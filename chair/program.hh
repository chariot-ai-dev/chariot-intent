// WRITTEN by chair/tools/compile.py from the rules (image chair_all v-ff151f60eb73). Do not edit: change the rules and run chair/check.sh generate.
#pragma once
#include "chair/engine.hh"

namespace rules::all {

// the facts, by name: fact::name<args>; an argument is a number of its type
namespace fact {
enum class Band : int { ok_, close_, too_close_, critical_ };
enum class Cause : int { person_, narrow_ };
enum class Dest : int { goal_, onward_ };
enum class Dir : int { n_, e_, s_, w_ };
enum class End : int { crossing_, road_, unknown_, over_edge_, no_room_, near_, lost_, person_, stop_, brake_, there_ };
enum class Flow : int { a_, b_, c_ };
enum class How : int { good_, fair_, oncoming_, crossing_, turning_, slow_, fast_, standing_, thin_, gone_ };
enum class Lean : int { any_, left_, right_ };
enum class Mkind : int { road_, object_, person_ };
enum class Obj : int { lead_, follower_, leadleft_, followleft_, leadright_, followright_, a1_, a2_, a3_, vru1_, vru2_, vru3_ };
enum class Pace : int { normal_, slow_, creep_, stand_ };
enum class Prio : int { ego_, obj_, same_ };
enum class Resp : int { none_, brake_min_correct_, brake_min_, brake_max_ };
enum class Rest : int { done_, aside_, askew_, along_ };
enum class Room : int { roomy_, tight_, none_ };
enum class Sector : int { s0_, s1_, s2_, s3_, s4_, s5_, s6_, s7_ };
enum class Side : int { left_, right_ };
enum class Spot : int { touched_, ahead_, left_, right_ };
enum class Stand : int { nose_, back_, side_, any_ };
enum class Unst : int { none_, continue_, drive_away_, brake_ };
enum class Walk : int { near_, on_ };
enum class Why : int { person_, unsure_ };
enum class Wish : int { easy_, usual_, brisk_ };
enum class Zclass : int { none_, far_, near_, at_, in_ };
enum class Zone : int { nextzone_ };
enum class Zrole : int { here_, ahead_ };
constexpr int beat = 0;
constexpr int changing(Side a0) { return 1 + int(a0); }
constexpr int drive_away_sector(Sector a0) { return 3 + int(a0); }
constexpr int resp_lat_left(Resp a0) { return 11 + int(a0); }
constexpr int resp_lat_right(Resp a0) { return 15 + int(a0); }
constexpr int resp_lon(Resp a0) { return 19 + int(a0); }
constexpr int resp_unst(Unst a0) { return 23 + int(a0); }
constexpr int agree = 27;
constexpr int clear = 28;
constexpr int fits(Stand a0, Room a1) { return 29 + (int(a0)) * 3 + int(a1); }
constexpr int never_mind = 41;
constexpr int park_at(Spot a0, Stand a1) { return 42 + (int(a0)) * 4 + int(a1); }
constexpr int person_drives = 58;
constexpr int rest(Rest a0) { return 59 + int(a0); }
constexpr int seen(Spot a0) { return 63 + int(a0); }
constexpr int park_stands = 67;
constexpr int stop_now = 68;
constexpr int unclear(Why a0) { return 69 + int(a0); }
constexpr int unseen(Spot a0) { return 71 + int(a0); }
constexpr int unstopped = 75;
constexpr int park_waited = 76;
constexpr int blocked(Zrole a0) { return 77 + int(a0); }
constexpr int blocked_by(Obj a0) { return 79 + int(a0); }
constexpr int group_ahead = 91;
constexpr int group_in(Zrole a0) { return 92 + int(a0); }
constexpr int margin(Side a0, Mkind a1, Band a2) { return 94 + ((int(a0)) * 3 + int(a1)) * 4 + int(a2); }
constexpr int path_open = 118;
constexpr int roomier(Side a0) { return 119 + int(a0); }
constexpr int slow_for(Cause a0) { return 121 + int(a0); }
constexpr int nav_waited = 123;
constexpr int walker_close = 124;
constexpr int walker_gone = 125;
constexpr int way_free = 126;
constexpr int closed(Flow a0) { return 127 + int(a0); }
constexpr int gap(Flow a0) { return 130 + int(a0); }
constexpr int inside(Flow a0) { return 133 + int(a0); }
constexpr int near_exit = 136;
constexpr int on_way = 137;
constexpr int runs(Flow a0, How a1) { return 138 + (int(a0)) * 10 + int(a1); }
constexpr int steady = 168;
constexpr int drives = 169;
constexpr int leans(Lean a0) { return 170 + int(a0); }
constexpr int rests = 173;
constexpr int wished(Wish a0) { return 174 + int(a0); }
constexpr int above_target = 177;
constexpr int accel_no = 178;
constexpr int accel_ok = 179;
constexpr int at_dest = 180;
constexpr int at_target = 181;
constexpr int below_target = 182;
constexpr int by_rule(Zone a0) { return 183 + int(a0); }
constexpr int conflict(Zone a0) { return 184 + int(a0); }
constexpr int cross_overlap(Zone a0) { return 185 + int(a0); }
constexpr int cross_settled(Zone a0) { return 186 + int(a0); }
constexpr int cross_unsettled(Zone a0) { return 187 + int(a0); }
constexpr int crossing(Obj a0, Walk a1) { return 188 + (int(a0)) * 2 + int(a1); }
constexpr int inch_no(Zone a0) { return 212 + int(a0); }
constexpr int inch_room(Zone a0) { return 213 + int(a0); }
constexpr int keep_no = 214;
constexpr int keep_ok = 215;
constexpr int late(Zone a0) { return 216 + int(a0); }
constexpr int lead_ok = 217;
constexpr int lead_slow = 218;
constexpr int off_road = 219;
constexpr int on_road = 220;
constexpr int road_hidden(Zone a0) { return 221 + int(a0); }
constexpr int share(Zone a0) { return 222 + int(a0); }
constexpr int unseen_ahead = 223;
constexpr int wait_turn(Zone a0) { return 224 + int(a0); }
constexpr int zbusy(Zone a0) { return 225 + int(a0); }
constexpr int zone_at(Zone a0, Zclass a1) { return 226 + (int(a0)) * 5 + int(a1); }
constexpr int zprio(Zone a0, Prio a1) { return 231 + (int(a0)) * 3 + int(a1); }
constexpr int asked_go(Dir a0) { return 234 + int(a0); }
constexpr int curb_dir(Dir a0) { return 238 + int(a0); }
constexpr int go_on = 242;
constexpr int goal_reach(Dest a0) { return 243 + int(a0); }
constexpr int leg_end(End a0) { return 245 + int(a0); }
constexpr int may_start = 256;
constexpr int no_start(End a0) { return 257 + int(a0); }
constexpr int open_dir(Dir a0) { return 268 + int(a0); }
constexpr int pace(Pace a0) { return 272 + int(a0); }
constexpr int place(Dest a0) { return 276 + int(a0); }
constexpr int wc_stands = 278;
constexpr int kCount = 279;
constexpr const char* kName[kCount] = {"beat", "changing(left)", "changing(right)", "drive_away_sector(s0)", "drive_away_sector(s1)", "drive_away_sector(s2)", "drive_away_sector(s3)", "drive_away_sector(s4)", "drive_away_sector(s5)", "drive_away_sector(s6)", "drive_away_sector(s7)", "resp_lat_left(none)", "resp_lat_left(brake_min_correct)", "resp_lat_left(brake_min)", "resp_lat_left(brake_max)", "resp_lat_right(none)", "resp_lat_right(brake_min_correct)", "resp_lat_right(brake_min)", "resp_lat_right(brake_max)", "resp_lon(none)", "resp_lon(brake_min_correct)", "resp_lon(brake_min)", "resp_lon(brake_max)", "resp_unst(none)", "resp_unst(continue)", "resp_unst(drive_away)", "resp_unst(brake)", "agree", "clear", "fits(nose,roomy)", "fits(nose,tight)", "fits(nose,none)", "fits(back,roomy)", "fits(back,tight)", "fits(back,none)", "fits(side,roomy)", "fits(side,tight)", "fits(side,none)", "fits(any,roomy)", "fits(any,tight)", "fits(any,none)", "never_mind", "park_at(touched,nose)", "park_at(touched,back)", "park_at(touched,side)", "park_at(touched,any)", "park_at(ahead,nose)", "park_at(ahead,back)", "park_at(ahead,side)", "park_at(ahead,any)", "park_at(left,nose)", "park_at(left,back)", "park_at(left,side)", "park_at(left,any)", "park_at(right,nose)", "park_at(right,back)", "park_at(right,side)", "park_at(right,any)", "person_drives", "rest(done)", "rest(aside)", "rest(askew)", "rest(along)", "seen(touched)", "seen(ahead)", "seen(left)", "seen(right)", "park_stands", "stop_now", "unclear(person)", "unclear(unsure)", "unseen(touched)", "unseen(ahead)", "unseen(left)", "unseen(right)", "unstopped", "park_waited", "blocked(here)", "blocked(ahead)", "blocked_by(lead)", "blocked_by(follower)", "blocked_by(leadleft)", "blocked_by(followleft)", "blocked_by(leadright)", "blocked_by(followright)", "blocked_by(a1)", "blocked_by(a2)", "blocked_by(a3)", "blocked_by(vru1)", "blocked_by(vru2)", "blocked_by(vru3)", "group_ahead", "group_in(here)", "group_in(ahead)", "margin(left,road,ok)", "margin(left,road,close)", "margin(left,road,too_close)", "margin(left,road,critical)", "margin(left,object,ok)", "margin(left,object,close)", "margin(left,object,too_close)", "margin(left,object,critical)", "margin(left,person,ok)", "margin(left,person,close)", "margin(left,person,too_close)", "margin(left,person,critical)", "margin(right,road,ok)", "margin(right,road,close)", "margin(right,road,too_close)", "margin(right,road,critical)", "margin(right,object,ok)", "margin(right,object,close)", "margin(right,object,too_close)", "margin(right,object,critical)", "margin(right,person,ok)", "margin(right,person,close)", "margin(right,person,too_close)", "margin(right,person,critical)", "path_open", "roomier(left)", "roomier(right)", "slow_for(person)", "slow_for(narrow)", "nav_waited", "walker_close", "walker_gone", "way_free", "closed(a)", "closed(b)", "closed(c)", "gap(a)", "gap(b)", "gap(c)", "inside(a)", "inside(b)", "inside(c)", "near_exit", "on_way", "runs(a,good)", "runs(a,fair)", "runs(a,oncoming)", "runs(a,crossing)", "runs(a,turning)", "runs(a,slow)", "runs(a,fast)", "runs(a,standing)", "runs(a,thin)", "runs(a,gone)", "runs(b,good)", "runs(b,fair)", "runs(b,oncoming)", "runs(b,crossing)", "runs(b,turning)", "runs(b,slow)", "runs(b,fast)", "runs(b,standing)", "runs(b,thin)", "runs(b,gone)", "runs(c,good)", "runs(c,fair)", "runs(c,oncoming)", "runs(c,crossing)", "runs(c,turning)", "runs(c,slow)", "runs(c,fast)", "runs(c,standing)", "runs(c,thin)", "runs(c,gone)", "steady", "drives", "leans(any)", "leans(left)", "leans(right)", "rests", "wished(easy)", "wished(usual)", "wished(brisk)", "above_target", "accel_no", "accel_ok", "at_dest", "at_target", "below_target", "by_rule(nextzone)", "conflict(nextzone)", "cross_overlap(nextzone)", "cross_settled(nextzone)", "cross_unsettled(nextzone)", "crossing(lead,near)", "crossing(lead,on)", "crossing(follower,near)", "crossing(follower,on)", "crossing(leadleft,near)", "crossing(leadleft,on)", "crossing(followleft,near)", "crossing(followleft,on)", "crossing(leadright,near)", "crossing(leadright,on)", "crossing(followright,near)", "crossing(followright,on)", "crossing(a1,near)", "crossing(a1,on)", "crossing(a2,near)", "crossing(a2,on)", "crossing(a3,near)", "crossing(a3,on)", "crossing(vru1,near)", "crossing(vru1,on)", "crossing(vru2,near)", "crossing(vru2,on)", "crossing(vru3,near)", "crossing(vru3,on)", "inch_no(nextzone)", "inch_room(nextzone)", "keep_no", "keep_ok", "late(nextzone)", "lead_ok", "lead_slow", "off_road", "on_road", "road_hidden(nextzone)", "share(nextzone)", "unseen_ahead", "wait_turn(nextzone)", "zbusy(nextzone)", "zone_at(nextzone,none)", "zone_at(nextzone,far)", "zone_at(nextzone,near)", "zone_at(nextzone,at)", "zone_at(nextzone,in)", "zprio(nextzone,ego)", "zprio(nextzone,obj)", "zprio(nextzone,same)", "asked_go(n)", "asked_go(e)", "asked_go(s)", "asked_go(w)", "curb_dir(n)", "curb_dir(e)", "curb_dir(s)", "curb_dir(w)", "go_on", "goal_reach(goal)", "goal_reach(onward)", "leg_end(crossing)", "leg_end(road)", "leg_end(unknown)", "leg_end(over_edge)", "leg_end(no_room)", "leg_end(near)", "leg_end(lost)", "leg_end(person)", "leg_end(stop)", "leg_end(brake)", "leg_end(there)", "may_start", "no_start(crossing)", "no_start(road)", "no_start(unknown)", "no_start(over_edge)", "no_start(no_room)", "no_start(near)", "no_start(lost)", "no_start(person)", "no_start(stop)", "no_start(brake)", "no_start(there)", "open_dir(n)", "open_dir(e)", "open_dir(s)", "open_dir(w)", "pace(normal)", "pace(slow)", "pace(creep)", "pace(stand)", "place(goal)", "place(onward)", "wc_stands"};
}  // namespace fact

// ---- responder: 15 rules, 40 ground events
constexpr const char* m0_tick__status[] = {"running", "success", "failure", "idle"};
constexpr const char* m0_tick__gen[] = {"g0", "g1", "g2", "g3"};
constexpr const char* m0_obj[] = {"lead", "follower", "leadleft", "followleft", "leadright", "followright", "a1", "a2", "a3", "vru1", "vru2", "vru3"};
constexpr const char* m0_side[] = {"left", "right"};
constexpr const char* m0_constel[] = {"same_dir", "opp_dir", "xing_ego_prio", "xing_obj_prio", "xing_same_prio", "unstructured", "not_relevant"};
constexpr const char* m0_resp[] = {"none", "brake_min_correct", "brake_min", "brake_max"};
constexpr const char* m0_before[] = {"none", "long", "lat", "both"};
constexpr const char* m0_xcase[] = {"able_to_stop", "safe_long", "no_overlap", "none"};
constexpr const char* m0_zone[] = {"nextzone"};
constexpr const char* m0_zclass[] = {"none", "far", "near", "at", "in"};
constexpr const char* m0_prio[] = {"ego", "obj", "same"};
constexpr const char* m0_walk[] = {"near", "on"};
constexpr const char* m0_unst[] = {"none", "continue", "drive_away", "brake"};
constexpr const char* m0_sector[] = {"s0", "s1", "s2", "s3", "s4", "s5", "s6", "s7"};
constexpr const char* m0_zrole[] = {"here", "ahead"};
constexpr const char* m0_dir[] = {"n", "e", "s", "w"};
constexpr const char* m0_cause[] = {"person", "narrow"};
constexpr const char* m0_end[] = {"crossing", "road", "unknown", "over_edge", "no_room", "near", "lost", "person", "stop", "brake", "there"};
constexpr const char* m0_dest[] = {"goal", "onward"};
constexpr const char* m0_domain[] = {"responder", "park", "nav", "stream", "way", "planner", "wc"};
constexpr const char* m0_resource[] = {"controls"};
constexpr Type m0_types[] = {{m0_tick__status, 4}, {m0_tick__gen, 4}, {m0_obj, 12}, {m0_side, 2}, {m0_constel, 7}, {m0_resp, 4}, {m0_before, 4}, {m0_xcase, 4}, {m0_zone, 1}, {m0_zclass, 5}, {m0_prio, 3}, {m0_walk, 2}, {m0_unst, 4}, {m0_sector, 8}, {m0_zrole, 2}, {m0_dir, 4}, {m0_cause, 2}, {m0_end, 11}, {m0_dest, 2}, {m0_domain, 7}, {m0_resource, 1}};
constexpr Pred m0_preds[] = {{"away", 0, 1, 0, {0, 0, 0}, -1, false}, {"beat", 1, 1, 0, {0, 0, 0}, 0, false}, {"brakes", 2, 4, 1, {5, 0, 0}, -1, false}, {"busy", 6, 1, 0, {0, 0, 0}, -1, false}, {"changing", 7, 2, 1, {3, 0, 0}, 1, false}, {"drive_away_sector", 9, 8, 1, {13, 0, 0}, 3, false}, {"idle", 17, 1, 0, {0, 0, 0}, -1, false}, {"now", 18, 1, 0, {0, 0, 0}, -1, false}, {"resp_lat_left", 19, 4, 1, {5, 0, 0}, 11, false}, {"resp_lat_right", 23, 4, 1, {5, 0, 0}, 15, false}, {"resp_lon", 27, 4, 1, {5, 0, 0}, 19, false}, {"resp_unst", 31, 4, 1, {12, 0, 0}, 23, false}, {"tick__active", 35, 7, 1, {19, 0, 0}, -1, true}, {"tick__cancel", 42, 7, 1, {19, 0, 0}, -1, false}, {"tick__done", 49, 7, 1, {19, 0, 0}, -1, true}, {"tick__gen", 56, 28, 3, {19, 20, 1}, -1, false}, {"tick__grant", 84, 7, 2, {19, 20, 0}, -1, false}, {"tick__release", 91, 7, 2, {19, 20, 0}, -1, false}, {"tick__released", 98, 28, 3, {19, 20, 1}, -1, true}, {"tick__want", 126, 7, 2, {19, 20, 0}, -1, true}, {"unst_quiet", 133, 4, 1, {12, 0, 0}, -1, false}};
constexpr Lit m0_lits[] = {{6, kConsume, {0, 0, 0}, false}, {10, kPersist, {0, 0, 0}, false}, {2, kFixed, {0, 0, 0}, false}, {6, kConsume, {0, 0, 0}, false}, {4, kPersist, {-1, 0, 0}, false}, {8, kPersist, {0, 0, 0}, false}, {2, kFixed, {0, 0, 0}, false}, {6, kConsume, {0, 0, 0}, false}, {4, kPersist, {-2, 0, 0}, false}, {9, kPersist, {0, 0, 0}, false}, {2, kFixed, {0, 0, 0}, false}, {6, kConsume, {0, 0, 0}, false}, {11, kPersist, {-3, 0, 0}, false}, {13, kConsume, {-1, 0, 0}, false}, {0, kConsume, {0, 0, 0}, false}, {13, kConsume, {-1, 0, 0}, false}, {3, kConsume, {0, 0, 0}, false}, {6, kConsume, {0, 0, 0}, false}, {13, kConsume, {-1, 0, 0}, false}, {17, kConsume, {-1, 0, 0}, false}, {15, kPersist, {-1, 0, 1}, false}, {7, kConsume, {0, 0, 0}, true}, {3, kPersist, {0, 0, 0}, false}, {16, kPersist, {-1, -1, 0}, false}, {10, kPersist, {0, 0, 0}, false}, {2, kFixed, {0, 0, 0}, false}, {7, kConsume, {0, 0, 0}, true}, {3, kPersist, {0, 0, 0}, false}, {16, kPersist, {-1, -1, 0}, false}, {4, kPersist, {-1, 0, 0}, false}, {8, kPersist, {0, 0, 0}, false}, {2, kFixed, {0, 0, 0}, false}, {7, kConsume, {0, 0, 0}, true}, {3, kPersist, {0, 0, 0}, false}, {16, kPersist, {-1, -1, 0}, false}, {4, kPersist, {-2, 0, 0}, false}, {9, kPersist, {0, 0, 0}, false}, {2, kFixed, {0, 0, 0}, false}, {7, kConsume, {0, 0, 0}, true}, {0, kPersist, {0, 0, 0}, false}, {16, kPersist, {-1, -1, 0}, false}, {11, kPersist, {-3, 0, 0}, false}, {5, kPersist, {0, 0, 0}, false}, {0, kConsume, {0, 0, 0}, false}, {11, kPersist, {0, 0, 0}, false}, {20, kFixed, {0, 0, 0}, false}, {3, kConsume, {0, 0, 0}, false}, {10, kPersist, {-1, 0, 0}, false}, {8, kPersist, {-1, 0, 0}, false}, {9, kPersist, {-1, 0, 0}, false}, {1, kConsume, {0, 0, 0}, true}, {10, kPersist, {0, 0, 0}, false}, {2, kFixed, {0, 0, 0}, false}};
constexpr Out m0_outs[] = {{3, {0, 0, 0}, kNoPort}, {12, {-1, 0, 0}, kActive}, {19, {-1, -1, 0}, kWant}, {3, {0, 0, 0}, kNoPort}, {12, {-1, 0, 0}, kActive}, {19, {-1, -1, 0}, kWant}, {3, {0, 0, 0}, kNoPort}, {12, {-1, 0, 0}, kActive}, {19, {-1, -1, 0}, kWant}, {0, {0, 0, 0}, kNoPort}, {12, {-1, 0, 0}, kActive}, {19, {-1, -1, 0}, kWant}, {6, {0, 0, 0}, kNoPort}, {6, {0, 0, 0}, kNoPort}, {6, {0, 0, 0}, kNoPort}, {18, {-1, 0, 1}, kReleased}, {6, {0, 0, 0}, kNoPort}, {14, {-1, 0, 0}, kDone}, {17, {-1, -1, 0}, kNoPort}, {6, {0, 0, 0}, kNoPort}, {14, {-1, 0, 0}, kDone}, {17, {-1, -1, 0}, kNoPort}};
constexpr Apart m0_apart[] = {{0, 0}};
constexpr Rule m0_rules[] = {
    {"guard", "A response is due ({R}): I take the controls.", "R", 1.0, 0, 3, 0, 3, 0, 0, 0, 1, -1, false, {5, 0, 0, 0, 0, 0, 0, 0, 0, 0}},
    {"guard_left", "My lane change to the left is no longer safe: I take the controls.", "R", 1.0, 3, 4, 3, 3, 0, 0, 0, 1, -1, false, {5, 0, 0, 0, 0, 0, 0, 0, 0, 0}},
    {"guard_right", "My lane change to the right is no longer safe: I take the controls.", "R", 1.0, 7, 4, 6, 3, 0, 0, 0, 1, -1, false, {5, 0, 0, 0, 0, 0, 0, 0, 0, 0}},
    {"guard_away", "People too close and both of us standing: I take the controls to drive away.", "", 1.0, 11, 2, 9, 3, 0, 0, 0, 0, -1, false, {0, 0, 0, 0, 0, 0, 0, 0, 0, 0}},
    {"cancel_away", "Stopped: I drop my goal.", "", 1.0, 13, 2, 12, 1, 0, 0, 0, 0, -1, false, {0, 0, 0, 0, 0, 0, 0, 0, 0, 0}},
    {"cancel", "Stopped: I drop my goal.", "", 1.0, 15, 2, 13, 1, 0, 0, 0, 0, -1, false, {0, 0, 0, 0, 0, 0, 0, 0, 0, 0}},
    {"cancel_none", "Stopped as I finished: nothing left to drop.", "", 1.0, 17, 2, 14, 1, 0, 0, 0, 0, -1, false, {0, 0, 0, 0, 0, 0, 0, 0, 0, 0}},
    {"released", "I gave {R} back: I say which grant.", "R,G", 1.0, 19, 2, 15, 1, 0, 0, 0, 2, -1, false, {20, 1, 0, 0, 0, 0, 0, 0, 0, 0}},
    {"brake_lon", "I brake: the proper response, {R}.", "R", 1.0, 21, 5, 16, 0, 0, 0, 0, 1, -1, false, {5, 0, 0, 0, 0, 0, 0, 0, 0, 0}},
    {"stop_lat_left", "I stop moving left: the lateral response.", "R", 1.0, 26, 6, 16, 0, 0, 0, 0, 1, -1, false, {5, 0, 0, 0, 0, 0, 0, 0, 0, 0}},
    {"stop_lat_right", "I stop moving right: the lateral response.", "R", 1.0, 32, 6, 16, 0, 0, 0, 0, 1, -1, false, {5, 0, 0, 0, 0, 0, 0, 0, 0, 0}},
    {"drive_away", "I drive away from them, toward {S}.", "S", 1.0, 38, 5, 16, 0, 0, 0, 0, 1, -1, false, {13, 0, 0, 0, 0, 0, 0, 0, 0, 0}},
    {"away_done", "The free space asks nothing of me again: the plan has the controls again.", "R", 1.0, 43, 3, 16, 3, 0, 0, 0, 1, -1, false, {12, 0, 0, 0, 0, 0, 0, 0, 0, 0}},
    {"stand_down", "Nothing asks a response: the plan has the controls again.", "", 1.0, 46, 4, 19, 3, 0, 0, 0, 0, -1, false, {0, 0, 0, 0, 0, 0, 0, 0, 0, 0}},
    {"hold_now", "A response is due ({R}): nothing moves, whoever has the controls.", "R", 1.0, 50, 3, 22, 0, 0, 0, 0, 1, -1, false, {5, 0, 0, 0, 0, 0, 0, 0, 0, 0}}};
constexpr uint16_t m0_rank[] = {1, 2, 6, 5, 4, 3, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16, 17, 18, 19, 23, 22, 21, 20, 27, 26, 25, 24, 31, 30, 29, 28, 35, 33, 34, 32, 39, 37, 36, 40, 41, 38, 42, 46, 44, 43, 47, 48, 45, 49, 53, 51, 50, 54, 55, 52, 56, 69, 70, 71, 72, 61, 62, 63, 64, 57, 58, 59, 60, 73, 74, 75, 76, 77, 78, 79, 80, 65, 66, 67, 68, 81, 82, 83, 84, 88, 86, 85, 89, 90, 87, 91, 95, 93, 92, 96, 97, 94, 98, 111, 112, 113, 114, 103, 104, 105, 106, 99, 100, 101, 102, 115, 116, 117, 118, 119, 120, 121, 122, 107, 108, 109, 110, 123, 124, 125, 126, 130, 128, 127, 131, 132, 129, 133, 137, 135, 136, 134};
constexpr Start m0_starts[] = {{3, 1}, {4, 1}, {5, 1}, {17, 1}, {56, 1}, {133, 1}, {134, 1}};
// ---- park: 43 rules, 1476 ground events
constexpr const char* m1_spot[] = {"touched", "ahead", "left", "right"};
constexpr const char* m1_stand[] = {"nose", "back", "side", "any"};
constexpr const char* m1_room[] = {"roomy", "tight", "none"};
constexpr const char* m1_rest[] = {"done", "aside", "askew", "along"};
constexpr const char* m1_why[] = {"person", "unsure"};
constexpr const char* m1_tries[] = {"t3", "t2", "t1", "t0"};
constexpr const char* m1_tick__status[] = {"running", "success", "failure", "idle"};
constexpr const char* m1_tick__gen[] = {"g0", "g1", "g2", "g3"};
constexpr const char* m1_obj[] = {"lead", "follower", "leadleft", "followleft", "leadright", "followright", "a1", "a2", "a3", "vru1", "vru2", "vru3"};
constexpr const char* m1_side[] = {"left", "right"};
constexpr const char* m1_constel[] = {"same_dir", "opp_dir", "xing_ego_prio", "xing_obj_prio", "xing_same_prio", "unstructured", "not_relevant"};
constexpr const char* m1_resp[] = {"none", "brake_min_correct", "brake_min", "brake_max"};
constexpr const char* m1_before[] = {"none", "long", "lat", "both"};
constexpr const char* m1_xcase[] = {"able_to_stop", "safe_long", "no_overlap", "none"};
constexpr const char* m1_zone[] = {"nextzone"};
constexpr const char* m1_zclass[] = {"none", "far", "near", "at", "in"};
constexpr const char* m1_prio[] = {"ego", "obj", "same"};
constexpr const char* m1_walk[] = {"near", "on"};
constexpr const char* m1_unst[] = {"none", "continue", "drive_away", "brake"};
constexpr const char* m1_sector[] = {"s0", "s1", "s2", "s3", "s4", "s5", "s6", "s7"};
constexpr const char* m1_zrole[] = {"here", "ahead"};
constexpr const char* m1_dir[] = {"n", "e", "s", "w"};
constexpr const char* m1_cause[] = {"person", "narrow"};
constexpr const char* m1_end[] = {"crossing", "road", "unknown", "over_edge", "no_room", "near", "lost", "person", "stop", "brake", "there"};
constexpr const char* m1_dest[] = {"goal", "onward"};
constexpr const char* m1_domain[] = {"responder", "park", "nav", "stream", "way", "planner", "wc"};
constexpr const char* m1_resource[] = {"controls"};
constexpr Type m1_types[] = {{m1_spot, 4}, {m1_stand, 4}, {m1_room, 3}, {m1_rest, 4}, {m1_why, 2}, {m1_tries, 4}, {m1_tick__status, 4}, {m1_tick__gen, 4}, {m1_obj, 12}, {m1_side, 2}, {m1_constel, 7}, {m1_resp, 4}, {m1_before, 4}, {m1_xcase, 4}, {m1_zone, 1}, {m1_zclass, 5}, {m1_prio, 3}, {m1_walk, 2}, {m1_unst, 4}, {m1_sector, 8}, {m1_zrole, 2}, {m1_dir, 4}, {m1_cause, 2}, {m1_end, 11}, {m1_dest, 2}, {m1_domain, 7}, {m1_resource, 1}};
constexpr Pred m1_preds[] = {{"agree", 0, 1, 0, {0, 0, 0}, 27, false}, {"agreed", 1, 16, 2, {0, 1, 0}, -1, false}, {"better", 17, 9, 2, {2, 2, 0}, -1, false}, {"clear", 26, 1, 0, {0, 0, 0}, 28, false}, {"differ", 27, 4, 2, {4, 4, 0}, -1, false}, {"fits", 31, 12, 2, {1, 2, 0}, 29, false}, {"free_hands", 43, 1, 0, {0, 0, 0}, -1, false}, {"hands", 44, 1, 0, {0, 0, 0}, -1, false}, {"idle", 45, 1, 0, {0, 0, 0}, -1, false}, {"last", 46, 4, 1, {5, 0, 0}, -1, false}, {"left", 50, 4, 1, {5, 0, 0}, -1, false}, {"less", 54, 16, 2, {5, 5, 0}, -1, false}, {"looks", 70, 16, 2, {0, 1, 0}, -1, false}, {"never_mind", 86, 1, 0, {0, 0, 0}, 41, false}, {"no_worse", 87, 9, 2, {2, 2, 0}, -1, false}, {"now", 96, 1, 0, {0, 0, 0}, -1, false}, {"offers", 97, 16, 2, {0, 1, 0}, -1, false}, {"other", 113, 16, 2, {1, 1, 0}, -1, false}, {"park_at", 129, 16, 2, {0, 1, 0}, 42, false}, {"parks", 145, 16, 2, {0, 1, 0}, -1, false}, {"person_drives", 161, 1, 0, {0, 0, 0}, 58, false}, {"rest", 162, 4, 1, {3, 0, 0}, 59, false}, {"seen", 166, 4, 1, {0, 0, 0}, 63, false}, {"some", 170, 3, 1, {2, 0, 0}, -1, false}, {"stands", 173, 1, 0, {0, 0, 0}, 67, false}, {"stop_now", 174, 1, 0, {0, 0, 0}, 68, false}, {"tick__active", 175, 7, 1, {25, 0, 0}, -1, true}, {"tick__cancel", 182, 7, 1, {25, 0, 0}, -1, false}, {"tick__done", 189, 7, 1, {25, 0, 0}, -1, true}, {"tick__gen", 196, 28, 3, {25, 26, 7}, -1, false}, {"tick__grant", 224, 7, 2, {25, 26, 0}, -1, false}, {"tick__release", 231, 7, 2, {25, 26, 0}, -1, false}, {"tick__released", 238, 28, 3, {25, 26, 7}, -1, true}, {"tick__want", 266, 7, 2, {25, 26, 0}, -1, true}, {"unclear", 273, 2, 1, {4, 0, 0}, 69, false}, {"unseen", 275, 4, 1, {0, 0, 0}, 71, false}, {"unstopped", 279, 1, 0, {0, 0, 0}, 75, false}, {"waited", 280, 1, 0, {0, 0, 0}, 76, false}, {"waits", 281, 32, 3, {0, 1, 4}, -1, false}};
constexpr Lit m1_lits[] = {{8, kConsume, {0, 0, 0}, false}, {18, kConsume, {0, 1, 0}, true}, {18, kConsume, {0, 1, 0}, true}, {16, kConsume, {2, 3, 0}, false}, {18, kConsume, {0, 1, 0}, true}, {19, kPersist, {2, 3, 0}, false}, {35, kPersist, {0, 0, 0}, false}, {12, kConsume, {0, 1, 0}, false}, {12, kConsume, {0, -4, 0}, false}, {22, kPersist, {0, 0, 0}, false}, {5, kPersist, {1, 3, 0}, false}, {5, kPersist, {2, 4, 0}, false}, {17, kFixed, {1, 2, 0}, false}, {14, kFixed, {3, 4, 0}, false}, {12, kConsume, {0, -4, 0}, false}, {22, kPersist, {0, 0, 0}, false}, {5, kPersist, {1, 3, 0}, false}, {5, kPersist, {2, 4, 0}, false}, {17, kFixed, {1, 2, 0}, false}, {2, kFixed, {4, 3, 0}, false}, {5, kPersist, {-1, -3, 0}, false}, {5, kPersist, {-2, -3, 0}, false}, {5, kPersist, {-3, 1, 0}, false}, {23, kFixed, {1, 0, 0}, false}, {12, kConsume, {0, -4, 0}, false}, {22, kPersist, {0, 0, 0}, false}, {5, kPersist, {-1, -3, 0}, false}, {5, kPersist, {-2, -3, 0}, false}, {5, kPersist, {-3, -3, 0}, false}, {12, kConsume, {0, -4, 0}, false}, {22, kPersist, {0, 0, 0}, false}, {22, kPersist, {0, 0, 0}, false}, {12, kConsume, {0, 1, 0}, false}, {5, kPersist, {1, -1, 0}, false}, {22, kPersist, {0, 0, 0}, false}, {12, kConsume, {0, 1, 0}, false}, {5, kPersist, {1, -2, 0}, false}, {22, kPersist, {0, 0, 0}, false}, {12, kConsume, {0, 1, 0}, false}, {5, kPersist, {1, -3, 0}, false}, {13, kConsume, {0, 0, 0}, true}, {16, kConsume, {0, 1, 0}, false}, {0, kConsume, {0, 0, 0}, true}, {16, kConsume, {0, 1, 0}, false}, {0, kConsume, {0, 0, 0}, true}, {8, kPersist, {0, 0, 0}, false}, {3, kPersist, {0, 0, 0}, false}, {1, kConsume, {0, 1, 0}, false}, {34, kPersist, {2, 0, 0}, false}, {1, kConsume, {0, 1, 0}, false}, {34, kPersist, {3, 0, 0}, false}, {38, kConsume, {0, 1, 2}, false}, {4, kFixed, {2, 3, 0}, false}, {3, kPersist, {0, 0, 0}, false}, {38, kConsume, {0, 1, 2}, false}, {37, kPersist, {0, 0, 0}, false}, {38, kConsume, {0, 1, 2}, false}, {24, kConsume, {0, 0, 0}, true}, {21, kConsume, {-2, 0, 0}, true}, {3, kPersist, {0, 0, 0}, false}, {10, kConsume, {2, 0, 0}, false}, {19, kPersist, {0, 1, 0}, false}, {11, kFixed, {2, 3, 0}, false}, {24, kConsume, {0, 0, 0}, true}, {21, kConsume, {-3, 0, 0}, true}, {3, kPersist, {0, 0, 0}, false}, {10, kConsume, {2, 0, 0}, false}, {19, kPersist, {0, 1, 0}, false}, {11, kFixed, {2, 3, 0}, false}, {24, kConsume, {0, 0, 0}, true}, {21, kConsume, {-4, 0, 0}, true}, {3, kPersist, {0, 0, 0}, false}, {10, kConsume, {2, 0, 0}, false}, {19, kPersist, {0, 1, 0}, false}, {11, kFixed, {2, 3, 0}, false}, {24, kConsume, {0, 0, 0}, true}, {21, kConsume, {-1, 0, 0}, true}, {10, kConsume, {2, 0, 0}, false}, {19, kConsume, {0, 1, 0}, false}, {24, kConsume, {0, 0, 0}, true}, {21, kConsume, {2, 0, 0}, true}, {10, kConsume, {3, 0, 0}, false}, {9, kFixed, {3, 0, 0}, false}, {19, kConsume, {0, 1, 0}, false}, {25, kConsume, {0, 0, 0}, true}, {10, kConsume, {2, 0, 0}, false}, {19, kConsume, {0, 1, 0}, false}, {25, kConsume, {0, 0, 0}, true}, {1, kConsume, {0, 1, 0}, false}, {25, kConsume, {0, 0, 0}, true}, {38, kConsume, {0, 1, 2}, false}, {25, kConsume, {0, 0, 0}, true}, {16, kConsume, {0, 1, 0}, false}, {20, kPersist, {0, 0, 0}, false}, {10, kConsume, {2, 0, 0}, false}, {19, kConsume, {0, 1, 0}, false}, {20, kPersist, {0, 0, 0}, false}, {1, kConsume, {0, 1, 0}, false}, {20, kPersist, {0, 0, 0}, false}, {38, kConsume, {0, 1, 2}, false}, {6, kConsume, {0, 0, 0}, false}, {36, kPersist, {0, 0, 0}, false}, {12, kPersist, {0, 1, 0}, false}, {6, kConsume, {0, 0, 0}, false}, {36, kPersist, {0, 0, 0}, false}, {16, kPersist, {0, 1, 0}, false}, {6, kConsume, {0, 0, 0}, false}, {36, kPersist, {0, 0, 0}, false}, {19, kPersist, {0, 1, 0}, false}, {7, kConsume, {0, 0, 0}, false}, {8, kPersist, {0, 0, 0}, false}, {36, kPersist, {0, 0, 0}, false}, {15, kConsume, {0, 0, 0}, true}, {12, kPersist, {0, 1, 0}, false}, {15, kConsume, {0, 0, 0}, true}, {16, kPersist, {0, 1, 0}, false}, {15, kConsume, {0, 0, 0}, true}, {1, kPersist, {0, 1, 0}, false}, {15, kConsume, {0, 0, 0}, true}, {38, kPersist, {0, 1, 2}, false}, {15, kConsume, {0, 0, 0}, true}, {30, kPersist, {-2, -1, 0}, false}, {19, kPersist, {0, 1, 0}, false}, {27, kConsume, {-2, 0, 0}, false}, {7, kConsume, {0, 0, 0}, false}, {27, kConsume, {-2, 0, 0}, false}, {6, kPersist, {0, 0, 0}, false}, {31, kConsume, {-2, 0, 0}, false}, {29, kPersist, {-2, 0, 1}, false}};
constexpr Out m1_outs[] = {{12, {0, 1, 0}, kNoPort}, {12, {0, 1, 0}, kNoPort}, {8, {0, 0, 0}, kNoPort}, {12, {0, 1, 0}, kNoPort}, {12, {0, 2, 0}, kNoPort}, {12, {0, -3, 0}, kNoPort}, {8, {0, 0, 0}, kNoPort}, {16, {0, 1, 0}, kNoPort}, {16, {0, 1, 0}, kNoPort}, {8, {0, 0, 0}, kNoPort}, {8, {0, 0, 0}, kNoPort}, {1, {0, 1, 0}, kNoPort}, {19, {0, 1, 0}, kNoPort}, {10, {-1, 0, 0}, kNoPort}, {38, {0, 1, 2}, kNoPort}, {38, {0, 1, 3}, kNoPort}, {19, {0, 1, 0}, kNoPort}, {10, {-1, 0, 0}, kNoPort}, {16, {0, 1, 0}, kNoPort}, {10, {3, 0, 0}, kNoPort}, {10, {3, 0, 0}, kNoPort}, {10, {3, 0, 0}, kNoPort}, {8, {0, 0, 0}, kNoPort}, {8, {0, 0, 0}, kNoPort}, {8, {0, 0, 0}, kNoPort}, {8, {0, 0, 0}, kNoPort}, {8, {0, 0, 0}, kNoPort}, {8, {0, 0, 0}, kNoPort}, {8, {0, 0, 0}, kNoPort}, {8, {0, 0, 0}, kNoPort}, {8, {0, 0, 0}, kNoPort}, {7, {0, 0, 0}, kNoPort}, {26, {-2, 0, 0}, kActive}, {33, {-2, -1, 0}, kWant}, {7, {0, 0, 0}, kNoPort}, {26, {-2, 0, 0}, kActive}, {33, {-2, -1, 0}, kWant}, {7, {0, 0, 0}, kNoPort}, {26, {-2, 0, 0}, kActive}, {33, {-2, -1, 0}, kWant}, {6, {0, 0, 0}, kNoPort}, {28, {-2, 0, 0}, kDone}, {31, {-2, -1, 0}, kNoPort}, {6, {0, 0, 0}, kNoPort}, {32, {-2, 0, 1}, kReleased}};
constexpr Apart m1_apart[] = {{0, 0}};
constexpr Rule m1_rules[] = {
    {"look", "I look whether I can stand there.", "S,W", 1.0, 0, 2, 0, 1, 0, 0, 0, 2, -1, false, {0, 1, 0, 0, 0, 0, 0, 0, 0, 0}},
    {"look_again", "I look at the other place instead.", "S,W,T,V", 1.0, 2, 2, 1, 1, 0, 0, 0, 4, -1, false, {0, 1, 0, 1, 0, 0, 0, 0, 0, 0}},
    {"busy", "I am parking already. Say stop first.", "S,W,T,V", 1.0, 4, 2, 2, 0, 0, 0, 0, 4, -1, false, {0, 1, 0, 1, 0, 0, 0, 0, 0, 0}},
    {"no_place", "I see no place there.", "S,W", 1.0, 6, 2, 2, 1, 0, 0, 0, 2, -1, false, {0, 1, 0, 0, 0, 0, 0, 0, 0, 0}},
    {"choose_first", "Either would do: I take {W}.", "S,W,V,A,B", 1.0, 8, 6, 3, 1, 0, 0, 0, 5, -1, false, {0, 1, 1, 2, 2, 0, 0, 0, 0, 0}},
    {"choose_second", "Only {V} fits well: I take that.", "S,W,V,A,B", 1.0, 14, 6, 4, 1, 0, 0, 0, 5, -1, false, {0, 1, 1, 2, 2, 0, 0, 0, 0, 0}},
    {"choose_side", "Only along the wall fits: I take that.", "S,A", 1.0, 20, 6, 5, 1, 0, 0, 0, 2, -1, false, {0, 2, 0, 0, 0, 0, 0, 0, 0, 0}},
    {"refuse_any", "I do not fit in there, whichever way.", "S", 1.0, 26, 5, 6, 1, 0, 0, 0, 1, -1, false, {0, 0, 0, 0, 0, 0, 0, 0, 0, 0}},
    {"offer", "I can park there, {W}. Shall I?", "S,W", 1.0, 31, 3, 7, 1, 0, 0, 0, 2, -1, false, {0, 1, 0, 0, 0, 0, 0, 0, 0, 0}},
    {"offer_tight", "It is tight there, {W}. Shall I?", "S,W", 1.0, 34, 3, 8, 1, 0, 0, 0, 2, -1, false, {0, 1, 0, 0, 0, 0, 0, 0, 0, 0}},
    {"refuse", "I do not fit in there.", "S,W", 1.0, 37, 3, 9, 1, 0, 0, 0, 2, -1, false, {0, 1, 0, 0, 0, 0, 0, 0, 0, 0}},
    {"leave_it", "All right, I stay here.", "T,V", 1.0, 40, 2, 10, 1, 0, 0, 0, 2, -1, false, {0, 1, 0, 0, 0, 0, 0, 0, 0, 0}},
    {"hear_yes", "You said yes.", "S,W", 1.0, 42, 2, 11, 1, 0, 0, 0, 2, -1, false, {0, 1, 0, 0, 0, 0, 0, 0, 0, 0}},
    {"no_question", "There is nothing to agree to: I do nothing.", "", 1.0, 44, 2, 12, 0, 0, 0, 0, 0, -1, false, {0, 0, 0, 0, 0, 0, 0, 0, 0, 0}},
    {"park", "I park, {W}.", "S,W", 1.0, 46, 2, 12, 2, 0, 0, 0, 2, -1, false, {0, 1, 0, 0, 0, 0, 0, 0, 0, 0}},
    {"wait", "I wait: {Y}.", "S,W,Y", 1.0, 48, 2, 14, 1, 0, 0, 0, 3, -1, false, {0, 1, 4, 0, 0, 0, 0, 0, 0, 0}},
    {"wait_on", "I still wait, now for another reason: {Z}.", "S,W,Y,Z", 1.0, 50, 3, 15, 1, 0, 0, 0, 4, -1, false, {0, 1, 4, 4, 0, 0, 0, 0, 0, 0}},
    {"park_now", "It is free now: I park, {W}.", "S,W,Y", 1.0, 53, 2, 16, 2, 0, 0, 0, 3, -1, false, {0, 1, 4, 0, 0, 0, 0, 0, 0, 0}},
    {"too_long", "I have waited too long. Shall I still park, {W}?", "S,W,Y", 1.0, 55, 2, 18, 1, 0, 0, 0, 3, -1, false, {0, 1, 4, 0, 0, 0, 0, 0, 0, 0}},
    {"shift", "I stand a little beside it: I shift over.", "S,W,N,M", 1.0, 57, 6, 19, 1, 0, 0, 0, 4, -1, false, {0, 1, 5, 5, 0, 0, 0, 0, 0, 0}},
    {"straighten", "I stand askew: I straighten up.", "S,W,N,M", 1.0, 63, 6, 20, 1, 0, 0, 0, 4, -1, false, {0, 1, 5, 5, 0, 0, 0, 0, 0, 0}},
    {"roll", "I am a little too short or too far: I roll there.", "S,W,N,M", 1.0, 69, 6, 21, 1, 0, 0, 0, 4, -1, false, {0, 1, 5, 5, 0, 0, 0, 0, 0, 0}},
    {"parked", "I am parked. The brake is on.", "S,W,N", 1.0, 75, 4, 22, 1, 0, 0, 0, 3, -1, false, {0, 1, 5, 0, 0, 0, 0, 0, 0, 0}},
    {"enough", "I stand still a little {R}, and do not get it better. The brake is on.", "S,W,R,N", 1.0, 79, 5, 23, 1, 0, 0, 0, 4, -1, false, {0, 1, 3, 5, 0, 0, 0, 0, 0, 0}},
    {"stop_parking", "You said stop: I stand.", "S,W,N", 1.0, 84, 3, 24, 1, 0, 0, 0, 3, -1, false, {0, 1, 5, 0, 0, 0, 0, 0, 0, 0}},
    {"stop_before", "You said stop: I do not begin.", "S,W", 1.0, 87, 2, 25, 1, 0, 0, 0, 2, -1, false, {0, 1, 0, 0, 0, 0, 0, 0, 0, 0}},
    {"stop_waiting", "You said stop: I do not wait for it any more.", "S,W,Y", 1.0, 89, 2, 26, 1, 0, 0, 0, 3, -1, false, {0, 1, 4, 0, 0, 0, 0, 0, 0, 0}},
    {"stop_asking", "You said stop: I stay here.", "S,W", 1.0, 91, 2, 27, 1, 0, 0, 0, 2, -1, false, {0, 1, 0, 0, 0, 0, 0, 0, 0, 0}},
    {"taken_over", "A person drives: I am out of it.", "S,W,N", 1.0, 93, 3, 28, 1, 0, 0, 0, 3, -1, false, {0, 1, 5, 0, 0, 0, 0, 0, 0, 0}},
    {"taken_before", "A person drives: I do not begin.", "S,W", 1.0, 96, 2, 29, 1, 0, 0, 0, 2, -1, false, {0, 1, 0, 0, 0, 0, 0, 0, 0, 0}},
    {"taken_waiting", "A person drives: I do not wait for it any more.", "S,W,Y", 1.0, 98, 2, 30, 1, 0, 0, 0, 3, -1, false, {0, 1, 4, 0, 0, 0, 0, 0, 0, 0}},
    {"take_hold", "I look at a place: I ask for the controls.", "S,W", 1.0, 100, 3, 31, 3, 0, 0, 0, 2, -1, false, {0, 1, 0, 0, 0, 0, 0, 0, 0, 0}},
    {"take_asking", "I have asked you already: I ask for the controls.", "S,W", 1.0, 103, 3, 34, 3, 0, 0, 0, 2, -1, false, {0, 1, 0, 0, 0, 0, 0, 0, 0, 0}},
    {"take_parking", "I park already: I ask for the controls.", "S,W", 1.0, 106, 3, 37, 3, 0, 0, 0, 2, -1, false, {0, 1, 0, 0, 0, 0, 0, 0, 0, 0}},
    {"let_go", "I am done with it: I give the controls back.", "", 1.0, 109, 3, 40, 3, 0, 0, 0, 0, -1, false, {0, 0, 0, 0, 0, 0, 0, 0, 0, 0}},
    {"stand_looking", "I stand while I look.", "S,W", 1.0, 112, 2, 43, 0, 0, 0, 0, 2, -1, false, {0, 1, 0, 0, 0, 0, 0, 0, 0, 0}},
    {"stand_asking", "I stand until you answer.", "S,W", 1.0, 114, 2, 43, 0, 0, 0, 0, 2, -1, false, {0, 1, 0, 0, 0, 0, 0, 0, 0, 0}},
    {"stand_agreed", "I stand before I begin.", "S,W", 1.0, 116, 2, 43, 0, 0, 0, 0, 2, -1, false, {0, 1, 0, 0, 0, 0, 0, 0, 0, 0}},
    {"stand_waiting", "I stand and wait: {Y}.", "S,W,Y", 1.0, 118, 2, 43, 0, 0, 0, 0, 3, -1, false, {0, 1, 4, 0, 0, 0, 0, 0, 0, 0}},
    {"piece", "I drive the piece, {W}.", "S,W", 1.0, 120, 3, 43, 0, 0, 0, 0, 2, -1, false, {0, 1, 0, 0, 0, 0, 0, 0, 0, 0}},
    {"cancel_held", "Stopped: the controls are not mine any more. The base hears the person's stop itself.", "", 1.0, 123, 2, 43, 1, 0, 0, 0, 0, -1, false, {0, 0, 0, 0, 0, 0, 0, 0, 0, 0}},
    {"cancel_none", "Stopped as I finished.", "", 1.0, 125, 2, 44, 0, 0, 0, 0, 0, -1, false, {0, 0, 0, 0, 0, 0, 0, 0, 0, 0}},
    {"released", "I gave {R} back: I say which grant.", "R,G", 1.0, 127, 2, 44, 1, 0, 0, 0, 2, -1, false, {26, 7, 0, 0, 0, 0, 0, 0, 0, 0}}};
constexpr uint16_t m1_rank[] = {1, 16, 15, 17, 14, 4, 3, 5, 2, 8, 7, 9, 6, 12, 11, 13, 10, 22, 23, 21, 25, 26, 24, 19, 20, 18, 27, 28, 29, 30, 31, 39, 40, 38, 36, 37, 35, 42, 43, 41, 33, 34, 32, 44, 45, 46, 50, 49, 48, 47, 54, 53, 52, 51, 70, 69, 68, 67, 66, 65, 64, 63, 62, 61, 60, 59, 58, 57, 56, 55, 85, 84, 86, 83, 73, 72, 74, 71, 77, 76, 78, 75, 81, 80, 82, 79, 87, 92, 93, 91, 95, 96, 94, 89, 90, 88, 97, 112, 111, 113, 110, 100, 99, 101, 98, 104, 103, 105, 102, 108, 107, 109, 106, 124, 123, 125, 122, 120, 119, 121, 118, 128, 127, 129, 126, 116, 115, 117, 114, 144, 143, 145, 142, 132, 131, 133, 130, 136, 135, 137, 134, 140, 139, 141, 138, 160, 159, 161, 158, 148, 147, 149, 146, 152, 151, 153, 150, 156, 155, 157, 154, 162, 166, 164, 165, 163, 170, 167, 168, 169, 172, 173, 171, 174, 175, 179, 177, 176, 180, 181, 178, 182, 186, 184, 183, 187, 188, 185, 189, 193, 191, 190, 194, 195, 192, 196, 209, 210, 211, 212, 201, 202, 203, 204, 197, 198, 199, 200, 213, 214, 215, 216, 217, 218, 219, 220, 205, 206, 207, 208, 221, 222, 223, 224, 228, 226, 225, 229, 230, 227, 231, 235, 233, 232, 236, 237, 234, 238, 251, 252, 253, 254, 243, 244, 245, 246, 239, 240, 241, 242, 255, 256, 257, 258, 259, 260, 261, 262, 247, 248, 249, 250, 263, 264, 265, 266, 270, 268, 267, 271, 272, 269, 273, 274, 275, 279, 276, 277, 278, 280, 281, 310, 311, 308, 309, 312, 313, 306, 307, 286, 287, 284, 285, 288, 289, 282, 283, 294, 295, 292, 293, 296, 297, 290, 291, 302, 303, 300, 301, 304, 305, 298, 299};
constexpr Start m1_starts[] = {{18, 1}, {19, 1}, {22, 1}, {28, 1}, {29, 1}, {43, 1}, {45, 1}, {49, 1}, {55, 1}, {60, 1}, {65, 1}, {87, 1}, {88, 1}, {89, 1}, {91, 1}, {92, 1}, {117, 1}, {170, 1}, {171, 1}, {200, 1}};
// ---- nav: 25 rules, 60 ground events
constexpr const char* m2_tick__status[] = {"running", "success", "failure", "idle"};
constexpr const char* m2_tick__gen[] = {"g0", "g1", "g2", "g3"};
constexpr const char* m2_obj[] = {"lead", "follower", "leadleft", "followleft", "leadright", "followright", "a1", "a2", "a3", "vru1", "vru2", "vru3"};
constexpr const char* m2_side[] = {"left", "right"};
constexpr const char* m2_constel[] = {"same_dir", "opp_dir", "xing_ego_prio", "xing_obj_prio", "xing_same_prio", "unstructured", "not_relevant"};
constexpr const char* m2_resp[] = {"none", "brake_min_correct", "brake_min", "brake_max"};
constexpr const char* m2_before[] = {"none", "long", "lat", "both"};
constexpr const char* m2_xcase[] = {"able_to_stop", "safe_long", "no_overlap", "none"};
constexpr const char* m2_zone[] = {"nextzone"};
constexpr const char* m2_zclass[] = {"none", "far", "near", "at", "in"};
constexpr const char* m2_prio[] = {"ego", "obj", "same"};
constexpr const char* m2_walk[] = {"near", "on"};
constexpr const char* m2_unst[] = {"none", "continue", "drive_away", "brake"};
constexpr const char* m2_sector[] = {"s0", "s1", "s2", "s3", "s4", "s5", "s6", "s7"};
constexpr const char* m2_zrole[] = {"here", "ahead"};
constexpr const char* m2_dir[] = {"n", "e", "s", "w"};
constexpr const char* m2_cause[] = {"person", "narrow"};
constexpr const char* m2_end[] = {"crossing", "road", "unknown", "over_edge", "no_room", "near", "lost", "person", "stop", "brake", "there"};
constexpr const char* m2_dest[] = {"goal", "onward"};
constexpr const char* m2_domain[] = {"responder", "park", "nav", "stream", "way", "planner", "wc"};
constexpr const char* m2_resource[] = {"controls"};
constexpr const char* m2_mkind[] = {"road", "object", "person"};
constexpr const char* m2_band[] = {"ok", "close", "too_close", "critical"};
constexpr Type m2_types[] = {{m2_tick__status, 4}, {m2_tick__gen, 4}, {m2_obj, 12}, {m2_side, 2}, {m2_constel, 7}, {m2_resp, 4}, {m2_before, 4}, {m2_xcase, 4}, {m2_zone, 1}, {m2_zclass, 5}, {m2_prio, 3}, {m2_walk, 2}, {m2_unst, 4}, {m2_sector, 8}, {m2_zrole, 2}, {m2_dir, 4}, {m2_cause, 2}, {m2_end, 11}, {m2_dest, 2}, {m2_domain, 7}, {m2_resource, 1}, {m2_mkind, 3}, {m2_band, 4}};
constexpr Pred m2_preds[] = {{"beat", 0, 1, 0, {0, 0, 0}, 0, false}, {"blocked", 1, 2, 1, {14, 0, 0}, 77, false}, {"blocked_by", 3, 12, 1, {2, 0, 0}, 79, false}, {"detouring", 15, 1, 0, {0, 0, 0}, -1, false}, {"group_ahead", 16, 1, 0, {0, 0, 0}, 91, false}, {"group_in", 17, 2, 1, {14, 0, 0}, 92, false}, {"holding", 19, 1, 0, {0, 0, 0}, -1, false}, {"idle", 20, 1, 0, {0, 0, 0}, -1, false}, {"left", 21, 1, 0, {0, 0, 0}, -1, false}, {"margin", 22, 24, 3, {3, 21, 22}, 94, false}, {"now", 46, 1, 0, {0, 0, 0}, -1, false}, {"path_open", 47, 1, 0, {0, 0, 0}, 118, false}, {"roomier", 48, 2, 1, {3, 0, 0}, 119, false}, {"slow_for", 50, 2, 1, {16, 0, 0}, 121, false}, {"tick__active", 52, 7, 1, {19, 0, 0}, -1, true}, {"tick__cancel", 59, 7, 1, {19, 0, 0}, -1, false}, {"tick__done", 66, 7, 1, {19, 0, 0}, -1, true}, {"tick__gen", 73, 28, 3, {19, 20, 1}, -1, false}, {"tick__grant", 101, 7, 2, {19, 20, 0}, -1, false}, {"tick__release", 108, 7, 2, {19, 20, 0}, -1, false}, {"tick__released", 115, 28, 3, {19, 20, 1}, -1, true}, {"tick__want", 143, 7, 2, {19, 20, 0}, -1, true}, {"waited", 150, 1, 0, {0, 0, 0}, 123, false}, {"walker_close", 151, 1, 0, {0, 0, 0}, 124, false}, {"walker_gone", 152, 1, 0, {0, 0, 0}, 125, false}, {"way_free", 153, 1, 0, {0, 0, 0}, 126, false}, {"yielding", 154, 1, 0, {0, 0, 0}, -1, false}};
constexpr Lit m2_lits[] = {{7, kConsume, {0, 0, 0}, false}, {4, kPersist, {0, 0, 0}, false}, {7, kConsume, {0, 0, 0}, false}, {2, kPersist, {0, 0, 0}, false}, {7, kConsume, {0, 0, 0}, false}, {1, kPersist, {0, 0, 0}, false}, {7, kConsume, {0, 0, 0}, false}, {23, kPersist, {0, 0, 0}, false}, {15, kConsume, {-3, 0, 0}, false}, {3, kConsume, {0, 0, 0}, false}, {15, kConsume, {-3, 0, 0}, false}, {6, kConsume, {0, 0, 0}, false}, {15, kConsume, {-3, 0, 0}, false}, {26, kConsume, {0, 0, 0}, false}, {7, kConsume, {0, 0, 0}, false}, {15, kConsume, {-3, 0, 0}, false}, {19, kConsume, {-3, 0, 0}, false}, {17, kPersist, {-3, 0, 1}, false}, {26, kConsume, {0, 0, 0}, false}, {22, kPersist, {0, 0, 0}, false}, {5, kPersist, {0, 0, 0}, false}, {26, kConsume, {0, 0, 0}, false}, {24, kPersist, {0, 0, 0}, false}, {6, kConsume, {0, 0, 0}, false}, {10, kConsume, {0, 0, 0}, true}, {18, kPersist, {-3, -1, 0}, false}, {22, kPersist, {0, 0, 0}, false}, {5, kPersist, {0, 0, 0}, false}, {6, kConsume, {0, 0, 0}, false}, {25, kPersist, {0, 0, 0}, false}, {11, kPersist, {0, 0, 0}, false}, {9, kConsume, {0, 1, -2}, true}, {9, kConsume, {0, 1, -3}, true}, {9, kConsume, {0, 1, -4}, true}, {3, kConsume, {0, 0, 0}, false}, {11, kPersist, {0, 0, 0}, false}, {10, kPersist, {0, 0, 0}, false}, {0, kConsume, {0, 0, 0}, true}, {3, kPersist, {0, 0, 0}, false}, {12, kPersist, {0, 0, 0}, false}, {8, kConsume, {0, 0, 0}, false}, {7, kPersist, {0, 0, 0}, false}, {13, kPersist, {0, 0, 0}, false}, {8, kConsume, {0, 0, 0}, false}, {26, kPersist, {0, 0, 0}, false}, {8, kConsume, {0, 0, 0}, false}, {6, kPersist, {0, 0, 0}, false}, {10, kConsume, {0, 0, 0}, true}, {7, kPersist, {0, 0, 0}, false}, {13, kPersist, {0, 0, 0}, false}, {10, kConsume, {0, 0, 0}, true}, {26, kPersist, {0, 0, 0}, false}, {10, kConsume, {0, 0, 0}, true}, {6, kPersist, {0, 0, 0}, false}};
constexpr Out m2_outs[] = {{6, {0, 0, 0}, kNoPort}, {14, {-3, 0, 0}, kActive}, {21, {-3, -1, 0}, kWant}, {6, {0, 0, 0}, kNoPort}, {14, {-3, 0, 0}, kActive}, {21, {-3, -1, 0}, kWant}, {6, {0, 0, 0}, kNoPort}, {14, {-3, 0, 0}, kActive}, {21, {-3, -1, 0}, kWant}, {26, {0, 0, 0}, kNoPort}, {14, {-3, 0, 0}, kActive}, {21, {-3, -1, 0}, kWant}, {7, {0, 0, 0}, kNoPort}, {7, {0, 0, 0}, kNoPort}, {7, {0, 0, 0}, kNoPort}, {7, {0, 0, 0}, kNoPort}, {20, {-3, 0, 1}, kReleased}, {6, {0, 0, 0}, kNoPort}, {7, {0, 0, 0}, kNoPort}, {16, {-3, 0, 0}, kDone}, {19, {-3, -1, 0}, kNoPort}, {3, {0, 0, 0}, kNoPort}, {16, {-3, 0, 0}, kDone}, {19, {-3, -1, 0}, kNoPort}, {7, {0, 0, 0}, kNoPort}, {16, {-3, 0, 0}, kDone}, {19, {-3, -1, 0}, kNoPort}, {7, {0, 0, 0}, kNoPort}, {8, {0, 0, 0}, kNoPort}, {8, {0, 0, 0}, kNoPort}, {8, {0, 0, 0}, kNoPort}};
constexpr Apart m2_apart[] = {{0, 0}};
constexpr Rule m2_rules[] = {
    {"to_blocked", "A group blocks the narrow path ahead: I take the controls to wait.", "", 1.0, 0, 2, 0, 3, 0, 0, 0, 0, -1, false, {0, 0, 0, 0, 0, 0, 0, 0, 0, 0}},
    {"to_blocked_by", "The way is blocked by {R}: I take the controls to wait.", "R", 1.0, 2, 2, 3, 3, 0, 0, 0, 1, -1, false, {2, 0, 0, 0, 0, 0, 0, 0, 0, 0}},
    {"to_blocked_still", "The mover cannot get on in {Z}, and it names no one: I take the controls to wait.", "Z", 1.0, 4, 2, 6, 3, 0, 0, 0, 1, -1, false, {14, 0, 0, 0, 0, 0, 0, 0, 0, 0}},
    {"to_yield", "A walker close ahead means to meet me: I take the controls to yield.", "", 1.0, 6, 2, 9, 3, 0, 0, 0, 0, -1, false, {0, 0, 0, 0, 0, 0, 0, 0, 0, 0}},
    {"cancel", "Stopped: I drop my goal.", "", 1.0, 8, 2, 12, 1, 0, 0, 0, 0, -1, false, {0, 0, 0, 0, 0, 0, 0, 0, 0, 0}},
    {"cancel_holding", "Stopped: I drop my goal.", "", 1.0, 10, 2, 13, 1, 0, 0, 0, 0, -1, false, {0, 0, 0, 0, 0, 0, 0, 0, 0, 0}},
    {"cancel_yielding", "Stopped: I drop my goal.", "", 1.0, 12, 2, 14, 1, 0, 0, 0, 0, -1, false, {0, 0, 0, 0, 0, 0, 0, 0, 0, 0}},
    {"cancel_none", "Stopped as I finished: nothing left to drop.", "", 1.0, 14, 2, 15, 1, 0, 0, 0, 0, -1, false, {0, 0, 0, 0, 0, 0, 0, 0, 0, 0}},
    {"released", "I gave {R} back: I say which grant.", "R,G", 1.0, 16, 2, 16, 1, 0, 0, 0, 2, -1, false, {20, 1, 0, 0, 0, 0, 0, 0, 0, 0}},
    {"yield_to_blocked", "I have yielded long enough at someone in {Z}: I wait as at anyone in the way, and a detour ends it.", "Z", 1.0, 18, 3, 17, 1, 0, 0, 0, 1, -1, false, {14, 0, 0, 0, 0, 0, 0, 0, 0, 0}},
    {"yield_done", "The walker has gone: the plan has the controls again.", "", 1.0, 21, 2, 18, 3, 0, 0, 0, 0, -1, false, {0, 0, 0, 0, 0, 0, 0, 0, 0, 0}},
    {"detour", "I have waited long enough at the group in {Z}: I ask for a detour and give the plan the controls.", "Z", 1.0, 23, 5, 21, 3, 0, 0, 0, 1, -1, false, {14, 0, 0, 0, 0, 0, 0, 0, 0, 0}},
    {"hold_done", "The way has opened by itself: the plan has the controls again.", "", 1.0, 28, 3, 24, 3, 0, 0, 0, 0, -1, false, {0, 0, 0, 0, 0, 0, 0, 0, 0, 0}},
    {"slow_near", "{K} is close on my {S}: no faster than slowly.", "S,K", 1.0, 31, 1, 27, 0, 0, 0, 0, 2, -1, false, {3, 21, 0, 0, 0, 0, 0, 0, 0, 0}},
    {"creep", "{K} is too close on my {S}: I creep, and come no nearer.", "S,K", 1.0, 32, 1, 27, 0, 0, 0, 0, 2, -1, false, {3, 21, 0, 0, 0, 0, 0, 0, 0, 0}},
    {"wait_near", "{K} is right beside me on my {S}: I stand while it is.", "S,K", 1.0, 33, 1, 27, 0, 0, 0, 0, 2, -1, false, {3, 21, 0, 0, 0, 0, 0, 0, 0, 0}},
    {"detoured", "The route has left the group: read on the tick after the detour's, whose readings are old.", "", 1.0, 34, 3, 27, 1, 0, 0, 0, 0, -1, false, {0, 0, 0, 0, 0, 0, 0, 0, 0, 0}},
    {"round", "I go round them, on the {S}.", "S", 1.0, 37, 3, 28, 0, 0, 0, 0, 1, -1, false, {3, 0, 0, 0, 0, 0, 0, 0, 0, 0}},
    {"slow", "No faster than slowly here ({C}): a limit on what the plan does, never a word to go.", "C", 1.0, 40, 3, 28, 0, 0, 0, 1, 1, -1, false, {16, 0, 0, 0, 0, 0, 0, 0, 0, 0}},
    {"yield_walker", "I yield to the walker.", "", 1.0, 43, 2, 28, 0, 0, 0, 1, 0, -1, false, {0, 0, 0, 0, 0, 0, 0, 0, 0, 0}},
    {"wait_group", "I wait at the group.", "", 1.0, 45, 2, 28, 0, 0, 0, 1, 0, -1, false, {0, 0, 0, 0, 0, 0, 0, 0, 0, 0}},
    {"decide", "I have a limit to state.", "C", 1.0, 47, 3, 28, 1, 0, 0, 0, 1, 1, false, {16, 0, 0, 0, 0, 0, 0, 0, 0, 0}},
    {"decide_yield", "I yield, with the controls or before I have them.", "", 1.0, 50, 2, 29, 1, 0, 0, 0, 0, 1, false, {0, 0, 0, 0, 0, 0, 0, 0, 0, 0}},
    {"decide_wait", "I wait, with the controls or before I have them.", "", 1.0, 52, 2, 30, 1, 0, 0, 0, 0, 1, false, {0, 0, 0, 0, 0, 0, 0, 0, 0, 0}},
    {"back", "The beat is over.", "", 1.0, 54, 0, 31, 0, 0, 0, 1, 0, 0, false, {0, 0, 0, 0, 0, 0, 0, 0, 0, 0}}};
constexpr uint16_t m2_rank[] = {1, 3, 2, 10, 7, 11, 8, 12, 9, 4, 5, 6, 13, 14, 15, 16, 17, 19, 18, 20, 21, 22, 33, 31, 34, 32, 25, 23, 26, 24, 29, 27, 30, 28, 45, 43, 46, 44, 37, 35, 38, 36, 41, 39, 42, 40, 47, 48, 49, 50, 52, 51, 56, 54, 53, 57, 58, 55, 59, 63, 61, 60, 64, 65, 62, 66, 70, 68, 67, 71, 72, 69, 73, 86, 87, 88, 89, 78, 79, 80, 81, 74, 75, 76, 77, 90, 91, 92, 93, 94, 95, 96, 97, 82, 83, 84, 85, 98, 99, 100, 101, 105, 103, 102, 106, 107, 104, 108, 112, 110, 109, 113, 114, 111, 115, 128, 129, 130, 131, 120, 121, 122, 123, 116, 117, 118, 119, 132, 133, 134, 135, 136, 137, 138, 139, 124, 125, 126, 127, 140, 141, 142, 143, 147, 145, 144, 148, 149, 146, 150, 151, 152, 153, 154, 155};
constexpr Start m2_starts[] = {{20, 1}, {81, 1}};
// ---- stream: 24 rules, 124 ground events
constexpr const char* m3_flow[] = {"a", "b", "c"};
constexpr const char* m3_how[] = {"good", "fair", "oncoming", "crossing", "turning", "slow", "fast", "standing", "thin", "gone"};
constexpr const char* m3_spare[] = {"c2", "c1", "c0"};
constexpr const char* m3_tick__status[] = {"running", "success", "failure", "idle"};
constexpr const char* m3_tick__gen[] = {"g0", "g1", "g2", "g3"};
constexpr const char* m3_obj[] = {"lead", "follower", "leadleft", "followleft", "leadright", "followright", "a1", "a2", "a3", "vru1", "vru2", "vru3"};
constexpr const char* m3_side[] = {"left", "right"};
constexpr const char* m3_constel[] = {"same_dir", "opp_dir", "xing_ego_prio", "xing_obj_prio", "xing_same_prio", "unstructured", "not_relevant"};
constexpr const char* m3_resp[] = {"none", "brake_min_correct", "brake_min", "brake_max"};
constexpr const char* m3_before[] = {"none", "long", "lat", "both"};
constexpr const char* m3_xcase[] = {"able_to_stop", "safe_long", "no_overlap", "none"};
constexpr const char* m3_zone[] = {"nextzone"};
constexpr const char* m3_zclass[] = {"none", "far", "near", "at", "in"};
constexpr const char* m3_prio[] = {"ego", "obj", "same"};
constexpr const char* m3_walk[] = {"near", "on"};
constexpr const char* m3_unst[] = {"none", "continue", "drive_away", "brake"};
constexpr const char* m3_sector[] = {"s0", "s1", "s2", "s3", "s4", "s5", "s6", "s7"};
constexpr const char* m3_zrole[] = {"here", "ahead"};
constexpr const char* m3_dir[] = {"n", "e", "s", "w"};
constexpr const char* m3_cause[] = {"person", "narrow"};
constexpr const char* m3_end[] = {"crossing", "road", "unknown", "over_edge", "no_room", "near", "lost", "person", "stop", "brake", "there"};
constexpr const char* m3_dest[] = {"goal", "onward"};
constexpr const char* m3_domain[] = {"responder", "park", "nav", "stream", "way", "planner", "wc"};
constexpr const char* m3_resource[] = {"controls"};
constexpr Type m3_types[] = {{m3_flow, 3}, {m3_how, 10}, {m3_spare, 3}, {m3_tick__status, 4}, {m3_tick__gen, 4}, {m3_obj, 12}, {m3_side, 2}, {m3_constel, 7}, {m3_resp, 4}, {m3_before, 4}, {m3_xcase, 4}, {m3_zone, 1}, {m3_zclass, 5}, {m3_prio, 3}, {m3_walk, 2}, {m3_unst, 4}, {m3_sector, 8}, {m3_zrole, 2}, {m3_dir, 4}, {m3_cause, 2}, {m3_end, 11}, {m3_dest, 2}, {m3_domain, 7}, {m3_resource, 1}};
constexpr Pred m3_preds[] = {{"alone", 0, 1, 0, {0, 0, 0}, -1, false}, {"better", 1, 100, 2, {1, 1, 0}, -1, false}, {"closed", 101, 3, 1, {0, 0, 0}, 127, false}, {"fits", 104, 10, 1, {1, 0, 0}, -1, false}, {"follows", 114, 3, 1, {0, 0, 0}, -1, false}, {"free_hands", 117, 1, 0, {0, 0, 0}, -1, false}, {"gap", 118, 3, 1, {0, 0, 0}, 130, false}, {"hands", 121, 1, 0, {0, 0, 0}, -1, false}, {"inside", 122, 3, 1, {0, 0, 0}, 133, false}, {"joins", 125, 3, 1, {0, 0, 0}, -1, false}, {"left", 128, 3, 1, {2, 0, 0}, -1, false}, {"less", 131, 9, 2, {2, 2, 0}, -1, false}, {"near_exit", 140, 1, 0, {0, 0, 0}, 136, false}, {"now", 141, 1, 0, {0, 0, 0}, -1, false}, {"on_way", 142, 1, 0, {0, 0, 0}, 137, false}, {"person_drives", 143, 1, 0, {0, 0, 0}, 58, false}, {"runs", 144, 30, 2, {0, 1, 0}, 138, false}, {"steady", 174, 1, 0, {0, 0, 0}, 168, false}, {"stop_now", 175, 1, 0, {0, 0, 0}, 68, false}, {"tick__active", 176, 7, 1, {22, 0, 0}, -1, true}, {"tick__cancel", 183, 7, 1, {22, 0, 0}, -1, false}, {"tick__done", 190, 7, 1, {22, 0, 0}, -1, true}, {"tick__gen", 197, 28, 3, {22, 23, 4}, -1, false}, {"tick__grant", 225, 7, 2, {22, 23, 0}, -1, false}, {"tick__release", 232, 7, 2, {22, 23, 0}, -1, false}, {"tick__released", 239, 28, 3, {22, 23, 4}, -1, true}, {"tick__want", 267, 7, 2, {22, 23, 0}, -1, true}, {"unfit", 274, 10, 1, {1, 0, 0}, -1, false}, {"unstopped", 284, 1, 0, {0, 0, 0}, 75, false}};
constexpr Lit m3_lits[] = {{0, kConsume, {0, 0, 0}, false}, {14, kPersist, {0, 0, 0}, false}, {6, kConsume, {0, 0, 0}, true}, {16, kPersist, {0, -1, 0}, false}, {14, kPersist, {0, 0, 0}, false}, {9, kConsume, {0, 0, 0}, false}, {8, kConsume, {0, 0, 0}, true}, {16, kPersist, {0, 1, 0}, false}, {3, kFixed, {1, 0, 0}, false}, {9, kConsume, {0, 0, 0}, false}, {2, kConsume, {0, 0, 0}, true}, {14, kPersist, {0, 0, 0}, false}, {4, kConsume, {0, 0, 0}, false}, {6, kConsume, {2, 0, 0}, true}, {10, kConsume, {4, 0, 0}, false}, {16, kPersist, {0, 1, 0}, false}, {16, kPersist, {2, 3, 0}, false}, {1, kFixed, {3, 1, 0}, false}, {11, kFixed, {4, 5, 0}, false}, {17, kConsume, {0, 0, 0}, true}, {10, kConsume, {0, 0, 0}, false}, {11, kFixed, {1, 0, 0}, false}, {4, kConsume, {0, 0, 0}, false}, {16, kPersist, {0, 1, 0}, false}, {27, kFixed, {1, 0, 0}, false}, {9, kConsume, {0, 0, 0}, false}, {16, kPersist, {0, 1, 0}, false}, {27, kFixed, {1, 0, 0}, false}, {12, kPersist, {0, 0, 0}, false}, {4, kConsume, {0, 0, 0}, false}, {12, kPersist, {0, 0, 0}, false}, {9, kConsume, {0, 0, 0}, false}, {18, kConsume, {0, 0, 0}, true}, {4, kConsume, {0, 0, 0}, false}, {18, kConsume, {0, 0, 0}, true}, {9, kConsume, {0, 0, 0}, false}, {15, kPersist, {0, 0, 0}, false}, {4, kConsume, {0, 0, 0}, false}, {15, kPersist, {0, 0, 0}, false}, {9, kConsume, {0, 0, 0}, false}, {5, kConsume, {0, 0, 0}, false}, {28, kPersist, {0, 0, 0}, false}, {9, kPersist, {0, 0, 0}, false}, {5, kConsume, {0, 0, 0}, false}, {28, kPersist, {0, 0, 0}, false}, {4, kPersist, {0, 0, 0}, false}, {7, kConsume, {0, 0, 0}, false}, {0, kPersist, {0, 0, 0}, false}, {28, kPersist, {0, 0, 0}, false}, {13, kConsume, {0, 0, 0}, true}, {23, kPersist, {-4, -1, 0}, false}, {9, kPersist, {0, 0, 0}, false}, {13, kConsume, {0, 0, 0}, true}, {23, kPersist, {-4, -1, 0}, false}, {4, kPersist, {0, 0, 0}, false}, {20, kConsume, {-4, 0, 0}, false}, {7, kConsume, {0, 0, 0}, false}, {20, kConsume, {-4, 0, 0}, false}, {5, kPersist, {0, 0, 0}, false}, {24, kConsume, {-4, 0, 0}, false}, {22, kPersist, {-4, 0, 1}, false}, {0, kConsume, {0, 0, 0}, false}, {14, kPersist, {0, 0, 0}, false}, {6, kConsume, {0, 0, 0}, true}, {16, kPersist, {0, -2, 0}, false}, {0, kPersist, {0, 0, 0}, false}, {14, kPersist, {0, 0, 0}, false}, {16, kPersist, {0, -2, 0}, false}, {6, kPersist, {0, 0, 0}, false}};
constexpr Out m3_outs[] = {{9, {0, 0, 0}, kNoPort}, {4, {0, 0, 0}, kNoPort}, {0, {0, 0, 0}, kNoPort}, {9, {2, 0, 0}, kNoPort}, {10, {5, 0, 0}, kNoPort}, {10, {1, 0, 0}, kNoPort}, {0, {0, 0, 0}, kNoPort}, {0, {0, 0, 0}, kNoPort}, {0, {0, 0, 0}, kNoPort}, {0, {0, 0, 0}, kNoPort}, {0, {0, 0, 0}, kNoPort}, {0, {0, 0, 0}, kNoPort}, {0, {0, 0, 0}, kNoPort}, {0, {0, 0, 0}, kNoPort}, {7, {0, 0, 0}, kNoPort}, {19, {-4, 0, 0}, kActive}, {26, {-4, -1, 0}, kWant}, {7, {0, 0, 0}, kNoPort}, {19, {-4, 0, 0}, kActive}, {26, {-4, -1, 0}, kWant}, {5, {0, 0, 0}, kNoPort}, {21, {-4, 0, 0}, kDone}, {24, {-4, -1, 0}, kNoPort}, {5, {0, 0, 0}, kNoPort}, {25, {-4, 0, 1}, kReleased}, {9, {0, 0, 0}, kNoPort}};
constexpr Apart m3_apart[] = {{0, 0}};
constexpr Rule m3_rules[] = {
    {"join", "These people go our way: I join them.", "S", 1.0, 0, 4, 0, 1, 0, 0, 0, 1, -1, false, {0, 0, 0, 0, 0, 0, 0, 0, 0, 0}},
    {"follow", "I am in: I move along with them.", "S,K", 1.0, 4, 5, 1, 1, 0, 0, 0, 2, -1, false, {0, 1, 0, 0, 0, 0, 0, 0, 0, 0}},
    {"too_late", "The gap has closed: I go on by myself.", "S", 1.0, 9, 2, 2, 1, 0, 0, 0, 1, -1, false, {0, 0, 0, 0, 0, 0, 0, 0, 0, 0}},
    {"change", "Others get on better: I change over to them.", "S,K,T,L,N,M", 1.0, 11, 8, 3, 2, 0, 0, 0, 6, -1, false, {0, 1, 0, 1, 2, 2, 0, 0, 0, 0}},
    {"settle", "I have moved along steadily: I may change once more.", "M,N", 1.0, 19, 3, 5, 1, 0, 0, 0, 2, -1, false, {2, 2, 0, 0, 0, 0, 0, 0, 0, 0}},
    {"leave", "This stream is {K} now: I leave it.", "S,K", 1.0, 22, 3, 6, 1, 0, 0, 0, 2, -1, false, {0, 1, 0, 0, 0, 0, 0, 0, 0, 0}},
    {"give_up", "This stream is {K} now: I do not join it.", "S,K", 1.0, 25, 3, 7, 1, 0, 0, 0, 2, -1, false, {0, 1, 0, 0, 0, 0, 0, 0, 0, 0}},
    {"leave_near", "We are nearly there: I leave the stream.", "S", 1.0, 28, 2, 8, 1, 0, 0, 0, 1, -1, false, {0, 0, 0, 0, 0, 0, 0, 0, 0, 0}},
    {"give_up_near", "We are nearly there: I do not join any more.", "S", 1.0, 30, 2, 9, 1, 0, 0, 0, 1, -1, false, {0, 0, 0, 0, 0, 0, 0, 0, 0, 0}},
    {"stop_following", "You said stop: I leave the stream.", "S", 1.0, 32, 2, 10, 1, 0, 0, 0, 1, -1, false, {0, 0, 0, 0, 0, 0, 0, 0, 0, 0}},
    {"stop_joining", "You said stop: I do not join.", "S", 1.0, 34, 2, 11, 1, 0, 0, 0, 1, -1, false, {0, 0, 0, 0, 0, 0, 0, 0, 0, 0}},
    {"taken_over", "You drive: I do not follow anybody.", "S", 1.0, 36, 2, 12, 1, 0, 0, 0, 1, -1, false, {0, 0, 0, 0, 0, 0, 0, 0, 0, 0}},
    {"taken_joining", "You drive: I do not join.", "S", 1.0, 38, 2, 13, 1, 0, 0, 0, 1, -1, false, {0, 0, 0, 0, 0, 0, 0, 0, 0, 0}},
    {"take_join", "I am to join them: I ask for the controls.", "S", 1.0, 40, 3, 14, 3, 0, 0, 0, 1, -1, false, {0, 0, 0, 0, 0, 0, 0, 0, 0, 0}},
    {"take_follow", "I am with them already: I ask for the controls.", "S", 1.0, 43, 3, 17, 3, 0, 0, 0, 1, -1, false, {0, 0, 0, 0, 0, 0, 0, 0, 0, 0}},
    {"let_go", "I am by myself again: I give the controls back.", "", 1.0, 46, 3, 20, 3, 0, 0, 0, 0, -1, false, {0, 0, 0, 0, 0, 0, 0, 0, 0, 0}},
    {"toward", "I move over to them.", "S", 1.0, 49, 3, 23, 0, 0, 0, 0, 1, -1, false, {0, 0, 0, 0, 0, 0, 0, 0, 0, 0}},
    {"with_them", "I move along with them.", "S", 1.0, 52, 3, 23, 0, 0, 0, 0, 1, -1, false, {0, 0, 0, 0, 0, 0, 0, 0, 0, 0}},
    {"cancel_held", "Stopped: the controls are not mine any more. The base hears the person's stop itself.", "", 1.0, 55, 2, 23, 1, 0, 0, 0, 0, -1, false, {0, 0, 0, 0, 0, 0, 0, 0, 0, 0}},
    {"cancel_none", "Stopped as I finished.", "", 1.0, 57, 2, 24, 0, 0, 0, 0, 0, -1, false, {0, 0, 0, 0, 0, 0, 0, 0, 0, 0}},
    {"released", "I gave {R} back: I say which grant.", "R,G", 1.0, 59, 2, 24, 1, 0, 0, 0, 2, -1, false, {23, 4, 0, 0, 0, 0, 0, 0, 0, 0}},
    {"join_fair", "These people go roughly our way: I join them.", "S", 1.0, 61, 4, 25, 1, 0, 0, 1, 1, -1, false, {0, 0, 0, 0, 0, 0, 0, 0, 0, 0}},
    {"look_on", "Nobody goes quite our way, but some nearly do.", "S", 1.0, 65, 4, 26, 0, 0, 0, 0, 1, 1, false, {0, 0, 0, 0, 0, 0, 0, 0, 0, 0}},
    {"back", "The tick is over.", "", 1.0, 69, 0, 26, 0, 0, 0, 1, 0, 0, false, {0, 0, 0, 0, 0, 0, 0, 0, 0, 0}}};
constexpr uint16_t m3_rank[] = {1, 46, 43, 47, 42, 51, 48, 44, 49, 50, 45, 16, 13, 17, 12, 21, 18, 14, 19, 20, 15, 56, 53, 57, 52, 61, 58, 54, 59, 60, 55, 6, 3, 7, 2, 11, 8, 4, 9, 10, 5, 96, 93, 97, 92, 101, 98, 94, 99, 100, 95, 66, 63, 67, 62, 71, 68, 64, 69, 70, 65, 26, 23, 27, 22, 31, 28, 24, 29, 30, 25, 76, 73, 77, 72, 81, 78, 74, 79, 80, 75, 86, 83, 87, 82, 91, 88, 84, 89, 90, 85, 36, 33, 37, 32, 41, 38, 34, 39, 40, 35, 102, 103, 104, 109, 106, 110, 105, 114, 111, 107, 112, 113, 108, 115, 116, 117, 118, 119, 120, 121, 122, 123, 124, 125, 126, 127, 128, 131, 130, 129, 140, 139, 138, 137, 136, 135, 134, 133, 132, 141, 142, 143, 144, 149, 146, 150, 145, 154, 151, 147, 152, 153, 148, 159, 156, 160, 155, 164, 161, 157, 162, 163, 158, 169, 166, 170, 165, 174, 171, 167, 172, 173, 168, 175, 176, 180, 178, 177, 181, 182, 179, 183, 187, 185, 184, 188, 189, 186, 190, 194, 192, 191, 195, 196, 193, 197, 210, 211, 212, 213, 202, 203, 204, 205, 198, 199, 200, 201, 214, 215, 216, 217, 218, 219, 220, 221, 206, 207, 208, 209, 222, 223, 224, 225, 229, 227, 226, 230, 231, 228, 232, 236, 234, 233, 237, 238, 235, 239, 252, 253, 254, 255, 244, 245, 246, 247, 240, 241, 242, 243, 256, 257, 258, 259, 260, 261, 262, 263, 248, 249, 250, 251, 264, 265, 266, 267, 271, 269, 268, 272, 273, 270, 274, 279, 276, 280, 275, 284, 281, 277, 282, 283, 278, 285};
constexpr Start m3_starts[] = {{0, 1}, {2, 1}, {104, 1}, {105, 1}, {117, 1}, {128, 1}, {132, 1}, {136, 1}, {209, 1}, {276, 1}, {277, 1}, {278, 1}, {279, 1}, {280, 1}, {281, 1}, {282, 1}, {283, 1}};
// ---- way: 6 rules, 17 ground events
constexpr const char* m4_tick__status[] = {"running", "success", "failure", "idle"};
constexpr const char* m4_tick__gen[] = {"g0", "g1", "g2", "g3"};
constexpr const char* m4_obj[] = {"lead", "follower", "leadleft", "followleft", "leadright", "followright", "a1", "a2", "a3", "vru1", "vru2", "vru3"};
constexpr const char* m4_side[] = {"left", "right"};
constexpr const char* m4_constel[] = {"same_dir", "opp_dir", "xing_ego_prio", "xing_obj_prio", "xing_same_prio", "unstructured", "not_relevant"};
constexpr const char* m4_resp[] = {"none", "brake_min_correct", "brake_min", "brake_max"};
constexpr const char* m4_before[] = {"none", "long", "lat", "both"};
constexpr const char* m4_xcase[] = {"able_to_stop", "safe_long", "no_overlap", "none"};
constexpr const char* m4_zone[] = {"nextzone"};
constexpr const char* m4_zclass[] = {"none", "far", "near", "at", "in"};
constexpr const char* m4_prio[] = {"ego", "obj", "same"};
constexpr const char* m4_walk[] = {"near", "on"};
constexpr const char* m4_unst[] = {"none", "continue", "drive_away", "brake"};
constexpr const char* m4_sector[] = {"s0", "s1", "s2", "s3", "s4", "s5", "s6", "s7"};
constexpr const char* m4_zrole[] = {"here", "ahead"};
constexpr const char* m4_dir[] = {"n", "e", "s", "w"};
constexpr const char* m4_cause[] = {"person", "narrow"};
constexpr const char* m4_end[] = {"crossing", "road", "unknown", "over_edge", "no_room", "near", "lost", "person", "stop", "brake", "there"};
constexpr const char* m4_dest[] = {"goal", "onward"};
constexpr const char* m4_domain[] = {"responder", "park", "nav", "stream", "way", "planner", "wc"};
constexpr const char* m4_resource[] = {"controls"};
constexpr const char* m4_pace[] = {"normal", "slow", "creep", "stand"};
constexpr const char* m4_wish[] = {"easy", "usual", "brisk"};
constexpr const char* m4_lean[] = {"any", "left", "right"};
constexpr Type m4_types[] = {{m4_tick__status, 4}, {m4_tick__gen, 4}, {m4_obj, 12}, {m4_side, 2}, {m4_constel, 7}, {m4_resp, 4}, {m4_before, 4}, {m4_xcase, 4}, {m4_zone, 1}, {m4_zclass, 5}, {m4_prio, 3}, {m4_walk, 2}, {m4_unst, 4}, {m4_sector, 8}, {m4_zrole, 2}, {m4_dir, 4}, {m4_cause, 2}, {m4_end, 11}, {m4_dest, 2}, {m4_domain, 7}, {m4_resource, 1}, {m4_pace, 4}, {m4_wish, 3}, {m4_lean, 3}};
constexpr Pred m4_preds[] = {{"along", 0, 1, 0, {0, 0, 0}, -1, false}, {"drives", 1, 1, 0, {0, 0, 0}, 169, false}, {"idle", 2, 1, 0, {0, 0, 0}, -1, false}, {"leans", 3, 3, 1, {23, 0, 0}, 170, false}, {"now", 6, 1, 0, {0, 0, 0}, -1, false}, {"rests", 7, 1, 0, {0, 0, 0}, 173, false}, {"tick__active", 8, 7, 1, {19, 0, 0}, -1, true}, {"tick__cancel", 15, 7, 1, {19, 0, 0}, -1, false}, {"tick__done", 22, 7, 1, {19, 0, 0}, -1, true}, {"tick__gen", 29, 28, 3, {19, 20, 1}, -1, false}, {"tick__grant", 57, 7, 2, {19, 20, 0}, -1, false}, {"tick__release", 64, 7, 2, {19, 20, 0}, -1, false}, {"tick__released", 71, 28, 3, {19, 20, 1}, -1, true}, {"tick__want", 99, 7, 2, {19, 20, 0}, -1, true}, {"unstopped", 106, 1, 0, {0, 0, 0}, 75, false}, {"wished", 107, 3, 1, {22, 0, 0}, 174, false}};
constexpr Lit m4_lits[] = {{2, kConsume, {0, 0, 0}, false}, {1, kPersist, {0, 0, 0}, false}, {14, kPersist, {0, 0, 0}, false}, {4, kConsume, {0, 0, 0}, true}, {0, kPersist, {0, 0, 0}, false}, {1, kPersist, {0, 0, 0}, false}, {10, kPersist, {-5, -1, 0}, false}, {15, kPersist, {0, 0, 0}, false}, {3, kPersist, {1, 0, 0}, false}, {0, kConsume, {0, 0, 0}, false}, {5, kPersist, {0, 0, 0}, false}, {7, kConsume, {-5, 0, 0}, false}, {0, kConsume, {0, 0, 0}, false}, {2, kConsume, {0, 0, 0}, false}, {7, kConsume, {-5, 0, 0}, false}, {11, kConsume, {-5, 0, 0}, false}, {9, kPersist, {-5, 0, 1}, false}};
constexpr Out m4_outs[] = {{0, {0, 0, 0}, kNoPort}, {6, {-5, 0, 0}, kActive}, {13, {-5, -1, 0}, kWant}, {2, {0, 0, 0}, kNoPort}, {8, {-5, 0, 0}, kDone}, {11, {-5, -1, 0}, kNoPort}, {2, {0, 0, 0}, kNoPort}, {2, {0, 0, 0}, kNoPort}, {12, {-5, 0, 1}, kReleased}};
constexpr Apart m4_apart[] = {{0, 0}};
constexpr Rule m4_rules[] = {
    {"set_off", "I am to go on: I ask for the controls.", "", 1.0, 0, 3, 0, 3, 0, 0, 0, 0, -1, false, {0, 0, 0, 0, 0, 0, 0, 0, 0, 0}},
    {"onward", "I go on, {W}, by {L}.", "W,L", 1.0, 3, 6, 3, 0, 0, 0, 0, 2, -1, false, {22, 23, 0, 0, 0, 0, 0, 0, 0, 0}},
    {"rest", "I do not drive any more: I give the controls back.", "", 1.0, 9, 2, 3, 3, 0, 0, 0, 0, -1, false, {0, 0, 0, 0, 0, 0, 0, 0, 0, 0}},
    {"cancel", "Stopped: I drop my goal.", "", 1.0, 11, 2, 6, 1, 0, 0, 0, 0, -1, false, {0, 0, 0, 0, 0, 0, 0, 0, 0, 0}},
    {"cancel_none", "Stopped as I finished: nothing left to drop.", "", 1.0, 13, 2, 7, 1, 0, 0, 0, 0, -1, false, {0, 0, 0, 0, 0, 0, 0, 0, 0, 0}},
    {"released", "I gave {R} back: I say which grant.", "R,G", 1.0, 15, 2, 8, 1, 0, 0, 0, 2, -1, false, {20, 1, 0, 0, 0, 0, 0, 0, 0, 0}}};
constexpr uint16_t m4_rank[] = {1, 2, 3, 4, 5, 6, 7, 8, 12, 10, 9, 13, 14, 11, 15, 19, 17, 16, 20, 21, 18, 22, 26, 24, 23, 27, 28, 25, 29, 42, 43, 44, 45, 34, 35, 36, 37, 30, 31, 32, 33, 46, 47, 48, 49, 50, 51, 52, 53, 38, 39, 40, 41, 54, 55, 56, 57, 61, 59, 58, 62, 63, 60, 64, 68, 66, 65, 69, 70, 67, 71, 84, 85, 86, 87, 76, 77, 78, 79, 72, 73, 74, 75, 88, 89, 90, 91, 92, 93, 94, 95, 80, 81, 82, 83, 96, 97, 98, 99, 103, 101, 100, 104, 105, 102, 106, 107, 109, 110, 108};
constexpr Start m4_starts[] = {{2, 1}, {45, 1}};
// ---- planner: 25 rules, 39 ground events
constexpr const char* m5_tick__status[] = {"running", "success", "failure", "idle"};
constexpr const char* m5_tick__gen[] = {"g0", "g1", "g2", "g3"};
constexpr const char* m5_obj[] = {"lead", "follower", "leadleft", "followleft", "leadright", "followright", "a1", "a2", "a3", "vru1", "vru2", "vru3"};
constexpr const char* m5_side[] = {"left", "right"};
constexpr const char* m5_constel[] = {"same_dir", "opp_dir", "xing_ego_prio", "xing_obj_prio", "xing_same_prio", "unstructured", "not_relevant"};
constexpr const char* m5_resp[] = {"none", "brake_min_correct", "brake_min", "brake_max"};
constexpr const char* m5_before[] = {"none", "long", "lat", "both"};
constexpr const char* m5_xcase[] = {"able_to_stop", "safe_long", "no_overlap", "none"};
constexpr const char* m5_zone[] = {"nextzone"};
constexpr const char* m5_zclass[] = {"none", "far", "near", "at", "in"};
constexpr const char* m5_prio[] = {"ego", "obj", "same"};
constexpr const char* m5_walk[] = {"near", "on"};
constexpr const char* m5_unst[] = {"none", "continue", "drive_away", "brake"};
constexpr const char* m5_sector[] = {"s0", "s1", "s2", "s3", "s4", "s5", "s6", "s7"};
constexpr const char* m5_zrole[] = {"here", "ahead"};
constexpr const char* m5_dir[] = {"n", "e", "s", "w"};
constexpr const char* m5_cause[] = {"person", "narrow"};
constexpr const char* m5_end[] = {"crossing", "road", "unknown", "over_edge", "no_room", "near", "lost", "person", "stop", "brake", "there"};
constexpr const char* m5_dest[] = {"goal", "onward"};
constexpr const char* m5_domain[] = {"responder", "park", "nav", "stream", "way", "planner", "wc"};
constexpr const char* m5_resource[] = {"controls"};
constexpr Type m5_types[] = {{m5_tick__status, 4}, {m5_tick__gen, 4}, {m5_obj, 12}, {m5_side, 2}, {m5_constel, 7}, {m5_resp, 4}, {m5_before, 4}, {m5_xcase, 4}, {m5_zone, 1}, {m5_zclass, 5}, {m5_prio, 3}, {m5_walk, 2}, {m5_unst, 4}, {m5_sector, 8}, {m5_zrole, 2}, {m5_dir, 4}, {m5_cause, 2}, {m5_end, 11}, {m5_dest, 2}, {m5_domain, 7}, {m5_resource, 1}};
constexpr Pred m5_preds[] = {{"above_target", 0, 1, 0, {0, 0, 0}, 177, false}, {"accel_no", 1, 1, 0, {0, 0, 0}, 178, false}, {"accel_ok", 2, 1, 0, {0, 0, 0}, 179, false}, {"at_dest", 3, 1, 0, {0, 0, 0}, 180, false}, {"at_target", 4, 1, 0, {0, 0, 0}, 181, false}, {"below_target", 5, 1, 0, {0, 0, 0}, 182, false}, {"busy", 6, 1, 0, {0, 0, 0}, -1, false}, {"by_rule", 7, 1, 1, {8, 0, 0}, 183, false}, {"closing_in", 8, 5, 1, {9, 0, 0}, -1, false}, {"conflict", 13, 1, 1, {8, 0, 0}, 184, false}, {"cross_overlap", 14, 1, 1, {8, 0, 0}, 185, false}, {"cross_settled", 15, 1, 1, {8, 0, 0}, 186, false}, {"cross_unsettled", 16, 1, 1, {8, 0, 0}, 187, false}, {"crossing", 17, 24, 2, {2, 11, 0}, 188, false}, {"go", 41, 1, 0, {0, 0, 0}, -1, false}, {"idle", 42, 1, 0, {0, 0, 0}, -1, false}, {"inch_no", 43, 1, 1, {8, 0, 0}, 212, false}, {"inch_room", 44, 1, 1, {8, 0, 0}, 213, false}, {"keep_no", 45, 1, 0, {0, 0, 0}, 214, false}, {"keep_ok", 46, 1, 0, {0, 0, 0}, 215, false}, {"late", 47, 1, 1, {8, 0, 0}, 216, false}, {"lead_ok", 48, 1, 0, {0, 0, 0}, 217, false}, {"lead_slow", 49, 1, 0, {0, 0, 0}, 218, false}, {"no_trip", 50, 1, 0, {0, 0, 0}, -1, false}, {"now", 51, 1, 0, {0, 0, 0}, -1, false}, {"off_road", 52, 1, 0, {0, 0, 0}, 219, false}, {"on_road", 53, 1, 0, {0, 0, 0}, 220, false}, {"road_hidden", 54, 1, 1, {8, 0, 0}, 221, false}, {"share", 55, 1, 1, {8, 0, 0}, 222, false}, {"soft", 56, 4, 1, {5, 0, 0}, -1, false}, {"tick__active", 60, 7, 1, {19, 0, 0}, -1, true}, {"tick__cancel", 67, 7, 1, {19, 0, 0}, -1, false}, {"tick__done", 74, 7, 1, {19, 0, 0}, -1, true}, {"tick__gen", 81, 28, 3, {19, 20, 1}, -1, false}, {"tick__grant", 109, 7, 2, {19, 20, 0}, -1, false}, {"tick__release", 116, 7, 2, {19, 20, 0}, -1, false}, {"tick__released", 123, 28, 3, {19, 20, 1}, -1, true}, {"tick__want", 151, 7, 2, {19, 20, 0}, -1, true}, {"trip", 158, 1, 0, {0, 0, 0}, -1, false}, {"unseen_ahead", 159, 1, 0, {0, 0, 0}, 223, false}, {"wait_turn", 160, 1, 1, {8, 0, 0}, 224, false}, {"yields_to", 161, 3, 1, {10, 0, 0}, -1, false}, {"zbusy", 164, 1, 1, {8, 0, 0}, 225, false}, {"zone_at", 165, 5, 2, {8, 9, 0}, 226, false}, {"zprio", 170, 3, 2, {8, 10, 0}, 231, false}};
constexpr Lit m5_lits[] = {{15, kConsume, {0, 0, 0}, false}, {38, kPersist, {0, 0, 0}, false}, {31, kConsume, {-6, 0, 0}, false}, {6, kConsume, {0, 0, 0}, false}, {15, kConsume, {0, 0, 0}, false}, {31, kConsume, {-6, 0, 0}, false}, {35, kConsume, {-6, 0, 0}, false}, {33, kPersist, {-6, 0, 1}, false}, {6, kConsume, {0, 0, 0}, false}, {38, kConsume, {0, 0, 0}, false}, {3, kPersist, {0, 0, 0}, false}, {24, kConsume, {0, 0, 0}, true}, {6, kPersist, {0, 0, 0}, false}, {34, kPersist, {-6, -1, 0}, false}, {7, kPersist, {-1, 0, 0}, false}, {9, kPersist, {-1, 0, 0}, false}, {42, kPersist, {-1, 0, 0}, false}, {44, kPersist, {-1, 1, 0}, false}, {41, kFixed, {1, 0, 0}, false}, {43, kPersist, {-1, 0, 0}, false}, {8, kFixed, {0, 0, 0}, false}, {24, kConsume, {0, 0, 0}, true}, {6, kPersist, {0, 0, 0}, false}, {34, kPersist, {-6, -1, 0}, false}, {9, kPersist, {-1, 0, 0}, false}, {27, kPersist, {-1, 0, 0}, false}, {16, kPersist, {-1, 0, 0}, false}, {44, kPersist, {-1, 1, 0}, false}, {41, kFixed, {1, 0, 0}, false}, {43, kPersist, {-1, 0, 0}, false}, {8, kFixed, {0, 0, 0}, false}, {24, kConsume, {0, 0, 0}, true}, {6, kPersist, {0, 0, 0}, false}, {34, kPersist, {-6, -1, 0}, false}, {9, kPersist, {-1, 0, 0}, false}, {27, kPersist, {-1, 0, 0}, false}, {17, kPersist, {-1, 0, 0}, false}, {44, kPersist, {-1, 0, 0}, false}, {41, kFixed, {0, 0, 0}, false}, {24, kConsume, {0, 0, 0}, true}, {6, kPersist, {0, 0, 0}, false}, {34, kPersist, {-6, -1, 0}, false}, {10, kPersist, {-1, 0, 0}, false}, {29, kFixed, {0, 0, 0}, false}, {24, kConsume, {0, 0, 0}, true}, {6, kPersist, {0, 0, 0}, false}, {34, kPersist, {-6, -1, 0}, false}, {12, kPersist, {-1, 0, 0}, false}, {20, kPersist, {-1, 0, 0}, false}, {44, kPersist, {-1, -1, 0}, false}, {29, kFixed, {0, 0, 0}, false}, {24, kConsume, {0, 0, 0}, true}, {6, kPersist, {0, 0, 0}, false}, {34, kPersist, {-6, -1, 0}, false}, {39, kPersist, {0, 0, 0}, false}, {29, kFixed, {0, 0, 0}, false}, {24, kConsume, {0, 0, 0}, true}, {6, kPersist, {0, 0, 0}, false}, {34, kPersist, {-6, -1, 0}, false}, {13, kPersist, {-10, 0, 0}, false}, {43, kPersist, {-1, 1, 0}, false}, {8, kFixed, {1, 0, 0}, false}, {24, kConsume, {0, 0, 0}, true}, {6, kPersist, {0, 0, 0}, false}, {34, kPersist, {-6, -1, 0}, false}, {28, kPersist, {-1, 0, 0}, false}, {40, kPersist, {-1, 0, 0}, false}, {42, kPersist, {-1, 0, 0}, false}, {43, kPersist, {-1, 0, 0}, false}, {8, kFixed, {0, 0, 0}, false}, {23, kConsume, {0, 0, 0}, false}, {26, kPersist, {0, 0, 0}, false}, {38, kConsume, {0, 0, 0}, false}, {6, kConsume, {0, 0, 0}, false}, {25, kPersist, {0, 0, 0}, false}, {38, kConsume, {0, 0, 0}, false}, {15, kConsume, {0, 0, 0}, false}, {25, kPersist, {0, 0, 0}, false}, {14, kConsume, {0, 0, 0}, false}, {6, kPersist, {0, 0, 0}, false}, {34, kPersist, {-6, -1, 0}, false}, {5, kPersist, {0, 0, 0}, false}, {21, kPersist, {0, 0, 0}, false}, {2, kPersist, {0, 0, 0}, false}, {11, kPersist, {-1, 0, 0}, false}, {14, kConsume, {0, 0, 0}, false}, {6, kPersist, {0, 0, 0}, false}, {34, kPersist, {-6, -1, 0}, false}, {7, kPersist, {-1, 0, 0}, false}, {5, kPersist, {0, 0, 0}, false}, {21, kPersist, {0, 0, 0}, false}, {2, kPersist, {0, 0, 0}, false}, {12, kPersist, {-1, 0, 0}, false}, {14, kConsume, {0, 0, 0}, false}, {6, kPersist, {0, 0, 0}, false}, {34, kPersist, {-6, -1, 0}, false}, {5, kPersist, {0, 0, 0}, false}, {21, kPersist, {0, 0, 0}, false}, {1, kPersist, {0, 0, 0}, false}, {19, kPersist, {0, 0, 0}, false}, {14, kConsume, {0, 0, 0}, false}, {6, kPersist, {0, 0, 0}, false}, {34, kPersist, {-6, -1, 0}, false}, {4, kPersist, {0, 0, 0}, false}, {19, kPersist, {0, 0, 0}, false}, {14, kConsume, {0, 0, 0}, false}, {6, kPersist, {0, 0, 0}, false}, {34, kPersist, {-6, -1, 0}, false}, {0, kPersist, {0, 0, 0}, false}, {29, kFixed, {0, 0, 0}, false}, {14, kConsume, {0, 0, 0}, false}, {6, kPersist, {0, 0, 0}, false}, {34, kPersist, {-6, -1, 0}, false}, {22, kPersist, {0, 0, 0}, false}, {19, kPersist, {0, 0, 0}, false}, {14, kConsume, {0, 0, 0}, false}, {6, kPersist, {0, 0, 0}, false}, {34, kPersist, {-6, -1, 0}, false}, {18, kPersist, {0, 0, 0}, false}, {29, kFixed, {0, 0, 0}, false}, {24, kConsume, {0, 0, 0}, true}, {34, kPersist, {-6, -1, 0}, false}};
constexpr Out m5_outs[] = {{6, {0, 0, 0}, kNoPort}, {30, {-6, 0, 0}, kActive}, {37, {-6, -1, 0}, kWant}, {15, {0, 0, 0}, kNoPort}, {15, {0, 0, 0}, kNoPort}, {36, {-6, 0, 1}, kReleased}, {15, {0, 0, 0}, kNoPort}, {32, {-6, 0, 0}, kDone}, {35, {-6, -1, 0}, kNoPort}, {38, {0, 0, 0}, kNoPort}, {23, {0, 0, 0}, kNoPort}, {15, {0, 0, 0}, kNoPort}, {32, {-6, 0, 0}, kDone}, {35, {-6, -1, 0}, kNoPort}, {23, {0, 0, 0}, kNoPort}, {15, {0, 0, 0}, kNoPort}, {14, {0, 0, 0}, kNoPort}};
constexpr Apart m5_apart[] = {{0, 0}};
constexpr Rule m5_rules[] = {
    {"drive", "I drive on to my destination: I ask for the controls.", "", 1.0, 0, 2, 0, 3, 0, 0, 0, 0, -1, false, {0, 0, 0, 0, 0, 0, 0, 0, 0, 0}},
    {"cancel", "Stopped: I drop my goal.", "", 1.0, 2, 2, 3, 1, 0, 0, 0, 0, -1, false, {0, 0, 0, 0, 0, 0, 0, 0, 0, 0}},
    {"cancel_none", "Stopped as I finished: nothing left to drop.", "", 1.0, 4, 2, 4, 1, 0, 0, 0, 0, -1, false, {0, 0, 0, 0, 0, 0, 0, 0, 0, 0}},
    {"released", "I gave {R} back: I say which grant.", "R,G", 1.0, 6, 2, 5, 1, 0, 0, 0, 2, -1, false, {20, 1, 0, 0, 0, 0, 0, 0, 0, 0}},
    {"arrive", "I am there.", "", 1.0, 8, 3, 6, 3, 0, 0, 0, 0, -1, false, {0, 0, 0, 0, 0, 0, 0, 0, 0, 0}},
    {"yield_zone", "The zone ahead is not mine to take and someone comes: I stop before its line.", "C,P", 1.0, 11, 10, 9, 0, 0, 0, 0, 2, -1, false, {9, 10, 0, 0, 0, 0, 0, 0, 0, 0}},
    {"yield_hidden", "The zone ahead is not mine to take, I cannot see its road, and I am too fast or have no room to go on: I stop before it.", "C,P", 1.0, 21, 10, 9, 0, 0, 0, 0, 2, -1, false, {9, 10, 0, 0, 0, 0, 0, 0, 0, 0}},
    {"inch_hidden", "I still cannot see that road, and there is room: I go on at a walk to where I can; never up to the crossing lane.", "P", 1.0, 31, 8, 9, 0, 0, 0, 0, 1, -1, false, {10, 0, 0, 0, 0, 0, 0, 0, 0, 0}},
    {"brake_cross", "A car at the zone ahead has not shown it yields, and we would be there together: I ease off, {R}, so I can still stop short.", "R", 1.0, 39, 5, 9, 0, 0, 0, 0, 1, -1, false, {5, 0, 0, 0, 0, 0, 0, 0, 0, 0}},
    {"brake_cross_late", "The zone ahead is mine, but a car at it has not shown it yields and I am late for it: I ease off, {R}, rather than hold on.", "R", 1.0, 44, 7, 9, 0, 0, 0, 0, 1, -1, false, {5, 0, 0, 0, 0, 0, 0, 0, 0, 0}},
    {"brake_unseen", "I cannot see my own way as far as I would need to stop: I ease off, {R}.", "R", 1.0, 51, 5, 9, 0, 0, 0, 0, 1, -1, false, {5, 0, 0, 0, 0, 0, 0, 0, 0, 0}},
    {"yield_walker", "A walker is at the crossing ahead: I stop before it.", "W,C", 1.0, 56, 6, 9, 0, 0, 0, 0, 2, -1, false, {11, 9, 0, 0, 0, 0, 0, 0, 0, 0}},
    {"yield_merge", "The merge ahead: not my turn, and the other lane comes: I let it in.", "C", 1.0, 62, 8, 9, 0, 0, 0, 0, 1, -1, false, {9, 0, 0, 0, 0, 0, 0, 0, 0, 0}},
    {"take_trip", "I am on a road, and told to go on: I have a trip.", "", 1.0, 70, 2, 9, 1, 0, 0, 0, 0, -1, false, {0, 0, 0, 0, 0, 0, 0, 0, 0, 0}},
    {"end_trip", "I am on no road any more: no trip, and the controls back.", "", 1.0, 72, 3, 10, 4, 0, 0, 0, 0, -1, false, {0, 0, 0, 0, 0, 0, 0, 0, 0, 0}},
    {"drop_trip", "I am on no road any more, and had not begun.", "", 1.0, 75, 3, 14, 2, 0, 0, 0, 0, -1, false, {0, 0, 0, 0, 0, 0, 0, 0, 0, 0}},
    {"accel", "Below what I want, nothing slow ahead, room before the lead: I speed up.", "", 1.0, 78, 7, 16, 0, 0, 0, 1, 0, -1, false, {0, 0, 0, 0, 0, 0, 0, 0, 0, 0}},
    {"keep_cross", "Below what I want, but a car at the zone ahead has not shown it yields: I keep my speed until it does.", "", 1.0, 85, 8, 16, 0, 0, 0, 1, 0, -1, false, {0, 0, 0, 0, 0, 0, 0, 0, 0, 0}},
    {"keep_gap", "Below what I want, but no room to speed up before the lead: I keep my speed.", "", 1.0, 93, 7, 16, 0, 0, 0, 1, 0, -1, false, {0, 0, 0, 0, 0, 0, 0, 0, 0, 0}},
    {"keep_limit", "At what I want: I keep my speed.", "", 1.0, 100, 5, 16, 0, 0, 0, 1, 0, -1, false, {0, 0, 0, 0, 0, 0, 0, 0, 0, 0}},
    {"brake_target", "Above what I want: I ease off, {R}.", "R", 1.0, 105, 5, 16, 0, 0, 0, 1, 1, -1, false, {5, 0, 0, 0, 0, 0, 0, 0, 0, 0}},
    {"keep_lead", "The lead is slow and no lane is free: I follow it.", "", 0.01, 110, 5, 16, 0, 0, 0, 1, 0, -1, false, {0, 0, 0, 0, 0, 0, 0, 0, 0, 0}},
    {"brake_follow", "The lead is closing in on me: I ease off, {R}.", "R", 1.0, 115, 5, 16, 0, 0, 0, 1, 1, -1, false, {5, 0, 0, 0, 0, 0, 0, 0, 0, 0}},
    {"decide", "Nothing calls for a yield, the controls are mine: I go on with the plan.", "", 1.0, 120, 2, 16, 1, 0, 0, 0, 0, 1, false, {0, 0, 0, 0, 0, 0, 0, 0, 0, 0}},
    {"back", "The plan is made: the next beat starts with safety.", "", 1.0, 122, 0, 17, 0, 0, 0, 1, 0, 0, false, {0, 0, 0, 0, 0, 0, 0, 0, 0, 0}}};
constexpr uint16_t m5_rank[] = {1, 2, 3, 4, 5, 6, 7, 8, 13, 10, 12, 9, 11, 14, 15, 16, 17, 30, 31, 24, 25, 32, 33, 26, 27, 34, 35, 28, 29, 18, 19, 20, 21, 22, 23, 36, 37, 38, 39, 40, 41, 42, 43, 44, 45, 46, 47, 48, 49, 50, 51, 52, 53, 54, 55, 56, 60, 59, 58, 57, 64, 62, 61, 65, 66, 63, 67, 71, 69, 68, 72, 73, 70, 74, 78, 76, 75, 79, 80, 77, 81, 94, 95, 96, 97, 86, 87, 88, 89, 82, 83, 84, 85, 98, 99, 100, 101, 102, 103, 104, 105, 90, 91, 92, 93, 106, 107, 108, 109, 113, 111, 110, 114, 115, 112, 116, 120, 118, 117, 121, 122, 119, 123, 136, 137, 138, 139, 128, 129, 130, 131, 124, 125, 126, 127, 140, 141, 142, 143, 144, 145, 146, 147, 132, 133, 134, 135, 148, 149, 150, 151, 155, 153, 152, 156, 157, 154, 158, 159, 160, 161, 162, 163, 164, 165, 170, 167, 169, 166, 168, 171, 172, 173};
constexpr Start m5_starts[] = {{10, 1}, {11, 1}, {42, 1}, {50, 1}, {57, 1}, {101, 1}, {162, 1}, {163, 1}};
// ---- wc: 14 rules, 48 ground events
constexpr const char* m6_tick__status[] = {"running", "success", "failure", "idle"};
constexpr const char* m6_tick__gen[] = {"g0", "g1", "g2", "g3"};
constexpr const char* m6_obj[] = {"lead", "follower", "leadleft", "followleft", "leadright", "followright", "a1", "a2", "a3", "vru1", "vru2", "vru3"};
constexpr const char* m6_side[] = {"left", "right"};
constexpr const char* m6_constel[] = {"same_dir", "opp_dir", "xing_ego_prio", "xing_obj_prio", "xing_same_prio", "unstructured", "not_relevant"};
constexpr const char* m6_resp[] = {"none", "brake_min_correct", "brake_min", "brake_max"};
constexpr const char* m6_before[] = {"none", "long", "lat", "both"};
constexpr const char* m6_xcase[] = {"able_to_stop", "safe_long", "no_overlap", "none"};
constexpr const char* m6_zone[] = {"nextzone"};
constexpr const char* m6_zclass[] = {"none", "far", "near", "at", "in"};
constexpr const char* m6_prio[] = {"ego", "obj", "same"};
constexpr const char* m6_walk[] = {"near", "on"};
constexpr const char* m6_unst[] = {"none", "continue", "drive_away", "brake"};
constexpr const char* m6_sector[] = {"s0", "s1", "s2", "s3", "s4", "s5", "s6", "s7"};
constexpr const char* m6_zrole[] = {"here", "ahead"};
constexpr const char* m6_dir[] = {"n", "e", "s", "w"};
constexpr const char* m6_cause[] = {"person", "narrow"};
constexpr const char* m6_end[] = {"crossing", "road", "unknown", "over_edge", "no_room", "near", "lost", "person", "stop", "brake", "there"};
constexpr const char* m6_dest[] = {"goal", "onward"};
constexpr const char* m6_domain[] = {"responder", "park", "nav", "stream", "way", "planner", "wc"};
constexpr const char* m6_resource[] = {"controls"};
constexpr const char* m6_pace[] = {"normal", "slow", "creep", "stand"};
constexpr const char* m6_wish[] = {"easy", "usual", "brisk"};
constexpr const char* m6_lean[] = {"any", "left", "right"};
constexpr const char* m6_mkind[] = {"road", "object", "person"};
constexpr const char* m6_band[] = {"ok", "close", "too_close", "critical"};
constexpr Type m6_types[] = {{m6_tick__status, 4}, {m6_tick__gen, 4}, {m6_obj, 12}, {m6_side, 2}, {m6_constel, 7}, {m6_resp, 4}, {m6_before, 4}, {m6_xcase, 4}, {m6_zone, 1}, {m6_zclass, 5}, {m6_prio, 3}, {m6_walk, 2}, {m6_unst, 4}, {m6_sector, 8}, {m6_zrole, 2}, {m6_dir, 4}, {m6_cause, 2}, {m6_end, 11}, {m6_dest, 2}, {m6_domain, 7}, {m6_resource, 1}, {m6_pace, 4}, {m6_wish, 3}, {m6_lean, 3}, {m6_mkind, 3}, {m6_band, 4}};
constexpr Pred m6_preds[] = {{"asked_go", 0, 4, 1, {15, 0, 0}, 234, false}, {"beat", 4, 1, 0, {0, 0, 0}, 0, false}, {"curb_dir", 5, 4, 1, {15, 0, 0}, 238, false}, {"go_on", 9, 1, 0, {0, 0, 0}, 242, false}, {"goal_reach", 10, 2, 1, {18, 0, 0}, 243, false}, {"leg_end", 12, 11, 1, {17, 0, 0}, 245, false}, {"margin", 23, 24, 3, {3, 24, 25}, 94, false}, {"may_start", 47, 1, 0, {0, 0, 0}, 256, false}, {"no_start", 48, 11, 1, {17, 0, 0}, 257, false}, {"off", 59, 1, 0, {0, 0, 0}, -1, false}, {"on", 60, 1, 0, {0, 0, 0}, -1, false}, {"open_dir", 61, 4, 1, {15, 0, 0}, 268, false}, {"pace", 65, 4, 1, {21, 0, 0}, 272, false}, {"person_drives", 69, 1, 0, {0, 0, 0}, 58, false}, {"place", 70, 2, 1, {18, 0, 0}, 276, false}, {"stands", 72, 1, 0, {0, 0, 0}, 278, false}, {"stop_now", 73, 1, 0, {0, 0, 0}, 68, false}};
constexpr Lit m6_lits[] = {{3, kConsume, {0, 0, 0}, true}, {9, kConsume, {0, 0, 0}, false}, {7, kPersist, {0, 0, 0}, false}, {14, kPersist, {0, 0, 0}, false}, {10, kPersist, {0, 0, 0}, false}, {4, kConsume, {0, 0, 0}, true}, {9, kPersist, {0, 0, 0}, false}, {4, kConsume, {0, 0, 0}, true}, {3, kConsume, {0, 0, 0}, true}, {7, kPersist, {0, 0, 0}, false}, {10, kPersist, {0, 0, 0}, false}, {3, kConsume, {0, 0, 0}, true}, {9, kPersist, {0, 0, 0}, false}, {8, kPersist, {0, 0, 0}, false}, {16, kConsume, {0, 0, 0}, true}, {10, kConsume, {0, 0, 0}, false}, {16, kConsume, {0, 0, 0}, true}, {9, kPersist, {0, 0, 0}, false}, {10, kConsume, {0, 0, 0}, false}, {5, kPersist, {0, 0, 0}, false}, {10, kConsume, {0, 0, 0}, false}, {15, kPersist, {0, 0, 0}, false}, {6, kPersist, {0, -1, -4}, false}, {10, kConsume, {0, 0, 0}, false}, {15, kPersist, {0, 0, 0}, false}, {6, kPersist, {0, -2, -4}, false}, {10, kConsume, {0, 0, 0}, false}, {13, kPersist, {0, 0, 0}, false}, {0, kConsume, {0, 0, 0}, true}, {2, kPersist, {0, 0, 0}, false}, {0, kConsume, {0, 0, 0}, true}, {11, kPersist, {0, 0, 0}, false}, {1, kConsume, {0, 0, 0}, true}, {10, kPersist, {0, 0, 0}, false}, {12, kPersist, {0, 0, 0}, false}};
constexpr Out m6_outs[] = {{10, {0, 0, 0}, kNoPort}, {9, {0, 0, 0}, kNoPort}, {9, {0, 0, 0}, kNoPort}, {9, {0, 0, 0}, kNoPort}, {9, {0, 0, 0}, kNoPort}, {9, {0, 0, 0}, kNoPort}};
constexpr Apart m6_apart[] = {{0, 0}};
constexpr Rule m6_rules[] = {
    {"start", "The person starts me: I go to {D}.", "D", 1.0, 0, 4, 0, 1, 0, 0, 0, 1, -1, false, {18, 0, 0, 0, 0, 0, 0, 0, 0, 0}},
    {"reach", "The person asks for {D} instead: I go there.", "D", 1.0, 4, 2, 1, 0, 0, 0, 0, 1, -1, false, {18, 0, 0, 0, 0, 0, 0, 0, 0, 0}},
    {"note_place", "The person names {D}: I note it, and go there once I am started.", "D", 1.0, 6, 2, 1, 0, 0, 0, 0, 1, -1, false, {18, 0, 0, 0, 0, 0, 0, 0, 0, 0}},
    {"drives_already", "The person starts me, and I drive already: nothing to do.", "", 1.0, 8, 3, 1, 0, 0, 0, 0, 0, -1, false, {0, 0, 0, 0, 0, 0, 0, 0, 0, 0}},
    {"refuse_start", "The person starts me, but I do not start now ({C}).", "C", 1.0, 11, 3, 1, 0, 0, 0, 0, 1, -1, false, {17, 0, 0, 0, 0, 0, 0, 0, 0, 0}},
    {"reach_none", "The person says stop: I stop, and I do not start again by myself.", "", 1.0, 14, 2, 1, 1, 0, 0, 0, 0, -1, false, {0, 0, 0, 0, 0, 0, 0, 0, 0, 0}},
    {"ignore_stop", "The person says stop, and I do not drive: nothing to do.", "", 1.0, 16, 2, 2, 0, 0, 0, 0, 0, -1, false, {0, 0, 0, 0, 0, 0, 0, 0, 0, 0}},
    {"hand_over", "My way ends here ({C}). I have stopped: please take over.", "C", 1.0, 18, 2, 2, 1, 0, 0, 0, 1, -1, false, {17, 0, 0, 0, 0, 0, 0, 0, 0, 0}},
    {"hand_over_road", "The road is too near on my {S}. I have stopped: please take over.", "S", 1.0, 20, 3, 3, 1, 0, 0, 0, 1, -1, false, {3, 0, 0, 0, 0, 0, 0, 0, 0, 0}},
    {"hand_over_object", "Something is too near on my {S}. I have stopped: please take over.", "S", 1.0, 23, 3, 4, 1, 0, 0, 0, 1, -1, false, {3, 0, 0, 0, 0, 0, 0, 0, 0, 0}},
    {"taken_over", "A person drives: I am out of it until I am started again.", "", 1.0, 26, 2, 5, 1, 0, 0, 0, 0, -1, false, {0, 0, 0, 0, 0, 0, 0, 0, 0, 0}},
    {"refuse_go", "The gate: going {D} from here crosses a curb or enters a road. I refuse.", "D", 1.0, 28, 2, 6, 0, 0, 0, 0, 1, -1, false, {15, 0, 0, 0, 0, 0, 0, 0, 0, 0}},
    {"ignore_go", "Going {D} is open; the route is the mover's, so it needs nothing of me.", "D", 1.0, 30, 2, 6, 0, 0, 0, 0, 1, -1, false, {15, 0, 0, 0, 0, 0, 0, 0, 0, 0}},
    {"paced", "I may move, {P}.", "P", 1.0, 32, 3, 6, 0, 0, 0, 0, 1, -1, false, {21, 0, 0, 0, 0, 0, 0, 0, 0, 0}}};
constexpr uint16_t m6_rank[] = {2, 1, 3, 4, 5, 7, 6, 8, 9, 10, 11, 12, 14, 20, 23, 18, 17, 16, 15, 19, 21, 13, 22, 34, 32, 35, 33, 26, 24, 27, 25, 30, 28, 31, 29, 46, 44, 47, 45, 38, 36, 39, 37, 42, 40, 43, 41, 48, 50, 56, 59, 54, 53, 52, 51, 55, 57, 49, 58, 60, 61, 63, 62, 64, 65, 67, 68, 66, 69, 70, 71, 72, 73, 74};
constexpr Start m6_starts[] = {{59, 1}};
// ---- chair_director: 38 rules, 33845 ground events
constexpr const char* m7_tick__status[] = {"running", "success", "failure", "idle"};
constexpr const char* m7_tick__gen[] = {"g0", "g1", "g2", "g3"};
constexpr const char* m7_age[] = {"a0", "a1", "a2", "a3"};
constexpr const char* m7_grant_cause[] = {"asked", "woken"};
constexpr const char* m7_ticket[] = {"t0", "t1", "t2", "t3", "t4", "t5", "t6", "t7"};
constexpr const char* m7_domain[] = {"responder", "park", "nav", "stream", "way", "planner", "wc"};
constexpr const char* m7_resource[] = {"controls"};
constexpr const char* m7_kind[] = {"none"};
constexpr Type m7_types[] = {{m7_tick__status, 4}, {m7_tick__gen, 4}, {m7_age, 4}, {m7_grant_cause, 2}, {m7_ticket, 8}, {m7_domain, 7}, {m7_resource, 1}, {m7_kind, 1}};
constexpr Pred m7_preds[] = {{"age_of", 0, 28, 2, {5, 2, 0}, -1, false}, {"changed", 28, 7, 1, {5, 0, 0}, -1, false}, {"commit", 35, 7, 2, {5, 6, 0}, -1, false}, {"free", 42, 1, 1, {6, 0, 0}, -1, false}, {"gen", 43, 8, 3, {6, 1, 3}, -1, false}, {"gnext", 51, 16, 2, {1, 1, 0}, -1, false}, {"held", 67, 28, 2, {5, 2, 0}, -1, false}, {"holder", 95, 7, 2, {5, 6, 0}, -1, false}, {"issue", 102, 8, 2, {6, 4, 0}, -1, false}, {"late_release", 110, 7, 2, {5, 6, 0}, -1, false}, {"mature_grant", 117, 4, 1, {2, 0, 0}, -1, false}, {"nocommit", 121, 7, 1, {5, 0, 0}, -1, false}, {"offpath", 128, 7, 1, {5, 0, 0}, -1, false}, {"older", 135, 16, 2, {2, 2, 0}, -1, false}, {"owed", 151, 7, 2, {5, 6, 0}, -1, false}, {"owing", 158, 7, 2, {5, 6, 0}, -1, false}, {"path", 165, 7, 1, {5, 0, 0}, -1, false}, {"priority", 172, 49, 2, {5, 5, 0}, -1, false}, {"queued", 221, 56, 3, {5, 6, 4}, -1, false}, {"serving", 277, 8, 2, {6, 4, 0}, -1, false}, {"skipped", 285, 8, 2, {6, 4, 0}, -1, false}, {"tick", 293, 1, 0, {0, 0, 0}, -1, false}, {"tick__active", 294, 7, 1, {5, 0, 0}, -1, false}, {"tick__cancel", 301, 7, 1, {5, 0, 0}, -1, true}, {"tick__committed", 308, 7, 2, {5, 6, 0}, -1, false}, {"tick__done", 315, 7, 1, {5, 0, 0}, -1, false}, {"tick__gen", 322, 28, 3, {5, 6, 1}, -1, true}, {"tick__goal", 350, 7, 1, {5, 0, 0}, -1, false}, {"tick__grant", 357, 7, 2, {5, 6, 0}, -1, true}, {"tick__released", 364, 28, 3, {5, 6, 1}, -1, false}, {"tick__revoke", 392, 7, 2, {5, 6, 0}, -1, true}, {"tick__stop", 399, 1, 0, {0, 0, 0}, -1, false}, {"tick__stuck", 400, 7, 1, {5, 0, 0}, -1, false}, {"tick__want", 407, 7, 2, {5, 6, 0}, -1, false}, {"tick__yield", 414, 7, 2, {5, 6, 0}, -1, false}, {"tick_s", 421, 7, 1, {5, 0, 0}, -1, false}, {"tnext", 428, 64, 2, {4, 4, 0}, -1, false}, {"top", 492, 4, 1, {2, 0, 0}, -1, false}, {"young_grant", 496, 4, 1, {2, 0, 0}, -1, false}};
constexpr Lit m7_lits[] = {{3, kConsume, {1, 0, 0}, false}, {19, kConsume, {1, 2, 0}, false}, {18, kConsume, {0, 1, 2}, false}, {4, kConsume, {1, 4, 5}, false}, {5, kFixed, {4, 6, 0}, false}, {36, kFixed, {2, 3, 0}, false}, {7, kConsume, {3, 1, 0}, false}, {6, kConsume, {3, 4, 0}, false}, {8, kConsume, {1, 5, 0}, false}, {4, kConsume, {1, 7, 8}, false}, {18, kConsume, {0, 1, 2}, false}, {17, kFixed, {0, 3, 0}, false}, {5, kFixed, {7, 9, 0}, false}, {36, kFixed, {5, 6, 0}, false}, {20, kConsume, {0, 1, 0}, false}, {19, kConsume, {0, 1, 0}, false}, {36, kFixed, {1, 2, 0}, false}, {7, kConsume, {0, 1, 0}, false}, {29, kConsume, {0, 1, 2}, false}, {4, kPersist, {1, 2, 3}, false}, {6, kConsume, {0, 4, 0}, false}, {10, kFixed, {4, 0, 0}, false}, {7, kPersist, {0, 1, 0}, false}, {29, kConsume, {0, 1, 2}, false}, {4, kPersist, {1, 2, 3}, false}, {6, kPersist, {0, 4, 0}, false}, {38, kFixed, {4, 0, 0}, false}, {4, kPersist, {1, 3, 4}, false}, {29, kConsume, {0, 1, 2}, false}, {18, kConsume, {0, 1, 5}, false}, {4, kPersist, {1, 3, -1}, false}, {7, kPersist, {0, 1, 0}, false}, {29, kConsume, {0, 1, 2}, false}, {3, kPersist, {1, 0, 0}, false}, {9, kConsume, {0, 1, 0}, false}, {9, kConsume, {0, 1, 0}, false}, {7, kPersist, {2, 1, 0}, false}, {9, kConsume, {0, 1, 0}, false}, {7, kConsume, {0, 1, 0}, false}, {6, kConsume, {0, 2, 0}, false}, {10, kFixed, {2, 0, 0}, false}, {32, kConsume, {0, 0, 0}, false}, {7, kConsume, {0, 1, 0}, false}, {6, kConsume, {0, 2, 0}, false}, {31, kPersist, {0, 0, 0}, false}, {16, kConsume, {0, 0, 0}, false}, {27, kConsume, {0, 0, 0}, false}, {31, kPersist, {0, 0, 0}, false}, {7, kConsume, {0, 1, 0}, false}, {11, kPersist, {0, 0, 0}, false}, {6, kConsume, {0, 2, 0}, false}, {19, kPersist, {1, 3, 0}, false}, {8, kPersist, {1, 3, 0}, false}, {31, kPersist, {0, 0, 0}, false}, {18, kConsume, {0, 1, 2}, false}, {24, kConsume, {0, 1, 0}, false}, {11, kConsume, {0, 0, 0}, false}, {24, kConsume, {0, 1, 0}, false}, {2, kPersist, {0, 1, 0}, false}, {34, kConsume, {0, 1, 0}, false}, {2, kConsume, {0, 1, 0}, false}, {31, kPersist, {0, 0, 0}, false}, {2, kConsume, {0, 1, 0}, false}, {7, kPersist, {0, 1, 0}, false}, {34, kConsume, {0, 1, 0}, false}, {15, kConsume, {0, 1, 0}, false}, {14, kConsume, {0, 1, 0}, false}, {7, kConsume, {0, 1, 0}, false}, {6, kConsume, {0, 2, 0}, false}, {31, kPersist, {0, 0, 0}, false}, {14, kConsume, {0, 1, 0}, false}, {21, kConsume, {0, 0, 0}, false}, {6, kConsume, {0, 1, 0}, false}, {13, kFixed, {1, 2, 0}, false}, {21, kConsume, {0, 0, 0}, false}, {6, kPersist, {0, 1, 0}, false}, {37, kFixed, {1, 0, 0}, false}, {21, kConsume, {0, 0, 0}, false}, {3, kPersist, {0, 0, 0}, false}, {1, kConsume, {0, 0, 0}, false}, {0, kConsume, {0, 1, 0}, false}, {35, kConsume, {0, 0, 0}, false}, {0, kConsume, {0, 1, 0}, false}, {13, kFixed, {1, 2, 0}, false}, {35, kConsume, {0, 0, 0}, false}, {0, kPersist, {0, 1, 0}, false}, {37, kFixed, {1, 0, 0}, false}, {22, kConsume, {0, 0, 0}, false}, {12, kConsume, {0, 0, 0}, false}, {22, kConsume, {0, 0, 0}, false}, {16, kPersist, {0, 0, 0}, false}, {25, kConsume, {0, 0, 0}, false}, {16, kConsume, {0, 0, 0}, false}, {27, kConsume, {0, 0, 0}, false}, {25, kConsume, {0, 0, 0}, false}, {12, kPersist, {0, 0, 0}, false}, {33, kConsume, {0, 1, 0}, false}, {8, kConsume, {1, 2, 0}, false}, {36, kFixed, {2, 3, 0}, false}, {4, kPersist, {1, 3, 4}, false}, {29, kConsume, {0, 1, 2}, false}, {3, kPersist, {1, 0, 0}, false}, {29, kConsume, {0, 1, 2}, false}, {7, kPersist, {3, 1, 0}, false}, {29, kConsume, {0, 1, 2}, false}, {29, kPersist, {0, 1, 2}, false}, {33, kPersist, {0, 1, 0}, false}};
constexpr Out m7_outs[] = {{7, {0, 1, 0}, kNoPort}, {6, {0, -1, 0}, kNoPort}, {28, {0, 1, 0}, kGrant}, {19, {1, 3, 0}, kNoPort}, {4, {1, 6, -1}, kNoPort}, {26, {0, 1, 6}, kGen}, {7, {0, 1, 0}, kNoPort}, {6, {0, -1, 0}, kNoPort}, {30, {3, 1, 0}, kRevoke}, {28, {0, 1, 0}, kGrant}, {20, {1, 2, 0}, kNoPort}, {18, {3, 1, 5}, kNoPort}, {8, {1, 6, 0}, kNoPort}, {4, {1, 9, -1}, kNoPort}, {26, {0, 1, 9}, kGen}, {19, {0, 2, 0}, kNoPort}, {3, {1, 0, 0}, kNoPort}, {30, {0, 1, 0}, kRevoke}, {9, {0, 1, 0}, kNoPort}, {20, {1, 5, 0}, kNoPort}, {9, {0, 1, 0}, kNoPort}, {3, {1, 0, 0}, kNoPort}, {30, {0, 1, 0}, kRevoke}, {3, {1, 0, 0}, kNoPort}, {30, {0, 1, 0}, kRevoke}, {23, {0, 0, 0}, kCancel}, {12, {0, 0, 0}, kNoPort}, {3, {1, 0, 0}, kNoPort}, {30, {0, 1, 0}, kRevoke}, {20, {1, 2, 0}, kNoPort}, {2, {0, 1, 0}, kNoPort}, {11, {0, 0, 0}, kNoPort}, {15, {0, 1, 0}, kNoPort}, {11, {0, 0, 0}, kNoPort}, {14, {0, 1, 0}, kNoPort}, {3, {1, 0, 0}, kNoPort}, {30, {0, 1, 0}, kRevoke}, {6, {0, 2, 0}, kNoPort}, {0, {0, -1, 0}, kNoPort}, {0, {0, 2, 0}, kNoPort}, {16, {0, 0, 0}, kNoPort}, {27, {0, 0, 0}, kNoPort}, {12, {0, 0, 0}, kNoPort}, {18, {0, 1, 2}, kNoPort}, {8, {1, 3, 0}, kNoPort}};
constexpr Apart m7_apart[] = {{2, 3}, {2, 3}, {0, 2}, {2, 3}, {0, 3}};
constexpr Rule m7_rules[] = {
    {"grant_on_want", "{R} is free and it is {D}'s turn: {D} holds it.", "D,R,T,T2,G,K,G2", 1.0, 0, 6, 0, 6, 0, 0, 0, 7, -1, false, {5, 6, 4, 4, 1, 3, 1, 0, 0, 0}},
    {"preempt", "{D} comes first: it takes {R} from {X}, who takes a new ticket.", "D,R,T,X,A,T3,T4,G,K,G2", 1.0, 6, 8, 6, 9, 0, 0, 0, 10, -1, false, {5, 6, 4, 5, 2, 4, 4, 1, 3, 1}},
    {"skip_ticket", "{D}'s turn was taken by priority: the next ticket's turn.", "R,T,T2", 1.0, 14, 3, 15, 1, 0, 0, 0, 3, -1, false, {6, 4, 4, 0, 0, 0, 0, 0, 0, 0}},
    {"release_on_report", "{D} gives {R} back.", "D,R,G,K,A", 1.0, 17, 5, 16, 2, 0, 0, 0, 5, -1, false, {5, 6, 1, 3, 2, 0, 0, 0, 0, 0}},
    {"release_report_wait", "{D} gives {R} back while its grant is young: the release waits.", "D,R,G,K,A", 1.0, 22, 5, 18, 1, 0, 0, 0, 5, -1, false, {5, 6, 1, 3, 2, 0, 0, 0, 0, 0}},
    {"unwant", "{D} is done with a grant that is over, and waits with a ticket: it no longer asks for {R}.", "D,R,G,G2,K,T", 1.0, 27, 3, 19, 1, 0, 1, 0, 6, -1, false, {5, 6, 1, 1, 3, 4, 0, 0, 0, 0}},
    {"release_crossed", "{D} was done before it saw the grant it asked for: that grant is over too, once old enough.", "D,R,G,G2", 1.0, 30, 3, 20, 1, 1, 1, 0, 4, -1, false, {5, 6, 1, 1, 0, 0, 0, 0, 0, 0}},
    {"late_release_free", "{D}'s release waited; {R} is free now.", "D,R", 1.0, 33, 2, 21, 0, 2, 0, 0, 2, -1, false, {5, 6, 0, 0, 0, 0, 0, 0, 0, 0}},
    {"late_release_other", "{D}'s release waited; {X} holds {R} now.", "D,R,X", 1.0, 35, 2, 21, 0, 2, 1, 0, 3, -1, false, {5, 6, 5, 0, 0, 0, 0, 0, 0, 0}},
    {"release_report_late", "{D}'s grant is old enough: {R} is free.", "D,R,A", 1.0, 37, 4, 21, 2, 3, 0, 0, 3, -1, false, {5, 6, 2, 0, 0, 0, 0, 0, 0, 0}},
    {"release_stuck", "{D} is stuck: {R} is free.", "D,R,A", 1.0, 41, 3, 23, 2, 3, 0, 0, 3, -1, false, {5, 6, 2, 0, 0, 0, 0, 0, 0, 0}},
    {"stop_cancel", "Stopped: {D}'s goal is cancelled.", "D", 1.0, 44, 3, 25, 2, 3, 0, 0, 1, -1, false, {5, 0, 0, 0, 0, 0, 0, 0, 0, 0}},
    {"stop_release", "Stopped: no ticket for {R} is left, {R} is free.", "D,R,A,T", 1.0, 47, 6, 27, 2, 3, 0, 0, 4, -1, false, {5, 6, 2, 4, 0, 0, 0, 0, 0, 0}},
    {"stop_dequeue", "Stopped: {D}'s ticket for {R} is passed over.", "D,R,T", 1.0, 53, 2, 29, 1, 3, 0, 0, 3, -1, false, {5, 6, 4, 0, 0, 0, 0, 0, 0, 0}},
    {"commit_on", "{D}'s action on {R} is atomic.", "D,R", 1.0, 55, 2, 30, 1, 3, 0, 0, 2, -1, false, {5, 6, 0, 0, 0, 0, 0, 0, 0, 0}},
    {"commit_more", "{D} says again that its action on {R} is atomic.", "D,R", 1.0, 57, 2, 31, 0, 3, 0, 0, 2, -1, false, {5, 6, 0, 0, 0, 0, 0, 0, 0, 0}},
    {"commit_off", "{D}'s atomic action on {R} is over.", "D,R", 1.0, 59, 2, 31, 1, 3, 0, 0, 2, -1, false, {5, 6, 0, 0, 0, 0, 0, 0, 0, 0}},
    {"stop_committed", "Stopped: {D}'s action on {R} is atomic, its revoke waits.", "D,R", 1.0, 61, 3, 32, 1, 3, 0, 0, 2, -1, false, {5, 6, 0, 0, 0, 0, 0, 0, 0, 0}},
    {"yield_owing", "{D}'s atomic action on {R} is over, and a stop came: the revoke is owed.", "D,R", 1.0, 64, 2, 33, 2, 3, 0, 0, 2, -1, false, {5, 6, 0, 0, 0, 0, 0, 0, 0, 0}},
    {"owed_release", "The stop's revoke: {R} is free.", "D,R,A", 1.0, 66, 3, 35, 2, 3, 0, 0, 3, -1, false, {5, 6, 2, 0, 0, 0, 0, 0, 0, 0}},
    {"owed_drop", "Stopped again: what was owed is this stop's.", "D,R", 1.0, 69, 2, 37, 0, 3, 0, 0, 2, -1, false, {5, 6, 0, 0, 0, 0, 0, 0, 0, 0}},
    {"age_grant", "A tick: {D}'s grant is older.", "D,A,B", 1.0, 71, 3, 37, 1, 3, 0, 0, 3, -1, false, {5, 2, 2, 0, 0, 0, 0, 0, 0, 0}},
    {"age_grant_top", "A tick: {D}'s grant is as old as it counts.", "D,A", 1.0, 74, 3, 38, 0, 3, 0, 0, 2, -1, false, {5, 2, 0, 0, 0, 0, 0, 0, 0, 0}},
    {"tick_free", "A tick: {R} is free.", "R", 1.0, 77, 2, 38, 0, 3, 0, 0, 1, -1, false, {6, 0, 0, 0, 0, 0, 0, 0, 0, 0}},
    {"status_reset", "{D}'s status changed: its age starts again.", "D,A", 1.0, 79, 2, 38, 1, 3, 0, 0, 2, -1, false, {5, 2, 0, 0, 0, 0, 0, 0, 0, 0}},
    {"status_age", "A tick: {D}'s status is older.", "D,A,B", 1.0, 81, 3, 39, 1, 3, 0, 0, 3, -1, false, {5, 2, 2, 0, 0, 0, 0, 0, 0, 0}},
    {"status_top", "A tick: {D}'s status is as old as it counts.", "D,A", 1.0, 84, 3, 40, 0, 3, 0, 0, 2, -1, false, {5, 2, 0, 0, 0, 0, 0, 0, 0, 0}},
    {"path_push", "{D} is active: on the path.", "D", 1.0, 87, 2, 40, 2, 3, 0, 0, 1, -1, false, {5, 0, 0, 0, 0, 0, 0, 0, 0, 0}},
    {"active_more", "{D} is active, and on the path already.", "D", 1.0, 89, 2, 42, 0, 3, 0, 0, 1, -1, false, {5, 0, 0, 0, 0, 0, 0, 0, 0, 0}},
    {"path_pop", "{D} is done: off the path.", "D", 1.0, 91, 3, 42, 1, 3, 0, 0, 1, -1, false, {5, 0, 0, 0, 0, 0, 0, 0, 0, 0}},
    {"done_off", "{D} is done, and off the path already.", "D", 1.0, 94, 2, 43, 0, 3, 0, 0, 1, -1, false, {5, 0, 0, 0, 0, 0, 0, 0, 0, 0}},
    {"want_queue", "{D} asks for {R}: it takes a ticket.", "D,R,T,T2", 1.0, 96, 3, 43, 2, 3, 0, 1, 4, -1, false, {5, 6, 4, 4, 0, 0, 0, 0, 0, 0}},
    {"release_old", "{D} released a grant that is over: the release is stale.", "D,R,G,G2,K", 1.0, 99, 2, 45, 0, 3, 1, 1, 5, -1, false, {5, 6, 1, 1, 3, 0, 0, 0, 0, 0}},
    {"release_on_free", "{D} released {R}, and {R} is free already: the release is stale.", "D,R,G", 1.0, 101, 2, 45, 0, 4, 0, 1, 3, -1, false, {5, 6, 1, 0, 0, 0, 0, 0, 0, 0}},
    {"release_other", "{D} released {R}, and {X} holds it: the release is stale.", "D,R,G,X", 1.0, 103, 2, 45, 0, 4, 1, 1, 4, -1, false, {5, 6, 1, 5, 0, 0, 0, 0, 0, 0}},
    {"to_settle", "A release is left over.", "D,R,G", 1.0, 105, 1, 45, 0, 5, 0, 0, 3, 1, false, {5, 6, 1, 0, 0, 0, 0, 0, 0, 0}},
    {"to_settle_want", "A request is in.", "D,R", 1.0, 106, 1, 45, 0, 5, 0, 0, 2, 1, false, {5, 6, 0, 0, 0, 0, 0, 0, 0, 0}},
    {"from_settle", "Back to the beat.", "", 1.0, 107, 0, 45, 0, 5, 0, 1, 0, 0, false, {0, 0, 0, 0, 0, 0, 0, 0, 0, 0}}};
constexpr uint16_t m7_rank[] = {13, 14, 15, 16, 5, 6, 7, 8, 1, 2, 3, 4, 17, 18, 19, 20, 21, 22, 23, 24, 9, 10, 11, 12, 25, 26, 27, 28, 32, 30, 29, 33, 34, 31, 35, 39, 37, 36, 40, 41, 38, 42, 43, 44, 45, 46, 47, 48, 49, 50, 51, 52, 53, 54, 55, 56, 57, 58, 59, 60, 61, 62, 63, 64, 65, 66, 67, 80, 81, 82, 83, 72, 73, 74, 75, 68, 69, 70, 71, 84, 85, 86, 87, 88, 89, 90, 91, 76, 77, 78, 79, 92, 93, 94, 95, 99, 97, 96, 100, 101, 98, 102, 103, 104, 105, 106, 107, 108, 109, 110, 114, 112, 111, 115, 116, 113, 117, 118, 119, 120, 121, 125, 123, 122, 126, 127, 124, 128, 132, 130, 129, 133, 134, 131, 135, 136, 137, 138, 139, 140, 141, 142, 143, 144, 145, 146, 147, 148, 149, 150, 151, 155, 153, 152, 156, 157, 154, 158, 162, 160, 159, 163, 164, 161, 165, 169, 167, 166, 170, 171, 168, 172, 197, 195, 194, 198, 199, 196, 200, 183, 181, 180, 184, 185, 182, 186, 176, 174, 173, 177, 178, 175, 179, 204, 202, 201, 205, 206, 203, 207, 211, 209, 208, 212, 213, 210, 214, 190, 188, 187, 191, 192, 189, 193, 218, 216, 215, 219, 220, 217, 221, 246, 247, 248, 249, 250, 251, 252, 253, 230, 231, 232, 233, 234, 235, 236, 237, 222, 223, 224, 225, 226, 227, 228, 229, 254, 255, 256, 257, 258, 259, 260, 261, 262, 263, 264, 265, 266, 267, 268, 269, 238, 239, 240, 241, 242, 243, 244, 245, 270, 271, 272, 273, 274, 275, 276, 277, 278, 279, 280, 281, 282, 283, 284, 285, 286, 287, 288, 289, 290, 291, 292, 293, 294, 298, 296, 295, 299, 300, 297, 301, 305, 303, 302, 306, 307, 304, 308, 312, 310, 309, 313, 314, 311, 315, 319, 317, 316, 320, 321, 318, 322, 335, 336, 337, 338, 327, 328, 329, 330, 323, 324, 325, 326, 339, 340, 341, 342, 343, 344, 345, 346, 331, 332, 333, 334, 347, 348, 349, 350, 354, 352, 351, 355, 356, 353, 357, 361, 359, 358, 362, 363, 360, 364, 377, 378, 379, 380, 369, 370, 371, 372, 365, 366, 367, 368, 381, 382, 383, 384, 385, 386, 387, 388, 373, 374, 375, 376, 389, 390, 391, 392, 396, 394, 393, 397, 398, 395, 399, 400, 404, 402, 401, 405, 406, 403, 407, 411, 409, 408, 412, 413, 410, 414, 418, 416, 415, 419, 420, 417, 421, 425, 423, 422, 426, 427, 424, 428, 429, 430, 431, 432, 433, 434, 435, 436, 437, 438, 439, 440, 441, 442, 443, 444, 445, 446, 447, 448, 449, 450, 451, 452, 453, 454, 455, 456, 457, 458, 459, 460, 461, 462, 463, 464, 465, 466, 467, 468, 469, 470, 471, 472, 473, 474, 475, 476, 477, 478, 479, 480, 481, 482, 483, 484, 485, 486, 487, 488, 489, 490, 491, 492, 493, 494, 495, 496, 497, 498, 499, 500};
constexpr Start m7_starts[] = {{0, 1}, {4, 1}, {8, 1}, {12, 1}, {16, 1}, {20, 1}, {24, 1}, {42, 1}, {44, 1}, {52, 1}, {57, 1}, {62, 1}, {63, 1}, {102, 1}, {119, 1}, {120, 1}, {121, 1}, {122, 1}, {123, 1}, {124, 1}, {125, 1}, {126, 1}, {127, 1}, {128, 1}, {129, 1}, {130, 1}, {131, 1}, {132, 1}, {133, 1}, {134, 1}, {136, 1}, {141, 1}, {146, 1}, {173, 1}, {174, 1}, {175, 1}, {176, 1}, {177, 1}, {181, 1}, {182, 1}, {183, 1}, {184, 1}, {189, 1}, {190, 1}, {191, 1}, {197, 1}, {198, 1}, {205, 1}, {277, 1}, {429, 1}, {438, 1}, {447, 1}, {456, 1}, {465, 1}, {474, 1}, {483, 1}, {484, 1}, {495, 1}, {496, 1}, {497, 1}};
constexpr Member kMembersOf[] = {
    {"responder", m0_types, m0_preds, m0_rules, m0_lits, m0_outs, m0_apart, m0_rank, m0_starts, 21, 15, 137, 7, 2, 1, 7, 16, 15, 13},
    {"park", m1_types, m1_preds, m1_rules, m1_lits, m1_outs, m1_apart, m1_rank, m1_starts, 39, 43, 313, 20, 4, 1, 15, 30, 29, 27},
    {"nav", m2_types, m2_preds, m2_rules, m2_lits, m2_outs, m2_apart, m2_rank, m2_starts, 27, 25, 155, 2, 4, 2, 10, 18, 17, 15},
    {"stream", m3_types, m3_preds, m3_rules, m3_lits, m3_outs, m3_apart, m3_rank, m3_starts, 29, 24, 285, 17, 4, 2, 13, 23, 22, 20},
    {"way", m4_types, m4_preds, m4_rules, m4_lits, m4_outs, m4_apart, m4_rank, m4_starts, 16, 6, 110, 2, 2, 1, 4, 10, 9, 7},
    {"planner", m5_types, m5_preds, m5_rules, m5_lits, m5_outs, m5_apart, m5_rank, m5_starts, 45, 25, 173, 8, 3, 2, 24, 34, 33, 31},
    {"wc", m6_types, m6_preds, m6_rules, m6_lits, m6_outs, m6_apart, m6_rank, m6_starts, 17, 14, 74, 1, 4, 1, -1, -1, -1, -1},
    {"chair_director", m7_types, m7_preds, m7_rules, m7_lits, m7_outs, m7_apart, m7_rank, m7_starts, 39, 38, 500, 60, 1, 2, -1, 28, 26, 23}};
constexpr Image kImage = {"chair_all", "ff151f60eb73", kMembersOf, 8, 279, 31, 21, 35, 1, -1, 0, 33, 29, 22, 25};

}  // namespace rules::all
