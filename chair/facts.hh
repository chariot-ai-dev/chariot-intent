// facts.hh: the one place where metres, metres per second and seconds become the words the rules read.
//
// It holds what a word needs to stay true for a while: hysteresis, latches, words said once. It decides nothing. Every bound that another program
// needs as well is from numbers.hh; what is here alone stands at the top with its reason.
//
// | fact                     | from                  | oldest    | when its source is missing, old, of another epoch, or no number            |
// |--------------------------|-----------------------|-----------|---------------------------------------------------------------------------|
// | pace                     | all of them           | see below | stand                                                                     |
// | margin(side, kind, band) | map, tracks, near     | 0.6 s     | road, thing and person critical on both sides                             |
// | may_start / no_start     | stick, map, pose      | 0.3 s     | no_start(lost)                                                            |
// | person_drives            | stick                 | 0.3 s     | not said; no_start(lost) and stand are, and after 5 s leg_end(lost)       |
// | leg_end                  | stick, pose, map      | 0.3 s     | as above; a new epoch: leg_end(lost)                                      |
// | wc_stands                | pose                  | 0.2 s     | not said                                                                  |
// | go_on, goal_reach, stop_now, park_at, agree, never_mind | wish   | its valid_ms | not said; the stop is taken at any age: it only takes away       |
// | resp_*                   | tracks, pose          | 0.6 s     | resp_lon(brake_min)                                                       |
// | walker_close / _gone     | tracks, pose          | 0.6 s     | neither: who waits goes on waiting                                        |
// | group_ahead / path_open, way_free, roomier | tracks, map | 0.6 s | none of them: the same                                                   |
// | runs, gap, inside, steady, on_way | tracks, pose | 0.6 s     | none; closed(own): it is alone again                                      |
// | seen / unseen, fits      | map                   | 0.6 s     | unseen                                                                    |
// | clear / unclear          | tracks, pose          | 0.6 s     | unclear(unsure)                                                           |
// | park_stands, rest        | pose                  | 0.2 s     | not said                                                                  |
// | drives / rests, on_road / off_road | own state, map | 0.6 s   | rests, off_road                                                           |
// | the road planner's       | tracks, pose, map     | 0.6 s     | unseen_ahead, accel_no, keep_no; never one that lets it go faster         |
// | unstopped                | wish                  | -         | not said in the tick of a stop                                            |
// | room to people           | the newest plan, too  | 0.5 s     | the way is taken to go on as now                                          |
//
// Beside the words, for the Director: `keeps`, m/s, what the owner's distances to people leave. Without map or tracks `pace` stands the chair.
//
// pace: stand when the pose is older than pose_age_max, the map or the tracks than view_age_stop, the stick than command_age_max, the parking brake is closed or
// something touches; slow when the sight ahead, the tracks or the map are older than view_age_front, or a near-field sensor says it is broken.
#pragma once
#include <algorithm>
#include <array>
#include <cmath>
#include <cstdint>

#include "chair/chair.hh"
#include "chair/commands.hh"
#include "chair/numbers.hh"

namespace rules {
namespace F = all::fact;
namespace N = chair::num;

struct Settings {
    bool road = false;              // CH-REQ-24: on a road where a person took it. Simulation only
    uint32_t near_sensors = 0;      // how many near-field sensors this chair has; with fewer in the message it is slow
    bool step_out = true;           // slower where somebody can step out of ground that a wall hides. What it costs among many people is not measured yet
    bool leave = false;             // from somebody who stands nearer than person_stop it may creep away, when its way leads away from them all along. Off: a proposal, for it moves though somebody is that near
    bool may_step = false;          // slower past somebody who stands beside the way and could step in. Off: a proposal, it costs pace among many people
};

struct In {                         // what there is at this tick. plan: the planner's newest answer, and the generation it has to be of
    uint64_t now; const chair::PoseAt& pose; const chair::MapView& map; const chair::Tracks& tracks; const chair::Nears& nears; const chair::Stick& stick; const chair::Wish& wish; const chair::Plan& plan; uint32_t generation;
};

// Nobody else's numbers: how the words of this file are made.
constexpr double kAhead = 1.0;        // s of driving, beyond the stopping way: what counts as the way it is about to go
constexpr double kBack = 0.5;         // m it backs up to make room (the planner: 0.4)
constexpr double kRollOut = 0.5;      // s more than braking takes: pictures, the next word, the last centimetres
constexpr double kSetOff = 0.1;      // m/s: slower is setting off
constexpr double kTick = 0.1;         // s from one word to the next
constexpr double kBetter = 0.5;       // s there has to be more room to things and edges before it goes faster again
constexpr double kSteps = 1.5;        // m/s of somebody who steps out of where nobody can see them
constexpr double kClear = 0.5;        // s in which nobody who stands beside it may have been too near before it sets off: places are measured to some centimetres
constexpr double kNotices = 0.35;     // s from somebody's first step to the chair's first braking: a look, a tick of the rules, the planner's, the brake's delay
constexpr double kLooksAhead = 3.5;   // m before the outline where somebody who stands counts
constexpr double kRetry = 1.0;        // s a plan whose way was not free is asked again while the chair stands, moved on to now; then a new one has to come
constexpr double kFar = 1.0;          // m: farther is ok for every kind
constexpr double kTouch = 1e-3;       // m: nearer than that to a thing is touching it
constexpr double kStill = 0.05;       // m/s, rad/s: below it stands
constexpr double kPersonStill = 0.25; // m/s: a person who stands
constexpr double kGone = 0.6;         // s without such a person, and they are gone
constexpr double kPatience = 3.0;     // s it waits for a group before it goes round
constexpr double kGroup = 2.0;        // m between two who stand together
constexpr double kGroupAhead = 2.5;   // m before the outline where a group is in the way
constexpr double kTraffic = 0.5;      // m: a vehicle or a bicycle will come nearer than that …
constexpr double kTrafficTime = 2.5;  // s … by then
constexpr double kPatienceEnd = 2.0;  // s it may go on and does not, with a road before it: the way ends there
constexpr double kLooks = 1.0;        // s after a word to go: so long the ground map may need until it knows the ground round the chair
constexpr double kAnswer = 30.0;      // s a question stands
constexpr double kPlaceFar = 4.0;     // m: a place to park farther off is not seen well enough
constexpr double kBeside = 1.0;       // m from the way of a manoeuvre: somebody there, and no piece begins
constexpr double kSure = 0.05;        // m: less sure of its own place, and it begins no piece
constexpr double kRoomy = 0.07, kLeast = 0.03;                      // m to things where it parks: with room; the least

enum class Ground : uint8_t { walk, road, crossing, edge, thing, person, unknown };

inline bool finite(const chair::Pose2& p) { return std::isfinite(p.x) && std::isfinite(p.y) && std::isfinite(p.heading); }
inline bool finite(const chair::PoseAt& p) { return finite(p.p) && std::isfinite(p.v) && std::isfinite(p.w); }
inline double age(uint64_t now, uint64_t t) { return t && t <= now ? 1e-9 * double(now - t) : 1e9; }      // what comes from the future is as old as can be
inline double to_hull(double x, double y) {           // m from the outline at the origin; 0: in it
    const double mid = (N::hull_front - N::hull_rear) / 2, half = (N::hull_front + N::hull_rear) / 2;
    return std::hypot(std::max(0.0, std::abs(x - mid) - half), std::max(0.0, std::abs(y) - N::hull_side));
}
constexpr double kMid = (N::hull_front - N::hull_rear) / 2;
inline bool rolls(const chair::Track& t) { return t.kind == chair::TrackKind::vehicle || t.kind == chair::TrackKind::cyclist; }
inline bool sound(const chair::Track& t) { return std::isfinite(t.x) && std::isfinite(t.y) && std::isfinite(t.vx) && std::isfinite(t.vy) && std::isfinite(t.radius); }

// margin's words: worse at once, better only with better_hold more room than the bound. `critical` is of the stopping way alone: what can no longer
// be avoided; a way that only leads there is too_close. As world/margin.py of the scenes, and compared with it (tests/margin_words.txt).
class Bands {
  public:
    enum Kind { road, object, person };
    static double bound(int kind, int band) {         // metres from which on the word holds
        constexpr double t[3][3] = {{N::road_slow, N::road_creep, N::road_stop}, {N::thing_slow, N::thing_creep, N::thing_stop > kTouch ? N::thing_stop : kTouch}, {N::person_slow, N::person_creep, N::person_stop}};
        return t[kind][band];
    }
    static int band(int kind, double gap) { for (int b = 0; b < 3; ++b) if (gap >= bound(kind, b) - 1e-6) return b; return 3; }      // no number: the worst
    // LASTS: s the better word must have stood, by steps of DT. The room is measured along the plan, and the plan goes by what is permitted: a word that gets better
    // at once and worse again makes the planner weave between walls. Too near is never held: there the next word decides whether it may start
    int say(int side, int kind, double way, double stop, double lasts = 0, double dt = 0) {
        int& old = said_[side][kind];
        double& since = since_[side][kind];
        const int now = word(kind, way, stop);
        const int better = old < 0 || now >= old ? now : std::min(word(kind, way - N::better_hold, stop - N::better_hold), old);
        since = better < old ? since + dt : 0;
        if (better >= old || old == 3 || since >= lasts) { old = better; since = 0; }
        return old;
    }
    int said(int side, int kind) const { return said_[side][kind]; }
  private:
    static int word(int kind, double way, double stop) { const int there = band(kind, way), here = band(kind, stop); return here == 3 ? 3 : std::max(here, std::min(there, 2)); }
    double since_[2][3] = {};
    int said_[2][3] = {{-1, -1, -1}, {-1, -1, -1}};
};

// What is around, in the chair's own frame of this tick.
class Around {
  public:
    bool step_out = false, may_step = false, leave = false;      // Settings::step_out, may_step, leave
    bool map_ok = false, tracks_ok = false, pose_ok = false;
    bool planned = false, meets = false;               // the way is the plan's; somebody will be nearer than they may be, by the chair's own motion
    double aside = N::speed_max;                       // the same to make room for somebody who comes: they are no reason to stay
    double view = N::speed_max;                        // m/s: what hidden ground before it leaves
    double stands_by = N::speed_max;                   // m/s: what those who stand beside its way leave
    bool back_free = false;                            // nobody near the outline as it backs up a little
    double keeps = N::speed_max;                       // m/s: what the distances to people leave
    double v = 0, w = 0, stop = 0, way = 0;            // m: the stopping way; the way it is about to go
    double sight = 1e9, map_age = 1e9, tracks_age = 1e9;
    double gap_way[2][3], gap_stop[2][3];              // [left, right][road, object, person]
    Ground nearest = Ground::road;                  // of what is nearest to a road's kind of bound, for the reason
    uint32_t n = 0;
    struct Body { uint32_t id; chair::TrackKind kind; double x, y, vx, vy, r, unsure; };      // r: with UNSURE in it, m
    std::array<Body, 32> body{};

