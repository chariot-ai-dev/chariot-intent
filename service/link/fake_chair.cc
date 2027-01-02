// A fake chair for whoever writes the phone's side: the link's real transport and record layer (chair_side), a script
// of readings, and test pictures. Nothing here drives anything.
#include <poll.h>
#include <unistd.h>

#include <algorithm>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <ctime>
#include <fstream>
#include <sstream>
#include <string>
#include <vector>

#include "usb_hub.hh"
#include "carrier_aoa.hh"
#include "carrier_tcp.hh"
#include "chair_side.hh"
#include "test_picture.hh"

using namespace chairlink;
namespace v = chairlink::vocab;

namespace {

uint64_t now_ns() {
  timespec t;
  clock_gettime(CLOCK_MONOTONIC, &t);
  return uint64_t(t.tv_sec) * 1000000000u + uint64_t(t.tv_nsec);
}
uint64_t now_ms() { return now_ns() / 1000000u; }  // the records' time; the session counts nanoseconds

// The value of a word of the contract, or 0.
template <size_t N>
int word(const char* const (&words)[N], const std::string& w) {
  for (size_t i = 1; i < N; i++)
    if (w == words[i]) return int(i);
  return 0;
}

struct Switches {
  std::vector<std::pair<std::string, int>> freeze;  // reading, seconds into the session
  int silent = -1, restart = -1;
};

// One line of the script into the readings, or a fault. False: not understood.
bool apply(const std::string& line, ChairSide& side, uint64_t now) {
  std::istringstream in(line);
  std::string what, a, b, c, d;
  in >> what >> a >> b >> c >> d;
  v::State& s = side.readings();
  const auto mark = [&](auto& r) { r.sample_ms = now, r.valid = true; };
  if (what == "drives") return mark(s.drives), (s.drives.who = v::Driver(word(v::kDriverWords, a))) != v::Driver::unset_;
  if (what == "brake") return mark(s.brake), (s.brake.brake = v::Brake(word(v::kBrakeWords, a))) != v::Brake::unset_;
  if (what == "standstill") return mark(s.standstill), s.standstill.still = a == "yes", a == "yes" || a == "no";
  if (what == "pace") return mark(s.pace), (s.pace.pace = v::Pace(word(v::kPaceWords, a))) != v::Pace::unset_;
  if (what == "start") {
    mark(s.start);
    s.start.may_start = a == "yes";
    s.start.no_start = v::End(word(v::kEndWords, b));
    return a == "yes" || (a == "no" && s.start.no_start != v::End::unset_);
  }
  if (what == "leg_end") return mark(s.leg_end), (s.leg_end.end = v::End(word(v::kEndWords, a))) != v::End::unset_;
  if (what == "weather")
    return mark(s.weather), (s.weather.weather = v::WeatherWord(word(v::kWeatherWordWords, a))) != v::WeatherWord::unset_;
  if (what == "fork") {
    mark(s.fork);
    s.fork.id = uint32_t(atoi(a.c_str()));
    const auto has = [&](const char* w) { return b == w || c == w || d == w; };
    s.fork.left = has("left"), s.fork.right = has("right"), s.fork.straight = has("straight");
    return true;
  }
  if (what == "margin") {
    if (a == "clear") return s.margin.n = 0, true;
    v::MarginReading* m = s.margin.add();
    if (!m) return false;
    mark(*m);
    m->side = v::Side(word(v::kSideWords, a));
    m->kind = v::MarginKind(word(v::kMarginKindWords, b));
    m->band = v::Band(word(v::kBandWords, c));
    return m->side != v::Side::unset_ && m->kind != v::MarginKind::unset_ && m->band != v::Band::unset_;
  }
  if (what == "fault") {
    v::Fault f{};
    f.system = v::FaultSystem(word(v::kFaultSystemWords, a));
    f.event = v::FaultEvent(word(v::kFaultEventWords, b));
    f.weight = v::FaultWeight(word(v::kFaultWeightWords, c));
    f.drive = v::FaultDrive(word(v::kFaultDriveWords, d));
    f.episode = 1;
    f.observed_ms = now;
    if (f.system == v::FaultSystem::unset_ || f.event == v::FaultEvent::unset_) return false;
    side.fault(f, now);
    return true;
  }
  return false;
}

struct Script {
  std::vector<std::string> start;
  std::vector<std::vector<std::string>> changes;
  bool load(const std::string& path) {
    std::ifstream f(path);
    std::string line;
    std::vector<std::string>* to = nullptr;
    while (std::getline(f, line)) {
      if (line.empty() || line[0] == '#') continue;
      if (line == "[start]") to = &start;
      else if (line == "[change]") changes.emplace_back(), to = &changes.back();
      else if (to) to->push_back(line);
    }
    return !start.empty();
  }
};

// Each reading's sample time moves on while its source "lives"; a frozen one keeps the last.
void sample(ChairSide& side, const Switches& sw, uint64_t since_ms, uint64_t now) {
  v::State& s = side.readings();
  const auto frozen = [&](const char* name) {
    return std::any_of(sw.freeze.begin(), sw.freeze.end(), [&](const std::pair<std::string, int>& f) {
      return f.first == name && since_ms >= uint64_t(f.second) * 1000;
    });
  };
  const auto live = [&](auto& r, const char* name) {
    if (r.sample_ms && !frozen(name)) r.sample_ms = now, r.valid = true;
  };
  live(s.drives, "drives"), live(s.brake, "brake"), live(s.standstill, "standstill"), live(s.pace, "pace");
  live(s.start, "start"), live(s.leg_end, "leg_end"), live(s.fork, "fork"), live(s.weather, "weather");
  for (size_t i = 0; i < s.margin.n; i++) live(s.margin.at[i], "margin");
}

// A wish is accepted; a turn or a parking is first asked about. What is accepted runs a second later and is done
// three seconds later.
struct Chair : Port, Handler, Output {
  const Script& script;
  const Switches& sw;
  ChairSide* side = nullptr;
  Session* session = nullptr;
  std::string paired_path;
  bool pair_next = false, stopped = false, muted = false;
  uint64_t opened_ms = 0, next_change = 0;
  size_t change = 0;
  struct Job {
    uint64_t request, since;
    int done;
    bool ask;
  };
  std::vector<Job> jobs;
  std::vector<uint8_t> jpeg;
  uint64_t picture_number = 0;

