// missing.hh: which input the rules have to do without, and what is wrong with it: "stick:none map:old". For the state message and the log: the permit itself
// can only say `fault`. Its bounds are those of facts.hh; it decides nothing.
#pragma once
#include <cstdio>

#include "chair/facts.hh"

namespace rules {

// WANTS_PLAN: the chair may go, so the planner should have an answer to this generation. Returns how many are missing; OUT: names, one space between.
inline int missing(const In& in, bool wants_plan, char* out, size_t size) {
    size_t at = 0; int n = 0;
    if (size) out[0] = 0;
    const auto say = [&](const char* what, const char* how) {
        if (!how) return;
        ++n;
        const int k = std::snprintf(out + at, size - at, "%s%s:%s", at ? " " : "", what, how);
        if (k > 0 && size_t(k) < size - at) at += size_t(k); else if (at < size) out[at] = 0;      // whole names only
    };
    const auto stale = [&](uint64_t t, double most) -> const char* { return !t ? "none" : t > in.now ? "future" : age(in.now, t) > most ? "old" : nullptr; };
    const auto or_else = [](const char* a, const char* b) { return a ? a : b; };
    say("stick", or_else(stale(in.stick.t_ns, N::command_age_max), !in.stick.link ? "no_link" : in.stick.driver == chair::Driver::nobody || in.stick.driver == chair::Driver::self || in.stick.driver == chair::Driver::rider || in.stick.driver == chair::Driver::helper ? nullptr : "driver"));
    say("pose", or_else(stale(in.pose.t_ns, N::pose_age_max), finite(in.pose) ? nullptr : "bad"));
    say("map", or_else(stale(in.map.t_ns, N::view_age_stop), !in.map.valid() ? "bad" : in.map.epoch != in.pose.epoch ? "epoch" : nullptr));
    bool well = in.tracks.n <= in.tracks.t.size();
    for (uint32_t i = 0; well && i < in.tracks.n; ++i) well = sound(in.tracks.t[i]);
    say("tracks", or_else(stale(in.tracks.t_ns, N::view_age_stop), !well ? "bad" : in.tracks.epoch != in.pose.epoch ? "epoch" : nullptr));
    if (wants_plan) say("plan", or_else(stale(in.plan.t_ns, N::plan_age_max), in.plan.generation != in.generation ? "generation" : in.plan.epoch != in.pose.epoch ? "epoch" : nullptr));
    return n;
}

}  // namespace rules