    void look(const In& in, bool on_road) {
        in_ = &in; road_ = on_road;
        pose_ok = finite(in.pose) && age(in.now, in.pose.t_ns) <= N::pose_age_max;
        map_age = age(in.now, in.map.t_ns); tracks_age = age(in.now, in.tracks.t_ns);
        map_ok = pose_ok && in.map.valid() && std::isfinite(in.map.res) && std::isfinite(in.map.x0) && std::isfinite(in.map.y0) && finite(in.map.pose) && in.map.epoch == in.pose.epoch && map_age <= N::view_age_stop;
        tracks_ok = pose_ok && in.tracks.epoch == in.pose.epoch && tracks_age <= N::view_age_stop && in.tracks.n <= in.tracks.t.size();
        v = pose_ok ? in.pose.v : 0; w = pose_ok ? in.pose.w : 0;
        stop = std::abs(v) * N::brake_delay + v * v / (2 * N::decel_sure); way = stop + std::abs(v) * kAhead;
        if (map_ok) in_map_ = chair::compose(chair::inverse(in.map.pose), in.pose.p);
        route(); bodies(); eyes(); gaps();
        view = N::speed_max; if (step_out) steps_out();
        stands_by = N::speed_max; if (may_step) steps_in();
    }
    bool unseen() const { return sight > N::view_age_stop + map_age; }      // where it goes, nobody has looked, or not lately
    // a point of the chair's frame -> what is there. Beyond the map, and where nobody has looked: unknown
    Ground at(double x, double y) const { uint32_t i; return cell(x, y, i) ? ground(i) : Ground::unknown; }
    bool free(Ground g) const { return g == Ground::walk || (road_ && (g == Ground::road || g == Ground::edge)); }
    double seen_ago(double x, double y) const { uint32_t i; return cell(x, y, i) && in_->map.age[i] != 255 ? 0.05 * in_->map.age[i] + map_age : 1e9; }
    chair::Pose2 pose_at(double s) const {             // after S metres of driving as now
        const double k = std::abs(v) > kStill ? w / v : 0, d = v < 0 ? -s : s, h = k * d;
        return std::abs(h) < 1e-6 ? chair::Pose2{d, 0, h} : chair::Pose2{std::sin(h) / k, (1 - std::cos(h)) / k, h};
    }
    Ground under() const {                             // the worst under the whole outline; where it hides the ground itself, nothing
        Ground worst = Ground::walk;
        for (double x = -N::hull_rear; x < N::hull_front + 0.05; x += 0.05)
            for (double y = -N::hull_side; y < N::hull_side + 0.05; y += 0.05) {
                const Ground g = at(std::min(x, N::hull_front), std::min(y, N::hull_side));
                if (g == Ground::road || g == Ground::crossing || g == Ground::edge) worst = std::max(worst, g);
            }
        return worst;
    }
    const In& in() const { return *in_; }
    // Under itself and right beside it the chair hides the ground. Never before it, the way it drives: nobody has seen that, so it is no way
    bool hidden(double x, double y, double half) const { return to_hull(x, y) < 0.05 + half && (v < -kStill ? x > -N::hull_rear : x < N::hull_front); }

