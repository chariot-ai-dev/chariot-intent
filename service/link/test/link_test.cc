// The transport's tests: no phone, no device, no network. `link_test` runs them; `link_test fuzz SECONDS` feeds
// random and damaged input.
#include <sys/stat.h>
#include <unistd.h>

#include <algorithm>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <ctime>
#include <deque>
#include <string>
#include <vector>

#include "carrier_aoa.hh"
#include "carrier_tcp.hh"
#include "usb_hub.hh"

using namespace chairlink;
using Bytes = std::vector<uint8_t>;

static int failed = 0, checks = 0;
#define CHECK(x)                                                     \
  do {                                                               \
    checks++;                                                        \
    if (!(x)) failed++, printf("FAIL %s:%d %s\n", __FILE__, __LINE__, #x); \
  } while (0)

// A stream in memory: what is written waits in `out` until the test moves it; `in` is what is read.
struct Pipe : ByteStream {
  std::deque<uint8_t> in;
  Bytes out;
  bool ended = false, closed = false, refuse_write = false;
  int chunk = 1 << 30;
  int read(uint8_t* b, int cap, int) noexcept override {
    if (closed) return -1;
    if (in.empty()) return ended ? -1 : 0;
    int n = std::min({cap, chunk, int(in.size())});
    for (int i = 0; i < n; i++) b[i] = in.front(), in.pop_front();
    return n;
  }
  bool write(const uint8_t* d, size_t n, int) noexcept override {
    if (closed || refuse_write) return false;
    out.insert(out.end(), d, d + n);
    return true;
  }
  void close() noexcept override { closed = true; }
};

struct Rec : Handler {
  bool accept = true, up = false;
  int ends = 0;
  End why = End::none;
  PublicKey peer{};
  std::vector<std::string> frames;
  bool paired(const PublicKey& k) noexcept override { return peer = k, accept; }
  void opened(const PublicKey&) noexcept override { up = true; }
  void frame(const uint8_t* d, size_t n) noexcept override { frames.emplace_back(reinterpret_cast<const char*>(d), n); }
  void ended(End e, const PublicKey&) noexcept override { why = e, ends++; }
};

struct Link {
  KeyPair chair_key, phone_key;
  Pipe cp, pp;
  Rec cr, pr;
  Options co, po;
  std::unique_ptr<Session> chair, phone;
  uint64_t t = 1000000000;
  Link() {
    generate(chair_key), generate(phone_key);
    po.initiator = true;
    make();
  }
  void make() {
    chair = std::make_unique<Session>(cp, chair_key, cr, co);
    phone = std::make_unique<Session>(pp, phone_key, pr, po);
  }
  static void drain(Session& s, Pipe& p, uint64_t t) {
    do s.step(t, 0);
    while (!p.in.empty() && s.why() == End::none);
    s.step(t, 0);
  }
  static void move(Pipe& from, Pipe& to) {
    to.in.insert(to.in.end(), from.out.begin(), from.out.end());
    from.out.clear();
  }
  // The three messages, each passed through `damage` on its way.
  template <class F>
  void shake(F damage) {
    phone->step(t, 0);
    damage(0, pp.out), move(pp, cp), drain(*chair, cp, t);
    damage(1, cp.out), move(cp, pp), drain(*phone, pp, t);
    damage(2, pp.out), move(pp, cp), drain(*chair, cp, t);
  }
  void shake() {
    shake([](int, Bytes&) {});
  }
};

static Bytes bytes(const std::string& s) { return Bytes(s.begin(), s.end()); }
static bool send(Session& s, const std::string& f) { return s.send(bytes(f).data(), f.size()); }
static void header(Bytes& b, size_t n) { b = {uint8_t(n >> 16), uint8_t(n >> 8), uint8_t(n)}; }

static void test_good() {
  for (int chunk : {1, 7, 1 << 30}) {
    Link l;
    l.cp.chunk = l.pp.chunk = chunk;
    l.shake();
    CHECK(l.chair->open() && l.phone->open() && l.cr.up && l.pr.up);
    CHECK(l.cr.peer == l.phone_key.pub && l.pr.peer == l.chair_key.pub);
    CHECK(send(*l.phone, "X") && send(*l.phone, "y") && !send(*l.phone, "") && l.phone->open());
    Link::move(l.pp, l.cp), Link::drain(*l.chair, l.cp, l.t);
    CHECK(l.cr.frames == (std::vector<std::string>{"X", "y"}));
    CHECK(send(*l.chair, "state"));
    Link::move(l.cp, l.pp), Link::drain(*l.phone, l.pp, l.t);
    CHECK(l.pr.frames.size() == 1 && l.pr.frames[0] == "state");
  }
}

static void test_wrong_prologue_and_key() {
  KeyPair a, b, other;
  generate(a), generate(b), generate(other);
  uint8_t m[512], p[64];
  size_t n, pn;
  {
    Handshake i(true, a), r(false, b, "chair_link 9", 12);
    CHECK(i.write(nullptr, 0, m, sizeof m, n) && r.read(m, n, p, sizeof p, pn));
    CHECK(r.write(nullptr, 0, m, sizeof m, n) && !i.read(m, n, p, sizeof p, pn));
    CHECK(!i.write(nullptr, 0, m, sizeof m, n));  // dead after a failure
  }
  {  // a third message made with another handshake's keys
    Handshake i(true, a), i2(true, other), r(false, b), r2(false, b);
    uint8_t m2[512];
    size_t n2;
    CHECK(i.write(nullptr, 0, m, sizeof m, n) && r.read(m, n, p, sizeof p, pn) && r.write(nullptr, 0, m, sizeof m, n));
    CHECK(i2.write(nullptr, 0, m2, sizeof m2, n2) && r2.read(m2, n2, p, sizeof p, pn) &&
          r2.write(nullptr, 0, m2, sizeof m2, n2) && i2.read(m2, n2, p, sizeof p, pn) &&
          i2.write(nullptr, 0, m2, sizeof m2, n2));
    CHECK(!r.read(m2, n2, p, sizeof p, pn) && !r.done());
  }
  {  // all zero as their ephemeral key: the shared secret would be zero
    Handshake r(false, b);
    uint8_t zero[32] = {};
    CHECK(r.read(zero, 32, p, sizeof p, pn) && !r.write(nullptr, 0, m, sizeof m, n) && !r.done());
  }
  {  // a payload goes through
    Handshake i(true, a), r(false, b);
    CHECK(i.write(nullptr, 0, m, sizeof m, n) && r.read(m, n, p, sizeof p, pn));
    CHECK(r.write(reinterpret_cast<const uint8_t*>("chair"), 5, m, sizeof m, n) && i.read(m, n, p, sizeof p, pn));
    CHECK(pn == 5 && memcmp(p, "chair", 5) == 0);
    CHECK(i.write(nullptr, 0, m, sizeof m, n) && r.read(m, n, p, sizeof p, pn) && r.done() && r.peer() == a.pub);
  }
}

static void test_unpaired() {
  Link l;
  l.cr.accept = false;
  l.shake();
  CHECK(l.chair->why() == End::unpaired && !l.cr.up && l.cr.peer == l.phone_key.pub && l.cp.closed);
  CHECK(!send(*l.chair, "x") && l.cr.ends == 1);
}

// Every bit of every byte of the three messages, header and body: the chair never opens.
static void test_bit_flips() {
  size_t total = 0, opened = 0;
  Bytes sizes[3];
  Link probe;
  size_t len[3] = {};
  probe.shake([&](int m, Bytes& b) { len[m] = b.size(); });
  for (int msg = 0; msg < 3; msg++)
    for (size_t at = 0; at < len[msg]; at++)
      for (int bit = 0; bit < 8; bit++) {
        Link l;
        l.shake([&](int m, Bytes& b) {
          if (m == msg && at < b.size()) b[at] ^= uint8_t(1 << bit);
        });
        // A longer length leaves the reader waiting: the stream then ends.
        l.cp.ended = true, l.pp.ended = true;
        Link::drain(*l.chair, l.cp, l.t), Link::drain(*l.phone, l.pp, l.t);
        total++;
        opened += l.cr.up || !l.cr.frames.empty() || l.chair->why() == End::none;
      }
  CHECK(total == (35 + 99 + 67) * 8 && opened == 0);
}

static void test_cut() {
  Link probe;
  probe.shake();
  send(*probe.phone, "hello");
  const size_t total = 35 + 67 + 3 + 5;  // what the chair reads
  for (size_t cut = 0; cut < total; cut++) {
    Link l;
    size_t left = cut;
    auto trim = [&](int m, Bytes& b) {
      if (m == 1) return;
      const size_t n = std::min(left, b.size());
      left -= n;
      b.resize(n);
    };
    l.shake(trim);
    if (l.phone->open()) {
      send(*l.phone, "hello");
      trim(3, l.pp.out);
      Link::move(l.pp, l.cp);
    }
    l.cp.ended = true;
    Link::drain(*l.chair, l.cp, l.t);
    const bool boundary = cut == 0 || cut == 35 || cut == 35 + 67;
    CHECK(l.chair->why() == (boundary ? End::peer_closed : End::cut) && l.cr.frames.empty() && l.cr.ends == 1);
  }
  // The initiator, cut anywhere in the chair's answer.
  for (size_t cut = 0; cut < 99; cut++) {
    Link l;
    l.shake([&](int m, Bytes& b) {
      if (m == 1) b.resize(cut);
    });
    l.pp.ended = true;
    Link::drain(*l.phone, l.pp, l.t);
    CHECK(!l.phone->open() && l.phone->why() != End::none);
  }
}

static void test_lengths() {
  // Before the handshake: only 32 bytes, then only a short third message. Refused on the header alone.
  for (size_t n : {size_t(33), size_t(16384), size_t(0xffffff)}) {
    Link l;
    Bytes h;
    header(h, n);
    l.cp.in.assign(h.begin(), h.end());
    Link::drain(*l.chair, l.cp, l.t);
    CHECK(l.chair->why() == End::too_long);
  }
  for (size_t n : {size_t(0), size_t(5)}) {
    Link l;
    Bytes h;
    header(h, n);
    l.cp.in.assign(h.begin(), h.end());
    Link::drain(*l.chair, l.cp, l.t);
    CHECK(l.chair->why() == End::bad_handshake);
  }
  {
    Link l;
    l.shake();
    CHECK(kMaxRecord == 16384);
    Bytes big(kMaxRecord, 'a'), over(kMaxRecord + 1, 'a');
    CHECK(l.phone->send(big.data(), big.size()) && !l.phone->send(over.data(), over.size()) && l.phone->open());
    Link::move(l.pp, l.cp), Link::drain(*l.chair, l.cp, l.t);
    CHECK(l.cr.frames.size() == 1 && l.cr.frames[0].size() == kMaxRecord && l.chair->open());
    CHECK(!l.chair->send(over.data(), over.size()) && l.chair->open());
  }
  {
    Link l;
    l.shake();
    Bytes h;
    header(h, kMaxRecord + 1);
    l.cp.in.assign(h.begin(), h.end());
    Link::drain(*l.chair, l.cp, l.t);
    CHECK(l.chair->why() == End::too_long && l.cr.frames.empty());
  }
}

// A phone of `chair_link 1`: it cannot read the chair's answer and leaves; or it goes on, and is refused there.
static void test_old_prologue() {
  for (bool goes_on : {false, true}) {
    Link l;
    Handshake old(true, l.phone_key, "chair_link 1", 12);
    uint8_t m[512], p[64];
    size_t n = 0, pn = 0;
    CHECK(old.write(nullptr, 0, m, sizeof m, n));
    Bytes b;
    header(b, n), b.insert(b.end(), m, m + n);
    l.cp.in.assign(b.begin(), b.end());
    Link::drain(*l.chair, l.cp, l.t);
    CHECK(l.cp.out.size() > 3 && !old.read(l.cp.out.data() + 3, l.cp.out.size() - 3, p, sizeof p, pn) && !old.done());
    if (goes_on) {
      header(b, 64), b.resize(3 + 64, 7);
      l.cp.in.assign(b.begin(), b.end());
    } else {
      l.cp.ended = true;
    }
    Link::drain(*l.chair, l.cp, l.t);
    CHECK(l.chair->why() == (goes_on ? End::bad_handshake : End::peer_closed));
    CHECK(l.chair->answer_refused() && !l.cr.up && l.cr.frames.empty());
  }
}

static void test_before_and_after_the_handshake() {
  // A record, or the stop, where a handshake message belongs.
  for (const std::string& r : {std::string("X"), std::string(20, 'r'), std::string(200, 'r')})
    for (int at : {0, 2}) {
      Link l;
      l.shake([&](int m, Bytes& b) {
        if (m == at) header(b, r.size()), b.insert(b.end(), r.begin(), r.end());
      });
      CHECK(!l.cr.up && l.cr.frames.empty() && l.chair->why() != End::none && !send(*l.chair, "S"));
    }
  {  // a record right behind the third message of an unpaired phone
    Link l;
    l.cr.accept = false;
    l.shake([&](int m, Bytes& b) {
      if (m == 2) b.insert(b.end(), {0, 0, 1, 'X'});
    });
    CHECK(l.chair->why() == End::unpaired && l.cr.frames.empty());
  }
  {  // an empty message
    Link l;
    l.shake();
    l.cp.in = {0, 0, 0};
    Link::drain(*l.chair, l.cp, l.t);
    CHECK(l.chair->why() == End::bad_record && l.cr.frames.empty());
  }
  {  // a replayed first message in place of the third
    Link l;
    Bytes first;
    l.shake([&](int m, Bytes& b) {
      if (m == 0) first = b;
      if (m == 2) b = first;
    });
    CHECK(!l.cr.up && l.chair->why() != End::none);
  }
}

static void test_time() {
  const uint64_t s = 1000000000;
  {
    Link l;
    l.shake();
    l.chair->step(l.t + 2 * s, 0);
    CHECK(l.chair->open());
    send(*l.phone, "T 1");
    Link::move(l.pp, l.cp);
    Link::drain(*l.chair, l.cp, l.t + 2 * s);
    l.chair->step(l.t + 4 * s, 0);
    CHECK(l.chair->open());
    l.chair->step(l.t + 4 * s + 1, 0);
    CHECK(l.chair->why() == End::silent);
  }
  {  // a trickle does not hold it
    Link l;
    l.shake();
    send(*l.phone, "abc");
    l.cp.chunk = 1;
    Link::move(l.pp, l.cp);
    for (int i = 1; i <= 10; i++) l.chair->step(l.t + i * s / 2, 0);
    CHECK(l.chair->why() == End::silent && l.cr.frames.empty());
  }
  {
    Link l;
    l.chair->step(l.t, 0);
    l.chair->step(l.t + 11 * s, 0);
    CHECK(l.chair->why() == End::handshake_timeout);
  }
  {
    Link l;
    l.shake();
    l.cp.refuse_write = true;
    CHECK(!send(*l.chair, "S") && l.chair->why() == End::write_failed);
  }
}

static void test_key_files() {
  char dir[] = "/tmp/linktest.XXXXXX";
  const char* base = getenv("TMPDIR");
  std::string d = base ? std::string(base) + "/linktest.XXXXXX" : dir;
  if (!mkdtemp(d.data())) {
    CHECK(false);
    return;
  }
  const std::string key = d + "/key", paired = d + "/paired";
  PublicKey pub, other{};
  const char* err = nullptr;
  CHECK(keygen_file(key.c_str(), pub, err));
  CHECK(!keygen_file(key.c_str(), other, err));
  struct stat st;
  CHECK(stat(key.c_str(), &st) == 0 && (st.st_mode & 0777) == 0600);
  KeyPair k;
  CHECK(load_key_file(key.c_str(), k, err) && k.pub == pub);
  chmod(key.c_str(), 0640);
  CHECK(!load_key_file(key.c_str(), k, err));
  CHECK(!is_paired(paired.c_str(), pub));
  CHECK(add_paired(paired.c_str(), pub) && is_paired(paired.c_str(), pub));
  other = pub, other[31] ^= 1;
  CHECK(!is_paired(paired.c_str(), other) && add_paired(paired.c_str(), other));
  CHECK(is_paired(paired.c_str(), pub) && is_paired(paired.c_str(), other));
  unlink(key.c_str()), unlink(paired.c_str()), rmdir(d.c_str());
}

static void test_tcp() {
  TcpListener l;
  TcpStream a, b;
  CHECK(l.listen_loopback(0) && a.connect_loopback(l.port()) && l.accept(b, 1000));
  KeyPair ck, pk;
  generate(ck), generate(pk);
  Rec cr, pr;
  Options po;
  po.initiator = true;
  Session chair(b, ck, cr), phone(a, pk, pr, po);
  for (int i = 0; i < 50 && !(chair.open() && phone.open()); i++) phone.step(1, 5), chair.step(1, 5);
  CHECK(chair.open() && phone.open() && send(phone, "X\n.\n"));
  for (int i = 0; i < 50 && cr.frames.empty(); i++) chair.step(1, 5);
  CHECK(cr.frames.size() == 1);
  phone.close();
  for (int i = 0; i < 50 && chair.step(1, 5); i++) {}
  CHECK(chair.why() == End::peer_closed);
}

// A phone that is not there: it records the accessory handshake, then is an accessory.
struct FakeUsb : UsbHost {
  struct State {
    std::vector<std::string> log;
    std::string strings[6];
    bool started = false, claimed = false;
    std::deque<Bytes> in;
    std::vector<size_t> outs;
    uint8_t protocol = 2;
  } s;
  struct Dev : UsbDevice {
    State& s;
    explicit Dev(State& st) : s(st) {}
    int control(bool in, uint8_t req, uint16_t index, uint8_t* data, uint16_t len) noexcept override {
      s.log.push_back(std::string(in ? "in " : "out ") + std::to_string(req) + " " + std::to_string(index));
      if (req == 51) return data[0] = s.protocol, data[1] = 0, 2;
      if (req == 52 && index < 6) s.strings[index] = reinterpret_cast<const char*>(data);
      if (req == 53) s.started = true;
      return len;
    }
    bool claim() noexcept override { return s.claimed = true; }
    int bulk_in(uint8_t* d, int cap, int) noexcept override {
      if (s.in.empty()) return 0;
      Bytes b = s.in.front();
      s.in.pop_front();
      if (int(b.size()) > cap) return -1;
      memcpy(d, b.data(), b.size());
      return int(b.size());
    }
    int bulk_out(const uint8_t*, int len, int) noexcept override { return s.outs.push_back(len), len; }
  };
  std::unique_ptr<UsbDevice> open(uint16_t v, int p) noexcept override {
    if (!s.started && v == 0x1234) return std::make_unique<Dev>(s);
    if (s.started && v == 0x18d1 && p == 0x2d01) return std::make_unique<Dev>(s);
    return nullptr;
  }
};

static void test_aoa() {
  {
    FakeUsb u;
    CHECK(!open_accessory(u, 0x9999, -1, {}, 100) && u.s.log.empty());  // nobody else is asked
    auto st = open_accessory(u, 0x1234, -1, {}, 500);
    CHECK(st && u.s.claimed);
    CHECK(u.s.log == (std::vector<std::string>{"in 51 0", "out 52 0", "out 52 1", "out 52 2", "out 52 3", "out 52 4",
                                               "out 52 5", "out 53 0"}));
    CHECK(u.s.strings[0] == "Nina" && u.s.strings[1] == "chair");
    if (!st) return;
    u.s.in.push_back({1, 2, 3, 4, 5});
    uint8_t b[3];
    CHECK(st->read(b, 3, 10) == 3 && b[2] == 3 && st->read(b, 3, 10) == 2 && b[1] == 5 && st->read(b, 3, 10) == 0);
    Bytes big(40000, 0);
    for (size_t n : {size_t(100), size_t(512), size_t(16384), big.size(), size_t(32768)}) {
      u.s.outs.clear();
      CHECK(st->write(big.data(), n, 1000));
      size_t sum = 0;
      for (size_t o : u.s.outs) {
        sum += o;
        CHECK(o <= 16384);
      }
      CHECK(sum == n && u.s.outs.back() % 512 != 0);
    }
    st->close();
    CHECK(st->read(b, 3, 10) == -1 && !st->write(b, 1, 10));
  }
  {
    FakeUsb u;
    u.s.protocol = 0;
    CHECK(!open_accessory(u, 0x1234, -1, {}, 100) && !u.s.started);
  }
}

// A hub's SuperSpeed ports: what is sent to it, byte for byte.
struct FakeHub : HubControl {
  std::vector<std::string> log;
  int state[5] = {0, 5, 4, 0, 0};  // by port: Rx.Detect, already disabled, U0, U0
  bool deaf = false;
  int control(uint8_t type, uint8_t request, uint16_t value, uint16_t index, uint8_t* data,
              uint16_t len) noexcept override {
    char t[64];
    snprintf(t, sizeof t, "%02x %u %u %04x %u", type, request, value, index, len);
    log.push_back(t);
    const int port = index & 0xff;
    if (type == 0xa3) {
      const int s = state[port] << 5 | 1 << 9;  // and powered
      data[0] = uint8_t(s), data[1] = uint8_t(s >> 8), data[2] = data[3] = 0;
      return 4;
    }
    if (!deaf) state[port] = index >> 8;
    return 0;
  }
};

static void test_hub() {
  FakeHub h;
  HubPass p = disable_superspeed(h, 3);
  CHECK(p.ports == 3 && p.changed == 2 && p.failed == 0);
  CHECK(h.log == (std::vector<std::string>{"a3 0 0 0001 4", "23 3 5 0401 0", "a3 0 0 0001 4", "a3 0 0 0002 4",
                                           "a3 0 0 0003 4", "23 3 5 0403 0", "a3 0 0 0003 4"}));
  h.log.clear();
  p = disable_superspeed(h, 3);
  CHECK(p.changed == 0 && p.failed == 0 && h.log.size() == 3);  // nothing is set twice
  h.deaf = true;
  p = disable_superspeed(h, 4);
  CHECK(p.changed == 0 && p.failed == 1);
  uint16_t v = 0, pr = 0;
  CHECK(parse_hub_id("0451:8140", v, pr) && v == 0x451 && pr == 0x8140);
  for (const char* bad : {"", "451:8140", "0451-8140", "0451:814g", "0000:8140", "0451:8140 ", "04:1:8140"})
    CHECK(!parse_hub_id(bad, v, pr));
}

// No right to open the hub's node: said once. The sysfs and the nodes are made up.
static void test_hub_watch() {
  char dir[] = "/tmp/linkhub.XXXXXX";
  if (!mkdtemp(dir)) {
    CHECK(false);
    return;
  }
  const std::string d = dir, e = d + "/2-1";
  mkdir(e.c_str(), 0700);
  const char* files[][2] = {{"idVendor", "0451"}, {"idProduct", "8140"}, {"speed", "5000"},
                            {"busnum", "2"},      {"devnum", "3"},       {"maxchild", "4"}};
  for (const auto& f : files) {
    FILE* o = fopen((e + "/" + f[0]).c_str(), "w");
    if (o) fprintf(o, "%s\n", f[1]), fclose(o);
  }
  HubWatch w;
  w.where(d, d + "/nodes");
  CHECK(w.look().empty());  // none configured
  w.set(0x451, 0x8140);
  CHECK(w.look().find("cannot be opened") != std::string::npos && w.look().empty());
  w.set(0x451, 0x8142);
  CHECK(w.look().empty());
  for (const auto& f : files) unlink((e + "/" + f[0]).c_str());
  rmdir(e.c_str()), rmdir(dir);
}

// Random bytes, random damage to a good run, random chunks: nothing may crash, and nothing but a whole handshake opens.
static void fuzz(int seconds) {
  const time_t end = time(nullptr) + seconds;
  unsigned seed = 1;
  long runs = 0, opened = 0;
  KeyPair ck, pk;
  generate(ck), generate(pk);
  while (time(nullptr) < end) {
    Link l;
    l.cp.chunk = 1 + rand_r(&seed) % 100;
    const int mode = rand_r(&seed) % 4;
    if (mode == 0) {  // noise from the start
      for (int i = rand_r(&seed) % 300; i > 0; i--) l.cp.in.push_back(uint8_t(rand_r(&seed)));
      l.cp.ended = true;
      Link::drain(*l.chair, l.cp, l.t);
      CHECK(!l.cr.up);
    } else {
      const int victim = rand_r(&seed) % 4;
      auto damage = [&](int m, Bytes& b) {
        if (mode == 1 || m != victim || b.empty()) return;
        switch (rand_r(&seed) % 4) {
          case 0: b[rand_r(&seed) % b.size()] ^= uint8_t(1 + rand_r(&seed) % 255); break;
          case 1: b.resize(rand_r(&seed) % b.size()); break;
          case 2: b.insert(b.begin() + rand_r(&seed) % b.size(), uint8_t(rand_r(&seed))); break;
          default: b.insert(b.end(), b.begin(), b.end());
        }
      };
      l.shake(damage);
      std::vector<std::string> sent;
      for (int i = 0; i < 3 && l.phone->open(); i++) {
        sent.push_back(std::string(1 + rand_r(&seed) % 200, char('a' + i)));
        send(*l.phone, sent.back());
      }
      damage(3, l.pp.out);
      Link::move(l.pp, l.cp);
      l.cp.ended = true;
      Link::drain(*l.chair, l.cp, l.t);
      for (int i = 0; i < 200 && l.chair->why() == End::none; i++) l.chair->step(l.t, 0);
      CHECK(l.chair->why() != End::none && l.cr.ends == 1);
      // The handshake is checked; the records are not: what is damaged or added behind its messages arrives, within
      // the bounds.
      if (mode == 1 || victim < 2) {
        CHECK(l.cr.frames.size() <= sent.size());
        for (size_t i = 0; i < l.cr.frames.size(); i++) CHECK(l.cr.frames[i] == sent[i]);
      }
      for (const std::string& f : l.cr.frames) CHECK(!f.empty() && f.size() <= kMaxRecord);
      opened += l.cr.up;
    }
    runs++;
    if (failed) break;
  }
  printf("fuzz: %ld runs, %ld of them got a session, %d s\n", runs, opened, seconds);
}

int main(int argc, char** argv) {
  if (argc == 3 && std::string(argv[1]) == "fuzz") {
    fuzz(atoi(argv[2]));
  } else {
    test_good();
    test_wrong_prologue_and_key();
    test_unpaired();
    test_bit_flips();
    test_cut();
    test_lengths();
    test_old_prologue();
    test_before_and_after_the_handshake();
    test_time();
    test_key_files();
    test_tcp();
    test_aoa();
    test_hub();
    test_hub_watch();
  }
  printf("%d checks, %d failed\n", checks, failed);
  return failed ? 1 : 0;
}