  Chair(const Script& s, const Switches& w) : script(s), sw(w) {}

  void stop() noexcept override {
    puts("STOP");
    stopped = true;
    jobs.clear();
    const uint64_t now = now_ms();
    apply("drives nobody", *side, now), apply("pace stand", *side, now), apply("start no stop", *side, now);
  }
  v::Reason wish(const v::Request& r) noexcept override {
    printf("wish %s, request %llu\n", v::kWishKindWords[int(r.wish.kind)], (unsigned long long)r.id);
    const bool ask = r.wish.kind == v::WishKind::turn_at_ || r.wish.kind == v::WishKind::park_at_;
    if (r.wish.kind == v::WishKind::go_on_ || r.wish.kind == v::WishKind::resume_plan_) stopped = false;
    jobs.push_back({r.id, now_ms(), 0, ask});
    return v::Reason::unset_;
  }
  void answered(uint32_t q, bool agree) noexcept override { printf("question %u: %s\n", q, agree ? "agree" : "never_mind"); }
  void weather(const v::Weather& w) noexcept override { printf("weather warning %s\n", w.active ? "on" : "off"); }
  bool picture(v::View view, uint64_t after, Picture& out) noexcept override {
    const uint64_t number = now_ms() / 500;  // two new pictures a second
    if (number <= after) return false;
    if (number != picture_number || jpeg.empty()) jpeg = test_jpeg(uint32_t(number + int(view)), 40000), picture_number = number;
    out.data = jpeg.data(), out.len = jpeg.size(), out.number = number, out.capture_ms = number * 500;
    out.source = v::Source::simulation_, out.valid_mask = 0xf;
    return true;
  }

  bool send(const uint8_t* d, size_t n) noexcept override { return muted || (session && session->send(d, n)); }