  private:
    bool cell(double x, double y, uint32_t& i) const {
        if (!map_ok) return false;
        const double c = std::cos(in_map_.heading), s = std::sin(in_map_.heading);
        return in_->map.cell(in_map_.x + c * x - s * y, in_map_.y + s * x + c * y, i);
    }
    Ground ground(uint32_t i) const {
        using chair::Cls; using chair::Use;
        const chair::MapView& m = in_->map;
        if (m.age[i] == 255) return Ground::unknown;
        switch (Cls(m.cls[i])) {
            case Cls::floor: case Cls::ramp:
                switch (Use(m.use[i])) {
                    case Use::sidewalk: return Ground::walk;
                    case Use::unknown: return Ground::unknown;
                    case Use::crosswalk: return Ground::crossing;
                    default: return Ground::road;          // a road, a cycle way, a car park, a number that is no use: not for walking
                }
            case Cls::kerb: case Cls::stairs_or_drop: return Ground::edge;
            case Cls::wall: case Cls::door: case Cls::glass: case Cls::furniture: case Cls::vegetation: case Cls::other_obstacle: return Ground::thing;
            case Cls::person: case Cls::vehicle: case Cls::mobility: return Ground::person;
            default: return Ground::unknown;
        }
    }
    void bodies() {
        n = 0;
        if (!tracks_ok) return;
        const chair::Pose2 back = chair::inverse(in_->pose.p);
        const double c = std::cos(back.heading), s = std::sin(back.heading), dt = tracks_age;
        for (uint32_t i = 0; i < in_->tracks.n; ++i) {
            const chair::Track& t = in_->tracks.t[i];
            if (!sound(t)) { tracks_ok = false; n = 0; return; }       // one that is nonsense: none of them is to be trusted
            const chair::Pose2 p = chair::compose(back, {t.x + t.vx * dt, t.y + t.vy * dt, 0});
            const double off = std::sqrt(std::max(0.0, double(std::max(t.p_xx, t.p_yy)))), unsure = std::min(0.1, std::isfinite(off) ? off : 0.1);
            body[n++] = {t.id, t.kind, p.x, p.y, c * t.vx - s * t.vy, s * t.vx + c * t.vy, std::max(0.0f, t.radius) + unsure, unsure};
        }
    }
    void eyes() {                                     // how old what it sees ahead is: as the planner asks it, so that both slow for the same
        sight = 1e9;
        if (!map_ok) return;
        std::array<double, 64> got{};
        size_t k = 0;
        for (double a = 0.5; a < 2.01; a += 0.25) for (double b = -0.5; b < 0.51; b += 0.25) got[k++] = seen_ago(v < -kStill ? -N::hull_rear - a : N::hull_front + a, b);
        std::nth_element(got.begin(), got.begin() + k / 4, got.begin() + k);
        sight = got[k / 4];
    }
    // Where the outline will be, in the chair's frame. NOW: on as it drives. WAY, STOP: along the plan while there is one, its stopping way too, else the same
    void route() {
        n_now_ = n_halt_ = n_way_ = n_stop_ = 0; planned = false;
        const double pace = std::max(std::abs(v), 0.1);
        for (double s = 0;; s = std::min(s + 0.1, way)) {
            const At q{s / pace, pose_at(s)};
            if (n_now_ < kPoints) now_at_[n_now_++] = q;
            if (s <= stop + 1e-9 && n_halt_ < kPoints) halt_at_[n_halt_++] = q;
            if (s >= way) break;
        }
        if (stop > 0 && n_halt_ < kPoints) halt_at_[n_halt_++] = {stop / pace, pose_at(stop)};
        const In& in = *in_;
        const chair::Plan& p = in.plan;
        const double old = age(in.now, p.t_ns);
        const bool stands = std::abs(v) < kStill;
        if (pose_ok && p.result == chair::PlanResult::good && p.n_way && p.n_way <= p.way.size() && p.n_stop <= p.stop.size() && p.epoch == in.pose.epoch && p.generation == in.generation && old <= (stands ? kRetry : N::plan_age_max)) {
            const chair::Pose2 back = chair::inverse(in.pose.p);
            const double from = stands ? 0 : old, until = from + kAhead + std::abs(v) / N::decel_sure;
            bool sound = true;
            way_at_[n_way_++] = {0, {}};
            for (uint32_t i = 0; i < p.n_way && sound; ++i) sound = add(p.way[i], back, from, until, way_at_, n_way_);
            stop_at_[n_stop_++] = {0, {}};
            for (uint32_t i = 0; i < p.n_stop && sound; ++i) sound = add(p.stop[i], back, from, 1e9, stop_at_, n_stop_);
            planned = sound && n_way_ > 1;
        }
        if (planned) return;
        way_at_ = now_at_; n_way_ = n_now_; stop_at_ = halt_at_; n_stop_ = n_halt_;
    }
    struct At { double t; chair::Pose2 p; };
    static constexpr int kPoints = 50;
    static bool add(const chair::PlanPoint& q, const chair::Pose2& back, double from, double until, std::array<At, kPoints>& out, int& n) {
        if (!std::isfinite(q.t) || !std::isfinite(q.x) || !std::isfinite(q.y) || !std::isfinite(q.heading)) return false;
        if (q.t > from + 1e-6 && q.t <= until && n < kPoints) out[n++] = {q.t - from, chair::compose(back, {q.x, q.y, q.heading})};
        return true;
    }
    static double apart(const At& at, double x, double y, double r, double* aside = nullptr) {       // from the outline there to a round thing
        const double c = std::cos(at.p.heading), q = std::sin(at.p.heading), dx = x - at.p.x, dy = y - at.p.y, b = -q * dx + c * dy;
        if (aside) *aside = b;
        return std::max(0.0, to_hull(c * dx + q * dy, b) - r);
    }
    void put(double (*gap)[3], int kind, double d, double b, double across) {
        if (d < kFar) for (int side = 0; side < 2; ++side) if (side == 0 ? b >= -across : b <= across) gap[side][kind] = std::min(gap[side][kind], d);      // across the chair's axis: on both sides
    }
    // Things and ground not along the plan: the planner keeps clear of them by itself, and goes by what is permitted. Measured along the plan, the word and the plan drove each
    // other, and the chair wove between walls
    void still(int kind, double x, double y, double half, double across) {       // what stands
        for (int pass = 0; pass < 2; ++pass) {
            const bool who = kind == Bands::person;      // somebody no track tells of
            const auto& at = who ? (pass ? stop_at_ : way_at_) : pass ? halt_at_ : now_at_;
            const int n_at = who ? (pass ? n_stop_ : n_way_) : pass ? n_halt_ : n_now_;
            double b, was = 0;
            for (int i = 0; i < n_at; ++i) {
                if (i && i + 1 < n_at && std::hypot(at[i].p.x - at[i - 1].p.x, at[i].p.y - at[i - 1].p.y) < 0.02 && std::abs(at[i].p.heading - at[i - 1].p.heading) < 0.02) continue;
                const double d = apart(at[i], x, y, half, &b);
                if (i == 0) was = d;
                if (i == 0 && planned && kind == Bands::object && apart(way_at_[n_way_ - 1], x, y, half) > was + 0.01) continue;      // it touches it, and the way leads off: that is how it gets away
                put(pass ? gap_stop : gap_way, kind, d, b, across);
            }
        }
    }
    // What walks. It counts for what the chair's OWN motion does: where the chair will be and where they will be at that time, and only while its own way
    // leads nearer to them. Somebody who comes up to a chair that stands, or that drives away from them, stops nobody.
    // `keeps` is the owner's distances as a speed: none from which it cannot be down to what is allowed there by the time it is there.
    void walks(int kind, const Body& q) {
        const bool who = kind == Bands::person;
        const double now = apart(way_at_[0], q.x, q.y, q.r);
        const bool away = who && leave && now < N::person_creep && leads_away(q, now);
        if (who && now < N::person_slow) keeps = std::min(keeps, now < N::person_stop && !away ? 0 : now < N::person_creep ? N::speed_creep : N::speed_slow);      // beside somebody, on whatever side and wherever it goes
        if (who) for (double s = 0; s <= kBack + 1e-9 && back_free; s += 0.05)      // straight back, as the planner makes room, nearer to them: where they are, and where they will be
            for (double t : {0.0, s / N::speed_creep}) {
                const double x = q.x + q.vx * t, y = q.y + q.vy * t, d = apart({0, {-s, 0, 0}}, x, y, q.r);
                back_free &= d >= N::person_creep || x > N::hull_front;      // who is before it is why it goes back
            }
        for (int pass = 0; pass < 2; ++pass) {
            const auto& at = pass ? stop_at_ : way_at_;
            const int n_at = pass ? n_stop_ : n_way_;
            double s = 0;
            for (int i = 1; i < n_at; ++i) {
                double b;
                const double x = q.x + q.vx * at[i].t, y = q.y + q.vy * at[i].t, d = apart(at[i], x, y, q.r, &b);
                const double before = s;
                s += std::hypot(at[i].p.x - at[i - 1].p.x, at[i].p.y - at[i - 1].p.y) + kMid * std::abs(at[i].p.heading - at[i - 1].p.heading);      // turning moves its corners
                if (who && !away && !pass && d < N::person_stop + q.unsure && at[i].t <= std::max(std::abs(v) / N::decel_sure + kRollOut, std::abs(v) < kSetOff ? kAhead : 0)) in_time = 0;      // it has to stand by then, whoever of the two comes; and it does not set off to stop at once
                if (d >= apart(at[i - 1], x, y, q.r) - 0.01 * (at[i].t - at[i - 1].t)) continue;      // 1 cm/s is no motion
                put(pass ? gap_stop : gap_way, kind, d, b, q.r);
                if (!who) continue;
                if (!pass && at[i].t <= std::abs(v) + 0.5 && d < N::person_stop) meets = true;
                if (!pass && d < N::person_slow) keeps = std::min(keeps, down_to(d < N::person_stop ? 0 : d < N::person_creep ? N::speed_creep : N::speed_slow, before));
            }
        }
        if (who && !away && std::abs(v) < kSetOff && std::hypot(q.vx, q.vy) < kPersonStill && now < N::person_creep && (now < N::person_stop || in_time <= 0)) near_ns_ = in_->now;      // both stand. Who walks by is soon gone
    }
    // They stand, and along its whole way, the plan's or else straight on, the outline comes no nearer to them and gets clear
    bool leads_away(const Body& q, double now) const {
        if (v < -kStill || std::hypot(q.vx, q.vy) > kPersonStill) return false;
        double was = now;
        for (int i = 1; i < (planned ? n_way_ : 7); ++i) { const double d = apart(planned ? way_at_[i] : At{0, {0.05 * i, 0, 0}}, q.x, q.y, q.r); if (d < was - 1e-4) return false; was = d; }
        return was > now + 0.03;
    }
    static double down_to(double then, double s) {     // m/s from which it is down to THEN within S metres; the delay, and the tick until the next word
        const double lag = (N::brake_delay + kTick) * N::decel_sure;
        return std::max(then, -lag + std::sqrt(lag * lag + then * then + 2 * N::decel_sure * s));
    }
    // Hidden ground: not seen now, beside ground to walk on, and a thing stands between it and the chair. Not what lies behind people, and not the end of what
    // it can see: in an open hall there is none. From there somebody may step out, and walk towards it while it brakes: it has to stand before they are there.
    void steps_out() {
        view = N::speed_max;
        if (!map_ok || v < -kStill) return;
        const double reach = N::speed_max * N::brake_delay + N::speed_max * N::speed_max / (2 * N::decel_sure) + kSteps * (N::brake_delay + N::speed_max / N::decel_sure) + 0.3, res = in_->map.res;
        const chair::MapView& m = in_->map;
        const chair::Pose2 back = chair::inverse(in_map_), mid = chair::compose(in_map_, {N::hull_front, 0, 0});
        const auto low = [&](double at, double first) { return uint32_t(std::max(0.0, std::floor((at - reach - first) / res))); };
        for (uint32_t cy = low(mid.y, m.y0); cy < m.ny && m.y0 + cy * res < mid.y + reach; ++cy) for (uint32_t cx = low(mid.x, m.x0); cx < m.nx && m.x0 + cx * res < mid.x + reach; ++cx) {
            const uint32_t i = cy * m.nx + cx;
            if (m.age[i] != 255 && 0.05 * m.age[i] + map_age <= N::view_age_stop) continue;      // seen: nearly all of them
            const chair::Pose2 q = chair::compose(back, {m.x0 + cx * res, m.y0 + cy * res, 0});
            const double x = q.x, y = q.y, r = to_hull(x, y);
            if (x < N::hull_front + 0.1 || r > reach || r >= nearest_hidden(view)) continue;
            const Ground g = at(x, y);
            if (g != Ground::unknown && g != Ground::walk) continue;
            bool beside = false;
            for (int k = 0; k < 4 && !beside; ++k) { const double a = x + (k == 0 ? res : k == 1 ? -res : 0), b = y + (k == 2 ? res : k == 3 ? -res : 0); beside = at(a, b) == Ground::walk && seen_ago(a, b) <= N::view_age_stop; }
            if (!beside) continue;
            bool behind = false;
            const double far = std::hypot(x - kMid, y);
            for (double s = res; s < far - res && !behind; s += res / 2) behind = at(kMid + (x - kMid) * s / far, y * s / far) == Ground::thing;
            if (behind) view = std::min(view, before(r));
        }
        view = std::max(view, N::speed_creep);         // it may always come to look round the corner
    }
    // Somebody who stands beside the way, seen, may walk into it without looking. It is to stand by the time they can be there. Not slower than it sets off with:
    // those who stand nearer than that would allow are reached too soon for any speed, and a slow chair is only longer in their way.
    void steps_in() {
        if (v < -kStill) return;
        for (uint32_t i = 0; i < n; ++i) {
            const Body& q = body[i];
            const double front = q.x - N::hull_front, beside = std::abs(q.y) - N::hull_side - q.r;
            if (q.kind != chair::TrackKind::person || std::hypot(q.vx, q.vy) > kPersonStill || front < 0 || front > kLooksAhead || beside < 0) continue;
            stands_by = std::min(stands_by, std::max(N::speed_start, N::decel_sure * (beside / kSteps - kNotices)));
        }
    }
    // the speed from which it stands 0.10 m before somebody who starts R away and comes at kSteps while it brakes; and the other way round
    static double before(double r) {
        const double a = N::decel_sure, b = N::brake_delay + kSteps / a, c = r - N::person_stop - kSteps * N::brake_delay;
        return c <= 0 ? 0 : a * (-b + std::sqrt(b * b + 2 * c / a));
    }
    static double nearest_hidden(double u) { return N::person_stop + kSteps * N::brake_delay + u * (N::brake_delay + kSteps / N::decel_sure) + u * u / (2 * N::decel_sure); }
    void gaps() {
        for (auto* g : {gap_way, gap_stop}) for (int s = 0; s < 2; ++s) for (int k = 0; k < 3; ++k) g[s][k] = map_ok && tracks_ok ? 1e9 : -1;
        nearest = Ground::road; meets = false; keeps = in_time = N::speed_max; back_free = true;
        if (!map_ok || !tracks_ok) return;
        const double res = in_->map.res, half = res / 2;
        // only what can matter: the box round the way, and the widest bound about it
        double x0 = -N::hull_rear, x1 = N::hull_front, y0 = -N::hull_side, y1 = N::hull_side;
        for (int i = 0; i < n_now_ + n_way_ + n_stop_; ++i) { const chair::Pose2 p = i < n_now_ ? now_at_[i].p : i < n_now_ + n_way_ ? way_at_[i - n_now_].p : stop_at_[i - n_now_ - n_way_].p; for (double a : {-N::hull_rear, N::hull_front}) for (double b : {-N::hull_side, N::hull_side}) {
            const chair::Pose2 q = chair::compose(p, {a, b, 0}); x0 = std::min(x0, q.x); x1 = std::max(x1, q.x); y0 = std::min(y0, q.y); y1 = std::max(y1, q.y); } }
        const double wide = 0.3 + N::better_hold + 2 * res;
        double least = 1e9;
        // the map's own cells, so that none is passed over when the chair stands askew to them
        double u0 = 1e9, u1 = -1e9, v0 = 1e9, v1 = -1e9;
        for (double a : {x0 - wide, x1 + wide}) for (double b : {y0 - wide, y1 + wide}) { const chair::Pose2 q = chair::compose(in_map_, {a, b, 0}); u0 = std::min(u0, q.x); u1 = std::max(u1, q.x); v0 = std::min(v0, q.y); v1 = std::max(v1, q.y); }
        const chair::Pose2 back = chair::inverse(in_map_);
        for (double cy = std::floor((v0 - in_->map.y0) / res); cy * res + in_->map.y0 < v1; ++cy)
            for (double cx = std::floor((u0 - in_->map.x0) / res); cx * res + in_->map.x0 < u1; ++cx) {
                const chair::Pose2 q = chair::compose(back, {in_->map.x0 + cx * res, in_->map.y0 + cy * res, 0});
                const double x = q.x, y = q.y;
                if (x < x0 - wide || x > x1 + wide || y < y0 - wide || y > y1 + wide) continue;
                const Ground g = cx >= 0 && cy >= 0 && cx < in_->map.nx && cy < in_->map.ny ? ground(uint32_t(cy) * in_->map.nx + uint32_t(cx)) : Ground::unknown;
                if (g == Ground::walk || (road_ && free(g))) continue;
                if (g == Ground::unknown && hidden(x, y, half)) continue;
                if (g == Ground::person) {             // the tracks say where people are; a cell that no track explains is somebody too
                    bool told = false;
                    for (uint32_t i = 0; i < n && !told; ++i) told = std::hypot(x - body[i].x, y - body[i].y) < body[i].r + 0.5;
                    if (told) continue;
                }
                const int kind = g == Ground::thing ? Bands::object : g == Ground::person ? Bands::person : Bands::road;
                still(kind, x, y, half, half);
                if (kind == Bands::road) { const double d = to_hull(x - std::min(way, std::max(0.0, x - N::hull_front)) * (v >= 0), y); if (d < least) { least = d; nearest = g; } }
            }
        for (uint32_t i = 0; i < n; ++i) walks(body[i].kind == chair::TrackKind::vehicle ? Bands::object : Bands::person, body[i]);
        if (near_ns_ && in_->now - near_ns_ < uint64_t(1e9 * kClear)) in_time = 0;      // not on and off as the places wander by centimetres
        aside = keeps; keeps = std::min(keeps, in_time);
        for (uint32_t i = 0; i < std::min<uint32_t>(in_->nears.n, 16); ++i) {
            const chair::Near& q = in_->nears.r[i];
            if (!q.ok || age(in_->now, q.t_ns) > N::view_age_other || !std::isfinite(q.range) || q.kind == chair::NearKind::none) continue;
            if (q.kind == chair::NearKind::edge && std::isfinite(q.drop) && std::abs(q.drop) <= N::step_self) continue;
            if (const double d = to_hull(q.x + q.range * std::cos(q.yaw), q.y + q.range * std::sin(q.yaw)); q.kind == chair::NearKind::edge && d < least) { least = d; nearest = Ground::edge; }
            still(q.kind == chair::NearKind::edge ? Bands::road : Bands::object, q.x + q.range * std::cos(q.yaw), q.y + q.range * std::sin(q.yaw), 0, 0.05);
        }
    }

