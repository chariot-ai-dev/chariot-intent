// ChairRules: a thin layer over rules::Director (chair/director.hh, tested without Theia). Every message only replaces what was
// known; the tick decides. What does not come grows old, and old is never the friendly word.
#include "lib/ChairRules.hh"

#include <chrono>
#include <cstdio>
#include <cstring>

#include "TimerService.hh"
#include "chair/convert.hh"

namespace ara::rules {

namespace {
constexpr uint32_t kTickMs = 100;

uint64_t now_ns() {                                       // CLOCK_MONOTONIC, as every *_ns in system.drive
    return uint64_t(std::chrono::duration_cast<std::chrono::nanoseconds>(std::chrono::steady_clock::now().time_since_epoch()).count());
}

// "nav.pass_by wc.paced": for the log and for whoever asks why.
void names(const ::rules::Director& d, char* out, size_t size) {
    size_t at = 0; out[0] = 0;
    for (int i = 0; i < d.fired(); ++i) {
        const auto& f = d.play().fired()[i]; const auto& m = ::rules::all::kImage.members[f.member];
        const int n = std::snprintf(out + at, size - at, "%s%s.%s", at ? " " : "", m.name, m.rules[f.rule].name);
        if (n < 0 || size_t(n) >= size - at) { out[at] = 0; return; }      // whole names only
        at += size_t(n);
    }
}

void step(ChairRules& node, ChairRulesState& s) {
    const uint64_t now = now_ns();
    const ::chair::Wish& wish = s.wishes.next();
    const ::chair::Permit p = s.core->step(now, s.pose, s.map, s.tracks, s.nears, s.stick, wish);
    node.broadcast_permit_out_permit(::chair::to(p));
    RulesState r{};
    r.seq = ++s.seq; r.t_ns = now; r.faults = s.core->faults(); r.maps_lost = s.maps_lost;
    names(*s.core, r.fired, sizeof r.fired);
    ::rules::missing({now, s.pose, s.map, s.tracks, s.nears, s.stick, wish, s.core->plan(), p.generation}, p.v_max > 0, r.missing, sizeof r.missing);
    node.broadcast_state_out_state(r);
    const int say = int(p.command) * 256 + int(p.reason);
    if (say != s.shown || std::strcmp(r.missing, s.lacked) != 0) {
        s.shown = say; std::snprintf(s.lacked, sizeof s.lacked, "%s", r.missing);
        std::fprintf(stderr, "[%s] command %d, reason %d, %.2f m/s, generation %u: %s%s%s\n", ChairRules::kNodeName, int(p.command), int(p.reason), double(p.v_max), unsigned(p.generation), r.fired, r.missing[0] ? "; missing " : "", r.missing);
    }
}
}  // namespace

void ChairRules::init(ChairRulesState&) {
    pg_join<PoseOdom>();
    pg_join<GroundMapHeader>();
    pg_join<TrackSet>();
    pg_join<NearSet>();
    pg_join<StickState>();
    pg_join<Wish>();
    pg_join<DrivePlan>();
    ::theia::runtime::send_after(::theia::runtime::process_timers(), kTickMs, *this, "tick");
}

void ChairRules::handle_info(const char* info, ChairRulesState& s) {
    if (!info || std::strcmp(info, "tick") != 0) return;
    ::theia::runtime::send_after(::theia::runtime::process_timers(), kTickMs, *this, "tick");
    step(*this, s);
}

void ChairRules::handle_cast(const PoseOdom& m, ChairRulesState& s) { s.pose = ::chair::from(m); }

void ChairRules::handle_cast(const GroundMapHeader& m, ChairRulesState& s) {
    // Cells that are not there, or not whole: the last map stays, and grows old.
    if (!s.shelf->take(m.seq, m.t_ns, m.chunk_bytes, s.next.data())) { ++s.maps_lost; return; }
    const ::chair::MapView map = ::chair::from(m, s.next.data(), m.chunk_bytes);
    if (!map.valid()) { ++s.maps_lost; return; }
    s.cells.swap(s.next); s.map = map;
}

void ChairRules::handle_cast(const TrackSet& m, ChairRulesState& s) { s.tracks = ::chair::from(m); }
void ChairRules::handle_cast(const NearSet& m, ChairRulesState& s) { s.nears = ::chair::from(m); }
void ChairRules::handle_cast(const StickState& m, ChairRulesState& s) { s.stick = ::chair::from(m); }
void ChairRules::handle_cast(const Wish& m, ChairRulesState& s) { s.wishes.add(::chair::from(m)); }
void ChairRules::handle_cast(const DrivePlan& m, ChairRulesState& s) { s.core->plan(::chair::from(m)); }

}  // namespace ara::rules
