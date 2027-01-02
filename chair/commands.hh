// commands.hh: what each rule means for the chair: the one table from a rule's name to a command, a reason, a side.
// It is checked while it is compiled, against the rules as they are in program.hh: a row whose rule is not there, a rule that speaks on the
// beat and has no row, a word of a type that is not there: each of them ends the build, and none of them changes how the chair behaves.
#pragma once
#include "chair/chair.hh"
#include "chair/program.hh"

namespace rules {
namespace P = all;

constexpr bool same(const char* a, const char* b) {
    while (*a && *a == *b) { ++a; ++b; }
    return *a == *b;
}
// A name that is not there gives an index past every table: in a constant expression the compiler refuses it.
constexpr int member_of(const char* name) { for (int i = 0; i < P::kImage.n; ++i) if (same(P::kImage.members[i].name, name)) return i; return 1 << 20; }
constexpr int pred_of(int m, const char* name) { const Member& M = P::kImage.members[m]; for (int i = 0; i < M.npreds; ++i) if (same(M.preds[i].name, name)) return i; return 1 << 20; }
constexpr int rule_of(int m, const char* name) { const Member& M = P::kImage.members[m]; for (int i = 0; i < M.nrules; ++i) if (same(M.rules[i].name, name)) return i; return -1; }

constexpr int kResponder = member_of("responder"), kPark = member_of("park"), kNav = member_of("nav"), kStream = member_of("stream"),
              kWay = member_of("way"), kPlanner = member_of("planner"), kWc = member_of("wc");
static_assert(kWc < P::kImage.n - 1 && kWay < kWc && kPark < kWay && kNav < kWay && kStream < kWay && kPlanner < kWc && kResponder == 0, "a member is missing");

// What a rule does to the tick's permission.
enum class Act : uint8_t {
    silent,         // it says something to the person, or changes a member's own state: nothing for the motion
    drive,          // the controls' holder: this is how the chair moves. Without one it stands
    hold,           // it stands, whoever drives
    limit,          // no faster than that, whoever drives
    pass,           // on which side to go round
    pace,           // may it move at all, and how fast at most: needed on every tick
    begin,          // self-driving starts, or the place changes: a new generation
    end,            // it ends and the person is asked to take over, until a new start
    refuse,         // it was told to go and does not: why, until the next word
    off,            // it ends because the person says so or drives
    park_begin,     // a parking manoeuvre begins: a new generation
    park_mend,      // one correction more: the next leg
    park_end,       // it stands where it is to stand
    asks            // it asks the person, and wants a yes
};
enum class From : uint8_t { none, kind, cause, why, end, holds };    // where the reason comes from: a word of the rule's own, by its variable
struct Row {
    int member; const char* rule; Act act;
    chair::Command command = chair::Command::stop; chair::Reason reason = chair::Reason::none;
    From from = From::none; char var = 0;             // the variable the reason is read from
    char side = 0;                                    // the variable the side is read from
};

using C = chair::Command;
using R = chair::Reason;
constexpr Row kRows[] = {
    {kResponder, "hold_now", Act::hold, C::stop, R::traffic},
    {kResponder, "brake_lon", Act::hold, C::stop, R::traffic},
    {kResponder, "stop_lat_left", Act::hold, C::stop, R::traffic},
    {kResponder, "stop_lat_right", Act::hold, C::stop, R::traffic},
    {kResponder, "drive_away", Act::hold, C::stop, R::traffic},        // a car's answer; the chair stands

    {kPark, "stand_looking", Act::hold, C::wait, R::goal},
    {kPark, "stand_asking", Act::asks, C::wait, R::asked},
    {kPark, "stand_agreed", Act::hold, C::wait, R::goal},
    {kPark, "stand_waiting", Act::hold, C::wait, R::none, From::why, 'Y'},
    {kPark, "piece", Act::drive, C::park, R::goal},
    {kPark, "park", Act::park_begin},
    {kPark, "park_now", Act::park_begin},
    {kPark, "shift", Act::park_mend},
    {kPark, "straighten", Act::park_mend},
    {kPark, "roll", Act::park_mend},
    {kPark, "parked", Act::park_end},
    {kPark, "enough", Act::park_end},

    {kNav, "slow", Act::limit, C::slow, R::none, From::cause, 'C'},
    {kNav, "slow_near", Act::limit, C::slow, R::none, From::kind, 'K', 'S'},
    {kNav, "creep", Act::limit, C::creep, R::none, From::kind, 'K', 'S'},
    {kNav, "wait_near", Act::hold, C::stop, R::none, From::kind, 'K', 'S'},
    {kNav, "yield_walker", Act::hold, C::yield, R::person},
    {kNav, "wait_group", Act::hold, C::wait, R::group},
    {kNav, "round", Act::pass, C::detour, R::group, From::none, 0, 'S'},
    {kNav, "detour", Act::silent},

    {kStream, "toward", Act::drive, C::follow, R::group},
    {kStream, "with_them", Act::drive, C::follow, R::group},

    {kWay, "onward", Act::drive, C::go, R::goal, From::none, 0, 'L'},

    {kPlanner, "accel", Act::drive, C::go, R::goal},
    {kPlanner, "keep_cross", Act::drive, C::go, R::crossing},
    {kPlanner, "keep_gap", Act::drive, C::go, R::traffic},
    {kPlanner, "keep_limit", Act::drive, C::go, R::goal},
    {kPlanner, "keep_lead", Act::drive, C::go, R::traffic},
    {kPlanner, "brake_target", Act::drive, C::slow, R::goal},
    {kPlanner, "brake_follow", Act::drive, C::creep, R::traffic},
    {kPlanner, "brake_unseen", Act::drive, C::creep, R::traffic},
    {kPlanner, "brake_cross", Act::hold, C::stop, R::crossing},
    {kPlanner, "brake_cross_late", Act::hold, C::stop, R::crossing},
    {kPlanner, "yield_zone", Act::hold, C::wait, R::crossing},
    {kPlanner, "yield_hidden", Act::hold, C::wait, R::crossing},
    {kPlanner, "yield_walker", Act::hold, C::wait, R::person},
    {kPlanner, "yield_merge", Act::hold, C::wait, R::traffic},
    {kPlanner, "inch_hidden", Act::hold, C::wait, R::crossing},        // a car goes on to see; the chair enters no crossing by itself

    {kWc, "start", Act::begin},
    {kWc, "reach", Act::begin},
    {kWc, "paced", Act::pace},
    {kWc, "hand_over", Act::end, C::hand_over, R::none, From::end, 'C'},
    {kWc, "hand_over_road", Act::end, C::hand_over, R::road, From::none, 0, 'S'},
    {kWc, "hand_over_object", Act::end, C::hand_over, R::thing, From::none, 0, 'S'},
    {kWc, "refuse_start", Act::refuse, C::stop, R::none, From::end, 'C'},
    {kWc, "reach_none", Act::off, C::stop, R::asked},
    {kWc, "taken_over", Act::off, C::stop, R::asked},
};
constexpr int kRowCount = int(sizeof kRows / sizeof *kRows);

namespace checked {
// The rule itself is the one row's, or nobody's.
constexpr int row_of(int m, int r) {
    for (int i = 0; i < kRowCount; ++i) if (kRows[i].member == m && same(kRows[i].rule, P::kImage.members[m].rules[r].name)) return i;
    return -1;
}
constexpr int var_of(const Rule& r, char name) {     // one letter, as the rules write them; the index, or -1
    int n = 0;
    for (const char* c = r.binds; *c; ++c) {
        if (*c == ',') { ++n; continue; }
        if (*c == name && (c[1] == ',' || !c[1]) && (c == r.binds || c[-1] == ',')) return n;
    }
    return -1;
}
constexpr bool rows_are_rules() {
    for (const Row& w : kRows) {
        const int r = rule_of(w.member, w.rule);
        if (r < 0) return false;
        const Rule& q = P::kImage.members[w.member].rules[r];
        if (w.var && var_of(q, w.var) < 0) return false;
        if (w.side && var_of(q, w.side) < 0) return false;
    }
    return true;
}
constexpr bool no_row_twice() {
    for (int i = 0; i < kRowCount; ++i) for (int k = 0; k < i; ++k) if (kRows[i].member == kRows[k].member && same(kRows[i].rule, kRows[k].rule)) return false;
    return true;
}
// A rule that uses up the beat's word, or one of this tick's words about room, says something to the motion: it must have a row. So must every rule of `wc` that
// begins or ends the driving, and every one of `park` that begins or mends a manoeuvre.
constexpr bool speaks(int m, const Rule& r) {
    const Member& M = P::kImage.members[m];
    for (int i = 0; i < r.lits; ++i) {
        const Lit& l = M.lits[r.lit + i];
        const char* p = M.preds[l.pred].name;
        if (l.kind == kConsume && (same(p, "now") || same(p, "beat") || same(p, "margin") || same(p, "go") || (r.post < 0 && same(p, "left") && m == kNav))) return r.post < 0;
        if (m == kWc && l.kind == kConsume && (same(p, "on") || same(p, "off"))) return true;
    }
    for (int i = 0; i < r.lits; ++i) if (m == kPark && M.lits[r.lit + i].kind == kConsume && same(M.preds[M.lits[r.lit + i].pred].name, "stands")) return true;
    for (int i = 0; i < r.outs; ++i) if (m == kPark && same(M.preds[M.outs[r.out + i].pred].name, "left")) return true;
    return false;
}
constexpr bool speakers_have_rows() {
    for (int m = 0; m < P::kImage.n - 1; ++m) for (int r = 0; r < P::kImage.members[m].nrules; ++r) if (speaks(m, P::kImage.members[m].rules[r]) && row_of(m, r) < 0) return false;
    return true;
}
static_assert(rows_are_rules(), "commands.hh has a row for a rule, or for a variable of it, that the rules do not have");
static_assert(no_row_twice(), "commands.hh has two rows for one rule");
static_assert(speakers_have_rows(), "a rule speaks to the motion and commands.hh does not say what it means");

struct Table { int8_t row[kMembers][64]; };
constexpr Table table() {
    Table t{};
    for (int m = 0; m < kMembers; ++m) for (int r = 0; r < 64; ++r) t.row[m][r] = int8_t(m < P::kImage.n - 1 && r < P::kImage.members[m].nrules ? row_of(m, r) : -1);
    return t;
}
static_assert(kRowCount < 128 && P::kImage.members[kPark].nrules <= 64 && P::kImage.members[kNav].nrules <= 64 && P::kImage.members[kPlanner].nrules <= 64, "the table is too small");
constexpr Table kTable = table();
}  // namespace checked

inline const Row* row(const Fired& f) { const int i = f.member < kMembers && f.rule < 64 ? checked::kTable.row[f.member][f.rule] : -1; return i < 0 ? nullptr : &kRows[i]; }
inline const char* word(const Fired& f, char var) {   // the word a fired rule has for VAR, or ""
    const Rule& r = P::kImage.members[f.member].rules[f.rule];
    const int v = var ? checked::var_of(r, var) : -1;
    return v < 0 ? "" : P::kImage.members[f.member].types[r.type[v]].names[f.v[v]];
}
inline chair::Side side_of(const Fired& f, const Row& w) {
    const char* s = word(f, w.side);
    return same(s, "left") ? chair::Side::left : same(s, "right") ? chair::Side::right : chair::Side::any;
}
inline chair::Reason reason_of(const Fired& f, const Row& w) {
    const char* s = word(f, w.var);
    switch (w.from) {
        case From::kind: return same(s, "person") ? R::person : same(s, "object") ? R::thing : R::road;
        case From::cause: return same(s, "person") ? R::person : R::no_room;
        case From::why: return same(s, "person") ? R::person : R::fault;
        case From::end:
            return same(s, "crossing") ? R::crossing : same(s, "road") ? R::road : same(s, "unknown") ? R::unknown_ground : same(s, "over_edge") ? R::step : same(s, "no_room") ? R::no_room
                 : same(s, "near") ? R::thing : same(s, "person") ? R::person : same(s, "stop") ? R::asked : same(s, "brake") ? R::brake : same(s, "there") ? R::goal : R::fault;      // `lost`, and a word nobody knows
        default: return w.reason;
    }
}

}  // namespace rules
