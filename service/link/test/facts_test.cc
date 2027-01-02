// The link's core: readings with their sample's time, nothing friendly from what is missing or old, requests as the
// chair's wishes. Time is the test's.
#include <cmath>
#include <cstdio>

#include "chair/numbers.hh"
#include "chair_facts.hh"

using namespace chairlink;
namespace v = chairlink::vocab;
using v::Reason;

static int failed = 0, checks = 0;
#define CHECK(x)                                                           \
  do {                                                                     \
    checks++;                                                              \
    if (!(x)) failed++, printf("FAIL %s:%d %s\n", __FILE__, __LINE__, #x); \
  } while (0)

constexpr uint64_t kNow = 100000;  // ms
static uint64_t ns(uint64_t ms) { return ms * 1000000u; }

static chair::Stick stick(uint64_t at, chair::Driver d = chair::Driver::self) {
  chair::Stick s;
  s.t_ns = ns(at), s.link = true, s.brake_closed = false, s.driver = d;
  return s;
}
static chair::PoseAt pose(uint64_t at, float speed = 0) {
  chair::PoseAt p;
  p.t_ns = ns(at), p.epoch = 1, p.v = speed;
  return p;
}
static chair::Permit permit(uint64_t at, chair::Command c = chair::Command::stop, float most = 0,
                            chair::Reason why = chair::Reason::none) {
  chair::Permit p;
  p.t_ns = ns(at), p.valid_ms = 500, p.command = c, p.v_max = most, p.reason = why;
  return p;
}
static v::Request ask(v::WishKind kind, uint64_t id = 1, uint64_t created = kNow) {
  v::Request r{};
  r.id = id, r.created_ms = created, r.lifetime_ms = 2000, r.origin = v::Origin::touch_;
  r.what = v::Request::What::wish_;
  r.wish.kind = kind;
  return r;
}
static v::State read(const ChairFacts& f, uint64_t now = kNow) {
  v::State s{};
  f.readings(s, now);
  v::expire(s, now);
  return s;
}
static bool nothing(const v::State& s) {
  return !s.drives.valid && !s.brake.valid && !s.standstill.valid && !s.pace.valid && !s.start.valid &&
         !s.leg_end.valid && !s.fork.valid && !s.weather.valid && !s.margin.n;
}

static void test_missing_old_future_and_nonsense() {
  ChairFacts f(1);
  CHECK(nothing(read(f)));
  f.stick(stick(kNow - 1001)), f.pose(pose(kNow - 1001)), f.permit(permit(kNow - 501));
  CHECK(nothing(read(f)));
  f.stick(stick(kNow + 50)), f.pose(pose(kNow + 50)), f.permit(permit(kNow + 50));
  CHECK(nothing(read(f)));
  chair::Stick lost = stick(kNow);
  lost.link = false;
  f.stick(lost), f.pose(pose(kNow, NAN)), f.permit(chair::Permit{});
  CHECK(nothing(read(f)));
  f.stick(stick(kNow, chair::Driver::unknown));
  CHECK(!read(f).drives.valid && read(f).brake.valid);
}

static void test_readings_carry_the_samples_time() {
  ChairFacts f(1);
  f.stick(stick(kNow - 400)), f.pose(pose(kNow - 300)), f.permit(permit(kNow - 200, chair::Command::go, 1.5f));
  const v::State s = read(f);
  CHECK(s.drives.valid && s.drives.who == v::Driver::self_ && s.drives.sample_ms == kNow - 400);
  CHECK(s.brake.valid && s.brake.brake == v::Brake::released_ && s.brake.sample_ms == kNow - 400);
  CHECK(s.standstill.valid && s.standstill.still && s.standstill.sample_ms == kNow - 300);
  CHECK(s.pace.valid && s.pace.pace == v::Pace::free_ && s.pace.sample_ms == kNow - 200);
  CHECK(!s.start.valid && !s.fork.valid && !s.weather.valid && !s.margin.n && !s.leg_end.valid);
  f.stick(stick(kNow, chair::Driver::helper)), f.permit(permit(kNow));
  CHECK(read(f).drives.who == v::Driver::person_ && !read(f).pace.valid);  // a person drives: not "stand"
  f.stick(stick(kNow));
  CHECK(read(f).pace.pace == v::Pace::stand_);
  f.permit(permit(kNow, chair::Command::go, float(chair::num::speed_creep)));
  CHECK(read(f).pace.pace == v::Pace::creep_);
  f.permit(permit(kNow, chair::Command::hand_over, 0, chair::Reason::crossing));
  CHECK(read(f).leg_end.valid && read(f).leg_end.end == v::End::crossing_);
  f.permit(permit(kNow, chair::Command::hand_over, 0, chair::Reason::fault));
  CHECK(!read(f).leg_end.valid);
}

static void test_wishes() {
  ChairFacts f(10);
  Wishes w;
  CHECK(f.wish(ask(v::WishKind::go_on_), kNow, w) == Reason::not_possible_ && !w.n);  // no rules, no wish
  f.permit(permit(kNow));
  CHECK(f.wish(ask(v::WishKind::go_on_), kNow, w) == Reason::unset_ && w.n == 1 && w.w[0].kind == chair::WishKind::go);
  CHECK(w.w[0].seq == 11 && w.w[0].t_ns == ns(kNow) && w.w[0].valid_ms == 2000 && w.w[0].source == 1);
  v::Request r = ask(v::WishKind::resume_plan_, 2, kNow + 300);
  r.origin = v::Origin::voice_, r.lifetime_ms = 60000;
  CHECK(f.wish(r, kNow, w) == Reason::unset_ && w.w[0].kind == chair::WishKind::resume && w.w[0].source == 2);
  CHECK(w.w[0].t_ns == ns(kNow) && w.w[0].valid_ms == 5000 && w.w[0].seq == 12);
  r = ask(v::WishKind::set_pace_, 3);
  r.wish.pace = v::WishPace::normal_;
  CHECK(f.wish(r, kNow, w) == Reason::unset_ && w.n == 3 && w.w[2].kind == chair::WishKind::faster);
  CHECK(w.w[0].seq != w.w[1].seq);
  r = ask(v::WishKind::turn_at_, 4);
  r.wish.way = v::Way::left_;
  CHECK(f.wish(r, kNow, w) == Reason::unset_ && w.w[0].kind == chair::WishKind::left);
  r.wish.way = v::Way::straight_;
  CHECK(f.wish(r, kNow, w) == Reason::not_possible_ && !w.n);
  CHECK(f.wish(ask(v::WishKind::park_at_, 5), kNow, w) == Reason::not_possible_ && !w.n);
  CHECK(f.wish(ask(v::WishKind::what_around_, 6), kNow, w) == Reason::not_possible_ && !w.n);
  const chair::Wish s = f.stop(kNow);
  CHECK(s.kind == chair::WishKind::stop && s.t_ns == ns(kNow) && s.valid_ms > 0);
}

static void test_done_only_from_what_was_seen_after() {
  ChairFacts f(1);
  f.permit(permit(kNow)), f.stick(stick(kNow - 10)), f.pose(pose(kNow - 10, 0.5f));
  Wishes w;
  f.wish(ask(v::WishKind::go_on_, 7), kNow, w);
  Progress p;
  CHECK(!f.progress(p, kNow));  // it drove before: that is no effect
  f.permit(permit(kNow + 100, chair::Command::go, 0.8f)), f.stick(stick(kNow + 100)), f.pose(pose(kNow + 100));
  CHECK(f.progress(p, kNow + 100) && p.request == 7 && p.phase == v::Phase::executing_);
  f.pose(pose(kNow + 200, 0.3f)), f.stick(stick(kNow + 200));
  CHECK(f.progress(p, kNow + 200) && p.phase == v::Phase::done_ && p.observed_ms == kNow + 200);
  CHECK(!f.progress(p, kNow + 200));
  f.permit(permit(kNow + 300));
  f.wish(ask(v::WishKind::go_on_, 8), kNow + 300, w);
  CHECK(!f.progress(p, kNow + 400));
  CHECK(f.progress(p, kNow + 30300) && p.phase == v::Phase::unknown_);
}

static void test_question_and_answer() {
  ChairFacts f(1);
  chair::Wish w;
  v::Question q;
  CHECK(!f.answer(true, kNow, w));  // nothing asked: a yes would be a word to go
  f.permit(permit(kNow, chair::Command::wait, 0, chair::Reason::asked));
  CHECK(f.question(q, kNow) && q.kind == v::QuestionKind::park_ && !f.question(q, kNow));
  CHECK(f.answer(true, kNow, w) && w.kind == chair::WishKind::yes);
  CHECK(f.answer(false, kNow, w) && w.kind == chair::WishKind::no);
  CHECK(!f.answer(true, kNow + 600, w) && !f.asking(kNow + 600));
}

static void test_cancel_revoke_and_stop_seen() {
  ChairFacts f(1);
  f.permit(permit(kNow));
  Wishes w;
  chair::Wish x;
  f.wish(ask(v::WishKind::go_on_, 3), kNow, w);
  CHECK(!f.cancel(9, kNow, x) && f.cancel(3, kNow, x) && x.kind == chair::WishKind::stop && !f.cancel(3, kNow, x));
  f.wish(ask(v::WishKind::go_on_, 4), kNow, w);
  CHECK(f.revoke(kNow, x) && x.kind == chair::WishKind::stop && !f.revoke(kNow, x));
  f.stop(kNow);
  uint64_t at = 0;
  CHECK(!f.stop_seen(at, kNow));  // the permission from before says nothing about this stop
  f.permit(permit(kNow + 100, chair::Command::go, 1));
  CHECK(!f.stop_seen(at, kNow + 100));
  f.permit(permit(kNow + 200));
  CHECK(f.stop_seen(at, kNow + 200) && at == kNow + 200 && !f.stop_seen(at, kNow + 200));
}

static void test_fault_of_the_controllers_link() {
  ChairFacts f(1);
  v::Fault x{};
  uint64_t t = kNow;
  int came = 0, cleared = 0, back = 0, silent = 0;
  const auto run = [&](uint64_t ms, int up) {  // up < 0: the connector says nothing
    for (uint64_t end = t + ms; t < end; t += 100) {
      if (up >= 0) f.controller(up != 0, t);
      while (f.fault(x, t)) {
        CHECK(x.system == v::FaultSystem::vehicle_network_);
        came += x.event == v::FaultEvent::came_, cleared += x.event == v::FaultEvent::cleared_;
        back += x.event == v::FaultEvent::back_, silent += x.event == v::FaultEvent::silent_;
      }
    }
  };
  run(10000, -1);  // never heard: no word either way
  run(10000, 1), run(1500, 0), run(1000, 1);
  CHECK(!came && !silent);
  run(3000, 0);
  CHECK(came == 1);
  run(30000, 1), run(100000, -1);  // silence clears nothing
  CHECK(!cleared && silent == 1);
  run(10000, 1), run(1000, 0);
  CHECK(back == 1);
  run(59000, 1);
  CHECK(!cleared);
  run(3000, 1);
  CHECK(cleared == 1 && came == 1);
}

static void test_figures() {
  ChairFacts f(1);
  v::Figures g{};
  CHECK(!f.figures(g, kNow));
  chair::PoseAt p = pose(kNow, 0.4f);
  p.p = {10, 5, chair::kPi / 2};
  f.pose(p);
  chair::Tracks t;
  t.t_ns = ns(kNow), t.epoch = 1, t.n = 2;
  t.t[0].kind = chair::TrackKind::person, t.t[0].x = 10, t.t[0].y = 7;
  t.t[1].kind = chair::TrackKind::vehicle, t.t[1].x = 9, t.t[1].y = 5;
  f.tracks(t);
  CHECK(f.figures(g, kNow) && g.speed_mps == 0.4f && g.battery_percent == kBatteryUnknown && g.step_auto_mm == 20 &&
        g.step_manual_mm == 40);
  CHECK(g.people.n == 1 && std::fabs(g.people.at[0].forward - 2) < 1e-4 && std::fabs(g.people.at[0].left) < 1e-4);
  CHECK(g.objects.n == 1 && std::fabs(g.objects.at[0].left - 1) < 1e-4);
  CHECK(g.usable_wh == kWhUnknown);  // no source: never "no energy left"
  f.battery(77, kNow);
  CHECK(f.figures(g, kNow) && g.battery_percent == 77);
  f.battery(0, kNow);
  CHECK(f.figures(g, kNow) && g.battery_percent == 0);  // an empty battery is a real word
  f.battery(-1, kNow);
  CHECK(f.figures(g, kNow) && g.battery_percent == kBatteryUnknown);
  f.battery(101, kNow);
  CHECK(f.figures(g, kNow) && g.battery_percent == kBatteryUnknown);
  f.battery(77, kNow - 3001);  // old
  CHECK(f.figures(g, kNow) && g.battery_percent == kBatteryUnknown);
  // A speed or a pose that is not known has no value to say so: there is no record, and so no 0.
  ChairFacts h(1);
  h.battery(50, kNow);
  h.pose(pose(kNow - 1001));
  CHECK(!h.figures(g, kNow));
  h.pose(pose(kNow, NAN));
  CHECK(!h.figures(g, kNow));
  chair::PoseAt nowhere = pose(kNow);
  nowhere.p.x = NAN;
  h.pose(nowhere);
  CHECK(!h.figures(g, kNow));
  p.epoch = 2;  // another odometry frame: nothing older may be joined with it
  f.pose(p);
  CHECK(f.figures(g, kNow) && !g.people.n && !g.objects.n);
}

int main() {
  test_missing_old_future_and_nonsense();
  test_readings_carry_the_samples_time();
  test_wishes();
  test_done_only_from_what_was_seen_after();
  test_question_and_answer();
  test_cancel_revoke_and_stop_seen();
  test_fault_of_the_controllers_link();
  test_figures();
  printf("facts_test: %d checks, %d failed\n", checks, failed);
  return failed ? 1 : 0;
}
