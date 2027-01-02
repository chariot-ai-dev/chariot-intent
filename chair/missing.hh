// missing.hh: which input the rules have to do without, and what is wrong with it: "stick:none map:old". For the state message and the log; the permit says
// the first of them as its reason. Its bounds are those of facts.hh; it decides nothing.
#pragma once
#include <cstdio>

#include "chair/facts.hh"

namespace rules {

// What is wrong with each, or nothing.
struct Lacks {
    const char *pose = nullptr, *map = nullptr, *tracks = nullptr, *stick = nullptr, *plan = nullptr;
    explicit Lacks(const In& in) {
        const auto stale = [&](uint64_t t, double most) -> const char* { return !t ? "none" : t > in.now ? "future" : age(in.now, t) > most ? "old" : nullptr; };
        const auto or_else = [](const char* a, const char* b) { return a ? a : b; };
        pose = or_else(stale(in.pose.t_ns, N::pose_age_max), finite(in.pose) ? nullptr : "bad");
        map = or_else(stale(in.map.t_ns, N::view_age_stop), !in.map.valid() ? "bad" : in.map.epoch != in.pose.epoch ? "epoch" : nullptr);
        bool well = in.tracks.n <= in.tracks.t.size();
        for (uint32_t i = 0; well && i < in.tracks.n; ++i) well = sound(in.tracks.t[i]);
        tracks = or_else(stale(in.tracks.t_ns, N::view_age_stop), !well ? "bad" : in.tracks.epoch != in.pose.epoch ? "epoch" : nullptr);
        const chair::Driver d = in.stick.driver;
        const bool someone = d == chair::Driver::nobody || d == chair::Driver::self || d == chair::Driver::rider || d == chair::Driver::helper;
        stick = or_else(stale(in.stick.t_ns, N::command_age_max), !in.stick.link ? "no_link" : someone ? nullptr : "driver");
        plan = or_else(stale(in.plan.t_ns, N::plan_age_max), in.plan.generation != in.generation ? "generation" : in.plan.epoch != in.pose.epoch ? "epoch" : nullptr);
    }
    // for the permit: the first of them that explains the others, else `fault`
    chair::Reason reason() const {
        return pose ? chair::Reason::no_pose : map ? chair::Reason::no_map : tracks ? chair::Reason::no_tracks : stick ? chair::Reason::no_stick : chair::Reason::fault;
    }
};

// WANTS_PLAN: the chair may go, so the planner should have an answer to this generation. Returns how many are missing; OUT: names, one space between.
inline int missing(const In& in, bool wants_plan, char* out, size_t size) {
    const Lacks l(in);
    size_t at = 0; int n = 0;
    if (size) out[0] = 0;
    const auto say = [&](const char* what, const char* how) {
        if (!how) return;
        ++n;
        const int k = std::snprintf(out + at, size - at, "%s%s:%s", at ? " " : "", what, how);
        if (k > 0 && size_t(k) < size - at) at += size_t(k); else if (at < size) out[at] = 0;      // whole names only
    };
    say("stick", l.stick); say("pose", l.pose); say("map", l.map); say("tracks", l.tracks);
    if (wants_plan) say("plan", l.plan);
    return n;
}

}  // namespace rules
