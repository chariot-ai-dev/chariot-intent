// How long one step takes on this machine, and how large a Director is. Not a pass or a fail.
#include <algorithm>
#include <cstdio>
#include <ctime>
#include <vector>
#include "chair/director.hh"
using namespace chair;
static double cpu() { timespec t; clock_gettime(CLOCK_THREAD_CPUTIME_ID, &t); return 1e6 * double(t.tv_sec) + 1e-3 * double(t.tv_nsec); }      // this thread's own work: other load on the machine is not in it
int main() {
    constexpr int NX = 240, NY = 240; constexpr float RES = 0.05f;
    std::vector<uint8_t> cls(NX * NY, uint8_t(Cls::floor)), use(NX * NY, uint8_t(Use::sidewalk)), age(NX * NY, 0);
    for (int j = 0; j < NY; ++j) for (int i = 0; i < NX; ++i) { if (j < 100) use[j * NX + i] = uint8_t(Use::road); if (j > 150) cls[j * NX + i] = uint8_t(Cls::wall); }
    auto* d = new rules::Director(rules::Settings{false, 0, true});      // with all there is
    PoseAt pose; pose.epoch = 1; pose.v = 1.2f; Tracks tracks; tracks.epoch = 1; tracks.n = 32;
    for (int i = 0; i < 32; ++i) { Track t; t.id = uint32_t(i + 1); t.kind = TrackKind::person; t.x = 2 + 0.3f * float(i); t.y = float(i % 5) - 2; t.vx = i % 3 ? 0.9f : -0.6f; tracks.t[size_t(i)] = t; }
    Stick stick; stick.link = true; stick.brake_closed = false; stick.driver = Driver::self;
    Wish wish; std::vector<double> us;
    uint64_t now = 1000000000000ull;
    for (int k = 0; k < 6000; ++k) {
        now += 100000000; pose.t_ns = tracks.t_ns = stick.t_ns = now;
        if (k % 100 == 20) wish = {wish.seq + 1, now, 2000, 1, k % 300 == 20 ? WishKind::park : WishKind::goal, {k % 300 == 20 ? 2.0 : 30.0, 0, 0}, false};
        if (k % 100 == 30) wish = {wish.seq + 1, now, 2000, 1, WishKind::yes, {}, false};
        const MapView map{now, 1, {}, RES, -6, -6, NX, NY, cls.data(), use.data(), age.data()};
        const double a = cpu();
        d->step(now, pose, map, tracks, {}, stick, wish);
        us.push_back(cpu() - a);
    }
    std::sort(us.begin(), us.end());
    std::printf("6000 steps, 32 people, a map of %d x %d cells: median %.0f us, 99 %% %.0f us, worst %.0f us; a Director is %zu kB\n", NX, NY, us[3000], us[5940], us[5999], sizeof(rules::Director) / 1024);
}
