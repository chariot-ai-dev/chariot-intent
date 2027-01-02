// What one step of the rules costs here, and how large a Director is. Not a pass or a fail; for the PC and for the board.
//   time_test [steps]
// The scene: 32 people followed, a map of 12 m by 12 m with a wall, a road and ground that nobody has seen behind the corner of the wall; every 10 s a place to go
// to or to park at, and a yes. Once without a plan, once with the planner's newest plan at each step.
#include <algorithm>
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <ctime>
#include <vector>
#include "chair/director.hh"
using namespace chair;
static double cpu() { timespec t; clock_gettime(CLOCK_THREAD_CPUTIME_ID, &t); return 1e6 * double(t.tv_sec) + 1e-3 * double(t.tv_nsec); }      // this thread's own work: other load on the machine is not in it
int main(int argc, char** argv) {
    const int steps = argc > 1 ? std::max(100, std::atoi(argv[1])) : 6000;
    constexpr int NX = 240, NY = 240; constexpr float RES = 0.05f;
    std::vector<uint8_t> cls(NX * NY, uint8_t(Cls::floor)), use(NX * NY, uint8_t(Use::sidewalk)), age(NX * NY, 0);
    for (int j = 0; j < NY; ++j) for (int i = 0; i < NX; ++i) {
        const int c = j * NX + i;
        if (j < 100) use[c] = uint8_t(Use::road);
        if (j > 150) { cls[c] = uint8_t(i < 170 ? Cls::wall : Cls::unknown); if (i >= 170) age[c] = 255; }
    }
    for (const bool planned : {false, true}) {
        auto* d = new rules::Director();
        PoseAt pose; pose.epoch = 1; pose.v = 1.2f; Tracks tracks; tracks.epoch = 1; tracks.n = 32;
        for (int i = 0; i < 32; ++i) { Track t; t.id = uint32_t(i + 1); t.kind = TrackKind::person; t.x = 2 + 0.3f * float(i); t.y = float(i % 5) - 2; t.vx = i % 3 ? 0.9f : -0.6f; tracks.t[size_t(i)] = t; }
        Stick stick; stick.link = true; stick.brake_closed = false; stick.driver = Driver::self;
        Wish wish; std::vector<double> us; Permit permit; double sum = 0;
        uint64_t now = 1000000000000ull;
        int drives = 0;
        for (int k = 0; k < steps; ++k) {
            now += 100000000; pose.t_ns = tracks.t_ns = stick.t_ns = now;
            if (k % 20 == 0) for (uint32_t i = 0; i < 32; ++i) tracks.t[i].y = float((i + uint32_t(k) / 20) % 5) * 0.9f - 2;      // not always the same people beside it
            if (k % 100 == 20) wish = {wish.seq + 1, now, 2000, 1, k % 300 == 20 ? WishKind::park : WishKind::goal, {k % 300 == 20 ? 2.0 : 30.0, 0, 0}, false};
            if (k % 100 == 30) wish = {wish.seq + 1, now, 2000, 1, WishKind::yes, {}, false};
            const MapView map{now, 1, {}, RES, -6, -6, NX, NY, cls.data(), use.data(), age.data()};
            Plan plan;
            if (planned) {
                plan.seq = uint32_t(k + 1); plan.t_ns = now; plan.epoch = 1; plan.generation = permit.generation; plan.result = PlanResult::good; plan.n_way = 20; plan.n_stop = 10;
                for (uint32_t i = 0; i < 20; ++i) { const float t = 0.1f * float(i), h = 0.2f * t; plan.way[i] = {t, 1.2f * t, 0.12f * t * t, h, 1.2f, 0.2f}; }
                for (uint32_t i = 0; i < 10; ++i) { const float t = 0.1f * float(i); plan.stop[i] = {t, 1.2f * t - 0.5f * t * t, 0, 0, 1.2f - t, 0}; }
            }
            const double a = cpu();
            if (planned) d->plan(plan);
            permit = d->step(now, pose, map, tracks, {}, stick, wish);
            us.push_back(cpu() - a); sum += us.back(); drives += permit.v_max > 0;
        }
        std::sort(us.begin(), us.end());
        const auto at = [&](double q) { return us[std::min(us.size() - 1, size_t(q * double(us.size())))]; };
        std::printf("%-14s %d steps, it may drive in %d: mean %.0f  median %.0f  99 %% %.0f  worst %.0f us\n", planned ? "with a plan" : "without a plan", steps, drives, sum / steps, at(0.5), at(0.99), us.back());
        delete d;
    }
    std::printf("a Director is %zu kB\n", sizeof(rules::Director) / 1024);
}
