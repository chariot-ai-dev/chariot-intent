// The link service over TCP on the loopback address, with a phone of the test's: pairing at the chair, what outlasts a
// restart and a kill, connects and disconnects, a phone that misbehaves or does not read, and a picture service that
// is there or not. Usage: service_test (all of it).
#include <arpa/inet.h>
#include <fcntl.h>
#include <netinet/in.h>
#include <sys/socket.h>
#include <sys/stat.h>
#include <sys/un.h>
#include <sys/wait.h>
#include <unistd.h>
#include <utime.h>

#include <csignal>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <ctime>
#include <functional>
#include <memory>
#include <string>
#include <vector>

#include "link_service.hh"

#if defined(__SANITIZE_ADDRESS__)
extern "C" size_t __sanitizer_get_current_allocated_bytes();
static size_t held() { return __sanitizer_get_current_allocated_bytes(); }
#else
static size_t held() { return 0; }
#endif

using namespace chairlink;
namespace v = chairlink::vocab;
using Bytes = std::vector<uint8_t>;

static int failed = 0, checks = 0;
#define CHECK(x)                                                           \
  do {                                                                     \
    checks++;                                                              \
    if (!(x)) failed++, printf("FAIL %s:%d %s\n", __FILE__, __LINE__, #x); \
  } while (0)

static uint64_t real_ns() {
  timespec t;
  clock_gettime(CLOCK_MONOTONIC, &t);
  return uint64_t(t.tv_sec) * 1000000000u + uint64_t(t.tv_nsec);
}

struct Host : ServiceHost {
  std::vector<chair::Wish> wishes;
  uint64_t last_ns = 0;
  bool die_on_wish = false;
  std::string text;
  void publish(const chair::Wish& w) noexcept override {
    if (die_on_wish) raise(SIGKILL);  // killed between the journal and the receipt
    wishes.push_back(w);
    last_ns = real_ns();
  }
  void log(const char* t) noexcept override { text += t, text += '\n'; }
  size_t count(chair::WishKind k) const {
    size_t n = 0;
    for (const auto& w : wishes) n += w.kind == k;
    return n;
  }
};

struct Phone : Handler {
  KeyPair key;
  TcpStream stream;
  std::unique_ptr<Session> session;
  std::vector<std::unique_ptr<v::Record>> got;
  uint64_t boot = 0, seq = 0;
  uint32_t number = 0;
  bool over = false, greet = true;

  Phone() { generate(key); }
  bool paired(const PublicKey&) noexcept override { return true; }
  void frame(const uint8_t* d, size_t n) noexcept override {
    auto r = std::make_unique<v::Record>();
    if (!v::decode(pb::Reader(d, n), *r, false)) return;
    if (r->body == v::Record::Body::hello_ && greet) {
      boot = r->boot, number = r->session;
      send(v::Record::Body::hello_, [&](v::Record& x) {
        x.hello.base_version = 1;
        x.hello.vocab_hash.set(v::kVocabHash, 32);
        x.hello.boot = boot, x.hello.session = number;
      });
    }
    got.push_back(std::move(r));
  }
  void ended(End, const PublicKey&) noexcept override { over = true; }
  bool connect(int port) {
    got.clear(), over = false, seq = 0;
    if (!stream.connect_loopback(port)) return false;
    Options o;
    o.initiator = true, o.idle_ms = 0;
    session = std::make_unique<Session>(stream, key, *this, o);
    return true;
  }
  void leave() { session.reset(), stream.close(); }
  void step() {
    for (int i = 0; session && i < 64; i++)
      if (!session->step(real_ns(), 0) || !session->progressed()) break;
  }
  template <class F>
  bool send(v::Record::Body body, F fill) {
    auto r = std::make_unique<v::Record>();
    memset(static_cast<void*>(r.get()), 0, sizeof *r);
    r->boot = boot, r->session = number, r->seq = ++seq, r->body = body;
    fill(*r);
    Bytes b(v::kMaxRecord);
    pb::Writer w(b.data(), b.size());
    v::encode(w, *r);
    return !w.bad && session && session->send(b.data(), w.n);
  }
  bool stop() {
    const uint8_t x = v::kStopByte;
    return session && session->send(&x, 1);
  }
  bool wish(uint64_t id, v::WishKind kind = v::WishKind::go_on_, v::Origin origin = v::Origin::touch_,
            uint64_t created = 0) {
    return send(v::Record::Body::request_, [&](v::Record& x) {
      x.request.id = id, x.request.created_ms = created ? created : real_ns() / 1000000u;
      x.request.lifetime_ms = 5000, x.request.uncertainty_ms = 5, x.request.origin = origin;
      x.request.what = v::Request::What::wish_;
      x.request.wish.kind = kind;
    });
  }
  const v::Record* last(v::Record::Body body) const {
    for (size_t i = got.size(); i-- > 0;)
      if (got[i]->body == body) return got[i].get();
    return nullptr;
  }
  v::Receipt receipt(uint64_t id) const {
    for (size_t i = got.size(); i-- > 0;)
      if (got[i]->body == v::Record::Body::receipt_ && got[i]->receipt.request == id) return got[i]->receipt;
    return {};
  }
};

// A chair that is awake: fresh messages at every step.
static void live(LinkService& s) {
  const uint64_t now = real_ns();
  chair::Permit p;
  p.t_ns = now, p.valid_ms = 500;
  chair::Stick k;
  k.t_ns = now, k.link = true, k.driver = chair::Driver::nobody;
  chair::PoseAt at;
  at.t_ns = now, at.epoch = 1;
  s.facts().permit(p), s.facts().stick(k), s.facts().pose(at);
}
static void turn(LinkService& s, Phone& ph, int times = 20) {
  for (int i = 0; i < times; i++) {
    live(s);
    s.step(real_ns(), 1);
    ph.step();
  }
}
template <class F>
static bool until(LinkService& s, Phone& ph, F what, int ms = 2000) {
  for (const uint64_t end = real_ns() + uint64_t(ms) * 1000000u; real_ns() < end;) {
    turn(s, ph, 1);
    if (what()) return true;
  }
  return false;
}

// A new short folder (a local socket's path has little room), taken away again at the end.
static std::vector<std::string> folders;
static std::string folder() {
  std::string t = "/tmp/linkXXXXXX";
  if (!mkdtemp(t.data())) return std::string();
  folders.push_back(t);
  return t;
}
static void remove_folders() {
  for (const std::string& d : folders) {
    for (const char* name : {"key", "chair.pub", "boot", "journal", "paired", "pair"})
      unlink((d + "/link/" + name).c_str());
    rmdir((d + "/link").c_str());
    unlink((d + "/pictures.sock").c_str());
    rmdir(d.c_str());
  }
}
static ServiceConfig config(const std::string& dir) {
  ServiceConfig c;
  c.dir = dir + "/link";
  c.carrier = "tcp";
  c.tcp_port = 0;
  c.pictures = dir + "/pictures.sock";
  return c;
}
static void allow_pairing(const ServiceConfig& c, long age_s = 0) {
  const std::string f = c.dir + "/pair";
  close(open(f.c_str(), O_WRONLY | O_CREAT, 0600));
  utimbuf t{time(nullptr) - age_s, time(nullptr) - age_s};
  utime(f.c_str(), &t);
}
static bool start(LinkService& s) {
  const char* error = "";
  const bool ok = s.start(real_ns() / 1000000u, error);
  if (!ok) printf("start: %s\n", error);
  return ok;
}
static bool open_session(LinkService& s, Phone& ph) {
  return ph.connect(s.port()) && until(s, ph, [&] { return ph.last(v::Record::Body::state_) != nullptr; });
}
static bool turned_away(LinkService& s, Phone& ph) {
  return ph.connect(s.port()) && until(s, ph, [&] { return ph.over; }) && !ph.last(v::Record::Body::state_);
}

static void test_start_refuses() {
  const std::string d = folder();
  Host h;
  const char* error = "";
  ServiceConfig c = config(d);
  c.tcp_address = "0.0.0.0";
  CHECK(!LinkService(c, h).start(1, error));
  c = config(d), c.carrier = "usb", c.usb_vendors = "18d1,*";
  CHECK(!LinkService(c, h).start(1, error));
  c = config(d), c.carrier = "wifi";
  CHECK(!LinkService(c, h).start(1, error));
  c = config(d);
  mkdir(c.dir.c_str(), 0755), chmod(c.dir.c_str(), 0755);
  CHECK(!LinkService(c, h).start(1, error));
  chmod(c.dir.c_str(), 0700);
  CHECK(LinkService(c, h).start(1, error));
  struct stat st;
  CHECK(stat((c.dir + "/key").c_str(), &st) == 0 && (st.st_mode & 0777) == 0600);
  CHECK(stat((c.dir + "/chair.pub").c_str(), &st) == 0);
}

static void test_pairing_and_unpairing() {
  const std::string d = folder();
  const ServiceConfig c = config(d);
  Host h;
  LinkService s(c, h);
  CHECK(start(s));
  Phone a, b;
  CHECK(turned_away(s, a));
  allow_pairing(c, 121);  // too old
  CHECK(turned_away(s, a) && access((c.dir + "/pair").c_str(), F_OK) != 0);
  allow_pairing(c);
  CHECK(open_session(s, a) && access((c.dir + "/pair").c_str(), F_OK) != 0);
  a.leave();
  CHECK(turned_away(s, b));  // the file is used up
  CHECK(open_session(s, a));
  CHECK(a.wish(50) && until(s, a, [&] { return a.receipt(50).phase == v::Phase::accepted_; }));
  // Taken away at the chair: the session ends at once, and what waits is stopped.
  const size_t stops = h.count(chair::WishKind::stop);
  const uint64_t t0 = real_ns();
  unlink((c.dir + "/paired").c_str());
  CHECK(until(s, a, [&] { return a.over; }));
  CHECK(real_ns() - t0 < 500000000u && h.count(chair::WishKind::stop) == stops + 1);
  CHECK(turned_away(s, a));
  // Another phone: its numbers start anew, and it hears nothing of the old one's.
  allow_pairing(c);
  CHECK(open_session(s, b) && b.last(v::Record::Body::state_)->state.receipts.n == 0);
  CHECK(b.wish(1) && until(s, b, [&] { return b.receipt(1).phase == v::Phase::accepted_; }));
  b.leave();
  CHECK(turned_away(s, a));
}

static void test_wishes_voice_and_stop() {
  const std::string d = folder();
  ServiceConfig c = config(d);
  Host h;
  {
    LinkService s(c, h);
    CHECK(start(s));
    Phone p;
    allow_pairing(c);
    CHECK(open_session(s, p));
    CHECK(p.wish(1, v::WishKind::go_on_, v::Origin::voice_) &&
          until(s, p, [&] { return p.receipt(1).phase == v::Phase::refused_; }));
    CHECK(p.receipt(1).reason == v::Reason::not_allowed_ && h.wishes.empty());
    CHECK(p.wish(2, v::WishKind::go_on_, v::Origin{}) &&
          until(s, p, [&] { return p.receipt(2).reason == v::Reason::not_allowed_; }) && h.wishes.empty());
    CHECK(p.wish(3) && until(s, p, [&] { return h.count(chair::WishKind::go) == 1; }));
    CHECK(p.stop() && until(s, p, [&] { return p.last(v::Record::Body::stop_receipt_) != nullptr; }));
    CHECK(h.count(chair::WishKind::stop) == 1);
    CHECK(until(s, p, [&] { return p.last(v::Record::Body::stop_receipt_)->stop_receipt.rules_ms > 0; }));
    CHECK(until(s, p, [&] { return p.receipt(3).phase == v::Phase::failed_; }));
    CHECK(until(s, p, [&] { return p.last(v::Record::Body::figures_) != nullptr; }));
    CHECK(p.last(v::Record::Body::state_)->state.source == v::Source::live_);
  }
  c.simulation = true;
  LinkService s(c, h);
  CHECK(start(s));
  Phone p;
  allow_pairing(c);
  CHECK(open_session(s, p) && p.last(v::Record::Body::state_)->state.source == v::Source::simulation_);
  CHECK(p.wish(1, v::WishKind::go_on_, v::Origin::voice_) &&
        until(s, p, [&] { return p.receipt(1).phase == v::Phase::accepted_; }));
  CHECK(h.wishes.back().source == 2);
}

// Killed in the middle of a request: after the number is on disk, before any answer has left.
static void test_killed_in_the_middle() {
  const std::string d = folder();
  const ServiceConfig c = config(d);
  Phone p;
  int to_parent[2], from_parent[2];
  CHECK(pipe(to_parent) == 0 && pipe(from_parent) == 0);
  const uint64_t created = real_ns() / 1000000u;
  const pid_t child = fork();
  if (child == 0) {
    Host h;
    h.die_on_wish = true;
    LinkService s(c, h);
    if (!start(s)) _exit(1);
    allow_pairing(c);
    const int port = s.port();
    if (write(to_parent[1], &port, sizeof port) != sizeof port) _exit(1);
    for (int i = 0; i < 20000; i++) live(s), s.step(real_ns(), 1), usleep(500);  // without a phone a step does not wait
    _exit(2);
  }
  int port = 0;
  CHECK(read(to_parent[0], &port, sizeof port) == sizeof port);
  CHECK(p.connect(port));
  const auto wait_for = [&](auto what) {
    for (int i = 0; i < 3000 && !what(); i++) p.step(), usleep(1000);
    return what();
  };
  CHECK(wait_for([&] { return p.last(v::Record::Body::state_) != nullptr; }));
  const uint64_t boot = p.boot;
  CHECK(p.wish(9, v::WishKind::go_on_, v::Origin::touch_, created));
  int status = 0;
  CHECK(waitpid(child, &status, 0) == child && WIFSIGNALED(status) && WTERMSIG(status) == SIGKILL);
  p.leave();
  Host h;
  LinkService s(c, h);
  CHECK(start(s));
  CHECK(open_session(s, p) && p.boot == boot + 1);
  // The same again: its old answer, and the chair is not asked a second time.
  CHECK(p.wish(9, v::WishKind::go_on_, v::Origin::touch_, created) &&
        until(s, p, [&] { return p.receipt(9).request == 9; }));
  CHECK(p.receipt(9).phase == v::Phase::unknown_ && h.wishes.empty());
  CHECK(p.wish(8) && until(s, p, [&] { return p.receipt(8).reason == v::Reason::old_number_; }));
}

static int open_fds() {
  int n = 0;
  for (int fd = 0; fd < 1024; fd++) n += fcntl(fd, F_GETFD) != -1;
  return n;
}

static void test_thousand_connects() {
  const std::string d = folder();
  const ServiceConfig c = config(d);
  Host h;
  LinkService s(c, h);
  CHECK(start(s));
  Phone p;
  allow_pairing(c);
  CHECK(open_session(s, p));
  p.leave();
  int fds = 0, opened = 0;
  size_t bytes = 0;
  for (int i = 0; i < 1000; i++) {
    if (i % 3 == 0) {  // gone in the middle of the handshake
      TcpStream t;
      t.connect_loopback(s.port());
      const uint8_t junk[5] = {0, 0, 32, 1, 2};
      t.write(junk, sizeof junk, 10);
      s.step(real_ns(), 0);
      t.close();
    } else {
      opened += open_session(s, p);
      p.leave();
    }
    for (int k = 0; k < 100 && s.connected(); k++) s.step(real_ns(), 1);
    if (i == 100) fds = open_fds(), h.text.clear(), h.text.shrink_to_fit(), bytes = held();
  }
  h.text.clear(), h.text.shrink_to_fit();
  p.got.clear();
  CHECK(opened == 666 && open_fds() == fds && !s.connected());
  if (bytes) CHECK(held() < bytes + 100000);
  printf("  1000 connects: fds %d -> %d, heap %zu -> %zu bytes\n", fds, open_fds(), bytes, held());
}

static void test_misbehaving_phone() {
  const std::string d = folder();
  const ServiceConfig c = config(d);
  Host h;
  LinkService s(c, h);
  CHECK(start(s));
  Phone p;
  allow_pairing(c);
  CHECK(open_session(s, p));
  // Rubbish on the stream.
  const uint8_t junk[64] = {0, 0, 40, 9, 9, 9};
  p.stream.write(junk, sizeof junk, 100);
  CHECK(until(s, p, [&] { return !s.connected(); }));
  // A length over the bound.
  TcpStream t;
  CHECK(t.connect_loopback(s.port()));
  const uint8_t huge[3] = {0xff, 0xff, 0xff};
  t.write(huge, 3, 100);
  turn(s, p, 20);
  CHECK(!s.connected());
  // A record of the chair's own.
  CHECK(open_session(s, p));
  p.send(v::Record::Body::state_, [](v::Record&) {});
  CHECK(until(s, p, [&] { return p.over; }));
  // A flood.
  CHECK(open_session(s, p));
  for (int i = 0; i < 300; i++) p.send(v::Record::Body::clock_, [](v::Record&) {});
  CHECK(until(s, p, [&] { return p.over; }));
  // Silence of the phone ends it after two seconds, and the next one is served.
  CHECK(open_session(s, p));
  CHECK(until(s, p, [&] { return p.over; }, 3000));
  CHECK(open_session(s, p));
}

// The records carry no check of their own: what is damaged or malformed ends the session and is never a wish.
static void test_garbage() {
  const std::string d = folder();
  const ServiceConfig c = config(d);
  Host h;
  LinkService s(c, h);
  CHECK(start(s));
  Phone p;
  allow_pairing(c);
  CHECK(open_session(s, p));
  const auto ends = [&](const Bytes& bytes) {
    if (!open_session(s, p) || !p.session->send(bytes.data(), bytes.size())) return false;
    return until(s, p, [&] { return p.over; });
  };
  // A good request, then damaged: cut short, grown, of an unknown type, and noise.
  const auto record = [&] {
    auto r = std::make_unique<v::Record>();
    memset(static_cast<void*>(r.get()), 0, sizeof *r);
    r->boot = p.boot, r->session = p.number, r->seq = p.seq + 1, r->body = v::Record::Body::request_;
    r->request.id = 900, r->request.created_ms = real_ns() / 1000000u, r->request.lifetime_ms = 5000;
    r->request.origin = v::Origin::touch_, r->request.what = v::Request::What::wish_;
    r->request.wish.kind = v::WishKind::go_on_;
    Bytes b(v::kMaxRecord);
    pb::Writer w(b.data(), b.size());
    v::encode(w, *r);
    b.resize(w.n);
    return b;
  };
  CHECK(open_session(s, p));
  Bytes b = record();
  b.pop_back();
  CHECK(ends(b));
  CHECK(open_session(s, p));
  b = record(), b.push_back(0xff);
  CHECK(ends(b));
  CHECK(open_session(s, p));
  b = record(), b.insert(b.end(), {0xfa, 0x06, 0x00});  // field 111: no such body
  CHECK(ends(b));
  CHECK(ends(Bytes(100, 0xff)) && ends(Bytes(100, 0)) && ends(Bytes{'Y'}));
  unsigned seed = 7;
  for (int i = 0; i < 100; i++) {
    Bytes noise(1 + rand_r(&seed) % 300);
    for (uint8_t& x : noise) x = uint8_t(rand_r(&seed));
    if (noise.size() == 1 && noise[0] == v::kStopByte) continue;
    CHECK(ends(noise));
  }
  CHECK(h.count(chair::WishKind::go) == 0);
  // Over the bound: refused on the length.
  CHECK(open_session(s, p));
  const uint8_t over[3] = {0, 0x40, 1};
  p.stream.write(over, sizeof over, 100);
  CHECK(until(s, p, [&] { return p.over; }) && h.text.find("over its bound") != std::string::npos);
}

// A phone that still speaks chair_link 1 is turned away in the handshake, and the log says so.
static void test_old_phone() {
  const std::string d = folder();
  const ServiceConfig c = config(d);
  Host h;
  LinkService s(c, h);
  CHECK(start(s));
  allow_pairing(c);
  KeyPair key;
  generate(key);
  TcpStream t;
  CHECK(t.connect_loopback(s.port()));
  Handshake old(true, key, "chair_link 1", 12);
  uint8_t m[512] = {0, 0, 32}, p[64];
  size_t n = 0, pn = 0;
  CHECK(old.write(nullptr, 0, m + 3, sizeof m - 3, n) && n == 32 && t.write(m, 3 + n, 100));
  int got = 0;
  for (int i = 0; i < 200 && got < 99; i++) {
    s.step(real_ns(), 1);
    const int r = t.read(m + got, int(sizeof m) - got, 5);
    got += r > 0 ? r : 0;
  }
  CHECK(got == 99 && !old.read(m + 3, 96, p, sizeof p, pn));
  t.close();
  for (int i = 0; i < 200 && s.connected(); i++) s.step(real_ns(), 1);
  CHECK(!s.connected() && h.text.find("older application") != std::string::npos && h.wishes.empty());
  CHECK(access((c.dir + "/pair").c_str(), F_OK) == 0 && access((c.dir + "/paired").c_str(), F_OK) != 0);
}

// A picture service: answers one question at a time, as chair/picture.hh says.
struct Pictures {
  int listener = -1, fd = -1, asked = 0;
  std::vector<uint8_t> jpeg = std::vector<uint8_t>(200000, 0x5a);
  explicit Pictures(const std::string& path) {
    sockaddr_un a{};
    a.sun_family = AF_UNIX;
    strncpy(a.sun_path, path.c_str(), sizeof a.sun_path - 1);
    listener = socket(AF_UNIX, SOCK_STREAM | SOCK_NONBLOCK, 0);
    if (bind(listener, reinterpret_cast<sockaddr*>(&a), sizeof a) != 0 || listen(listener, 2) != 0) perror("pictures");
  }
  ~Pictures() { close(fd), close(listener); }
  void step(uint64_t number) {
    if (fd < 0) fd = accept4(listener, nullptr, nullptr, 0);
    if (fd < 0) return;
    chair::PictureAsk q;
    const ssize_t n = recv(fd, &q, sizeof q, MSG_DONTWAIT);
    if (n == 0) close(fd), fd = -1;
    if (n != sizeof q || q.magic != chair::kPictureMagic) return;
    asked++;
    chair::PictureHead head;
    head.view = q.view, head.source = chair::PictureSource::simulation, head.valid = 0xf;
    head.number = number, head.capture_ns = real_ns(), head.status = chair::PictureStatus::no_update;
    if (number > q.after) head.status = chair::PictureStatus::picture, head.bytes = uint32_t(jpeg.size());
    if (send(fd, &head, sizeof head, MSG_NOSIGNAL) != sizeof head) return;
    for (size_t at = 0; at < head.bytes;) {
      const ssize_t w = send(fd, jpeg.data() + at, head.bytes - at, MSG_NOSIGNAL | MSG_DONTWAIT);
      if (w > 0) at += size_t(w);
      if (pump) pump();
    }
  }
  std::function<void()> pump;
};

static void ask_picture(Phone& p, uint32_t request, uint64_t after) {
  p.send(v::Record::Body::picture_request_, [&](v::Record& x) {
    x.picture_request.request = request, x.picture_request.view = v::View::egg_, x.picture_request.after = after;
  });
}

// The chair asks (its rules' permission says so); the phone's yes becomes the chair's yes, once.
static void test_question() {
  const std::string d = folder();
  const ServiceConfig c = config(d);
  Host h;
  LinkService s(c, h);
  CHECK(start(s));
  Phone p;
  allow_pairing(c);
  CHECK(open_session(s, p));
  bool asks = true;
  const auto step = [&] {
    live(s);
    if (asks) {
      chair::Permit q;
      q.t_ns = real_ns(), q.valid_ms = 500, q.command = chair::Command::wait, q.reason = chair::Reason::asked;
      s.facts().permit(q);
    }
    s.step(real_ns(), 1), p.step();
  };
  const auto run = [&] { for (int i = 0; i < 100; i++) step(); };
  run();
  const v::Record* r = p.last(v::Record::Body::question_);
  CHECK(r && r->question.kind == v::QuestionKind::park_ && r->question.parent == 0);
  const uint32_t number = r ? r->question.id : 0;
  const auto answer = [&](uint64_t id, v::Origin origin) {
    p.send(v::Record::Body::request_, [&](v::Record& x) {
      x.request.id = id, x.request.created_ms = real_ns() / 1000000u, x.request.lifetime_ms = 5000;
      x.request.uncertainty_ms = 5, x.request.origin = origin;
      x.request.what = v::Request::What::answer_;
      x.request.answer.question = number, x.request.answer.answer = v::AnswerWord::agree_;
    });
    run();
  };
  answer(1, v::Origin::voice_);
  CHECK(p.receipt(1).reason == v::Reason::not_allowed_ && h.wishes.empty());
  answer(2, v::Origin::touch_);
  CHECK(p.receipt(2).phase == v::Phase::done_ && h.count(chair::WishKind::yes) == 1);
  answer(3, v::Origin::touch_);  // used up
  CHECK(p.receipt(3).reason == v::Reason::no_question_ && h.count(chair::WishKind::yes) == 1);
  // It asks no more, and asks again: the question of before is over.
  asks = false, run();
  asks = true, run();
  asks = false, run();
  CHECK(p.last(v::Record::Body::state_) && !p.last(v::Record::Body::state_)->state.has_question);
  answer(4, v::Origin::touch_);
  CHECK(p.receipt(4).reason == v::Reason::no_question_ && h.count(chair::WishKind::yes) == 1);
}

static void test_pictures() {
  const std::string d = folder();
  const ServiceConfig c = config(d);
  Host h;
  LinkService s(c, h);
  CHECK(start(s));
  Phone p;
  allow_pairing(c);
  CHECK(open_session(s, p));
  const auto chunk = [&] { return p.last(v::Record::Body::picture_chunk_); };
  // No service: no update, and nothing else suffers.
  ask_picture(p, 1, 0);
  CHECK(until(s, p, [&] { return chunk() != nullptr; }) && chunk()->picture_chunk.no_update);
  Pictures svc(c.pictures);
  svc.pump = [&] { live(s), s.step(real_ns(), 0), p.step(); };
  size_t got = 0;
  ask_picture(p, 2, 0);
  CHECK(until(s, p, [&] {
    svc.step(3);
    size_t n = 0;
    for (const auto& r : p.got)
      if (r->body == v::Record::Body::picture_chunk_ && r->picture_chunk.request == 2) n += r->picture_chunk.data.len;
    got = n;
    return n == svc.jpeg.size();
  }));
  CHECK(got == 200000 && chunk()->picture_chunk.number == 3 && chunk()->picture_chunk.valid_mask == 0xf);
  ask_picture(p, 3, 3);  // none newer
  CHECK(until(s, p, [&] { return svc.step(3), chunk()->picture_chunk.request == 3; }) &&
        chunk()->picture_chunk.no_update);
  // A service that never answers: no update after a second, states go on, a stop passes.
  ask_picture(p, 4, 3);
  const size_t before = p.got.size();
  const size_t stops = h.count(chair::WishKind::stop);
  p.stop();
  CHECK(until(s, p, [&] { return h.count(chair::WishKind::stop) == stops + 1; }, 100));
  uint64_t next_clock = 0;
  CHECK(until(s, p, [&] {
    if (real_ns() > next_clock) next_clock = real_ns() + 500000000u, p.send(v::Record::Body::clock_, [](v::Record&) {});
    return chunk()->picture_chunk.request == 4;
  }, 2500));
  CHECK(chunk()->picture_chunk.no_update && p.got.size() > before + 5);
}

// The phone stops reading while the chair keeps talking. The stop must still be read at once.
static void test_slow_reader() {
  const std::string d = folder();
  const ServiceConfig c = config(d);
  Host h;
  LinkService s(c, h);
  CHECK(start(s));
  Pictures svc(c.pictures);
  Phone p;
  allow_pairing(c);
  CHECK(open_session(s, p));
  const int small = 4096;
  int fd = -1;
  for (int i = 3; i < 1024 && fd < 0; i++) {  // the phone's socket: the one connected to the service's port
    sockaddr_in a{};
    socklen_t n = sizeof a;
    if (getpeername(i, reinterpret_cast<sockaddr*>(&a), &n) == 0 && a.sin_family == AF_INET && ntohs(a.sin_port) == s.port())
      fd = i;
  }
  setsockopt(fd, SOL_SOCKET, SO_RCVBUF, &small, sizeof small);
  uint64_t worst = 0, total = 0;
  int stops = 0;
  uint32_t request = 0;
  double blocked_ms = 0;
  size_t backlog = 0;
  // 1.2 s without the phone reading (the service gives up after 2 s): pictures asked all along, a stop every 100 ms.
  svc.pump = [&] { live(s), s.step(real_ns(), 0); };
  for (const uint64_t end = real_ns() + 1200000000u; real_ns() < end;) {
    ask_picture(p, ++request, 0);
    for (int i = 0; i < 100; i++) {
      live(s);
      const uint64_t a = real_ns();
      s.step(a, 0);
      const double ms = double(real_ns() - a) / 1e6;
      if (ms > blocked_ms) blocked_ms = ms;
      svc.step(request + 1);
      if (s.backlog() > backlog) backlog = s.backlog();
      usleep(1000);
    }
    const size_t before = h.count(chair::WishKind::stop);
    const uint64_t sent = real_ns();
    p.stop();
    while (h.count(chair::WishKind::stop) == before && real_ns() < sent + 1000000000u) live(s), s.step(real_ns(), 1);
    const uint64_t took = h.last_ns - sent;
    CHECK(h.count(chair::WishKind::stop) == before + 1);
    worst = took > worst ? took : worst;
    total += took, stops++;
  }
  printf("  slow reader: %d stops, to the chair in %.3f ms mean, %.3f ms worst; longest step %.3f ms\n", stops,
         double(total) / stops / 1e6, double(worst) / 1e6, blocked_ms);
  CHECK(worst < 50000000u);
  CHECK(backlog > 0);  // records really did wait: the phone was behind all along
  printf("  slow reader: %zu bytes waited in the service at most\n", backlog);
  // It goes on talking and never reads: the session ends, the service lives.
  uint64_t next_clock = 0;
  for (const uint64_t end = real_ns() + 8000000000u; s.connected() && real_ns() < end;) {
    if (real_ns() > next_clock) {
      next_clock = real_ns() + 100000000u;
      ask_picture(p, ++request, 0);
    }
    live(s), s.step(real_ns(), 0);
    svc.step(request + 1);
    usleep(1000);
  }
  CHECK(!s.connected() && h.text.find("does not read") != std::string::npos);
  CHECK(open_session(s, p));
}

int main() {
  signal(SIGPIPE, SIG_IGN);
  test_start_refuses();
  test_pairing_and_unpairing();
  test_wishes_voice_and_stop();
  test_killed_in_the_middle();
  test_thousand_connects();
  test_misbehaving_phone();
  test_garbage();
  test_old_phone();
  test_question();
  test_pictures();
  test_slow_reader();
  remove_folders();
  printf("service_test: %d checks, %d failed\n", checks, failed);
  return failed ? 1 : 0;
}