  bool paired(const PublicKey& peer) noexcept override {
    if (is_paired(paired_path.c_str(), peer)) return true;
    char hex[65];
    to_hex(peer, hex);
    if (pair_next && add_paired(paired_path.c_str(), peer)) {
      pair_next = false;  // one key, once
      printf("paired %s\n", hex);
      return true;
    }
    printf("unpaired %s\n", hex);
    return false;
  }
  void opened(const PublicKey&) noexcept override {
    puts("session open");
    opened_ms = now_ms();
    next_change = opened_ms + 2000;
    muted = false;
    side->open(*this, opened_ms);
  }
  void frame(const uint8_t* data, size_t len) noexcept override {
    const bool was = side->update_needed();
    if (!side->record(data, len, now_ms())) {
      puts("the phone broke the protocol");
      session->close();
    } else if (!was && side->update_needed()) {
      puts("update needed: the phone has another vocabulary; only clock and stop");
    }
  }
  void ended(End why, const PublicKey&) noexcept override {
    printf("session ended: %s\n", end_text(why));
    if (session && session->answer_refused() && why != End::closed_here)
      puts("the handshake was given up after the chair's answer: an older application (chair_link 1), or another chair's key");
    side->closed(now_ms());
    jobs.clear();
  }

  void work(uint64_t now) {
    if (now >= next_change && !stopped && !script.changes.empty()) {
      next_change = now + 2000;
      for (const auto& l : script.changes[change++ % script.changes.size()]) apply(l, *side, now);
    }
    sample(*side, sw, now - opened_ms, now);
    for (auto& j : jobs) {
      if (j.ask) {
        v::Question q{};
        q.kind = v::QuestionKind::start_;
        j.ask = false;
        side->ask(j.request, q, now);
      } else if (j.done == 0 && now >= j.since + 1000 &&
                 side->progress(j.request, v::Phase::executing_, v::Reason::unset_, now, now)) {
        j.done = 1;
      } else if (j.done == 1 && now >= j.since + 3000 &&
                 side->progress(j.request, v::Phase::done_, v::Reason::unset_, now, now)) {
        j.done = 2;
      }
    }
    if (sw.silent >= 0 && !muted && now - opened_ms >= uint64_t(sw.silent) * 1000) {
      muted = true;
      puts("silent: nothing more is sent");
    }
  }
};

// One session. True if the chair is to restart.
bool run(ByteStream& stream, const KeyPair& key, Chair& chair, const Options& opt) {
  Session s(stream, key, chair, opt);
  chair.session = &s;
  bool restart = false;
  for (;;) {
    // All that has come, before anything more goes out: a stop is looked at between any two records.
    bool alive = s.step(now_ns(), 5);
    for (int i = 0; alive && s.progressed() && i < 64; i++) alive = s.step(now_ns(), 0);
    if (!alive) break;
    if (!s.open()) continue;
    const uint64_t now = now_ms();
    chair.work(now);
    chair.side->tick(now);
    if (chair.sw.restart >= 0 && now - chair.opened_ms >= uint64_t(chair.sw.restart) * 1000) {
      restart = true;
      s.close();
      break;
    }
  }
  chair.session = nullptr;
  fflush(stdout);
  return restart;
}

// Says on the terminal what the phone does with the accessory requests: each new line once, not at every probe.
struct Said {
  std::string last;
  void say(const std::string& t) {
    if (t == last) return;
    last = t;
    printf("usb: %s\n", t.c_str());
    fflush(stdout);
  }
};

struct LoggedDevice : UsbDevice {
  std::unique_ptr<UsbDevice> d;
  Said& said;
  LoggedDevice(std::unique_ptr<UsbDevice> dev, Said& s) : d(std::move(dev)), said(s) {}
  int control(bool in, uint8_t request, uint16_t index, uint8_t* data, uint16_t len) noexcept override {
    const int n = d->control(in, request, index, data, len);
    if (request == 51)
      said.say(n == 2 ? "the phone speaks accessory protocol " + std::to_string(data[0] | data[1] << 8)
                      : "no answer to the accessory protocol request: not a phone that takes it");
    else if (n < 0)
      said.say("accessory request " + std::to_string(request) + " failed");
    else if (request == 53)
      said.say("asked into accessory mode; waiting for it to come back as 18d1:2d00..2d05");
    return n;
  }
  bool claim() noexcept override {
    const bool ok = d->claim();
    said.say(ok ? "accessory interface claimed; waiting for the application's handshake"
                : "the accessory interface cannot be claimed");
    return ok;
  }
  int bulk_in(uint8_t* data, int cap, int wait_ms) noexcept override { return d->bulk_in(data, cap, wait_ms); }
  int bulk_out(const uint8_t* data, int len, int wait_ms) noexcept override { return d->bulk_out(data, len, wait_ms); }
};

void look_at(HubWatch& hub) {
  const std::string line = hub.look();
  if (!line.empty()) puts(line.c_str());
}

struct LoggedHost : UsbHost {
  UsbHost& h;
  Said said;
  explicit LoggedHost(UsbHost& host) : h(host) {}
  std::unique_ptr<UsbDevice> open(uint16_t vendor, int product) noexcept override {
    auto d = h.open(vendor, product);
    if (!d) return d;
    return std::make_unique<LoggedDevice>(std::move(d), said);
  }
};

int usage() {
  fputs(
      "fake_chair keygen FILE                   make the chair's key (mode 0600), print its public half\n"
      "fake_chair (--tcp PORT | --usb VID[:PID]) --key FILE --paired FILE [--pair]\n"
      "           [--script FILE] [--journal FILE] [--once] [--idle SECONDS] [--serial TEXT]\n"
      "           [--freeze READING[@S]] [--wrong-hash] [--silent S] [--restart S]\n"
      "  --tcp         listen on 127.0.0.1:PORT (with a phone: adb reverse tcp:PORT tcp:PORT)\n"
      "  --usb         the cable: the phone's USB vendor (and product) id, in hex\n"
      "  --usb-hub     keep this hub (its USB 3 half, vvvv:pppp) at high speed, e.g. 0451:8140\n"
      "  --pair        accept one new phone key, once\n"
      "  --freeze      S seconds into a session this reading's samples stop while the link runs (may be repeated)\n"
      "  --wrong-hash  offer another vocabulary hash\n"
      "  --silent      S seconds into a session send nothing more\n"
      "  --restart     after S seconds end the session and come back with a new boot number (once)\n"
      "  --idle        end a session after so long without a record (default 2, as the chair; 0: never)\n",
      stderr);
  return 2;
}

}  // namespace