    double in_time = N::speed_max;
    uint64_t near_ns_ = 0;                             // when somebody beside it last was too near
    const In* in_ = nullptr;
    chair::Pose2 in_map_;
    bool road_ = false;
    std::array<At, kPoints> way_at_{}, stop_at_{}, now_at_{}, halt_at_{};
    int n_way_ = 0, n_stop_ = 0, n_now_ = 0, n_halt_ = 0;
};

// Streams of people near the chair, in words. Who walks together: near each other, alike in direction and pace. Its own stream keeps its name.
class Streams {
  public:
    static constexpr int kFlows = 3;
    uint32_t leader[kFlows] = {0, 0, 0};              // the track to follow in each

    void forget() { for (Named& q : named_) q = Named{}; }
    // ALONG: the direction to the goal, in the chair's frame. MINE: the stream it is in or joins, -1 none; SINCE: s it has been so
    void say(Facts& f, const Around& a, double along, int mine, bool joins, double since, double t, bool may) {
        Group g[32]; int groups = 0;
        group(a, along, g, groups);
        bool taken[32] = {};
        for (int pass = 0; pass < 2; ++pass)          // its own first: it keeps its name
            for (int q = 0; q < kFlows; ++q) {
                if (!named_[q].on || (pass == 0) != (q == mine)) continue;
                int best = -1, most = 0;
                for (int i = 0; i < groups; ++i) if (!taken[i]) { const int c = common(named_[q], g[i]); if (c > most) { most = c; best = i; } }
                if (best >= 0) { taken[best] = true; take(named_[q], g[best], t); }
                else if (q != mine) named_[q].on = false;
                else if (t - named_[q].seen > kLost) named_[q].how = F::How::gone_;
            }
        for (int q = 0; q < kFlows; ++q) {
            if (named_[q].on) continue;
            int best = -1;
            for (int i = 0; i < groups; ++i) if (!taken[i] && ours(g[i].how) && (best < 0 || rank(g[i]) < rank(g[best]))) best = i;
            if (best < 0) break;
            taken[best] = true; named_[q] = Named{}; named_[q].on = true; take(named_[q], g[best], t); named_[q].said = named_[q].how;
        }
        for (int q = 0; q < kFlows; ++q) {
            Named& m = named_[q];
            leader[q] = m.on ? m.leader : 0;
            if (!m.on) continue;
            if (m.how == F::How::gone_) m.said = m.how;                                   // a class is said when it has lasted
            else if (m.how == m.said) m.fresh = false;
            else if (!m.fresh || m.next != m.how) { m.fresh = true; m.next = m.how; m.from = t; }
            else if (t - m.from >= kHolds) { m.said = m.how; m.fresh = false; }
            f.set(F::runs(F::Flow(q), m.said));
            if (q != mine && may && ours(m.how) && ours(m.said) && open(a, along, m)) f.set(F::gap(F::Flow(q)));
        }
        if (mine < 0) return;
        const Named& m = named_[mine];
        if (!m.on) { f.set(F::runs(F::Flow(mine), F::How::gone_)); if (joins) f.set(F::closed(F::Flow(mine))); return; }
        if (joins) { if (std::abs(m.aside) < kIn && ours(m.how)) f.set(F::inside(F::Flow(mine))); else if (since > kWaits) f.set(F::closed(F::Flow(mine))); }
    }

