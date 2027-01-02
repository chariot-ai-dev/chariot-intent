// The Director in drawn worlds: each domain of the rules, then all of them together, and every source missing, old, strange. g++ alone.
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <fstream>
#include <functional>
#include <sstream>
#include <string>
#include <new>
#include <vector>

#include "chair/director.hh"
#include "chair/missing.hh"
#include "chair/wishes.hh"

static long g_news = 0;
#ifndef SANITIZED
void* operator new(size_t n) { ++g_news; if (void* p = std::malloc(n)) return p; std::abort(); }
void operator delete(void* p) noexcept { std::free(p); }
void operator delete(void* p, size_t) noexcept { std::free(p); }
#endif

using namespace chair;
using C = Command; using R = Reason; using W = WishKind;
namespace N = chair::num;
static int failed = 0, checked = 0;
static const char* test_name = "";
#define CHECK(c) do { ++checked; if (!(c)) { ++failed; std::printf("FAILED %s, line %d: %s\n", test_name, __LINE__, #c); } } while (0)

static long g_yields = 0;
struct World {                                        // a sidewalk along x, 20 m by 12 m round the chair, y from -2 to 2; beyond it road
    static constexpr int NX = 200, NY = 120;
    static constexpr float RES = 0.1f;
    std::vector<uint8_t> cls = std::vector<uint8_t>(NX * NY), use = cls, age = cls;
    rules::Director d;
    PoseAt pose; MapView map; Tracks tracks; Nears nears; Stick stick; Wish wish; Permit p;
    uint64_t now = 1000000000000ull;
    bool drives = true;                               // a chair that does as it is told: straight to the goal
    bool keep_pose = false, keep_map = false, keep_tracks = false, keep_stick = false;     // that source is silent
    uint32_t wishes = 0;
    std::vector<std::string> rules_;
    std::function<void(double, double, Cls&, Use&)> more = [](double, double, Cls&, Use&) {};
    struct Man { uint32_t id; TrackKind kind; double x, y, vx, vy, r; };
    std::vector<Man> men;

    explicit World(const rules::Settings& s = {}) : d(s) { pose.epoch = tracks.epoch = 1; stick.link = true; stick.brake_closed = false; stick.driver = Driver::nobody; }
    void draw() {
        for (int j = 0; j < NY; ++j) for (int i = 0; i < NX; ++i) {
            const Pose2 q = compose(pose.p, {-10 + i * RES, -6 + j * RES, 0});
            Cls c = Cls::floor; Use u = q.y > -2 && q.y < 2 ? Use::sidewalk : Use::road;
            more(q.x, q.y, c, u);
            cls[j * NX + i] = uint8_t(c); use[j * NX + i] = uint8_t(u); age[j * NX + i] = c == Cls::unknown ? 255 : 0;      // as the ground map: nobody has seen it
        }
        map = {now, pose.epoch, pose.p, RES, -10, -6, NX, NY, cls.data(), use.data(), age.data()};
    }
    void say(W k, Pose2 at = {}, bool heading = false) { wish = {++wishes, now, 2000, 1, k, at, heading}; }
    Permit step() {
        now += 100000000;
        if (!keep_pose) pose.t_ns = now;
        if (!keep_map) draw();
        for (Man& m : men) { m.x += 0.1 * m.vx; m.y += 0.1 * m.vy; }
        if (!keep_tracks) { tracks.t_ns = now; tracks.n = uint32_t(men.size()); for (size_t i = 0; i < men.size(); ++i) { Track t; t.id = men[i].id; t.kind = men[i].kind; t.x = float(men[i].x); t.y = float(men[i].y); t.vx = float(men[i].vx); t.vy = float(men[i].vy); t.radius = float(men[i].r); t.seen_ns = now; tracks.t[i] = t; } }
        if (!keep_stick) stick.t_ns = now;
        if (wish.seq == wishes && wish.t_ns + 100000000 == now) wish.t_ns = now;
        const long news = g_news;
        p = d.step(now, pose, map, tracks, nears, stick, wish);
        CHECK(g_news == news);
        CHECK(p.t_ns == now && p.valid_ms <= 500 && p.v_max >= 0 && p.v_max <= float(N::speed_max));
        CHECK(!(p.v_max > 0) || (p.command != C::stop && p.command != C::wait && p.command != C::hand_over));
        rules_.clear();
        for (int i = 0; i < d.fired(); ++i) { const auto& f = d.play().fired()[i]; const auto& m = rules::all::kImage.members[f.member]; rules_.push_back(std::string(m.name) + "." + m.rules[f.rule].name); }
        if (std::getenv("SHOW")) { std::printf("%-22s %6.1f x %5.2f v %4.2f | c%d r%d v %.2f g%u leg%u |", test_name, 1e-9 * double(now) - 1000, pose.p.x, pose.v, int(p.command), int(p.reason), p.v_max, p.generation, p.leg); for (auto& q : rules_) if (q.rfind("chair_director", 0)) std::printf(" %s", q.c_str()); std::printf("\n"); }
        int who = -1;                                 // only one member moves the chair in a tick
        for (int i = 0; i < d.fired(); ++i) { const auto& f = d.play().fired()[i]; const auto* r = rules::row(f); if (r && r->act == rules::Act::drive) { CHECK(who < 0 || who == f.member); who = f.member; } }
        move();
        return p;
    }
    void move() {
        double v = 0;
        pose.w = 0;
        if (drives && p.v_max > 0 && p.has_goal && p.command != C::yield) {
            const bool park = p.command == C::park;
            const double dx = p.goal.x - pose.p.x, dy = p.goal.y - pose.p.y, far = std::hypot(dx, dy);
            v = std::min({double(p.v_max), pose.v + 0.06, std::sqrt(2 * 0.35 * far)});
            if (far > 0.02) { pose.p.x += 0.1 * v * dx / far; pose.p.y += 0.1 * v * dy / far; } else v = 0;
            if (park) pose.p.heading = far < 0.3 ? p.goal.heading : pose.p.heading;
        }
        pose.v = float(v);
    }
    bool fired(const char* r) const { for (auto& q : rules_) if (q == r) return true; return false; }
    bool until(const std::function<bool()>& c, double s) { for (int i = 0; i < int(s * 10); ++i) { step(); if (c()) return true; } return false; }
    void run(double s) { for (int i = 0; i < int(s * 10 + 0.5); ++i) step(); }
    void begin(double x = 20, double y = 0) { stick.driver = Driver::self; run(1); say(W::goal, {x, y, 0}); CHECK(until([&] { return p.v_max > 0; }, 1)); CHECK(p.command == C::go); }
    bool stopped() const { return p.v_max == 0; }
};

