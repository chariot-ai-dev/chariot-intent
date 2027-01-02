// director.hh: what the chair may do now, as one permission that expires.
//
// STAND-IN. The rules are not behind this header yet: a few distances decide, so that others can link and run. The
// interface is the final one.
#pragma once
#include <algorithm>
#include <cmath>
#include <cstdint>

#include "chair/chair.hh"
#include "chair/numbers.hh"

namespace rules {

class Director {
  public:
    static constexpr bool kStandIn = true;

    chair::Permit step(uint64_t now, const chair::PoseAt& pose, const chair::MapView& map, const chair::Tracks& tracks, const chair::Nears& nears,
                       const chair::Stick& stick, const chair::Wish& wish) {
        using namespace chair;
        Permit p;
        p.seq = ++seq_; p.t_ns = now; p.valid_ms = uint32_t(num::permit_age_max * 1000);
        const bool sees = fresh(now, pose.t_ns, num::pose_age_max) && map.valid() && fresh(now, map.t_ns, num::view_age_front) && map.epoch == pose.epoch &&
                          fresh(now, tracks.t_ns, num::view_age_front) && tracks.epoch == pose.epoch && finite(pose);
        const bool link = fresh(now, stick.t_ns, num::command_age_max) && stick.link;
        const bool by_hand = link && (stick.driver == Driver::rider || stick.driver == Driver::helper);
        const bool heard = wish.seq != 0 && wish.seq != wish_ && now >= wish.t_ns && now - wish.t_ns <= uint64_t(wish.valid_ms) * 1000000;
        if (wish.seq != 0) wish_ = wish.seq;
        if (by_hand || !link || (heard && wish.kind == WishKind::stop)) on_ = false;
        else if (heard && sees && !stick.brake_closed && (wish.kind == WishKind::go || wish.kind == WishKind::resume || wish.kind == WishKind::goal)) {
            on_ = true; ++generation_;
            goal_set_ = wish.kind == WishKind::goal;
            goal_ = wish.at;
        }
        p.generation = generation_;
        if (!sees) { p.reason = Reason::fault; on_ = false; return p; }
        if (!link) { p.reason = Reason::fault; return p; }
        if (stick.brake_closed) { p.reason = Reason::brake; on_ = false; return p; }
        if (!on_) { p.reason = Reason::asked; return p; }
        p.has_goal = goal_set_; p.goal = goal_;
        double d = 9;
        for (uint32_t i = 0; i < std::min<uint32_t>(tracks.n, tracks.t.size()); ++i) {
            const Track& t = tracks.t[i];
            const Pose2 at = compose(inverse(pose.p), Pose2{t.x, t.y, 0});
            const double x = std::max({0.0, -at.x - num::hull_rear, at.x - num::hull_front}), y = std::max(0.0, std::fabs(at.y) - num::hull_side);
            const double gap = std::hypot(x, y) - t.radius;
            if (!(gap >= d)) d = gap;                                   // also when it is no number
        }
        (void)nears;
        p.reason = d < num::person_slow ? Reason::person : Reason::none;
        if (!(d >= num::person_stop)) { p.command = Command::wait; return p; }
        p.command = d < num::person_creep ? Command::creep : d < num::person_slow ? Command::slow : Command::go;
        p.v_max = float(d < num::person_creep ? num::speed_creep : d < num::person_slow ? num::speed_slow : num::speed_start);
        p.room = float(num::person_slow);
        return p;
    }

  private:
    static bool fresh(uint64_t now, uint64_t t, double most) { return t && now >= t && double(now - t) <= most * 1e9; }
    static bool finite(const chair::PoseAt& p) { return std::isfinite(p.p.x) && std::isfinite(p.p.y) && std::isfinite(p.p.heading) && std::isfinite(p.v); }
    uint32_t seq_ = 0, generation_ = 0, wish_ = 0;
    bool on_ = false, goal_set_ = false;
    chair::Pose2 goal_;
};

}  // namespace rules