  private:
    static constexpr double kNear = 2.5, kAlike = 0.45, kPace = 0.5, kLead0 = 0.9, kLead1 = 7.0, kAside = 2.5, kSlowest = 0.5, kLane = 0.7, kIn = 0.35, kWaits = 6, kLost = 1, kHolds = 0.5;
    struct Group { uint32_t who = 0; F::How how = F::How::thin_; double aside = 0, ahead = 0; uint32_t leader = 0; uint32_t id[32]; int n = 0; };
    struct Named { bool on = false, fresh = false; F::How how = F::How::thin_, said = F::How::thin_, next = F::How::thin_; double aside = 0, ahead = 0, seen = 0, from = 0; uint32_t leader = 0, id[32] = {}; int n = 0; };
    static bool ours(F::How h) { return h == F::How::good_ || h == F::How::fair_; }
    static double rank(const Group& g) { return (g.how == F::How::good_ ? 0 : 100) + std::abs(g.aside); }
    static int common(const Named& m, const Group& g) { int c = 0; for (int i = 0; i < m.n; ++i) for (int k = 0; k < g.n; ++k) c += m.id[i] == g.id[k]; return c; }
    static void take(Named& m, const Group& g, double t) { m.how = g.how; m.aside = g.aside; m.ahead = g.ahead; m.leader = g.leader; m.seen = t; m.n = g.n; std::copy(g.id, g.id + g.n, m.id); }
    static bool open(const Around& a, double along, const Named& m) {          // the place behind its leader is free
        const double c = std::cos(along), s = std::sin(along), x = m.ahead - 1.3, y = m.aside, px = c * x - s * y, py = s * x + c * y;
        for (uint32_t i = 0; i < a.n; ++i) if (std::hypot(a.body[i].x - px, a.body[i].y - py) <= 0.5) return false;
        return a.free(a.at(px, py));
    }
    static void group(const Around& a, double along, Group* g, int& groups) {
        const double c = std::cos(along), s = std::sin(along);
        struct P { double x, y, vx, vy, fast, dir; int of; } p[32];
        for (uint32_t i = 0; i < a.n; ++i) {
            const auto& b = a.body[i];
            p[i] = {c * (b.x - kMid) + s * b.y, -s * (b.x - kMid) + c * b.y, c * b.vx + s * b.vy, -s * b.vx + c * b.vy, std::hypot(b.vx, b.vy), 0, -1};
            p[i].dir = std::atan2(p[i].vy, p[i].vx);
            if (b.kind == chair::TrackKind::vehicle || b.kind == chair::TrackKind::cyclist || p[i].fast <= 0.3) p[i].of = -2;
        }
        for (uint32_t i = 0; i < a.n; ++i) {
            if (p[i].of != -1) continue;
            int list[32], n = 0;
            list[n++] = int(i); p[i].of = groups;
            for (int k = 0; k < n; ++k) for (uint32_t j = 0; j < a.n; ++j) if (p[j].of == -1) {
                const P& u = p[list[k]];
                if (std::hypot(u.x - p[j].x, u.y - p[j].y) < kNear && std::abs(chair::wrap(u.dir - p[j].dir)) < kAlike && std::abs(u.fast - p[j].fast) < kPace) { p[j].of = groups; list[n++] = int(j); }
            }
            Group& q = g[groups++];
            q = Group{}; q.n = n;
            double vx = 0, vy = 0;
            for (int k = 0; k < n; ++k) { q.id[k] = a.body[list[k]].id; vx += p[list[k]].vx / n; vy += p[list[k]].vy / n; }
            const double fast = std::hypot(vx, vy), to = vx / std::max(fast, 1e-6);
            if (to < std::cos(0.5)) { q.how = to < -0.5 ? F::How::oncoming_ : F::How::crossing_; continue; }
            if (fast < kSlowest) { q.how = F::How::slow_; continue; }
            int leads = 0, first = -1;
            for (int k = 0; k < n; ++k) {
                const P& u = p[list[k]];
                if (!(u.x > kLead0 && u.x < kLead1 && std::abs(u.y) < kAside)) continue;
                ++leads;
                if (first < 0 || std::abs(u.y) + 0.25 * u.x < std::abs(p[first].y) + 0.25 * p[first].x) first = list[k];
            }
            if (leads < 2) continue;                  // thin
            double aside = 0; int with = 0, against = 0;
            for (int k = 0; k < n; ++k) { const P& u = p[list[k]]; if (u.x > kLead0 && u.x < kLead1 && std::abs(u.y) < kAside && std::abs(u.y - p[first].y) < 0.8) { aside += u.y; ++with; } }
            aside /= with;
            for (uint32_t j = 0; j < a.n; ++j) against += p[j].vx < -0.2 && p[j].x > 0 && p[j].x < kLead1 && std::abs(p[j].y - aside) < kLane;
            q.how = to > std::cos(0.3) && !against ? F::How::good_ : F::How::fair_;
            q.aside = aside; q.ahead = p[first].x; q.leader = a.body[first].id;
        }
    }
    Named named_[kFlows];
};

// The members' own states, by the names the rules give them: looked up while this is compiled.
template <int kMember, int kPred> struct State {
    static_assert(kPred < all::kImage.members[kMember].npreds, "the rules have no such state");
    static int which(const Play& p) { const Pred& q = all::kImage.members[kMember].preds[kPred]; for (int i = 0; i < q.cells; ++i) if (p.session(kMember).count(q.base + i)) return i; return -1; }      // which one of it, or -1
    static bool is(const Play& p) { return which(p) >= 0; }
};
using On = State<kWc, pred_of(kWc, "on")>;
using Looks = State<kPark, pred_of(kPark, "looks")>;
using Offers = State<kPark, pred_of(kPark, "offers")>;
using Agreed = State<kPark, pred_of(kPark, "agreed")>;
using Waits = State<kPark, pred_of(kPark, "waits")>;
using Parks = State<kPark, pred_of(kPark, "parks")>;
using ParkIdle = State<kPark, pred_of(kPark, "idle")>;
using Yielding = State<kNav, pred_of(kNav, "yielding")>;
using Holding = State<kNav, pred_of(kNav, "holding")>;
using Joins = State<kStream, pred_of(kStream, "joins")>;
using Follows = State<kStream, pred_of(kStream, "follows")>;

class Adapter {
  public:
    explicit Adapter(const Settings& s = {}) : set_(s) { around.step_out = s.step_out; around.may_step = s.may_step; around.leave = s.leave; }

    bool stop = false;                                // the person's stop came in this tick: the director's own, above all rules
    bool has_goal = false; chair::Pose2 goal;         // where base_link is to go, odom
    bool has_place = false; chair::Pose2 place;       // where it parks: base_link's pose there, odom
    F::Wish pace = F::Wish::usual_;
    Around around;
    uint32_t leader(int flow) const { return flow >= 0 && flow < Streams::kFlows ? streams_.leader[flow] : 0; }

    // The words of this tick. PLAY: as the last tick left it. MOVED: the last permission let it move.
    const Facts& read(const In& in, const Play& play, bool moved) {
        if (!begun_) { begun_ = in.now; last_ = in.now; }
        const double dt = in.now > last_ ? std::min(1.0, 1e-9 * double(in.now - last_)) : 0;
        last_ = std::max(last_, in.now); t_ += dt;
        f_.clear(); stop = false;
        on_ = On::is(play);
        new_epoch(in);
        around.look(in, set_.road && taken_);
        const Around& a = around;
        link_ = in.stick.link && age(in.now, in.stick.t_ns) <= N::command_age_max;
        hand_ = link_ && (in.stick.driver == chair::Driver::rider || in.stick.driver == chair::Driver::helper || in.stick.button);
        known_ = link_ && (hand_ || in.stick.driver == chair::Driver::nobody || in.stick.driver == chair::Driver::self);
        still_ = a.pose_ok && std::abs(a.v) < kStill && std::abs(a.w) < kStill;
        stood_ = still_ ? stood_ + dt : 0;
        unseen_ = still_ && around.map_ok && around.unseen() ? unseen_ + dt : 0;
        held_ = still_ && moved ? held_ + dt : 0;     // it may go, and does not
        blind_ = known_ && a.map_ok && a.tracks_ok ? 0 : blind_ + dt;
        under_ = a.map_ok ? a.under() : Ground::unknown;
        if (hand_ && a.map_ok && under_ == Ground::road) taken_ = true;
        if (a.map_ok && under_ == Ground::walk) taken_ = false;
        road_ = set_.road && taken_;
        crossing_ = road_ && crossing_within(a.stop + (crossing_ ? 1.5 : 1.0));      // it stops before it and does not roll on in little steps

        f_.set(F::beat);
        room(play, dt); wishes(in, play); parking(play, in, moved, dt); people(play, dt); traffic(); way(play, in); road(in); flows(play, in, dt); driving(play, in); speed(in);
        if (!stop) f_.set(F::unstopped);
        return f_;
    }
    void parked() { broken_ = false; if (!goal_new_) { has_goal = false; there_ = true; } }      // a place named meanwhile is where it goes next
    void begins_piece() { piece_moved_ = false; piece_stood_ = 0; }
    const Facts& facts() const { return f_; }
    const Facts& again(const Play& play) {                          // the same tick's words without those that are said once
        constexpr int once[] = {F::go_on, F::stop_now, F::agree, F::never_mind, F::steady, F::park_stands};
        for (int a : once) f_.n[a] = 0;
        for (int i = 0; i < 2; ++i) f_.n[F::goal_reach(F::Dest(i))] = 0;
        for (int i = 0; i < 16; ++i) f_.n[F::park_at(F::Spot(0), F::Stand(0)) + i] = 0;
        for (int i = 0; i < 4; ++i) f_.n[F::rest(F::Rest(i))] = 0;
        for (int i = 0; i < 3; ++i) f_.n[F::gap(F::Flow(i))] = f_.n[F::inside(F::Flow(i))] = f_.n[F::closed(F::Flow(i))] = 0;
        f_.n[F::drives] = f_.n[F::rests] = 0;
        f_.set(F::unstopped);
        on_ = On::is(play);                           // it may have been started just now
        way(play, around.in());
        return f_;
    }
    bool on() const { return on_; }
    bool by_hand() const { return hand_; }

  private:
    void new_epoch(const In& in) {
        if (!finite(in.pose) || !in.pose.t_ns) return;
        const bool other = epoch_set_ && in.pose.epoch != epoch_;
        epoch_ = in.pose.epoch; epoch_set_ = true;
        if (other) { has_goal = has_place = broken_ = false; streams_.forget(); lost_ = true; }        // odometry begins anew: no place of before is where it was
    }

