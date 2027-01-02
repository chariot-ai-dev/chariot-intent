#include "link_service.hh"

#include <fcntl.h>
#include <sys/stat.h>
#include <unistd.h>

#include <cerrno>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <ctime>

namespace chairlink {
namespace v = vocab;

namespace {

constexpr long kPairingSeconds = 120;
constexpr uint64_t kHubMs = 2000, kProbeMs = 500, kCheckMs = 100, kStuckMs = 2000;
// A phone says a few records a second, pictures included. Far more is a broken one.
constexpr uint32_t kMessagesPerSecond = 100, kStopsPerSecond = 200;

// Whole, or not at all, and kept through a loss of power.
bool write_file(const std::string& dir, const std::string& path, const char* text) noexcept {
  const std::string tmp = path + ".new";
  const int fd = open(tmp.c_str(), O_WRONLY | O_CREAT | O_TRUNC | O_CLOEXEC, 0600);
  if (fd < 0) return false;
  const size_t n = strlen(text);
  bool ok = fchmod(fd, 0600) == 0 && write(fd, text, n) == static_cast<ssize_t>(n) && fsync(fd) == 0;
  close(fd);
  ok = ok && rename(tmp.c_str(), path.c_str()) == 0;
  const int d = open(dir.c_str(), O_RDONLY | O_DIRECTORY | O_CLOEXEC);
  ok = ok && d >= 0 && fsync(d) == 0;
  if (d >= 0) close(d);
  return ok;
}

uint64_t read_number(const std::string& path) noexcept {
  char text[32] = {};
  const int fd = open(path.c_str(), O_RDONLY | O_CLOEXEC);
  if (fd < 0) return 0;
  const ssize_t n = read(fd, text, sizeof text - 1);
  close(fd);
  return n > 0 ? strtoull(text, nullptr, 10) : 0;
}

// "18d1,2717": one to `most` of them, each four hex digits at most and not 0.
size_t read_vendors(const std::string& text, uint16_t* out, size_t most) noexcept {
  size_t n = 0;
  for (const char* p = text.c_str(); n < most;) {
    char* end = nullptr;
    const unsigned long v = strtoul(p, &end, 16);
    if (end == p || !v || v > 0xffff) return 0;
    out[n++] = static_cast<uint16_t>(v);
    if (!*end) return n;
    if (*end != ',') return 0;
    p = end + 1;
  }
  return 0;
}

}  // namespace

int Outbox::read(uint8_t* buf, int cap, int wait_ms) noexcept {
  pump();
  if (!inner_ || failed_) return -1;
  return inner_->read(buf, cap, wait_ms);
}

bool Outbox::write(const uint8_t* data, size_t len, int) noexcept {
  if (!inner_ || failed_) return false;
  if (at_ && n_ + len > kCapacity) memmove(buf_.get(), buf_.get() + at_, n_ - at_), n_ -= at_, at_ = 0;
  if (n_ + len > kCapacity) return false;  // the phone has not read for far too long
  memcpy(buf_.get() + n_, data, len);
  n_ += len;
  pump();
  return !failed_;
}

void Outbox::pump() noexcept {
  while (inner_ && !failed_ && at_ < n_) {
    const int w = inner_->write_some(buf_.get() + at_, n_ - at_);
    if (w < 0) failed_ = true;
    if (w <= 0) break;
    at_ += static_cast<size_t>(w);
  }
  if (at_ == n_) at_ = n_ = 0;
}

LinkService::LinkService(const ServiceConfig& config, ServiceHost& host)
    : cfg_(config),
      host_(host),
      facts_([] {
        timespec t;
        clock_gettime(CLOCK_MONOTONIC, &t);
        // The top bit keeps these numbers apart from those of a program that counts from one.
        return 0x80000000u | static_cast<uint32_t>(t.tv_sec * 1000 + t.tv_nsec / 1000000);
      }()),
      pictures_(config.pictures.c_str()) {}

LinkService::~LinkService() {
  session_.reset();
}

bool LinkService::start(uint64_t now, const char*& error) noexcept {
  if (started_) return true;
  if (cfg_.carrier != "usb" && cfg_.carrier != "tcp") return error = "carrier: usb or tcp", false;
  if (cfg_.carrier == "tcp" && cfg_.tcp_address != "127.0.0.1")
    return error = "tcp_address: only 127.0.0.1", false;
  n_vendors_ = read_vendors(cfg_.usb_vendors, vendors_, sizeof vendors_ / sizeof vendors_[0]);
  if (cfg_.carrier == "usb" && !n_vendors_) return error = "usb_vendors: one to eight, in hex, with commas", false;
  uint16_t hub_vendor = 0, hub_product = 0;
  if (!cfg_.usb_hub.empty() && !parse_hub_id(cfg_.usb_hub, hub_vendor, hub_product))
    return error = "usb_hub: vendor:product in hex, four digits each, or empty", false;
  if (cfg_.carrier == "usb") hub_.set(hub_vendor, hub_product);
  if (mkdir(cfg_.dir.c_str(), 0700) != 0 && errno != EEXIST) return error = "the link's folder cannot be made", false;
  struct stat st;
  if (lstat(cfg_.dir.c_str(), &st) != 0 || !S_ISDIR(st.st_mode) || st.st_uid != geteuid() || (st.st_mode & 077))
    return error = "the link's folder is not its own: a directory of its user, mode 0700", false;

  const std::string key = file("key");
  PublicKey pub{};
  if (access(key.c_str(), F_OK) != 0) {
    const std::string fresh = file("key.new");
    unlink(fresh.c_str());
    if (!keygen_file(fresh.c_str(), pub, error)) return false;
    if (rename(fresh.c_str(), key.c_str()) != 0) return error = "the key could not be kept", false;
  }
  if (!load_key_file(key.c_str(), key_, error)) return false;
  char hex[66];
  to_hex(key_.pub, hex);
  hex[64] = '\n', hex[65] = 0;
  if (!write_file(cfg_.dir, file("chair.pub"), hex)) return error = "the folder cannot be written", false;

  // A new boot number, on disk before anybody hears it.
  const uint64_t last = read_number(file("boot"));
  const uint64_t boot = last ? last + 1 : static_cast<uint64_t>(time(nullptr));
  char text[32];
  snprintf(text, sizeof text, "%llu\n", static_cast<unsigned long long>(boot));
  if (!write_file(cfg_.dir, file("boot"), text)) return error = "the folder cannot be written", false;

  journal_ = Journal(file("journal").c_str());
  if (journal_.broken()) host_.log("the journal cannot be read: every new request is refused until pairing anew");
  chair_cfg_.chair_id = cfg_.chair_id.c_str();
  chair_cfg_.boot = boot;
  chair_cfg_.source = cfg_.simulation ? v::Source::simulation_ : v::Source::live_;
  chair_cfg_.voice_moves = cfg_.simulation;
  side_ = std::make_unique<ChairSide>(static_cast<Port&>(*this), journal_, chair_cfg_);

  if (cfg_.carrier == "tcp") {
    if (!listener_.listen_loopback(cfg_.tcp_port)) return error = "cannot listen on 127.0.0.1", false;
    host_.log("carrier tcp on 127.0.0.1: development only");
  } else {
    usb_ = system_usb();
    if (!usb_) host_.log("carrier usb: built without libusb, or USB cannot be reached: no phone will be found");
  }
  now_ms_ = now;
  // Before the first phone is looked for.
  if (const std::string line = hub_.look(); !line.empty()) host_.log(line.c_str());
  next_hub_ms_ = now + kHubMs;
  started_ = true;
  return true;
}

void LinkService::connect(uint64_t now_ns) noexcept {
  ByteStream* stream = nullptr;
  Options opt;
  if (cfg_.carrier == "tcp") {
    if (listener_.accept(tcp_, 0)) stream = &tcp_;
  } else if (usb_ && now_ms_ >= next_probe_ms_) {
    next_probe_ms_ = now_ms_ + kProbeMs;
    // No settling wait here: a phone that was just asked is found at a later probe.
    for (size_t i = 0; i < n_vendors_ && !aoa_; i++) aoa_ = open_accessory(*usb_, vendors_[i], -1, AccessoryId{}, 0);
    stream = aoa_.get();
    opt.handshake_ms = 30000;  // the phone may still be asking its person
  }
  if (!stream) return;
  outbox_.over(stream);
  session_ = std::make_unique<Session>(outbox_, key_, static_cast<Handler&>(*this), opt);
  drained_ms_ = window_ms_ = now_ms_;
  messages_ = stop_bytes_ = 0;
  (void)now_ns;
}

void LinkService::disconnect() noexcept {
  session_.reset();
  outbox_.close();
  outbox_.over(nullptr);
  aoa_.reset();
  pictures_.drop();
  if (open_) side_->closed(now_ms_);
  open_ = false;
}

void LinkService::serve(uint64_t now_ns, int wait_ms) noexcept {
  bool alive = session_->step(now_ns, wait_ms);
  for (int i = 0; alive && session_->progressed() && i < 64; i++) alive = session_->step(now_ns, 0);
  outbox_.pump();
  if (!outbox_.waiting()) drained_ms_ = now_ms_;
  if (alive && now_ms_ - drained_ms_ >= kStuckMs) {
    host_.log("the phone does not read: the session ends");
    session_->close();
    alive = false;
  }
  if (alive && open_ && now_ms_ >= next_check_ms_) {
    next_check_ms_ = now_ms_ + kCheckMs;
    // Taking the pairing away at the chair ends the session and what still waits.
    if (!is_paired(file("paired").c_str(), peer_)) {
      host_.log("the phone is no longer paired");
      chair::Wish w;
      if (facts_.revoke(now_ms_, w)) host_.publish(w);
      session_->close();
      alive = false;
    }
  }
  if (!alive) disconnect();
}

void LinkService::step(uint64_t now_ns, int wait_ms) noexcept {
  if (!started_) return;
  now_ms_ = now_ns / 1000000u;
  if (now_ms_ >= next_hub_ms_) {
    next_hub_ms_ = now_ms_ + kHubMs;
    if (const std::string line = hub_.look(); !line.empty()) host_.log(line.c_str());
  }
  if (!session_) connect(now_ns);
  if (session_) serve(now_ns, wait_ms);

  // What the chair says. Also without a phone: the faults have their times.
  facts_.readings(side_->readings(), now_ms_);
  v::Fault f{};
  while (facts_.fault(f, now_ms_)) side_->fault(f, now_ms_);
  Progress p;
  while (facts_.progress(p, now_ms_)) side_->progress(p.request, p.phase, p.reason, p.observed_ms, now_ms_);
  uint64_t rules_ms = 0;
  if (facts_.stop_seen(rules_ms, now_ms_)) side_->rules_stopped(rules_ms, now_ms_);
  v::Question q{};
  // Not taken as said while nobody can hear it: a phone that comes while the chair still asks gets it then.
  if (side_->ready() && facts_.question(q, now_ms_)) side_->ask(0, q, now_ms_);
  else if (side_->asking() && !facts_.asking(now_ms_)) side_->withdraw(v::Reason::overtaken_, now_ms_);
  if (!open_) return;
  side_->tick(now_ms_);
  if (now_ms_ >= next_figures_ms_) {
    next_figures_ms_ = now_ms_ + chair_cfg_.state_ms;
    v::Figures fig{};
    if (facts_.figures(fig, now_ms_)) side_->figures(fig, now_ms_);
  }
}

void LinkService::stop() noexcept { host_.publish(facts_.stop(now_ms_)); }

v::Reason LinkService::wish(const v::Request& r) noexcept {
  Wishes w;
  const v::Reason no = facts_.wish(r, now_ms_, w);
  for (uint32_t i = 0; i < w.n; i++) host_.publish(w.w[i]);
  return no;
}

void LinkService::answered(uint32_t, bool agree) noexcept {
  chair::Wish w;
  if (facts_.answer(agree, now_ms_, w)) host_.publish(w);
}

void LinkService::cancelled(uint64_t request) noexcept {
  chair::Wish w;
  if (facts_.cancel(request, now_ms_, w)) host_.publish(w);
}

void LinkService::weather(const v::Weather& w) noexcept {
  // No message of the chair takes a weather warning yet.
  host_.log(w.active ? "a weather warning came: nothing on the chair takes it yet" : "a weather warning was withdrawn");
}

bool LinkService::picture(v::View view, uint64_t after, Picture& out) noexcept {
  PictureClient::Got got;
  const auto a = pictures_.get(static_cast<chair::PictureView>(view), after, now_ms_, got);
  picture_pending_ = a == PictureClient::Answer::pending;
  if (a != PictureClient::Answer::ready) return false;
  out.data = got.data;
  out.len = got.head.bytes;
  out.number = got.head.number;
  out.capture_ms = got.head.capture_ns / 1000000u;
  out.source = static_cast<uint8_t>(got.head.source) <= static_cast<uint8_t>(v::Source::replay_)
                   ? static_cast<v::Source>(got.head.source)
                   : v::Source::unset_;
  out.valid_mask = got.head.valid;
  return true;
}

// A person at the chair made the file "pair" in the link's folder, less than two minutes ago.
bool LinkService::pairing_allowed() noexcept {
  const std::string path = file("pair");
  struct stat st;
  if (lstat(path.c_str(), &st) != 0) return false;
  const long age = static_cast<long>(time(nullptr) - st.st_mtime);
  // Used or not, it goes: one file lets one phone in.
  if (unlink(path.c_str()) != 0) return false;
  return S_ISREG(st.st_mode) && age >= -2 && age <= kPairingSeconds;
}

bool LinkService::paired(const PublicKey& peer) noexcept {
  const std::string path = file("paired");
  if (is_paired(path.c_str(), peer)) return true;
  if (!pairing_allowed()) {
    host_.log("a phone that is not paired was turned away");
    return false;
  }
  // One phone. A new pairing starts its request numbers anew, and hears nothing of the old one's.
  const std::string journal = file("journal");
  if (unlink(journal.c_str()) != 0 && errno != ENOENT) return false;
  journal_ = Journal(journal.c_str());
  side_->forget();
  char hex[66];
  to_hex(peer, hex);
  hex[64] = '\n', hex[65] = 0;
  if (!write_file(cfg_.dir, path, hex)) return false;
  host_.log("a phone was paired");
  return true;
}

void LinkService::opened(const PublicKey& peer) noexcept {
  peer_ = peer;
  open_ = true;
  next_check_ms_ = now_ms_;
  host_.log("session open");
  side_->open(static_cast<Output&>(*this), now_ms_);
}

void LinkService::frame(const uint8_t* data, size_t len) noexcept {
  if (now_ms_ - window_ms_ >= 1000) window_ms_ = now_ms_, messages_ = stop_bytes_ = 0;
  const bool stop = len == 1 && data[0] == v::kStopByte;
  const bool flood = stop ? ++stop_bytes_ > kStopsPerSecond : ++messages_ > kMessagesPerSecond;
  // A stop is taken before anything is counted against its sender.
  if (flood && !stop) {
    host_.log("the phone says far too much: the session ends");
    session_->close();
    return;
  }
  const bool was = side_->update_needed();
  if (!side_->record(data, len, now_ms_)) {
    host_.log("the phone broke the protocol: the session ends");
    session_->close();
  } else if (!was && side_->update_needed()) {
    host_.log("update needed: the phone has another vocabulary; only clock and stop are taken");
  } else if (flood) {
    session_->close();
  }
}

void LinkService::ended(End why, const PublicKey&) noexcept {
  char text[96];
  snprintf(text, sizeof text, "session ended: %s", end_text(why));
  host_.log(text);
  if (session_ && session_->answer_refused() && why != End::closed_here)
    host_.log("the handshake was given up after the chair's answer: an older application (this chair speaks chair_link 2), "
              "or it expects another chair's key");
}

bool LinkService::send(const uint8_t* record, size_t len) noexcept { return session_ && session_->send(record, len); }

}  // namespace chairlink