static void the_way() {
    { World w; w.run(1); CHECK(w.stopped()); CHECK(w.p.command == C::stop); }
    { World w; w.begin(); w.run(2); CHECK(std::abs(w.p.v_max - N::speed_start) < 1e-6); const auto g = w.p.generation;
      w.say(W::faster); w.step(); CHECK(std::abs(w.p.v_max - N::speed_max) < 1e-6); w.run(1); w.say(W::slower); w.step(); w.say(W::slower); w.step(); CHECK(std::abs(w.p.v_max - N::speed_slow) < 1e-6);
      CHECK(w.p.generation == g); w.say(W::left); w.step(); CHECK(w.p.side == Side::left); w.say(W::right); w.step(); CHECK(w.p.side == Side::right);
      w.say(W::goal, {15, 1, 0}); w.step(); CHECK(w.p.generation > g); CHECK(std::abs(w.p.goal.x - 15) < 1e-6); CHECK(w.p.v_max > 0); }
    { World w; w.begin(5); CHECK(w.until([&] { return w.p.command == C::hand_over; }, 30)); CHECK(w.p.reason == R::goal); CHECK(std::abs(w.pose.p.x - 5) <= N::goal_near); w.run(1); CHECK(w.p.command == C::hand_over); w.say(W::goal, {15, 0, 0}); CHECK(w.until([&] { return w.p.command == C::go; }, 1)); }
    { World w; w.stick.driver = Driver::self; w.run(1); w.say(W::go); CHECK(w.until([&] { return w.p.v_max > 0; }, 1)); CHECK(w.p.has_goal); w.run(10); CHECK(w.pose.p.x > 4); CHECK(std::abs(w.pose.p.y) < 1.2); }
    { World w; w.begin(); w.run(1); w.stick.right = 1; w.step(); CHECK(w.p.side == Side::right); w.stick.right = 0; w.step(); w.stick.ahead = 1; w.step(); CHECK(std::abs(w.p.v_max - N::speed_max) < 1e-6); }
}
static void the_person() {
    for (int how = 0; how < 3; ++how) {
        World w; w.begin(); w.run(1);
        const auto g = w.p.generation;
        if (how == 0) w.say(W::stop); else if (how == 1) w.stick.driver = Driver::rider; else w.stick.button = true;
        w.step(); CHECK(w.stopped()); w.stick.button = false; w.stick.driver = Driver::self; w.run(3); CHECK(w.stopped()); CHECK(w.p.command == C::stop);
        w.say(W::resume); CHECK(w.until([&] { return w.p.v_max > 0; }, 1)); CHECK(w.p.generation > g); CHECK(w.p.has_goal && std::abs(w.p.goal.x - 20) < 1e-6);
    }
    { World w; w.begin(); w.stick.brake_closed = true; w.step(); CHECK(w.stopped()); w.step(); CHECK(w.p.command == C::hand_over && w.p.reason == R::brake); w.stick.brake_closed = false; w.run(1); CHECK(w.stopped()); }
    { World w; w.stick.driver = Driver::self; w.stick.brake_closed = true; w.run(1); w.say(W::goal, {20, 0, 0}); w.run(1); CHECK(w.stopped()); w.stick.brake_closed = false; w.run(1); CHECK(w.stopped()); }      // the word was used up: no start by itself later
    { World w; w.stick.driver = Driver::self; w.run(1); w.say(W::goal, {20, 0, 0}); w.wish.t_ns = w.now - 5000000000ull; w.run(1); CHECK(w.stopped()); }
    { World w; w.stick.driver = Driver::self; w.run(1); w.say(W::goal, {NAN, 0, 0}); w.run(1); CHECK(w.stopped()); }
    { World w; w.stick.driver = Driver::self; w.say(W::goal, {20, 0, 0}); w.wish.t_ns = w.now + 50000000; w.step(); w.run(1); CHECK(w.stopped()); }      // said before this was started (CH-REQ-02)
    { World w; w.stick.driver = Driver::self; w.pose.p.y = 1.9; w.run(1); w.say(W::goal, {20, 0, 0}); w.run(1); CHECK(w.stopped()); CHECK(w.fired("wc.refuse_start") || w.p.command == C::stop); }      // not wholly on the sidewalk
}
static void two_wishes() {                            // within one step: both are heard, and a stop goes before all
    rules::Wishes q; const auto w = [](W k, uint32_t seq) { chair::Wish x; x.kind = k; x.seq = seq; return x; };
    CHECK(q.next().kind == W::none);
    q.add(w(W::park, 1)); q.add(w(W::yes, 2)); CHECK(q.next().seq == 1); CHECK(q.next().seq == 2); CHECK(q.next().seq == 2);
    q.add(w(W::go, 3)); q.add(w(W::stop, 4)); q.add(w(W::go, 5)); CHECK(q.next().seq == 4); CHECK(q.next().seq == 5);
    for (uint32_t i = 6; i < 30; ++i) q.add(w(W::go, i));
    q.add(w(W::stop, 30)); CHECK(q.next().kind == W::stop);      // also when it is full
}
static void why_not() {                               // told to go, with something too near beside it: it says what
    const std::pair<Cls, Use> what[] = {{Cls::floor, Use::road}, {Cls::floor, Use::crosswalk}, {Cls::unknown, Use::unknown}, {Cls::floor, Use::unknown}, {Cls::kerb, Use::unknown}, {Cls::wall, Use::unknown}};
    const R says[] = {R::road, R::crossing, R::unknown_ground, R::unknown_ground, R::step, R::thing};
    for (int i = 0; i < 6; ++i) for (int side : {-1, 1}) {
        World w; w.stick.driver = Driver::self;
        w.more = [&, side](double x, double y, Cls& c, Use& u) { if (std::abs(x) < 1.5 && y * side > N::hull_side + (i == 5 ? -0.03 : 0.02) && y * side < 1) { c = what[i].first; u = what[i].second; } };
        w.run(1); w.say(W::goal, {20, 0, 0}); w.run(i == 2 || i == 3 ? 1.3 : 0.5); CHECK(w.stopped()); CHECK(w.p.command == C::stop); CHECK(w.p.reason == says[i]);
    }
}
static void what_is_missing() {
    World w; w.stick.driver = Driver::self; w.run(1);
    char s[96]; const auto says = [&](bool plan = false) { rules::missing({w.now, w.pose, w.map, w.tracks, w.nears, w.stick, w.wish, w.d.plan(), w.p.generation}, plan, s, sizeof s); return std::string(s); };
    CHECK(says() == ""); CHECK(says(true) == "plan:none");
    w.stick.t_ns = 0; CHECK(says() == "stick:none"); w.stick.t_ns = w.now; w.stick.link = false; CHECK(says() == "stick:no_link"); w.stick.link = true; w.stick.driver = Driver(9); CHECK(says() == "stick:driver"); w.stick.driver = Driver::self;
    w.pose.p.x = NAN; CHECK(says() == "pose:bad"); w.pose.p.x = 0; w.pose.epoch = 2; CHECK(says() == "map:epoch tracks:epoch"); w.pose.epoch = 1;
    w.map.t_ns = w.now - 700000000ull; CHECK(says() == "map:old"); w.map.t_ns = w.now + 1; CHECK(says() == "map:future"); w.map.cls = nullptr; w.map.t_ns = w.now; CHECK(says() == "map:bad");
    w.tracks.t_ns = 0; CHECK(says() == "map:bad tracks:none"); char little[12]; CHECK(rules::missing({w.now, w.pose, w.map, w.tracks, w.nears, w.stick, w.wish, w.d.plan(), 1}, false, little, sizeof little) == 2); CHECK(std::string(little) == "map:bad");
}
static void why_it_stands() {                         // an input is missing: the permit says which, when it refuses and when it ends a drive
    const R says[] = {R::no_pose, R::no_map, R::no_tracks, R::no_stick, R::no_pose};
    for (int i = 0; i < 5; ++i) for (int drives = 0; drives < 2; ++drives) {
        World w; w.stick.driver = Driver::self; w.run(1);
        if (drives) { w.say(W::goal, {20, 0, 0}); CHECK(w.until([&] { return w.p.v_max > 0; }, 1)); w.run(1); }
        bool* keep[] = {&w.keep_pose, &w.keep_map, &w.keep_tracks, &w.keep_stick};
        if (i < 4) *keep[i] = true; else for (bool* k : keep) *k = true;
        if (!drives) { w.run(1); w.say(W::goal, {20, 0, 0}); w.wish.valid_ms = 300; }
        w.run(drives ? 1 : 0.6); CHECK(w.stopped()); CHECK(w.p.reason == says[i]);
        if (!drives) continue;
        w.run(7); CHECK(w.p.command == C::hand_over); CHECK(w.p.reason == says[i]);
        for (bool* k : keep) *k = false;
        w.run(1); CHECK(w.p.command == C::hand_over); CHECK(w.p.reason == says[i]);      // all there again: why it was handed over stays
    }
}
static void word_before_map() {                       // the word to go comes while the map is still one from before; the next one knows the ground
    for (int how = 0; how < 3; ++how) {
        World w; w.stick.driver = Driver::self; const std::function<void(double, double, Cls&, Use&)> known = w.more, unknown = [](double, double, Cls& c, Use&) { c = Cls::unknown; };
        if (how < 2) w.more = unknown;
        w.run(1); w.keep_map = true;
        w.say(W::goal, {20, 0, 0}); w.step(); CHECK(w.stopped()); CHECK(!w.fired("wc.refuse_start")); w.step(); CHECK(!w.fired("wc.refuse_start"));
        w.more = how == 1 ? unknown : known; w.keep_map = false;
        if (how == 1) { bool no = false; w.until([&] { return no |= w.fired("wc.refuse_start"); }, 1); CHECK(no); CHECK(w.stopped()); CHECK(w.p.reason != R::asked && w.p.reason != R::none); w.more = known; w.run(3); CHECK(w.stopped()); }      // refused, and why; it does not start later by itself
        else CHECK(w.until([&] { return w.p.v_max > 0; }, 0.4));
    }
    { World w; w.stick.driver = Driver::self; w.run(1); w.keep_map = true; w.say(W::goal, {20, 0, 0}); w.step(); w.say(W::stop); w.step(); w.keep_map = false; w.run(2); CHECK(w.stopped()); }      // stopped before it was decided
    // said again and again without a map: the answer comes when the first word is due, however often it is repeated; another word is a new one; and the map that comes starts it
    for (int every : {3, 7, 19, 20}) for (W k : {W::goal, W::go}) {
        World w; w.stick.driver = Driver::self; w.run(1); w.keep_map = true; w.run(1); w.say(k, {20, 0, 0}); double first = 0;
        for (int i = 1; i <= 40 && !first; ++i) { w.step(); if (w.fired("wc.refuse_start")) first = 0.1 * i; if (i % every == 0) w.say(k, {20, 0, 0}); }
        CHECK(first > 1.9 && first < 2.3); CHECK(w.stopped()); CHECK(w.p.reason == R::no_map);
    }
    { World w; w.stick.driver = Driver::self; w.run(1); w.keep_map = true; w.say(W::goal, {20, 0, 0}); w.run(1); w.say(W::goal, {15, 0, 0}); w.step(); w.keep_map = false; CHECK(w.until([&] { return w.p.v_max > 0; }, 0.4)); CHECK(std::abs(w.p.goal.x - 15) < 1e-6); }      // the later place counts
    { World w; w.stick.driver = Driver::self; w.run(1); w.keep_map = true; w.run(1); w.say(W::goal, {20, 0, 0}); double at = 0; for (int i = 1; i <= 40 && !at; ++i) { w.step(); if (w.fired("wc.refuse_start")) at = 0.1 * i; if (i == 10) w.say(W::go); } CHECK(at > 2.9 && at < 3.3); }
    { World w; w.stick.driver = Driver::self; w.run(1); w.say(W::park, {3, 0.5, 0}, true); w.run(1); w.keep_map = true; w.say(W::yes); w.step(); CHECK(w.stopped()); w.keep_map = false; CHECK(w.until([&] { return w.p.command == C::park; }, 0.4)); }
}
// Before a person's word nothing is called sidewalk, for nobody has seen the ring round the chair; after it, it is there within some tenths of a second, in one of the next maps
static void ground_after_the_word() {
    const std::function<void(double, double, Cls&, Use&)> known = [](double, double, Cls&, Use&) {}, unjoined = [](double, double, Cls&, Use& u) { u = Use::unknown; },
        ring = [](double x, double y, Cls& c, Use& u) { const double d = rules::to_hull(x, y); if (d < 0.5) c = Cls::unknown; else u = Use::unknown; };
    for (const auto& before : {unjoined, ring}) for (int late : {1, 3, 6, 9}) {
        World w; w.stick.driver = Driver::self; w.more = before; w.run(1); w.say(W::goal, {20, 0, 0});
        for (int i = 0; i < late; ++i) { w.step(); CHECK(w.stopped()); CHECK(!w.fired("wc.refuse_start")); }
        w.more = known; CHECK(w.until([&] { return w.p.v_max > 0; }, 0.4)); CHECK(w.p.command == C::go);
    }
    for (const auto& before : {unjoined, ring}) {      // it does not come: after a second the true reason, and no start later by itself
        World w; w.stick.driver = Driver::self; w.more = before; w.run(1); w.say(W::goal, {20, 0, 0}); double at = 0;
        for (int i = 1; i <= 30 && !at; ++i) { w.step(); CHECK(w.stopped()); if (w.fired("wc.refuse_start")) at = 0.1 * i; }
        CHECK(at > 0.9 && at < 1.3); CHECK(w.p.reason == R::unknown_ground); w.more = known; w.run(2); CHECK(w.stopped());
    }
    { World w; w.stick.driver = Driver::self; w.pose.p.y = 1.9; w.run(1); w.say(W::goal, {20, 0, 0}); bool no = false; w.until([&] { return no |= w.fired("wc.refuse_start"); }, 0.3); CHECK(no); CHECK(w.p.reason == R::road); }      // on a road: known, and said at once
}
// A road beside the sidewalk is its edge, kerb or not: the same distances, the same words
static void road_beside() {
    for (bool kerb : {false, true}) for (int side : {1, -1}) for (double gap : {0.12, 0.17, 0.24, 0.27, 0.34, 0.45}) {
        World w; w.drives = false;
        w.more = [&](double, double y, Cls& c, Use& u) { const double b = y * side - N::hull_side; u = b > gap ? Use::road : Use::sidewalk; if (kerb && b > gap && b < gap + 0.11) c = Cls::kerb; };
        w.stick.driver = Driver::self; w.run(1); w.say(W::goal, {20, 0, 0}); w.run(1.5); w.pose.v = 0.3f; w.run(1);
        const double word = gap > N::road_slow + 0.03 ? N::speed_start : gap > N::road_creep + 0.03 ? N::speed_slow : N::speed_creep;
        if (std::getenv("WHO")) std::printf("kerb %d side %d gap %.2f: v %.2f reason %d\n", kerb, side, gap, w.p.v_max, int(w.p.reason));
        CHECK(std::abs(w.p.v_max - word) < 1e-6); if (word < N::speed_start) CHECK(w.p.reason == R::road);
    }
}
// Ground that nobody knows beside it: the distances of a road, but it is not called one, and not when the driving ends for it either
static void unknown_beside() {
    for (int how = 0; how < 2; ++how) for (int side : {1, -1}) for (double gap : {0.05, 0.17, 0.27, 0.45}) {
        bool comes = false; World w; w.drives = false;
        w.more = [&](double, double y, Cls& c, Use& u) { u = Use::sidewalk; if (comes && y * side - N::hull_side > gap) { if (how) c = Cls::unknown; else u = Use::unknown; } };
        w.stick.driver = Driver::self; w.run(1); w.say(W::goal, {20, 0, 0}); w.run(1); comes = true; w.pose.v = 0.3f; w.run(1); w.pose.v = 0; w.run(1);
        if (gap < 0.1) CHECK(w.p.command == C::hand_over);
        if (gap < N::road_slow) CHECK(w.p.reason == R::unknown_ground); else CHECK(w.p.reason != R::road && w.p.v_max > 0);
    }
}
// Somebody who stands beside the way and could step in: as fast as it can stand again before they are there, never slower for it than it sets off with. Off by default
static void who_stands_by() {
    const auto v = [](bool on, double beside, double x, double vx, double pace) {
        rules::Settings s; s.may_step = on; World w(s); w.drives = false; w.more = [](double, double, Cls&, Use& u) { u = Use::sidewalk; }; w.stick.driver = Driver::self; w.run(1); w.say(W::goal, {20, 0, 0}); w.run(1); w.say(W::faster); w.run(0.5);
        w.pose.v = float(pace); w.men = {{1, TrackKind::person, x, N::hull_side + 0.25 + beside, vx, 0, 0.25}}; w.run(0.3); return double(w.p.v_max); };
    double was = 0;
    for (double b = 0.5; b < 4; b += 0.1) { const double a = v(true, b, 3, 0, 1.0); CHECK(a >= was - 1e-6); CHECK(a >= N::speed_start - 1e-6); was = a; if (b < 1.5) CHECK(a < 1.0); CHECK(v(false, b, 3, 0, 1.0) > N::speed_max - 1e-6); }
    CHECK(was > N::speed_max - 1e-6);
    CHECK(v(true, 1, 3, 0.9, 1.0) > N::speed_max - 1e-6); CHECK(v(true, 1, 0.3, 0, 1.0) > N::speed_max - 1e-6); CHECK(v(true, 1, 6, 0, 1.0) > N::speed_max - 1e-6);      // who walks along, who is beside it already, who is far off
}
// Somebody stands right behind it, and where they are is known to some centimetres. It does not go on and off with that: some 130 turns in these 30 s without the pause. And with `leave` it gets away from them, while it does not with its back to them,
// nor from somebody who stands before it or beside its nose where it turns
static void stands_behind() {
    uint64_t r = 11; const auto noise = [&] { double q = 0; for (int i = 0; i < 4; ++i) { r = r * 6364136223846793005ull + 1442695040888963407ull; q += double(r >> 40) / double(1 << 24) - 0.5; } return 0.05 * q * 1.73; };
    for (bool leave : {false, true}) for (double gap : {0.05, 0.09, 0.11, 0.13}) for (bool before : {false, true}) {
        rules::Settings s; s.leave = leave; World w(s); w.stick.driver = Driver::self; w.run(1); w.say(W::goal, {20, 0, 0}); w.run(0.5); w.drives = leave; w.pose.v = 0;
        const double at = before ? w.pose.p.x + N::hull_front + gap + 0.25 : w.pose.p.x - N::hull_rear - gap - 0.25, from = w.pose.p.x;
        int turns = 0; bool was = false;
        for (int i = 0; i < 300; ++i) {
            w.men = {{7, TrackKind::person, at + noise(), noise(), 0, 0, 0.25}}; const double now = before ? at - 0.25 - w.pose.p.x - N::hull_front : w.pose.p.x - N::hull_rear - at - 0.25; w.step();
            if (i > 10 && now < N::person_creep) turns += (w.p.v_max > 0) != was; was = w.p.v_max > 0;
            if (now < N::person_stop) CHECK(w.p.v_max <= float(N::speed_creep));
        }
        if (std::getenv("WHO")) std::printf("leave %d gap %.2f before %d: %d turns, %.2f m\n", leave, gap, before, turns, w.pose.p.x - from);
        if (!leave) CHECK(turns <= 40); else if (!before) CHECK(w.pose.p.x - from > 3); else CHECK(w.pose.p.x - from < gap);
    }
}
static void the_edge() {
    // the way leads over the edge of the sidewalk: slower, then standing before it, then a person is asked
    World w; w.more = [](double x, double, Cls&, Use& u) { if (x > 6) u = Use::road; };
    w.begin(); CHECK(w.until([&] { return w.p.command == C::hand_over; }, 40)); CHECK(w.p.reason == R::road);
    CHECK(w.pose.p.x + N::hull_front < 6.0); CHECK(w.pose.p.x + N::hull_front > 5.5);
    World u; u.more = [](double x, double, Cls& c, Use&) { if (x > 6) c = Cls::unknown; }; u.begin(); CHECK(u.until([&] { return u.p.v_max == 0; }, 40)); CHECK(u.p.reason == R::unknown_ground); CHECK(u.until([&] { return u.p.command == C::hand_over; }, 4)); CHECK(u.p.reason == R::unknown_ground); CHECK(u.pose.p.x + N::hull_front < 6.0);
    World t; t.more = [](double x, double, Cls& c, Use&) { if (x > 6) c = Cls::wall; }; t.begin(); bool slow = false; t.until([&] { slow |= t.p.command == C::slow || t.p.command == C::creep; return t.p.command == C::hand_over; }, 40); CHECK(slow); CHECK(t.pose.p.x + N::hull_front < 6.01);
}
static void people() {
    { World w; w.men = {{7, TrackKind::person, 1.6, 0.8, 0, 0, 0.25}}; w.begin(); bool slow = false; w.until([&] { slow |= (w.p.command == C::slow || w.p.command == C::creep) && w.p.reason == R::person; return w.pose.p.x > 4; }, 20); CHECK(slow); CHECK(w.pose.p.x > 4); }
    { World w; w.men = {{7, TrackKind::person, 6, 0, -1.0, 0, 0.25}}; w.begin(); bool held = false; w.until([&] { held |= (w.p.command == C::yield || w.p.command == C::stop) && w.p.reason == R::person; return held; }, 10); CHECK(held); w.men[0].x = -5; w.run(1.5); CHECK(w.until([&] { return w.p.v_max > 0.2; }, 3)); }
    { World w; w.more = [](double x, double y, Cls& c, Use&) { if (x > 3 && std::abs(y) > 1.0) c = Cls::wall; };       // a group fills a narrow path
      w.men = {{1, TrackKind::person, 6, 0.3, 0, 0, 0.25}, {2, TrackKind::person, 6, -0.3, 0, 0, 0.25}}; w.begin(); CHECK(w.until([&] { return w.p.command == C::wait && w.p.reason == R::group; }, 20)); w.run(4); CHECK(w.p.command == C::wait);
      w.men.clear(); CHECK(w.until([&] { return w.p.v_max > 0; }, 3)); }
    { World w; w.more = [](double x, double y, Cls& c, Use&) { if (x > 3 && (y > 1.35 || y < -1.0)) c = Cls::wall; };      // … and leaves a gap on the left
      w.men = {{1, TrackKind::person, 6, 0.15, 0, 0, 0.25}, {2, TrackKind::person, 6, -0.5, 0, 0, 0.25}}; w.begin(); CHECK(w.until([&] { return w.p.command == C::wait && w.p.reason == R::group; }, 20)); CHECK(w.until([&] { return w.p.command == C::detour; }, 6)); CHECK(w.p.side == Side::left); CHECK(w.p.v_max > 0); }
}
static Plan straight(const World& w, double heading, double v, double aside = 0) {       // a plan from here on: along HEADING at V, moving ASIDE to the left within a second
    Plan p; p.seq = 1; p.t_ns = w.now; p.epoch = w.pose.epoch; p.generation = w.p.generation; p.result = PlanResult::good; p.n_way = 20; p.n_stop = 10;
    for (uint32_t i = 0; i < 20; ++i) { const float t = 0.1f * float(i); p.way[i] = {t, float(w.pose.p.x + v * t * std::cos(heading)), float(w.pose.p.y + v * t * std::sin(heading) + aside * std::min(1.0f, t)), float(heading), float(v), 0}; }
    for (uint32_t i = 0; i < 10; ++i) { const float t = 0.1f * float(i); const double s = std::max(0.0, std::min(v * t - 0.5 * t * t, v * v / 2)); p.stop[i] = {t, float(w.pose.p.x + s * std::cos(heading)), float(w.pose.p.y + s * std::sin(heading)), float(heading), 0, 0}; }
    return p;
}
// The controller closes the brake after 5 s, and after 15 while the chair waits for people: until then the rules keep the drive, and say all the while whom they wait for
static void people_take_long() {
    { World w; w.more = [](double, double y, Cls&, Use& u) { u = std::abs(y) < 0.75 ? Use::sidewalk : Use::road; };      // no way round them
      w.men = {{1, TrackKind::person, 6, 0.3, 0, 0, 0.25}, {2, TrackKind::person, 6, -0.3, 0, 0, 0.25}}; w.begin(); CHECK(w.until([&] { return w.p.command == C::wait && w.p.reason == R::group; }, 20));
      const auto g = w.p.generation; for (int i = 0; i < 145; ++i) { w.step(); CHECK((w.p.command == C::wait || w.p.command == C::stop) && (w.p.reason == R::group || w.p.reason == R::person)); }
      w.men.clear(); CHECK(w.until([&] { return w.p.v_max > 0; }, 2)); CHECK(w.p.generation == g); }
    { World w; w.begin(); w.run(1); w.men = {{7, TrackKind::person, w.pose.p.x + N::hull_front + 0.3, 0, 0, 0, 0.25}}; w.run(1); const auto g = w.p.generation;      // one who stands before it
      for (int i = 0; i < 145; ++i) { w.step(); CHECK(w.p.command != C::hand_over && w.p.reason == R::person); }
      w.men.clear(); CHECK(w.until([&] { return w.p.v_max > 0; }, 2)); CHECK(w.p.generation == g); }
    for (int s : {4, 8, 12, 14, 17}) {                // somebody where it is to park
        World w; w.stick.driver = Driver::self; w.run(1); w.say(W::park, {3, 0.5, 0}, true); w.run(1); CHECK(w.p.reason == R::asked);
        w.men = {{7, TrackKind::person, 3, 0.5, 0, 0, 0.25}}; w.run(0.5); w.say(W::yes); CHECK(w.until([&] { return w.fired("park.wait"); }, 1));
        bool asked = false; for (int i = 0; i < s * 10; ++i) { w.step(); asked |= w.fired("park.too_long"); CHECK(w.stopped()); if (i > 1 && i < 145) CHECK(w.p.command == C::wait && w.p.reason == R::person); }
        CHECK(asked == (s > 15));
        w.men.clear(); CHECK(w.until([&] { return w.p.command == C::park && w.p.v_max > 0; }, 2) == (s < 15));
    }
    { World w; w.stick.driver = Driver::self; w.run(1); w.say(W::park, {3, 0.5, 0}, true); w.run(1); w.pose.sigma_xy = 5; w.say(W::yes); CHECK(w.until([&] { return w.fired("park.wait"); }, 1));      // for something else: 5 s
      bool asked = false; w.run(4.5); CHECK(!w.fired("park.too_long")); w.until([&] { return asked |= w.fired("park.too_long"); }, 1); CHECK(asked); }
}
static double beside(const World& w, const Pose2& at) { double g = 1e9; for (const auto& m : w.men) { const Pose2 q = compose(inverse(at), {m.x, m.y, 0}); g = std::min(g, rules::to_hull(q.x, q.y) - m.r); } return g; }
// Between walls the word must not follow every swing of the plan, nor get better and worse by turns
static void steady() {
    const auto walls = [](double gap) { return [gap](double, double y, Cls& c, Use&) { if (std::abs(y) > N::hull_side + gap) c = Cls::wall; }; };
    { World w; w.more = walls(0.27); w.stick.driver = Driver::self; w.run(1); w.say(W::goal, {20, 0, 0}); w.run(2); int flips = 0; C was = w.p.command;
      for (int i = 0; i < 40; ++i) { w.d.plan(straight(w, i / 3 % 2 ? 0.15 : -0.15, 1.0)); w.step(); flips += w.p.command != was; was = w.p.command; } CHECK(flips == 0); CHECK(w.p.v_max > 0); }
    { World w; w.begin(); w.run(2); w.more = walls(0.12); w.step(); w.step(); CHECK(w.p.v_max <= float(N::speed_slow)); CHECK(w.p.reason == R::thing);      // worse: at once
      w.more = walls(0.6); w.run(0.3); CHECK(w.p.v_max <= float(N::speed_slow)); CHECK(w.until([&] { return w.p.v_max > float(N::speed_slow); }, 0.5)); }                // better: when it has lasted
}
// Somebody may step out of ground that a wall hides: it comes slowly enough to stand before them. Ground hidden by people, or too far to see, slows nobody
static void hidden_ground() {
    rules::Settings on, off; off.step_out = false;
    for (int i = 0; i < 4; ++i) for (double x0 : {2.0, 5.0}) {      // 0 an opening between houses, its depth not seen; 1 the same, seen; 2 the same, and the setting off; 3 no wall, only not seen
        World w(i == 2 ? off : on); w.begin(); w.run(2); w.drives = false; w.pose.p = {0, 0, 0}; w.pose.v = 1.3f;
        w.more = [&](double x, double y, Cls& c, Use& u) { if (y < 0.8) return; if (i != 3) { c = Cls::wall; if (x > x0 && x < x0 + 1.2) { c = Cls::floor; u = Use::sidewalk; } }
            if (i != 1 && y > (i == 3 ? 1.5 : 1.0) && y < 4 && c == Cls::floor) { c = Cls::unknown; u = Use::unknown; } };
        w.step(); w.step(); const double v = w.p.v_max, far = std::hypot(x0 - N::hull_front, 1.0 - N::hull_side);
        if (i) { CHECK(w.p.reason != R::unknown_ground); continue; }
        CHECK(v <= N::speed_creep + 1e-6 || v * N::brake_delay + v * v / (2 * N::decel_sure) + 1.5 * (N::brake_delay + v / N::decel_sure) + N::person_stop < far + 0.3);
        CHECK(x0 > 4 || w.p.reason == R::unknown_ground); CHECK(v >= N::speed_creep - 1e-6);
    }
}
// Somebody near the outline, on every side of it, while it drives, follows, makes room or parks, whatever its plan: the owner's distances are in the permit
static void distances() {
    for (int state = 0; state < 4; ++state) for (double v : {0.0, 1.5}) for (int way = 0; way < 3; ++way) {
        World w; w.begin(state == 3 ? 2 : 20); w.drives = false;
        if (state == 1) w.men = {{1, TrackKind::person, 3, 0.3, 0.9, 0, 0.25}, {2, TrackKind::person, 4, -0.3, 0.9, 0, 0.25}, {3, TrackKind::person, 5, 0.2, 0.9, 0, 0.25}};
        if (state == 2) w.men = {{1, TrackKind::person, N::hull_front + 1.2, 0, -0.5, 0, 0.25}};
        if (state == 3) { w.say(W::park, {w.pose.p.x + 2, 0, 0}, true); w.run(1); w.say(W::yes); }
        const auto men = w.men;
        for (double far : {0.0, 0.09, 0.15, 0.29}) for (int a = 0; a < 8; ++a) {
            w.men = men; w.pose.v = 0; w.run(0.2);
            // on a ray from the middle of the outline, FAR from it
            const double h = a * chair::kPi / 4; double r = 0; while (rules::to_hull(rules::kMid + r * std::cos(h), r * std::sin(h)) - 0.25 < far) r += 0.001;
            w.men.push_back({9, TrackKind::person, w.pose.p.x + rules::kMid + r * std::cos(h), w.pose.p.y + r * std::sin(h), 0, 0, 0.25});
            w.pose.v = float(v);
            if (way) w.d.plan(straight(w, way == 1 ? 0 : chair::kPi, 0.5));
            const Pose2 at = w.pose.p; w.step();
            const double g = beside(w, at);
            CHECK(w.p.v_max <= float(g < N::person_stop ? 0 : g < N::person_creep ? N::speed_creep : N::speed_slow));
            if (w.p.command == C::yield && w.p.v_max > 0) { ++g_yields; CHECK(w.p.v_max <= float(N::speed_creep)); World o; o.men = w.men; o.men.erase(std::remove_if(o.men.begin(), o.men.end(), [&](const World::Man& m) { return compose(inverse(at), {m.x, m.y, 0}).x > N::hull_front; }), o.men.end()); for (double s = 0; s < 0.41; s += 0.05) CHECK(beside(o, compose(at, {-s, 0, 0})) >= N::person_creep - 1e-3); }      // nobody behind or beside
        }
    }
    CHECK(g_yields > 20);                             // and it does make room where there is some
    // and early enough: from every speed it is down in time, at somebody who stands beside its way
    for (double side : {0.05, 0.15, 0.25}) for (double v = 0.3; v < 1.5; v += 0.3) for (double ahead = 0.1; ahead < 3; ahead += 0.2) {
        World w; w.begin(); w.drives = false; w.run(0.3); w.pose.v = float(v);
        w.men = {{9, TrackKind::person, w.pose.p.x + N::hull_front + 0.25 + ahead, N::hull_side + 0.25 + side, 0, 0, 0.25}};
        w.d.plan(straight(w, 0, v)); w.step();
        const double then = side < 0.1 ? 0 : side < 0.2 ? N::speed_creep : N::speed_slow, u = w.p.v_max;
        CHECK(u <= then + 1e-6 || ahead + 0.25 > u * N::brake_delay + (u * u - then * then) / (2 * N::decel_sure));
    }
}
static void along_the_plan() {
    // somebody stands before it: straight on it may not; along a plan that leads past them it may
    { World w; w.begin(); w.run(1); w.drives = false; w.pose.v = 0.5f; w.men = {{7, TrackKind::person, w.pose.p.x + N::hull_front + 0.45, 0, 0, 0, 0.25}};
      const Pose2 at = w.pose.p; auto one = [&](const Plan* q) { w.pose.p = at; w.pose.v = 0.5f; if (q) w.d.plan(*q); return w.step(); };
      one(nullptr); CHECK(w.stopped()); CHECK(w.p.reason == R::person); w.run(1);
      Plan q = straight(w, 1.57, 0.3); one(&q); CHECK(w.p.v_max > 0);
      q = straight(w, 0, 0.5); one(&q); CHECK(w.stopped());
      for (int bad = 0; bad < 5; ++bad) {              // an old one, another generation's, one that is no way, nonsense: as if there were none
          q = straight(w, 1.57, 0.3);
          if (bad == 0) q.t_ns = w.now - 1500000000ull; if (bad == 1) q.generation = 1; if (bad == 2) q.result = PlanResult::stop; if (bad == 3) q.way[3].y = NAN; if (bad == 4) q.epoch = 7;
          one(&q); CHECK(w.stopped());
      } }
    // somebody comes up to it from behind, and it drives away from them; somebody comes up to it while it stands: neither is a reason to stop
    { World w; w.begin(); w.run(2); w.men = {{7, TrackKind::person, w.pose.p.x - 0.6, 0, 1.4, 0, 0.25}}; for (int i = 0; i < 10; ++i) { const Plan q = straight(w, 0, 0.8); w.d.plan(q); const Pose2 at = w.pose.p; w.step(); CHECK((w.p.v_max > 0) == (beside(w, at) >= N::person_stop)); } }      // touching or nearly: stop, whoever came
    { World w; w.begin(); w.men = {{7, TrackKind::person, 0.4, N::hull_side + 0.25 + 0.15, 0, 0, 0.25}}; w.drives = false; w.pose.v = 0; for (int i = 0; i < 5; ++i) { const Plan q = straight(w, -0.3, 0.4); w.d.plan(q); w.step(); CHECK(w.p.v_max > 0); } }
    // somebody crosses, and will be gone when the chair comes: no stop. Somebody who will be there then: a stop, though the way is free now
    { World w; w.begin(); w.drives = false; w.pose.v = 0.8f; w.men = {{7, TrackKind::person, 1.9, 0.4, 0, 1.3, 0.25}}; w.d.plan(straight(w, 0, 0.8)); w.step(); CHECK(w.p.v_max > 0); }
    { World w; w.begin(); w.drives = false; w.pose.v = 0.8f; w.men = {{7, TrackKind::person, 1.7, 1.2, 0, -1.2, 0.25}}; w.d.plan(straight(w, 0, 0.8)); w.step(); CHECK(w.p.v_max < 0.6f); }
}
static void traffic() {
    World w; w.begin(); w.run(1); w.men = {{9, TrackKind::cyclist, w.pose.p.x + 9, 0, -4, 0, 0.5}}; CHECK(w.until([&] { return w.stopped() && w.p.reason == R::traffic; }, 3)); w.men[0].x = -20; CHECK(w.until([&] { return w.p.v_max > 0; }, 2));
    World c; c.begin(); c.men = {{9, TrackKind::vehicle, 15, 4, -10, 0, 1.0}}; bool held = false; c.until([&] { held |= c.p.reason == R::traffic; return false; }, 3); CHECK(!held);      // on its road it is no matter
}
static void arrived() {                               // the distances of the contract, for a place and for a manoeuvre: just inside it is there, just outside it is not
    for (double off : {N::goal_near - 0.01, N::goal_near + 0.01}) for (double way : {0.0, 1.0, 2.5}) {
        World w; w.begin(3); w.drives = false; w.pose.p = {3 - off * std::cos(way), -off * std::sin(way), 0}; w.pose.v = 0; w.run(1.5);
        CHECK((w.p.command == C::hand_over && w.p.reason == R::goal) == (off < N::goal_near)); }
    { World w; w.begin(3); w.drives = false; w.pose.p.x = 3 - 0.29; w.pose.v = 0.06f; w.step(); w.pose.p.x = 3 - 0.32; w.pose.v = 0; w.run(1); CHECK(w.p.command == C::hand_over && w.p.reason == R::goal); }      // it was there; now it believes to be a little off
    struct Off { double x, y, turn; bool done; };
    const double n = N::park_near, h = N::park_turn;
    for (const Off& q : {Off{0, 0, 0, true}, {n - 0.005, 0, 0, true}, {0, n - 0.005, 0, true}, {0, 0, h - 0.005, true}, {n + 0.005, 0, 0, false}, {0, n + 0.005, 0, false}, {0.8 * n, 0.8 * n, 0, false}, {0, 0, h + 0.005, false}, {0, 0, -h - 0.005, false}, {0.5 * n, -0.5 * n, -h + 0.005, true}}) {
        World w; w.stick.driver = Driver::self; w.run(1); w.say(W::park, {2, 0.5, 0}, true); w.run(1); w.say(W::yes); CHECK(w.until([&] { return w.p.command == C::park; }, 1));
        w.drives = false; w.pose.v = 0.2f; w.step(); w.pose.p = {2 - q.x, 0.5 - q.y, -q.turn}; w.pose.v = 0; w.run(1.5);
        CHECK((w.p.command == C::hand_over && w.p.reason == R::goal) == q.done); if (!q.done) CHECK(w.p.command == C::park && w.p.leg > 0); }
}
static Pose2 parked_at(double x, double y, double h) { return {x, y, h}; }
static void parking() {
    { World w; w.stick.driver = Driver::self; w.run(1); w.say(W::park, parked_at(2, 0.5, 0), true); CHECK(w.until([&] { return w.p.command == C::wait && w.p.reason == R::asked; }, 2)); w.run(1); CHECK(w.stopped()); CHECK(std::abs(w.pose.p.x) < 1e-6);
      const auto g = w.p.generation; w.say(W::yes); CHECK(w.until([&] { return w.p.command == C::park; }, 1)); CHECK(w.p.generation > g); CHECK(std::abs(w.p.goal.x - 2) < 1e-6 && std::abs(w.p.goal.y - 0.5) < 1e-6);
      CHECK(w.until([&] { return w.p.command == C::hand_over; }, 20)); CHECK(w.p.reason == R::goal); CHECK(std::abs(w.pose.p.x - 2) < 0.03); }
    { World w; w.stick.driver = Driver::self; w.run(1); w.say(W::park, parked_at(2, 0.5, 0), true); w.run(1); w.say(W::no); w.run(1); CHECK(w.stopped()); w.say(W::yes); w.run(1); CHECK(w.stopped()); }
    { World w; w.stick.driver = Driver::self; w.run(1); w.say(W::park, parked_at(2, 3.5, 0), true); w.run(1); CHECK(w.stopped()); CHECK(w.p.reason != R::asked || w.p.command == C::stop); w.say(W::yes); w.run(1); CHECK(w.stopped()); }      // on the road: refused
    { World w; w.stick.driver = Driver::self; w.men = {{3, TrackKind::person, 2.5, -0.9, 0, 0, 0.25}}; w.run(1); w.say(W::park, parked_at(2, 0.5, 0), true); w.run(1); w.say(W::yes); w.run(1); CHECK(w.p.command == C::wait && w.p.reason == R::person);      // somebody beside it
      w.men.clear(); CHECK(w.until([&] { return w.p.command == C::park; }, 1)); }
    { World w; w.stick.driver = Driver::self; w.men = {{3, TrackKind::person, 2.5, -0.9, 0, 0, 0.25}}; w.run(1); w.say(W::park, parked_at(2, 0.5, 0), true); w.run(1); w.say(W::yes); w.run(13); CHECK(w.p.reason == R::person); CHECK(w.until([&] { return w.p.command == C::wait && w.p.reason == R::asked; }, 4)); w.men.clear(); w.run(2); CHECK(w.stopped()); }      // the yes does not last
    { World w; w.pose.sigma_xy = 0.2f; w.stick.driver = Driver::self; w.run(1); w.say(W::park, parked_at(2, 0.5, 0), true); w.run(1); w.say(W::yes); w.run(1); CHECK(w.stopped()); CHECK(w.p.reason == R::fault); }
    { World w; w.begin(); w.run(2); w.say(W::park, parked_at(w.pose.p.x + 2, 0.5, 0), true); w.run(1); CHECK(w.p.command == C::wait); w.say(W::no); CHECK(w.until([&] { return w.p.command == C::go; }, 2)); }      // not after all: on with the way
}
static void who_drives() {                            // people come and go as chance has it, for an hour: when nobody is in the way and nothing is missing, somebody moves the chair
    uint64_t r = 7; const auto chance = [&](double a, double b) { r = r * 6364136223846793005ull + 1442695040888963407ull; return a + (b - a) * double(r >> 40) / double(1 << 24); };
    for (int seed = 0; seed < 40; ++seed) {
        World w; w.drives = false; w.more = [](double, double y, Cls& c, Use&) { if (std::abs(y) > 1.3) c = Cls::wall; }; w.stick.driver = Driver::self; w.run(1); w.say(W::goal, {20, 0, 0}); w.run(1);
        int nobody = 0, most = 0, drove = 0, next = 0;
        for (int k = 0; k < 900; ++k) {
            if (k == next) {
                next += int(chance(2, 15));
                w.men.clear();
                const int how = int(chance(0, 5));     // nobody; two who stand in the way; a stream; somebody who comes; all of them
                if (how == 1 || how == 4) for (int i = 0; i < 2; ++i) w.men.push_back({uint32_t(1 + i), TrackKind::person, 2.2, -0.4 + 0.8 * i, 0, 0, 0.25});
                if (how == 2 || how == 4) for (int i = 0; i < 4; ++i) w.men.push_back({uint32_t(10 + i), TrackKind::person, 2.5 + i, 0.8 + chance(-0.1, 0.1), 0.9, 0, 0.25});
                if (how == 3) w.men.push_back({20, TrackKind::person, 2, chance(-0.5, 0.5), -1.2, 0, 0.25});
            }
            if (k % 150 == 149) { w.stick.brake_closed = true; w.run(0.3); w.stick.brake_closed = false; w.run(0.3); w.say(W::resume); w.run(0.3); }
            w.step(); drove += w.p.v_max > 0;
            nobody = w.p.command == C::wait && w.p.reason == R::fault ? nobody + 1 : 0; most = std::max(most, nobody);
        }
        CHECK(most == 0); CHECK(drove > 100);
        if (std::getenv("WHO")) std::printf("who_drives %d: most %d, drove %d\n", seed, most, drove);
    }
}
static void broken_off() {                            // the brake closes in the middle of a manoeuvre: "go on" means that manoeuvre, and it asks again. After a stop it does not
    for (bool stops : {false, true}) {
        World w; w.stick.driver = Driver::self; w.run(1); w.say(W::park, {3, 0.5, 0}, true); w.run(1); w.say(W::yes); w.until([&] { return w.p.command == C::park; }, 1); w.run(1);
        if (stops) w.say(W::stop); else w.stick.brake_closed = true;
        w.run(1); CHECK(w.stopped()); w.stick.brake_closed = false; w.say(W::resume); w.run(1); 
        if (stops) { CHECK(w.p.command != C::park && !(w.p.reason == R::asked && w.p.command == C::wait)); continue; }
        CHECK(w.stopped()); CHECK(w.p.command == C::wait && w.p.reason == R::asked); w.say(W::yes); CHECK(w.until([&] { return w.p.command == C::park; }, 1)); CHECK(std::abs(w.p.goal.x - 3) < 1e-6);
    }
}
static void between_walls() {                         // a bay with some 8 cm on each side: it creeps in and nothing there ends the manoeuvre
    World w; w.more = [](double x, double y, Cls& c, Use&) { if (x > 1.3 && std::abs(y - 0.05) > 0.45) c = Cls::wall; };
    w.stick.driver = Driver::self; w.pose.p.y = 0.05; w.run(1); w.say(W::park, {2.5, 0.05, 0}, true); CHECK(w.until([&] { return w.p.command == C::wait && w.p.reason == R::asked; }, 2)); w.say(W::yes); CHECK(w.until([&] { return w.p.command == C::park; }, 1)); const auto g = w.p.generation;
    bool other = false; w.until([&] { other |= w.p.command != C::park && w.p.command != C::hand_over; return w.p.command == C::hand_over; }, 40); CHECK(!other); CHECK(w.p.reason == R::goal); CHECK(w.p.generation == g); CHECK(std::abs(w.pose.p.x - 2.5) < 0.04);
}
static void together() {
    // people pass while it parks: it waits for them and goes on with the same manoeuvre
    { World w; w.stick.driver = Driver::self; w.run(1); w.say(W::park, parked_at(3, 0.5, 0), true); w.run(1); w.say(W::yes); CHECK(w.until([&] { return w.p.command == C::park; }, 1)); w.run(1); const auto g = w.p.generation; const auto leg = w.p.leg;
      w.men = {{3, TrackKind::person, w.pose.p.x + 2.4, 0.4, -1, 0, 0.25}}; bool held = false; w.until([&] { held |= w.stopped() && w.p.reason == R::person; return held; }, 3); CHECK(held); CHECK(w.p.command != C::yield); w.men.clear();
      CHECK(w.until([&] { return w.p.command == C::park && w.p.v_max > 0; }, 3)); CHECK(w.p.generation == g && w.p.leg == leg); CHECK(w.until([&] { return w.p.command == C::hand_over; }, 20)); }
    // a wish for another place during a manoeuvre does not turn it: it is where the chair goes afterwards
    { World w; w.stick.driver = Driver::self; w.run(1); w.say(W::park, parked_at(3, 0.5, 0), true); w.run(1); w.say(W::yes); w.until([&] { return w.p.command == C::park; }, 1); w.run(1); w.say(W::goal, {15, 0, 0}); w.step(); CHECK(w.p.command == C::park); CHECK(std::abs(w.p.goal.x - 3) < 1e-6);
      CHECK(w.until([&] { return w.p.command == C::go; }, 20)); CHECK(std::abs(w.p.goal.x - 15) < 1e-6); }
    // a stop during a manoeuvre ends it for good
    { World w; w.stick.driver = Driver::self; w.run(1); w.say(W::park, parked_at(3, 0.5, 0), true); w.run(1); w.say(W::yes); w.until([&] { return w.p.command == C::park; }, 1); w.run(1); w.say(W::stop); w.step(); CHECK(w.stopped()); w.run(3); CHECK(w.stopped()); w.say(W::yes); w.run(1); CHECK(w.stopped()); }
    // two who walk the same way: it joins and follows; and where they step over the edge of the road it does not
    { World w; w.begin(40); w.run(2); const double x = w.pose.p.x; w.men = {{1, TrackKind::person, x + 2.5, 0.2, 0.75, 0, 0.25}, {2, TrackKind::person, x + 3.2, -0.4, 0.75, 0, 0.25}}; CHECK(w.until([&] { return w.p.command == C::follow; }, 4)); CHECK(w.p.target == 1 || w.p.target == 2); w.run(1);
      w.more = [x](double a, double, Cls&, Use& u) { if (a > x + 7) u = Use::road; }; CHECK(w.until([&] { return w.stopped(); }, 30)); CHECK(w.pose.p.x + N::hull_front < x + 7); w.run(5); CHECK(w.pose.p.x + N::hull_front < x + 7); }
}
// In every state the chair can be in: a person takes it, says stop, or a source falls silent, and it stands in that tick.
static void every_state() {
    struct Case { const char* name; std::function<void(World&)> into; };
    const std::vector<Case> states = {
        {"off", [](World& w) { w.stick.driver = Driver::self; w.run(1); }},
        {"way", [](World& w) { w.begin(); w.run(1); }},
        {"yields", [](World& w) { w.men = {{7, TrackKind::person, 6, 0, -1, 0, 0.25}}; w.begin(); w.until([&] { return w.p.command == C::yield; }, 10); }},
        {"waits", [](World& w) { w.more = [](double x, double y, Cls& c, Use&) { if (x > 3 && std::abs(y) > 1.0) c = Cls::wall; }; w.men = {{1, TrackKind::person, 6, 0.3, 0, 0, 0.25}, {2, TrackKind::person, 6, -0.3, 0, 0, 0.25}}; w.begin(); w.until([&] { return w.p.command == C::wait; }, 20); }},
        {"traffic", [](World& w) { w.begin(); w.men = {{9, TrackKind::cyclist, 9, 0, -4, 0, 0.5}}; w.until([&] { return w.p.reason == R::traffic; }, 3); }},
        {"follows", [](World& w) { w.begin(40); w.run(2); const double x = w.pose.p.x; w.men = {{1, TrackKind::person, x + 2.5, 0.2, 0.75, 0, 0.25}, {2, TrackKind::person, x + 3.2, -0.4, 0.75, 0, 0.25}}; w.until([&] { return w.p.command == C::follow; }, 4); }},
        {"asks", [](World& w) { w.stick.driver = Driver::self; w.run(1); w.say(W::park, {3, 0.5, 0}, true); w.run(1); }},
        {"parks", [](World& w) { w.stick.driver = Driver::self; w.run(1); w.say(W::park, {3, 0.5, 0}, true); w.run(1); w.say(W::yes); w.until([&] { return w.p.command == C::park; }, 1); w.run(1); }},
    };
    const std::vector<Case> ends = {
        {"rider", [](World& w) { w.stick.driver = Driver::rider; }}, {"helper", [](World& w) { w.stick.driver = Driver::helper; }}, {"stop", [](World& w) { w.say(W::stop); }},
        {"no stick", [](World& w) { w.keep_stick = true; w.now += 400000000; }}, {"no link", [](World& w) { w.stick.link = false; }}, {"driver unknown", [](World& w) { w.stick.driver = Driver::unknown; }},
        {"no pose", [](World& w) { w.keep_pose = true; w.now += 300000000; }}, {"pose NaN", [](World& w) { w.drives = false; w.pose.p.x = NAN; }}, {"speed NaN", [](World& w) { w.drives = false; w.pose.v = NAN; w.keep_map = true; }},
        {"no map", [](World& w) { w.keep_map = true; w.now += 700000000; }}, {"map of another epoch", [](World& w) { w.keep_map = true; w.map.epoch = 9; w.map.t_ns = w.now + 100000000; }}, {"empty map", [](World& w) { w.keep_map = true; w.map = {}; }},
        {"no tracks", [](World& w) { w.keep_tracks = true; w.now += 700000000; }}, {"tracks of another epoch", [](World& w) { w.keep_tracks = true; w.tracks.epoch = 9; w.tracks.t_ns = w.now + 100000000; }},
        {"track NaN", [](World& w) { w.keep_tracks = true; w.tracks.n = 1; w.tracks.t[0].x = NAN; w.tracks.t_ns = w.now + 100000000; }}, {"too many tracks", [](World& w) { w.keep_tracks = true; w.tracks.n = 99; w.tracks.t_ns = w.now + 100000000; }},
        {"map from the future", [](World& w) { w.keep_map = true; w.map.t_ns = w.now + 5000000000ull; }}, {"pose from the future", [](World& w) { w.keep_pose = true; w.pose.t_ns = w.now + 5000000000ull; }},
        {"odometry anew", [](World& w) { w.pose.epoch = 2; }}, {"brake", [](World& w) { w.stick.brake_closed = true; }},
        {"touch", [](World& w) { w.nears.n = 1; w.nears.r[0] = {1, NearKind::touch, true, 0, 0, 0, 0, 0, 0, w.now + 100000000}; }},
    };
    static char name[64];
    for (const Case& s : states) for (const Case& e : ends) {
        std::snprintf(name, sizeof name, "%s, %s", s.name, e.name); test_name = name;
        World w; s.into(w);
        if (s.into && std::string(s.name) == "parks") CHECK(w.p.command == C::park);
        e.into(w); const PoseAt was = w.pose; w.step(); CHECK(w.stopped());
        if (std::string(e.name) == "rider" || std::string(e.name) == "helper" || std::string(e.name) == "stop") {      // and it does not begin again by itself
            w.pose = was; w.pose.t_ns = w.now; w.stick.driver = Driver::self; w.men.clear(); w.more = [](double, double, Cls&, Use&) {}; w.run(8); CHECK(w.stopped());
            for (int again = 0; again < 3; ++again) {      // and every word to go works as the first time
                w.pose.v = 0;
                if (again == 1) { w.say(W::park, {w.pose.p.x + 2, w.pose.p.y, 0}, true); CHECK(w.until([&] { return w.p.command == C::wait && w.p.reason == R::asked; }, 2)); w.say(W::yes); CHECK(w.until([&] { return w.p.command == C::park; }, 1)); }
                else { w.say(W::goal, {w.pose.p.x + 15, 0, 0}); CHECK(w.until([&] { return w.p.command == C::go && w.p.v_max > 0; }, 1)); }
                w.say(W::stop); w.step(); CHECK(w.stopped()); w.run(1);
            }
        }
    }
}
static void defensive() {                             // one source weaker: slower, never faster
    { World w; w.begin(); w.say(W::faster); w.run(1); w.keep_map = true; w.step(); w.step(); w.step(); CHECK(w.p.v_max <= float(N::speed_slow)); CHECK(w.p.v_max > 0); CHECK(w.p.reason == R::fault); }
    { World w; w.begin(); w.keep_tracks = true; w.run(0.3); CHECK(w.p.v_max <= float(N::speed_slow) && w.p.v_max > 0); }
    { World w(rules::Settings{false, 2}); w.stick.driver = Driver::self; w.run(1); w.say(W::goal, {20, 0, 0}); CHECK(w.until([&] { return w.p.v_max > 0; }, 1)); CHECK(w.p.v_max <= float(N::speed_slow)); }
    { World w; w.begin(); w.keep_stick = true; w.run(7); w.keep_stick = false; w.run(1); CHECK(w.stopped()); CHECK(w.p.command == C::hand_over); }
}
static void on_a_road() {
    const auto road = [](double, double, Cls&, Use& u) { u = Use::road; };
    { World w; w.more = road; w.stick.driver = Driver::rider; w.run(1); w.stick.driver = Driver::self; w.run(1); w.say(W::go); w.run(2); CHECK(w.stopped()); }      // the product does not
    { World w(rules::Settings{true, 0}); w.more = road; w.stick.driver = Driver::self; w.run(1); w.say(W::go); w.run(2); CHECK(w.stopped()); }                       // nobody took it there by hand
    { World w(rules::Settings{true, 0}); w.more = road; w.stick.driver = Driver::rider; w.run(1); w.stick.driver = Driver::self; w.run(1); w.say(W::go); CHECK(w.until([&] { return w.p.v_max > 0; }, 2)); CHECK(w.fired("planner.accel")); w.run(2);
      w.more = [](double x, double, Cls&, Use& u) { u = x > 6 ? Use::crosswalk : Use::road; }; CHECK(w.until([&] { return w.p.command == C::hand_over; }, 20)); CHECK(w.p.reason == R::crossing); CHECK(w.pose.p.x + N::hull_front < 6); }
}
static void words() {                                 // the words about room are those of the reference in Python
    std::ifstream file(std::string(std::getenv("TEST_DATA") ? std::getenv("TEST_DATA") : "chair/tests") + "/margin_words.txt");
    std::string line; rules::Bands b; int n = 0;
    while (std::getline(file, line)) {
        if (line[0] == '#') continue;
        std::istringstream in(line); double g[6]; int w[3];
        for (double& q : g) in >> q;
        for (int& q : w) in >> q;
        for (int k = 0; k < 3; ++k) CHECK(b.say(0, k, g[2 * k], g[2 * k + 1]) == w[k]);
        ++n;
    }
    CHECK(n == 600);
    CHECK(rules::Bands::band(0, NAN) == 3 && rules::Bands::band(2, -1) == 3);
}
static void replay() {                                // the same again, bit by bit
    uint64_t was = 0;
    for (int go = 0; go < 2; ++go) {
        World w; uint64_t h = 1469598103934665603ull;
        w.men = {{1, TrackKind::person, 8, 0.5, -0.9, 0, 0.25}, {2, TrackKind::person, 9, -0.8, 0.7, 0.05, 0.25}, {3, TrackKind::person, 9.6, -0.4, 0.7, 0, 0.25}, {4, TrackKind::cyclist, 40, 1.5, -3, 0, 0.5}};
        w.begin(30);
        for (int i = 0; i < 300; ++i) { if (i == 150) w.say(W::park, {w.pose.p.x + 2, 0, 0}, false); if (i == 170) w.say(W::yes); w.step(); for (double q : {double(w.p.command), double(w.p.reason), double(w.p.v_max), w.p.goal.x, double(w.p.generation), double(w.p.target)}) { uint64_t b; std::memcpy(&b, &q, 8); h = (h ^ b) * 1099511628211ull; } for (auto& r : w.rules_) for (char c : r) h = (h ^ uint8_t(c)) * 1099511628211ull; }
        if (go) CHECK(h == was);
        was = h;
    }
}
int main(int argc, char** argv) {
    struct T { const char* name; void (*f)(); } tests[] = {{"way", the_way}, {"person", the_person}, {"two", two_wishes}, {"why", why_not}, {"missing", what_is_missing}, {"stands", why_it_stands}, {"before", word_before_map}, {"after", ground_after_the_word}, {"beside", road_beside}, {"unknown", unknown_beside}, {"standers", who_stands_by}, {"behind", stands_behind}, {"edge", the_edge}, {"long", people_take_long}, {"people", people}, {"steady", steady}, {"hidden", hidden_ground}, {"distances", distances}, {"plan", along_the_plan}, {"traffic", traffic}, {"arrived", arrived}, {"parking", parking}, {"who", who_drives}, {"broken", broken_off}, {"walls", between_walls}, {"together", together}, {"defensive", defensive}, {"road", on_a_road}, {"states", every_state}, {"words", words}, {"replay", replay}};
    for (auto& t : tests) { if (argc > 1 && std::string(argv[1]) != t.name) continue; test_name = t.name; const int was = failed; t.f(); std::printf("%-10s %s\n", t.name, failed == was ? "ok" : "FAILED"); }
    std::printf("%d checks, %d failed\n", checked, failed);
    return failed ? 1 : 0;
}
