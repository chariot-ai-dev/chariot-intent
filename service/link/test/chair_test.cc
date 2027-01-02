// The record layer's tests, one or more for each rule of CH-IF-002 "Rules of the records" that the chair's side can
// show (3, "readings are copies", is the readers' own). No device, no network; time is the test's.
#include <unistd.h>

#include <algorithm>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <string>
#include <vector>

#include "carrier_tcp.hh"
#include "chair_side.hh"
#include "test_picture.hh"

using namespace chairlink;
namespace v = chairlink::vocab;
using Bytes = std::vector<uint8_t>;
using v::Phase;
using v::Reason;

static int failed = 0, checks = 0;
#define CHECK(x)                                                           \
  do {                                                                     \
    checks++;                                                              \
    if (!(x)) failed++, printf("FAIL %s:%d %s\n", __FILE__, __LINE__, #x); \
  } while (0)

struct Out : Output {
  std::vector<Bytes> sent;
  bool send(const uint8_t* d, size_t n) noexcept override {
    sent.emplace_back(d, d + n);
    return true;
  }
};

struct Chair : Port {
  int stops = 0, wishes = 0, weathers = 0;
  Reason say = Reason::unset_;
  std::vector<std::pair<uint32_t, bool>> answers;
  Bytes jpeg;
  uint64_t number = 1;
  void stop() noexcept override { stops++; }
  Reason wish(const v::Request&) noexcept override { return wishes++, say; }
  void answered(uint32_t q, bool a) noexcept override { answers.push_back({q, a}); }
  void weather(const v::Weather&) noexcept override { weathers++; }
  bool picture(v::View, uint64_t, Picture& p) noexcept override {
    if (jpeg.empty()) return false;
    p.data = jpeg.data(), p.len = jpeg.size(), p.number = number;
    return true;
  }
};

static std::unique_ptr<v::Record> decoded(const Bytes& b) {
  auto r = std::make_unique<v::Record>();
  if (!v::decode(pb::Reader(b.data(), b.size()), *r, false)) r->body = v::Record::Body::none_;
  return r;
}

// A chair side with a phone that says what the test says.
struct Rig {
  Chair chair;
  Out out;
  Journal journal;
  ChairConfig cfg;
  std::unique_ptr<ChairSide> side;
  uint64_t now = 100000, seq = 0;
  uint32_t session = 0;
  explicit Rig(const char* path = nullptr, bool greet = true) : journal(path) {
    cfg.boot = 7;
    side = std::make_unique<ChairSide>(chair, journal, cfg);
    connect(greet);
  }
  void connect(bool greet = true) {
    side->open(out, now);
    session++, seq = 0;
    if (greet) hello(v::kVocabHash);
  }
  // A record of the phone's, wrapped.
  template <class F>
  Bytes make(v::Record::Body body, F fill) {
    auto r = std::make_unique<v::Record>();
    memset(static_cast<void*>(r.get()), 0, sizeof *r);
    r->boot = cfg.boot, r->session = session, r->seq = ++seq, r->send_ms = now, r->body = body;
    fill(*r);
    Bytes b(v::kMaxRecord);
    pb::Writer w(b.data(), b.size());
    v::encode(w, *r);
    b.resize(w.bad ? 0 : w.n);
    return b;
  }
  bool feed(const Bytes& b) { return side->record(b.data(), b.size(), now); }
  bool stop() { return feed({v::kStopByte}); }
  Bytes hello_record(const uint8_t* hash) {
    return make(v::Record::Body::hello_, [&](v::Record& r) {
      r.hello.base_version = 1;
      r.hello.vocab_hash.set(hash, 32);
      r.hello.boot = cfg.boot, r.hello.session = session;
    });
  }
  bool hello(const uint8_t* hash) { return feed(hello_record(hash)); }
  Bytes clock_record() {
    return make(v::Record::Body::clock_, [&](v::Record& r) { r.clock.probe = 5, r.clock.phone_send_ms = 42; });
  }
  template <class F>
  Bytes request_record(uint64_t id, F fill, uint64_t created = 0, uint32_t life = 2000) {
    return make(v::Record::Body::request_, [&](v::Record& r) {
      r.request.id = id, r.request.created_ms = created ? created : now, r.request.lifetime_ms = life;
      r.request.origin = v::Origin::touch_;
      fill(r.request);
    });
  }
  static void go_on(v::Request& q) {
    q.what = v::Request::What::wish_;
    q.wish.kind = v::WishKind::go_on_;
  }
  static void park(v::Request& q) {
    q.what = v::Request::What::wish_;
    q.wish.kind = v::WishKind::park_at_, q.wish.spot = v::Spot::ahead_, q.wish.stand = v::Stand::any_;
  }
  bool wish(uint64_t id) { return feed(request_record(id, go_on)); }
  bool answer(uint64_t id, uint32_t question, uint64_t parent, bool agree = true) {
    return feed(request_record(id, [&](v::Request& q) {
      q.what = v::Request::What::answer_;
      q.answer.question = question, q.answer.parent = parent;
      q.answer.answer = agree ? v::AnswerWord::agree_ : v::AnswerWord::never_mind_;
    }));
  }
  std::vector<std::unique_ptr<v::Record>> all(v::Record::Body body) const {
    std::vector<std::unique_ptr<v::Record>> o;
    for (const Bytes& b : out.sent)
      if (auto r = decoded(b); r->body == body) o.push_back(std::move(r));
    return o;
  }
  size_t count(v::Record::Body body) const { return all(body).size(); }
  v::Receipt last_receipt() const {
    auto a = all(v::Record::Body::receipt_);
    return a.empty() ? v::Receipt{} : a.back()->receipt;
  }
  bool receipt_is(uint64_t id, Phase p, Reason r = Reason::unset_) const {
    const v::Receipt x = last_receipt();
    return x.request == id && x.phase == p && x.reason == r;
  }
  v::State state() {
    now += 100;
    side->tick(now);
    auto a = all(v::Record::Body::state_);
    return a.empty() ? v::State{} : a.back()->state;
  }
};

static void test_rule01_age_belongs_to_the_sample() {
  Rig r;
  v::State& in = r.side->readings();
  in.brake = {r.now, true, v::Brake::set_};
  in.pace = {r.now, true, v::Pace::stand_};
  const uint64_t frozen = r.now;
  for (int i = 0; i < 30; i++) {
    in.pace.sample_ms = r.now + 100;  // pace lives, brake's source has stopped
    const v::State s = r.state();
    CHECK(s.brake.sample_ms == frozen && s.brake.brake == v::Brake::set_);
    CHECK(s.brake.valid == (r.now - frozen <= v::kBrakeLifetimeMs));
    CHECK(s.pace.valid && s.pace.sample_ms == r.now);
  }
  CHECK(r.all(v::Record::Body::state_).back()->send_ms - frozen > 2000);
}

static void test_rule02_snapshots_replace_events_keep_order() {
  Rig r;
  uint64_t last_state = 0, last_event = 0;
  for (int i = 0; i < 5; i++) {
    r.wish(10 + i);
    v::Fault f{};
    f.system = v::FaultSystem::braking_, f.episode = 1, f.event = v::FaultEvent::came_;
    r.side->fault(f, r.now);
    r.state();
  }
  uint64_t seq = 0;
  std::vector<uint64_t> requests;
  for (const Bytes& b : r.out.sent) {
    auto x = decoded(b);
    CHECK(x->seq == ++seq);
    if (x->body == v::Record::Body::state_) CHECK(x->state.number == ++last_state);
    if (x->body == v::Record::Body::fault_) CHECK(x->fault.number == ++last_event);
    if (x->body == v::Record::Body::receipt_) requests.push_back(x->receipt.request);
  }
  CHECK(requests == (std::vector<uint64_t>{10, 11, 12, 13, 14}) && last_event == 5 && last_state == 5);
  const v::State s = r.state();
  CHECK(s.faults.n == 1 && s.faults.at[0].number == 5 && s.receipts.n == 5 && s.last_request == 14);
}

static void test_rule04_version_mismatch_only_clock_and_stop() {
  uint8_t other[32];
  memcpy(other, v::kVocabHash, 32);
  other[31] ^= 1;
  Rig r(nullptr, false);
  CHECK(r.hello(other) && r.side->update_needed() && !r.side->ready());
  const size_t before = r.out.sent.size();
  CHECK(r.wish(1) && r.chair.wishes == 0 && r.out.sent.size() == before);
  CHECK(r.feed(r.make(v::Record::Body::weather_, [](v::Record& x) { x.weather.active = true; })) && r.chair.weathers == 0);
  CHECK(r.feed(r.make(v::Record::Body::picture_request_, [](v::Record& x) { x.picture_request.request = 1; })));
  r.state();
  CHECK(r.out.sent.size() == before);
  CHECK(r.feed(r.clock_record()) && r.count(v::Record::Body::clock_) == 1);
  CHECK(r.stop() && r.chair.stops == 1);
}

static void test_rule05_once() {
  char dir[] = "linktest.XXXXXX";
  const char* tmp = getenv("TMPDIR");
  std::string d = std::string(tmp ? tmp : "/tmp") + "/" + dir;
  if (!mkdtemp(d.data())) {
    CHECK(false);
    return;
  }
  const std::string path = d + "/journal";
  Bytes first;
  {
    Rig r(path.c_str());
    first = r.request_record(5, Rig::go_on);
    CHECK(r.feed(first) && r.chair.wishes == 1 && r.receipt_is(5, Phase::accepted_));
    // The same sealed record again is a replay: the session's numbers catch it.
    CHECK(!r.feed(first));
    r.connect();
    // The same request again, newly wrapped: its old receipt, and nothing done.
    const uint64_t at = r.now;
    CHECK(r.feed(r.request_record(5, Rig::go_on, at)) && r.chair.wishes == 1 && r.receipt_is(5, Phase::accepted_));
    // The same number with another content.
    CHECK(r.feed(r.request_record(5, Rig::park)) && r.chair.wishes == 1);
    CHECK(r.receipt_is(5, Phase::refused_, Reason::changed_));
    // An old number never seen.
    CHECK(r.wish(4) && r.receipt_is(4, Phase::refused_, Reason::old_number_) && r.chair.wishes == 1);
    CHECK(r.wish(6) && r.chair.wishes == 2);
  }
  {  // across a restart of the chair
    Rig r(path.c_str());
    r.now = 100000;
    CHECK(r.feed(r.request_record(5, Rig::go_on, 100000)) && r.chair.wishes == 0);
    CHECK(r.receipt_is(5, Phase::unknown_));  // it was under way: not known to have happened
    CHECK(r.wish(2) && r.receipt_is(2, Phase::refused_, Reason::old_number_) && r.chair.wishes == 0);
  }
  {  // a damaged file refuses, it does not start again from nothing
    FILE* f = fopen(path.c_str(), "r+");
    fputc('x', f);
    fclose(f);
    Rig r(path.c_str());
    CHECK(r.wish(100) && r.chair.wishes == 0 && r.receipt_is(100, Phase::refused_, Reason::storage_));
  }
  unlink(path.c_str()), rmdir(d.c_str());
}

static void test_rule05_age_of_a_request() {
  Rig r;
  CHECK(r.feed(r.request_record(1, Rig::go_on, r.now - 2001, 2000)) && r.receipt_is(1, Phase::refused_, Reason::too_old_));
  CHECK(r.feed(r.request_record(2, Rig::go_on, r.now + 50)) && r.receipt_is(2, Phase::refused_, Reason::too_old_));
  CHECK(r.feed(r.request_record(3, Rig::go_on, r.now - 6000, 100000)) && r.receipt_is(3, Phase::refused_, Reason::too_old_));
  CHECK(r.chair.wishes == 0);
}

static void test_rule06_done_only_from_what_was_observed() {
  Rig r;
  r.wish(1);
  const uint64_t taken = r.now;
  r.now += 500;
  CHECK(!r.side->progress(1, Phase::done_, Reason::unset_, taken, r.now));  // seen before it was taken
  CHECK(!r.side->progress(1, Phase::done_, Reason::unset_, r.now + 1, r.now));
  CHECK(r.side->progress(1, Phase::executing_, Reason::unset_, r.now, r.now) && r.receipt_is(1, Phase::executing_));
  r.now += 500;
  CHECK(r.side->progress(1, Phase::done_, Reason::unset_, r.now, r.now) && r.receipt_is(1, Phase::done_));
  CHECK(!r.side->progress(1, Phase::executing_, Reason::unset_, r.now, r.now));
  r.chair.say = Reason::not_possible_;
  r.wish(2);
  CHECK(r.receipt_is(2, Phase::refused_, Reason::not_possible_));
  CHECK(!r.side->progress(2, Phase::done_, Reason::unset_, r.now, r.now));
  // turn_at names its fork.
  r.chair.say = Reason::unset_;
  r.side->readings().fork = {r.now, true, 3, true, false, false};
  const auto turn = [](uint32_t fork, v::Way way) {
    return [=](v::Request& q) {
      q.what = v::Request::What::wish_;
      q.wish.kind = v::WishKind::turn_at_, q.wish.fork = fork, q.wish.way = way;
    };
  };
  r.feed(r.request_record(3, turn(2, v::Way::left_)));
  CHECK(r.receipt_is(3, Phase::refused_, Reason::not_possible_));
  r.feed(r.request_record(4, turn(3, v::Way::right_)));
  CHECK(r.receipt_is(4, Phase::refused_, Reason::not_possible_));
  r.feed(r.request_record(5, turn(3, v::Way::left_)));
  CHECK(r.receipt_is(5, Phase::accepted_));
}

static uint32_t asked(Rig& r, uint64_t id) {  // the id of the question about request `id`
  r.feed(r.request_record(id, Rig::park));
  v::Question q{};
  q.kind = v::QuestionKind::park_;
  CHECK(r.side->ask(id, q, r.now));
  return r.all(v::Record::Body::question_).back()->question.id;
}

static void test_rule07_questions_expire() {
  {
    Rig r;
    const uint32_t q = asked(r, 1);
    CHECK(r.receipt_is(1, Phase::asking_) && r.state().has_question);
    CHECK(r.answer(2, q, 1) && r.chair.answers.size() == 1 && r.receipt_is(1, Phase::accepted_));
    r.stop();  // an answer already taken is not failed by a later stop
    CHECK(r.journal.find(2)->phase == Phase::done_ && r.journal.find(1)->phase == Phase::failed_);
    CHECK(r.answer(3, q, 1) && r.chair.answers.size() == 1 && r.receipt_is(3, Phase::refused_, Reason::no_question_));
  }
  {  // by time
    Rig r;
    const uint32_t q = asked(r, 1);
    r.now += r.cfg.question_ms;
    r.side->tick(r.now);
    CHECK(!r.side->asking() && r.all(v::Record::Body::receipt_).back()->receipt.reason == Reason::expired_);
    CHECK(r.answer(2, q, 1) && r.chair.answers.empty() && r.receipt_is(2, Phase::refused_, Reason::no_question_));
  }
  {  // by a stop
    Rig r;
    const uint32_t q = asked(r, 1);
    r.stop();
    CHECK(!r.side->asking() && r.answer(2, q, 1) && r.chair.answers.empty());
  }
  {  // by the person taking over
    Rig r;
    asked(r, 1);
    r.side->readings().drives = {r.now, true, v::Driver::person_};
    r.side->tick(r.now);
    CHECK(!r.side->asking() && r.receipt_is(1, Phase::refused_, Reason::taken_over_));
  }
  {  // by a lost link: the consent does not come back with the next session
    Rig r;
    const uint32_t q = asked(r, 1);
    r.side->closed(r.now);
    r.connect();
    CHECK(!r.state().has_question && r.answer(2, q, 1) && r.chair.answers.empty());
  }
  {  // by a newer one; the older number is then refused
    Rig r;
    const uint32_t q1 = asked(r, 1), q2 = asked(r, 2);
    CHECK(q2 > q1 && r.answer(3, q1, 1) && r.chair.answers.empty());
    CHECK(r.answer(4, q2, 2, false) && r.chair.answers.size() == 1 && !r.chair.answers[0].second);
    CHECK(r.receipt_is(2, Phase::refused_, Reason::cancelled_));
  }
  {  // cancelled by the phone
    Rig r;
    asked(r, 1);
    r.feed(r.request_record(2, [](v::Request& x) { x.what = v::Request::What::cancel_, x.cancel.request = 1; }));
    CHECK(!r.side->asking() && r.receipt_is(2, Phase::done_));
  }
}

// Rule 8 on the chair is the session's: two seconds without anything from the phone, and it closes.
struct Mem : ByteStream {
  Bytes in, out;
  size_t at = 0;
  int read(uint8_t* b, int cap, int) noexcept override {
    const int n = int(std::min<size_t>(size_t(cap), in.size() - at));
    if (n) memcpy(b, in.data() + at, size_t(n));
    at += size_t(n);
    return n;
  }
  bool write(const uint8_t* d, size_t n, int) noexcept override { return out.insert(out.end(), d, d + n), true; }
  void close() noexcept override {}
};
struct Quiet : Handler {
  bool paired(const PublicKey&) noexcept override { return true; }
  void frame(const uint8_t*, size_t) noexcept override {}
  void ended(End, const PublicKey&) noexcept override {}
};

static void test_rule08_silence() {
  KeyPair ck, pk;
  generate(ck), generate(pk);
  Mem c, p;
  Quiet h;
  Options po;
  po.initiator = true;
  Session chair(c, ck, h), phone(p, pk, h, po);
  uint64_t t = 1000000000;
  for (int i = 0; i < 20; i++) {
    phone.step(t, 0);
    c.in.insert(c.in.end(), p.out.begin(), p.out.end()), p.out.clear();
    chair.step(t, 0);
    p.in.insert(p.in.end(), c.out.begin(), c.out.end()), c.out.clear();
  }
  CHECK(chair.open() && phone.open());
  CHECK(chair.step(t + 2000000000u, 0) && !chair.step(t + 2000000001u, 0) && chair.why() == End::silent);
}

static void test_rule09_stop_between_any_two_records() {
  // A whole exchange; a stop goes in at every place, before the hello too.
  for (int at = 0; at <= 7; at++) {
    Rig r(nullptr, false);
    r.chair.jpeg = test_jpeg(1, 60000);
    uint32_t q = 0;
    int stops = 0;
    for (int step = 0; step <= 7; step++) {
      if (step == at) {
        const size_t sent = r.out.sent.size();
        CHECK(r.stop() && r.chair.stops == ++stops && r.out.sent.size() > sent);
        CHECK(decoded(r.out.sent.back())->body == v::Record::Body::stop_receipt_);
        CHECK(r.stop() && r.chair.stops == ++stops);  // repeated: no harm
      }
      switch (step) {
        case 0: CHECK(r.hello(v::kVocabHash)); break;
        case 1: CHECK(r.feed(r.clock_record())); break;
        case 2: q = asked(r, 1); break;
        case 3: CHECK(r.answer(2, q, 1)); break;
        case 4: CHECK(r.feed(r.make(v::Record::Body::picture_request_, [](v::Record& x) { x.picture_request.request = 1; }))); break;
        case 5: r.side->tick(r.now += 100); break;
        case 6: CHECK(r.wish(3)); break;
        default: break;
      }
    }
    // After an answer that a stop went before, nothing is consented to.
    if (at == 3) CHECK(r.chair.answers.empty());
    if (at == 7) CHECK(r.state().receipts.n > 0 && r.journal.find(3)->phase == Phase::failed_);
  }
}

static void test_rule10_records_and_pictures() {
  Rig r;
  r.chair.jpeg = test_jpeg(3, 60000);
  const auto ask_picture = [&](uint32_t id, uint64_t after) {
    return r.feed(r.make(v::Record::Body::picture_request_, [&](v::Record& x) {
      x.picture_request.request = id, x.picture_request.view = v::View::egg_, x.picture_request.after = after;
    }));
  };
  CHECK(ask_picture(1, 0));
  r.side->tick(r.now);
  r.side->tick(r.now += 5);
  auto some = r.all(v::Record::Body::picture_chunk_);
  CHECK(some.size() == 2 && some[1]->picture_chunk.offset == some[0]->picture_chunk.data.len);
  // A newer request ends the older picture: no more of it.
  r.chair.jpeg = test_jpeg(4, 40000), r.chair.number = 2;
  CHECK(ask_picture(2, 1));
  for (int i = 0; i < 10; i++) r.side->tick(r.now += 5);
  Bytes got;
  for (const auto& c : r.all(v::Record::Body::picture_chunk_)) {
    const v::PictureChunk& p = c->picture_chunk;
    if (p.request == 1) {
      CHECK(got.empty());
      continue;
    }
    CHECK(p.offset == got.size() && p.total == r.chair.jpeg.size() && p.number == 2);
    got.insert(got.end(), p.data.data, p.data.data + p.data.len);
  }
  CHECK(got == r.chair.jpeg);
  for (const Bytes& b : r.out.sent) CHECK(b.size() <= v::kMaxRecord);
  // Nothing newer: said so. Too large: never sent.
  r.out.sent.clear();
  ask_picture(3, 5);
  r.side->tick(r.now += 5);
  CHECK(r.all(v::Record::Body::picture_chunk_).back()->picture_chunk.no_update);
  r.chair.jpeg.assign(kMaxPictureBytes + 1, 0), r.chair.number = 9;
  r.out.sent.clear();
  ask_picture(4, 0);
  r.side->tick(r.now += 5);
  CHECK(r.all(v::Record::Body::picture_chunk_).back()->picture_chunk.no_update);
}

static void test_protocol_breaks_and_noise() {
  {
    Rig r(nullptr, false);
    CHECK(!r.wish(1) && r.chair.wishes == 0);  // before the hello
  }
  {
    Rig r;
    CHECK(!r.hello(v::kVocabHash));
  }
  {
    Rig r;
    r.session++;
    CHECK(!r.wish(1));  // another session's record
  }
  {
    Rig r;
    CHECK(!r.feed(r.make(v::Record::Body::state_, [](v::Record&) {})));  // the chair's own kind
  }
  // Every cut of a good request, and random damage: refused or harmless, and it never does anything twice.
  Rig probe;
  const Bytes good = probe.request_record(1, Rig::park);
  for (size_t n = 0; n < good.size(); n++) {
    Rig r;
    r.feed(Bytes(good.begin(), good.begin() + long(n)));
    CHECK(r.chair.wishes == 0);
  }
  unsigned seed = 1;
  for (int i = 0; i < 20000; i++) {
    Rig r;
    Bytes b = good;
    for (int k = 1 + rand_r(&seed) % 4; k > 0; k--) b[rand_r(&seed) % b.size()] ^= uint8_t(1 + rand_r(&seed) % 255);
    r.feed(b);
    CHECK(r.chair.wishes <= 1);
    if (failed) return;
  }
}

int main() {
  test_rule01_age_belongs_to_the_sample();
  test_rule02_snapshots_replace_events_keep_order();
  test_rule04_version_mismatch_only_clock_and_stop();
  test_rule05_once();
  test_rule05_age_of_a_request();
  test_rule06_done_only_from_what_was_observed();
  test_rule07_questions_expire();
  test_rule08_silence();
  test_rule09_stop_between_any_two_records();
  test_rule10_records_and_pictures();
  test_protocol_breaks_and_noise();
  printf("%d checks, %d failed\n", checks, failed);
  return failed ? 1 : 0;
}