int main(int argc, char** argv) {
  setvbuf(stdout, nullptr, _IOLBF, 0);  // into a journal or a pipe too, each line as it happens
  std::vector<std::string> a(argv + 1, argv + argc);
  const char* error = "";
  if (a.size() == 2 && a[0] == "keygen") {
    PublicKey pub;
    if (!keygen_file(a[1].c_str(), pub, error)) return fprintf(stderr, "%s\n", error), 1;
    char hex[65];
    to_hex(pub, hex);
    printf("%s\n", hex);
    return 0;
  }
  std::string key_path, paired_path, script_path, journal_path, usb, usb_hub, serial = "0";
  int port = -1;
  bool pair = false, once = false, wrong_hash = false;
  Switches sw;
  Options opt;
  for (size_t i = 0; i < a.size(); i++) {
    const auto value = [&]() { return i + 1 < a.size() ? a[++i] : std::string(); };
    if (a[i] == "--tcp") port = atoi(value().c_str());
    else if (a[i] == "--usb") usb = value();
    else if (a[i] == "--usb-hub") usb_hub = value();
    else if (a[i] == "--key") key_path = value();
    else if (a[i] == "--paired") paired_path = value();
    else if (a[i] == "--script") script_path = value();
    else if (a[i] == "--journal") journal_path = value();
    else if (a[i] == "--serial") serial = value();
    else if (a[i] == "--idle") opt.idle_ms = atoi(value().c_str()) * 1000;
    else if (a[i] == "--pair") pair = true;
    else if (a[i] == "--once") once = true;
    else if (a[i] == "--wrong-hash") wrong_hash = true;
    else if (a[i] == "--silent") sw.silent = atoi(value().c_str());
    else if (a[i] == "--restart") sw.restart = atoi(value().c_str());
    else if (a[i] == "--freeze") {
      const std::string f = value();
      const size_t at = f.find('@');
      sw.freeze.push_back({f.substr(0, at), at == std::string::npos ? 0 : atoi(f.c_str() + at + 1)});
    } else return usage();
  }
  if (key_path.empty() || paired_path.empty() || (port < 0) == usb.empty()) return usage();
  HubWatch hub;
  uint16_t hub_vendor = 0, hub_product = 0;
  if (!usb_hub.empty()) {
    if (usb.empty() || !parse_hub_id(usb_hub, hub_vendor, hub_product)) return usage();
    hub.set(hub_vendor, hub_product);
  }
  if (script_path.empty()) {
    const std::string self = argv[0];
    script_path = self.substr(0, self.find_last_of('/') + 1) + "fake_chair_script.txt";
    if (access(script_path.c_str(), R_OK) != 0) script_path = "fake_chair_script.txt";
  }
  Script script;
  if (!script.load(script_path)) return fprintf(stderr, "no script in %s\n", script_path.c_str()), 1;
  KeyPair key;
  if (!load_key_file(key_path.c_str(), key, error)) return fprintf(stderr, "%s\n", error), 1;
  char hex[65];
  to_hex(key.pub, hex);
  printf("the chair's public key: %s\n", hex);

  Journal journal(journal_path.empty() ? nullptr : journal_path.c_str());
  Chair chair(script, sw);
  chair.paired_path = paired_path;
  chair.pair_next = pair;
  ChairConfig cfg;
  cfg.chair_id = "fake-chair";
  cfg.source = v::Source::simulation_;
  cfg.voice_moves = true;
  cfg.boot = uint64_t(time(nullptr));
  if (wrong_hash) cfg.vocab_hash[0] ^= 1;
  auto side = std::make_unique<ChairSide>(chair, journal, cfg);
  chair.side = side.get();
  const auto begin = [&]() {
    for (const auto& l : script.start)
      if (!apply(l, *side, now_ms())) fprintf(stderr, "script: not understood: %s\n", l.c_str());
  };
  begin();
  const auto restarted = [&]() {
    cfg.boot++;
    sw.restart = -1;
    side = std::make_unique<ChairSide>(chair, journal, cfg);
    chair.side = side.get();
    chair.stopped = false;
    chair.change = 0;
    begin();
    printf("restarted, boot %llu\n", (unsigned long long)cfg.boot);
  };

  if (port >= 0) {
    TcpListener l;
    if (!l.listen_loopback(port)) return fprintf(stderr, "cannot listen on 127.0.0.1:%d\n", port), 1;
    printf("listening on 127.0.0.1:%d\n", l.port());
    fflush(stdout);
    for (;;) {
      TcpStream s;
      if (!l.accept(s, 1000)) continue;
      if (run(s, key, chair, opt)) restarted();
      else if (once) return 0;
    }
  }

  auto host = system_usb();
  if (!host) return fputs("built without USB (libusb), or USB cannot be reached\n", stderr), 1;
  char* end = nullptr;
  const long vendor = strtol(usb.c_str(), &end, 16);
  const long product = *end == ':' ? strtol(end + 1, nullptr, 16) : -1;
  if (vendor <= 0 || vendor > 0xffff || product > 0xffff) return usage();
  AccessoryId id;
  id.serial = serial.c_str();
  opt.handshake_ms = 30000;  // the phone may still be asking its person
  puts("waiting for the phone on USB");
  fflush(stdout);
  LoggedHost logged(*host);
  for (;;) {
    look_at(hub);  // at the start, and after a hub reset
    auto s = open_accessory(logged, uint16_t(vendor), int(product), id);
    if (!s) {
      poll(nullptr, 0, 500);
      continue;
    }
    if (run(*s, key, chair, opt)) restarted();
    else if (once) return 0;
  }
}