    void room(const Play& play, double dt) {
        for (int s = 0; s < 2; ++s) for (int k = 0; k < 3; ++k) {
            int b = bands_.say(s, k, around.gap_way[s][k], around.gap_stop[s][k], k == Bands::person || std::abs(around.v) < kStill ? 0 : kBetter, dt);
            // A manoeuvre goes between walls to a few centimetres, as its planner was asked: there a thing makes it creep and ends nothing. The last check keeps
            // it from touching, and without a map or tracks `pace` stands it
            if (k == Bands::object && Parks::is(play)) b = std::min(b, int(F::Band::too_close_));
            f_.set(F::margin(F::Side(s), F::Mkind(k), F::Band(b)));
        }
    }

    // ---- a person's words, each once
    void wishes(const In& in, const Play& play) {
        const chair::Wish& w = in.wish;
        stick_words(in);
        if (!w.seq || w.seq == wish_) return;
        if (w.kind == chair::WishKind::stop) { wish_ = w.seq; if (w.t_ns >= begun_ || on_) say_stop(); return; }      // a stop is heard however old it is
        if (w.t_ns > in.now) return;                                                        // not yet: its time has to come
        wish_ = w.seq;
        if (w.t_ns < begun_ || 1e-6 * double(in.now - w.t_ns) > double(w.valid_ms)) return;   // from before this began, or too late: no permission (CH-REQ-02)
        if (w.source == 3) stick_speaks_ = false;
        const bool parks = !ParkIdle::is(play);
        switch (w.kind) {
            case chair::WishKind::goal:
                if (!finite(chair::Pose2{w.at.x, w.at.y, 0})) return;
                goal = {w.at.x, w.at.y, 0}; has_goal = true; broken_ = false; goal_new_ = parks; onward_ = false; lean_ = F::Lean::any_; there_ = near_ = false;
                if (on_ && !parks) f_.set(F::goal_reach(F::Dest::goal_)); else ask_start(w, false);
                break;
            case chair::WishKind::go:
            case chair::WishKind::resume:
                if (broken_ && ParkIdle::is(play)) {       // go on with what was broken off: it looks again from where it stands now, and asks again
                    has_place = true; goal_new_ = false; surveyed_ = 0; asked_ = 0; place = {};
                    f_.set(F::park_at(F::Spot::touched_, F::Stand::any_));
                    break;
                }
                if (!has_goal) { onward_ = true; there_ = false; }
                ask_start(w, false);
                break;
            case chair::WishKind::park:
                if (!finite(chair::Pose2{w.at.x, w.at.y, 0}) || (w.has_heading && !std::isfinite(w.at.heading))) return;
                if (Parks::is(play)) { f_.set(F::park_at(F::Spot::touched_, F::Stand::any_)); return; }       // it says that it is busy
                spot_ = w.at; headed_ = w.has_heading; has_place = true; goal_new_ = false; surveyed_ = 0; asked_ = 0; place = {};
                f_.set(F::park_at(F::Spot::touched_, F::Stand::any_));
                break;
            case chair::WishKind::yes:
                if (Offers::is(play) && !on_) ask_start(w, true); else f_.set(F::agree);      // the yes is the word to go as well
                break;
            case chair::WishKind::no: f_.set(F::never_mind); break;
            case chair::WishKind::faster: faster(1); break;
            case chair::WishKind::slower: faster(-1); break;
            case chair::WishKind::left: lean_ = F::Lean::left_; leant_ = t_; break;
            case chair::WishKind::right: lean_ = F::Lean::right_; leant_ = t_; break;
            default: break;                           // `what` is the voice's own
        }
    }
    void ask_start(const chair::Wish& w, bool yes) {  // the same word again while the first is open: the answer comes when the first is due, or saying it again would put it off
        if (start_ && start_kind_ == w.kind) return;
        start_ = true; start_yes_ = yes; start_kind_ = w.kind; start_ns_ = w.t_ns; start_ms_ = w.valid_ms;
    }
    void say_stop() { start_ = false; f_.set(F::stop_now); stop = true; broken_ = false; }
    void faster(int d) { pace = F::Wish(std::max(0, std::min(2, int(pace) + d))); }
    void stick_words(const In& in) {                  // CH-REQ-11: the stick without its button, while the chair drives itself, is a wish
        if (!stick_speaks_ || !link_ || in.stick.button || in.stick.driver != chair::Driver::self || !std::isfinite(in.stick.ahead) || !std::isfinite(in.stick.right)) { pushed_ = true; return; }
        const bool far = std::abs(in.stick.ahead) > 0.5f || std::abs(in.stick.right) > 0.5f, back = std::abs(in.stick.ahead) < 0.2f && std::abs(in.stick.right) < 0.2f;
        if (far && !pushed_) {
            if (std::abs(in.stick.ahead) >= std::abs(in.stick.right)) faster(in.stick.ahead > 0 ? 1 : -1);
            else { lean_ = in.stick.right > 0 ? F::Lean::right_ : F::Lean::left_; leant_ = t_; }
        }
        if (far) pushed_ = true; else if (back) pushed_ = false;
    }

    // ---- on, off, the end
    void driving(const Play& play, const In& in) {
        const Around& a = around;
        if (hand_) { f_.set(F::person_drives); }
        if (still_ && a.map_ok && a.tracks_ok) f_.set(F::wc_stands);
        if (has_goal || onward_ || has_place) f_.set(F::place(has_goal ? F::Dest::goal_ : F::Dest::onward_));
        f_.set(F::wished(pace));
        if (lean_ != F::Lean::any_ && t_ - leant_ > 20) lean_ = F::Lean::any_;
        f_.set(F::leans(lean_));

        using E = F::End;
        const bool clear_ground = a.map_ok && (under_ == Ground::walk || (road_ && under_ == Ground::road));
        bool thing = false, ground = false;            // what is too near beside it: the person in the chair hears which
        for (int s = 0; s < 2; ++s) { thing |= bands_.said(s, Bands::object) == 3; ground |= bands_.said(s, Bands::road) == 3; }
        const auto named = [](Ground g) { return g == Ground::crossing ? E::crossing_ : g == Ground::edge ? E::over_edge_ : g == Ground::unknown ? E::unknown_ : E::road_; };
        if (stop) f_.set(F::no_start(E::stop_));
        else if (!known_ || !a.map_ok || !a.tracks_ok) f_.set(F::no_start(E::lost_));
        else if (hand_) f_.set(F::no_start(E::person_));
        else if (in.stick.brake_closed) f_.set(F::no_start(E::brake_));
        else if (!clear_ground) f_.set(F::no_start(named(under_)));
        else if (ground) f_.set(F::no_start(named(a.nearest)));
        else if (thing) f_.set(F::no_start(E::near_));
        else f_.set(F::may_start);

        // A word to go is judged by a ground map that is newer than the word: with it somebody vouches for the ground round the chair, and a map from before does
        // not know of that, and the first ones after the word may not, either. Until then it stands, as long as it is valid; what a map does not decide is decided at once
        if (start_ && (f_.has(F::no_start(E::person_)) || f_.has(F::no_start(E::stop_)) || f_.has(F::no_start(E::brake_)) || (a.map_ok && a.tracks_ok && known_ && in.map.t_ns > start_ns_ && !(f_.has(F::no_start(E::unknown_)) && in.now - start_ns_ < uint64_t(1e9 * kLooks))) || 1e-6 * double(in.now - start_ns_) >= double(start_ms_))) {
            start_ = false;
            f_.set(F::go_on);
            if (start_yes_ && f_.has(F::may_start)) f_.set(F::agree);      // refused: the question stands
        }

        // once so near it stays arrived, as the planner does, until it is clearly away: the place it believes to be at moves by centimetres while it stands
        near_ = on_ && has_goal && (dist_goal(in) <= N::goal_near || (near_ && dist_goal(in) < 2 * N::goal_near));
        if (!on_) { lost_ = false; if (ParkIdle::is(play)) there_ = false; return; }
        // Both of these stay at stand_to_brake: who sees nothing does not know that people are in the way, and ends() is never true for a person
        if (lost_ || blind_ > N::stand_to_brake) f_.set(F::leg_end(E::lost_));
        else if (link_ && in.stick.brake_closed) f_.set(F::leg_end(E::brake_));
        else if (still_ && ParkIdle::is(play)) {
            E why;
            if (there_ || near_) f_.set(F::leg_end(E::there_));
            else if (held_ > kPatienceEnd && ends(why) && (why != E::no_room_ || held_ > N::stand_to_brake)) f_.set(F::leg_end(why));
            else if (unseen_ > kPatienceEnd) f_.set(F::leg_end(E::unknown_));
            else if (crossing_) f_.set(F::leg_end(E::crossing_));
        }
    }
    double dist_goal(const In& in) const { return std::hypot(goal.x - in.pose.p.x, goal.y - in.pose.p.y); }      // of base_link, as every goal
    double to_goal(const In& in) const { const chair::Pose2 g = chair::compose(chair::inverse(in.pose.p), goal); return std::atan2(g.y, g.x); }
    bool ends(F::End& why) const {                    // straight before the outline the ground for walking stops
        if (!around.map_ok) return false;
        for (double x = N::hull_front + 0.05; x < N::hull_front + 1.0; x += 0.05) {
            const Ground g = around.at(x, 0);
            if (around.free(g)) continue;
            why = g == Ground::crossing ? F::End::crossing_ : g == Ground::road ? F::End::road_ : g == Ground::edge ? F::End::over_edge_ : g == Ground::unknown ? F::End::unknown_ : F::End::no_room_;
            return g != Ground::person;
        }
        return false;
    }

    void speed(const In& in) {
        const Around& a = around;
        bool touch = false, broken = in.nears.n < set_.near_sensors || in.nears.n > 16;
        for (uint32_t i = 0; i < std::min<uint32_t>(in.nears.n, 16); ++i) { const chair::Near& q = in.nears.r[i]; const bool old = age(in.now, q.t_ns) > N::view_age_other; touch |= q.ok && !old && q.kind == chair::NearKind::touch; broken |= !q.ok || old || !std::isfinite(q.range); }
        F::Pace p = F::Pace::normal_;
        if (a.sight > N::view_age_front + 1e-6 || a.tracks_age > N::view_age_front || a.map_age > N::view_age_front || broken) p = F::Pace::slow_;
        if (!a.pose_ok || !a.map_ok || !a.tracks_ok || a.unseen() || !known_ || hand_ || in.stick.brake_closed || touch || (crossing_)) p = F::Pace::stand_;
        f_.set(F::pace(p));
    }

    // ---- the way
    void way(const Play& play, const In& in) {
        const bool parks = !ParkIdle::is(play);
        if (onward_ && !has_goal) ahead(in);
        const bool goes = on_ && !parks && !hand_ && known_ && !there_ && (has_goal || (onward_ && found_)) && around.map_ok && !road_;
        f_.set(goes ? F::drives : F::rests);
    }
    void ahead(const In& in) {                        // no place named: the farthest it can see along the walk, rather straight on, or to the side a person named
        found_ = false;
        if (!around.map_ok) return;
        double best = -1e9;
        for (int k = -9; k <= 9; ++k) {
            const double h = k * chair::kPi / 18;     // 10 degrees
            double r = 0.3;
            while (r < 6.0 && open(r, h)) r += 0.1;
            const double turn = lean_ == F::Lean::any_ ? std::abs(h) : std::abs(h - (lean_ == F::Lean::left_ ? 1 : -1) * 0.8);
            if (r > 2.0 && r - 2.5 * turn > best) { best = r - 2.5 * turn; found_ = true; const double d = r - 0.8; onward = chair::compose(in.pose.p, {d * std::cos(h), d * std::sin(h), 0}); onward.heading = 0; }
        }
    }
    bool open(double r, double h) const { for (double b : {-0.45, 0.0, 0.45}) if (!around.free(around.at(kMid + r * std::cos(h) - b * std::sin(h), r * std::sin(h) + b * std::cos(h)))) return false; return true; }

    // ---- people
    void people(const Play& play, double dt) {
        const Around& a = around;
        const bool waits = Yielding::is(play) || Holding::is(play);
        nav_waits_ = waits ? nav_waits_ + dt : 0;
        if (nav_waits_ > kPatience) f_.set(F::nav_waited);
        if (!a.tracks_ok || !a.map_ok) { met_ = t_; return; }      // nobody knows: who waits goes on waiting
        if (a.meets) { met_ = t_; f_.set(F::walker_close); } else if (t_ - met_ >= kGone) f_.set(F::walker_gone);
        group();
        f_.set(F::way_free);
    }
    static bool rolls_(const Around::Body& b) { return b.kind == chair::TrackKind::vehicle || b.kind == chair::TrackKind::cyclist; }
    void group() {                                    // two or more who stand together before it
        const Around& a = around;
        const double lane = N::hull_side + N::person_creep;
        double left = -1e9, right = 1e9, at = 0;
        int who = 0;
        for (uint32_t i = 0; i < a.n; ++i) {
            const auto& b = a.body[i];
            if (std::hypot(b.vx, b.vy) > kPersonStill || b.x < N::hull_front || b.x > N::hull_front + kGroupAhead || std::abs(b.y) - b.r > lane) continue;
            for (uint32_t k = 0; k < a.n; ++k) {
                const auto& c = a.body[k];
                if (k == i || std::hypot(c.vx, c.vy) > kPersonStill || std::hypot(c.x - b.x, c.y - b.y) > kGroup) continue;
                ++who; at = b.x;
                left = std::max({left, b.y + b.r, c.y + c.r}); right = std::min({right, b.y - b.r, c.y - c.r});
            }
        }
        double wide[2] = {0, 0};
        if (who) for (int s = 0; s < 2; ++s) {
            const double from = s == 0 ? left : right, d = s == 0 ? 1 : -1;
            while (wide[s] < 2 && a.free(a.at(at, from + d * wide[s])) && a.free(a.at(at - 0.5, from + d * wide[s])) && a.free(a.at(at + 0.5, from + d * wide[s]))) wide[s] += 0.05;
        }
        const double easy = 2 * (N::hull_side + N::person_slow), least = 2 * (N::hull_side + N::person_stop) + 0.05;
        const bool shut = who && std::max(wide[0], wide[1]) < easy;
        if (shut) shut_ = t_;
        if (shut || t_ - shut_ < kGone) f_.set(F::group_ahead); else { f_.set(F::path_open); }
        if (shut) side_ = wide[0] >= least && wide[0] >= wide[1] ? 0 : wide[1] >= least ? 1 : -1;
        if (side_ >= 0 && (shut || t_ - shut_ < kGone)) { f_.set(F::roomier(F::Side(side_))); f_.set(F::group_in(F::Zrole::ahead_)); }
    }

    // ---- traffic: what rolls, and would come too near
    void traffic() {
        const Around& a = around;
        F::Resp r = F::Resp::none_;
        if (!a.tracks_ok) r = F::Resp::brake_min_;
        for (uint32_t i = 0; i < a.n; ++i) {
            const auto& b = a.body[i];
            if (!rolls_(b) || std::hypot(b.vx, b.vy) < 0.5) continue;
            for (double t = 0; t <= kTrafficTime; t += 0.1) {
                const chair::Pose2 p = chair::inverse(a.pose_at(std::abs(a.v) * t)), q = chair::compose(p, {b.x + b.vx * t, b.y + b.vy * t, 0});
                if (to_hull(q.x, q.y) - b.r < kTraffic) { r = std::max(r, t < 1.0 ? F::Resp::brake_max_ : F::Resp::brake_min_); break; }
            }
        }
        f_.set(F::resp_lon(r)); f_.set(F::resp_lat_left(F::Resp::none_)); f_.set(F::resp_lat_right(F::Resp::none_)); f_.set(F::resp_unst(F::Unst::none_));      // it changes no lane, and people are nav's
    }

    // ---- on a road, where a person took it
    bool crossing_within(double far) const { for (double x = N::hull_front; x < N::hull_front + far; x += 0.1) if (around.at(x, 0) == Ground::crossing) return true; return false; }
    void road(const In& in) {
        const Around& a = around;
        const bool drives = road_ && on_ && !hand_ && known_;
        f_.set(drives ? F::on_road : F::off_road);
        if (!drives) return;
        if (!has_goal) { onward_ = true; ahead(in); }
        const double want = std::min(wished(), N::speed_start), v = std::abs(a.v);
        f_.set(v > want + 0.1 ? F::above_target : v < want - 0.1 ? F::below_target : F::at_target);
        const bool sees = a.map_ok && a.tracks_ok && a.sight <= N::view_age_front;
        if (!sees) f_.set(F::unseen_ahead);
        double gap = a.tracks_ok ? 1e9 : 0;
        for (uint32_t i = 0; i < a.n; ++i) if (a.body[i].x > N::hull_front && std::abs(a.body[i].y) < 1.0 + a.body[i].r) gap = std::min(gap, a.body[i].x - N::hull_front - a.body[i].r);
        const double need = a.stop + 0.5;
        if (gap > need) { f_.set(F::keep_ok); f_.set(F::lead_ok); } else f_.set(F::keep_no);
        f_.set(gap > need + 1.0 ? F::accel_ok : F::accel_no);
        using Z = F::Zone;
        if (!crossing_ && sees) { f_.set(F::zone_at(Z::nextzone_, F::Zclass::none_)); f_.set(F::cross_settled(Z::nextzone_)); f_.set(F::by_rule(Z::nextzone_)); }
    }

    // ---- streams
    void flows(const Play& play, const In& in, double dt) {
        const int joins = Joins::which(play), follows = Follows::which(play), mine = joins >= 0 ? joins : follows, code = joins >= 0 ? 10 + joins : follows;
        flow_since_ = code == flow_ ? flow_since_ + dt : 0; flow_ = code;
        const bool far = has_goal && around.pose_ok && dist_goal(in) > 6.0;
        const bool may = on_ && !stop && !hand_ && known_ && ParkIdle::is(play) && around.tracks_ok && !road_;
        if (may) f_.set(far ? F::on_way : F::near_exit);
        if (!around.tracks_ok || !has_goal) { if (mine >= 0) { f_.set(F::runs(F::Flow(mine), F::How::gone_)); if (joins >= 0) f_.set(F::closed(F::Flow(mine))); } return; }
        streams_.say(f_, around, to_goal(in), mine, joins >= 0, flow_since_, t_, may && far);
        if (follows >= 0 && flow_since_ > 8.0) { f_.set(F::steady); flow_since_ = 0; }
    }

    // ---- parking
    void parking(const Play& play, const In& in, bool moved, double dt) {
        const Around& a = around;
        const bool idle = ParkIdle::is(play), parks = Parks::is(play), asks = Offers::is(play);
        if (idle && !f_.has(F::park_at(F::Spot::touched_, F::Stand::any_))) { surveyed_ = 0; asked_ = 0; waits_ = 0; return; }
        if (!on_ && (parks || ((Waits::is(play) || Agreed::is(play)) && !f_.has(F::go_on)))) { const bool b = !stop && !hand_; say_stop(); broken_ = b; }        // it was ended from elsewhere
        asked_ = asks ? asked_ + dt : 0;
        if (asks && (asked_ > kAnswer || hand_)) f_.set(F::never_mind);
        waits_ = Waits::is(play) ? waits_ + dt : 0;
        survey(in, play);
        if (hand_) return;
        bool beside = false, sure = a.tracks_ok && a.pose_ok && std::isfinite(in.pose.sigma_xy) && in.pose.sigma_xy <= kSure;
        if (sure && has_place) {
            const chair::Pose2 g = chair::compose(chair::inverse(in.pose.p), place);
            for (uint32_t i = 0; i < a.n && !beside; ++i) for (int k = 0; k <= 10 && !beside; ++k) {
                const double u = k / 10.0, h = u * chair::wrap(g.heading), x = a.body[i].x - u * g.x, y = a.body[i].y - u * g.y;
                beside = to_hull(std::cos(h) * x + std::sin(h) * y, -std::sin(h) * x + std::cos(h) * y) - a.body[i].r < kBeside;
            }
        }
        f_.set(!sure ? F::unclear(F::Why::unsure_) : beside ? F::unclear(F::Why::person_) : F::clear);
        // as the controller, which closes the brake then. Once it is clear it goes, however long it has waited
        if (waits_ >= (beside ? N::stand_to_brake_people : N::stand_to_brake) && !(sure && !beside)) f_.set(F::park_waited);
        if (!parks || !has_place || !a.pose_ok) return;
        if (!still_) piece_moved_ = true;
        piece_stood_ = still_ && moved ? piece_stood_ + dt : 0;
        const chair::Pose2 g = chair::compose(chair::inverse(in.pose.p), place);
        const double off = std::hypot(g.x, g.y), turn = std::abs(g.heading);
        if (off < 0.3 && turn < 0.35 && piece_stood_ > (piece_moved_ ? 0.6 : 2.5)) {
            const double c = std::cos(g.heading), s = std::sin(g.heading), aside = std::abs(-s * g.x + c * g.y) / N::park_near, along = std::abs(c * g.x + s * g.y) / N::park_near, askew = turn / N::park_turn;
            const double most = std::max({aside, along, askew});
            f_.set(F::park_stands); f_.set(F::rest(off <= N::park_near && turn <= N::park_turn ? F::Rest::done_ : most == aside ? F::Rest::aside_ : most == askew ? F::Rest::askew_ : F::Rest::along_));
            piece_stood_ = 0;
        }
    }
    void survey(const In& in, const Play& play) {     // which way of standing has room there: a part of the search a tick, so that no tick is long
        if (!has_place) return;
        if (surveyed_ == 0) {
            if (!around.map_ok || !around.pose_ok) { f_.set(F::unseen(F::Spot::touched_)); return; }
            spot_in_ = chair::compose(chair::inverse(in.pose.p), {spot_.x, spot_.y, headed_ ? spot_.heading : 0});
            const Ground g = around.at(spot_in_.x, spot_in_.y);
            if (std::hypot(spot_in_.x, spot_in_.y) > kPlaceFar || g == Ground::unknown) { f_.set(F::unseen(F::Spot::touched_)); return; }
            collect();
            way_out(); base_ = in.pose.p;
            surveyed_ = 1;
        }
        if (headed_ && surveyed_ == 1) { for (int s = 0; s < 3; ++s) fit(s, 0); surveyed_ = kParts; }      // one pose to look at
        for (int k = 0; k < 2 && surveyed_ < kParts; ++k, ++surveyed_) fit((surveyed_ - 1) / 7, (surveyed_ - 1) % 7 - 3);
        if (surveyed_ < kParts) return;
        f_.set(F::seen(F::Spot::touched_));
        for (int s = 0; s < 3; ++s) f_.set(F::fits(F::Stand(s), fits_[s] < kLeast ? F::Room::none_ : fits_[s] < kRoomy ? F::Room::tight_ : F::Room::roomy_));
        const int stand = Offers::which(play) >= 0 ? Offers::which(play) % 4 : Looks::which(play) >= 0 ? Looks::which(play) % 4 : -1;      // the stand is the second word of the state
        if (stand >= 0 && stand < 3) place = chair::compose(base_, fit_[stand]);
    }
    void collect() {                                  // what bounds the place, in the chair's frame
        shapes_ = 0; full_ = false;
        const double res = std::max(0.05, double(around.in().map.res));
        for (double x = spot_in_.x - 1.9; x < spot_in_.x + 1.9; x += res) for (double y = spot_in_.y - 1.9; y < spot_in_.y + 1.9; y += res) {
            const Ground g = around.at(x, y);
            if (g == Ground::walk || g == Ground::person) continue;
            if (g == Ground::unknown && around.hidden(x, y, res / 2)) continue;
            if (around.at(x + res, y) != Ground::walk && around.at(x - res, y) != Ground::walk && around.at(x, y + res) != Ground::walk && around.at(x, y - res) != Ground::walk) continue;      // behind another
            if (shapes_ < kShapes) shape_[shapes_++] = {float(x), float(y), float(res / 2 + (g == Ground::thing ? 0.0 : N::road_slow - kLeast))};      // from an edge it keeps the whole distance
            else full_ = true;
        }
    }
    void way_out() {                                  // which way the place is open: away from a wall
        double u = 0, v = 0, all = 0;
        for (int k = 0; k < 72; ++k) {
            const double h = k * chair::kPi / 36;
            double r = 0;
            while (r < 2.5 && around.at(spot_in_.x + r * std::cos(h), spot_in_.y + r * std::sin(h)) != Ground::thing) r += 0.05;
            u += r * std::cos(h); v += r * std::sin(h); all += r;
        }
        out_ = std::hypot(u, v) / std::max(0.1, all) < 0.12 ? 0 : std::atan2(v, u);       // nothing to stand at: as it stands now
    }
    void fit(int stand, int i) {                      // 0 nose, 1 back, 2 side: as the rules' word. I: the part, from -3 to 3, or 0 alone
        if (i == -3 || headed_) { fits_[stand] = -1; best_ = -1e9; }
        double h = stand == 0 ? out_ + chair::kPi : out_;
        if (stand == 2) { const double a = chair::wrap(out_ + chair::kPi / 2), b = chair::wrap(out_ - chair::kPi / 2); h = std::abs(a) < std::abs(b) ? a : b; }
        if (headed_) {                                // the person said how: the way of standing that is nearest to it, and no other
            const double d = std::abs(chair::wrap(spot_in_.heading - out_));
            if (stand != (d < chair::kPi / 4 ? 1 : d > 3 * chair::kPi / 4 ? 0 : 2)) return;
            h = spot_in_.heading;
        }
        for (int j = -3; j <= 3; ++j) for (int k = -3; k <= 3; ++k) {
            if (headed_ && (j || k)) continue;
            const double q = h + k * 5 * chair::kPi / 180, x = spot_in_.x + 0.1 * i, y = spot_in_.y + 0.1 * j, c = std::cos(q), s = std::sin(q);
            double room = full_ ? -1 : 1e9;
            for (int m = 0; m < shapes_ && room > kLeast / 2; ++m) { const double dx = shape_[m].x - x, dy = shape_[m].y - y; room = std::min(room, to_hull(c * dx + s * dy, -s * dx + c * dy) - shape_[m].r); }
            const double worth = std::min(room, 0.15) - 0.015 * std::hypot(i, j) - 0.05 * std::abs(k * 5 * chair::kPi / 180);
            if (worth > best_) { best_ = worth; fits_[stand] = room; fit_[stand] = {x, y, chair::wrap(q)}; }
        }
    }

  public:
    chair::Pose2 onward;                              // where base_link goes when no place was named, odom
    bool goes_onward() const { return !has_goal && onward_ && found_; }
    double wished() const { return pace == F::Wish::easy_ ? N::speed_slow : pace == F::Wish::brisk_ ? N::speed_max : N::speed_start; }

  private:
    static constexpr int kShapes = 1024, kParts = 22;
    struct Shape { float x, y, r; };
    Settings set_;
    Facts f_;
    Bands bands_;
    Streams streams_;
    uint64_t begun_ = 0, last_ = 0, start_ns_ = 0;
    uint32_t start_ms_ = 0;
    chair::WishKind start_kind_ = chair::WishKind::none;
    bool start_ = false, start_yes_ = false;          // a word to go that is not decided yet; it was the yes to a question
    double t_ = 0, stood_ = 0, held_ = 0, unseen_ = 0, blind_ = 0, nav_waits_ = 0, met_ = -1e9, shut_ = -1e9, flow_since_ = 0, leant_ = 0, asked_ = 0, waits_ = 0, piece_stood_ = 0, out_ = 0;
    uint32_t epoch_ = 0, wish_ = 0;
    bool epoch_set_ = false, on_ = false, link_ = false, hand_ = false, known_ = false, still_ = false, taken_ = false, road_ = false, lost_ = false, there_ = false, near_ = false, onward_ = false, found_ = false,
         stick_speaks_ = true, pushed_ = true, headed_ = false, piece_moved_ = false, full_ = false, goal_new_ = false, crossing_ = false,
         broken_ = false;                             // a manoeuvre that neither the person nor its own end has ended
    Ground under_ = Ground::unknown;
    F::Lean lean_ = F::Lean::any_;
    int side_ = -1, flow_ = -1, surveyed_ = 0, shapes_ = 0;
    chair::Pose2 spot_, spot_in_, base_, fit_[3];
    double fits_[3] = {-1, -1, -1}, best_ = -1e9;
    Shape shape_[kShapes];
};

}  // namespace rules
