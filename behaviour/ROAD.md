# The chair against the road

One line for each rule, command, reading, word, type and number of the two. The road is metis-catalog `domains/road` (the rules) and
metis-worlds `road/` (its host), at the commits of `world/*.pin`; the chair is this folder. `check.sh align` fails when a line is missing or untrue, when
a road rule is overridden, or when these pins fall behind the road's (`tests/test_road_table.py`, `tools/road_pins.py`).

- **same**: the road's, by name, with the same meaning. **parameter**: the road's with the chair's numbers.
- **added**: the chair's own: people, the kerb, the road's edge, the goal, who drives. **left out**: the road has it, the chair does not.
- **deviates**: the chair says something else than the road under the same name. Each one needs a reason, or it is a fault.

89 same, 31 parameter, 74 added, 83 left out, 3 deviates.

Removed on 2026-12-30, all accidental: the older pins; the restrictor that knew only `brake_min`; `inch_hidden`, a command that would have
stopped the program; `keep_gap`, `keep_lead` and `keep_cross`, which made a standing chair start; safety facts about roles nobody fills; a `go` command no
rule gives; the names `asked_start` and `veto` for the road's `go_on` and `stop_now`.

Must stay as they are, whatever the road does: the chair never enters a road by itself; it stops and hands over; after a person's stop
only a person starts it; the limits of chariot-device hold over everything here.

## Rules
<!-- table: rules -->
| rule | unit | chair | why |
|---|---|---|---|
| `guard` | responder_domain | same |  |
| `guard_left` | responder_domain | same | never fires: no lane change |
| `guard_right` | responder_domain | same | never fires: no lane change |
| `guard_away` | responder_domain | same |  |
| `cancel_away` | responder_domain | same |  |
| `cancel` | responder_domain | same |  |
| `cancel_none` | responder_domain | same |  |
| `released` | responder_domain | same |  |
| `brake_lon` | responder_domain | same |  |
| `stop_lat_left` | responder_domain | same | never fires: no lane change |
| `stop_lat_right` | responder_domain | same | never fires: no lane change |
| `drive_away` | responder_domain | same | here also for people too close |
| `away_done` | responder_domain | same |  |
| `stand_down` | responder_domain | same |  |
| `drive` | planner_domain | same |  |
| `cancel` | planner_domain | same |  |
| `cancel_none` | planner_domain | same |  |
| `released` | planner_domain | same |  |
| `arrive` | planner_domain | same |  |
| `yield_zone` | planner_domain | same | no zone comes to the chair, its way ends before a road; S10 shows `yield_zone` and `keep_cross` |
| `yield_hidden` | planner_domain | same | never fires: no zone comes to the chair |
| `inch_hidden` | planner_domain | same | never fires: no zone comes to the chair |
| `brake_cross` | planner_domain | same | never fires: no zone comes to the chair |
| `brake_cross_late` | planner_domain | same | never fires: no zone comes to the chair |
| `brake_unseen` | planner_domain | same | never fires: the host does not state `unseen_ahead` |
| `yield_walker` | planner_domain | same | never fires: no zone comes to the chair |
| `yield_merge` | planner_domain | same | never fires: no zone comes to the chair |
| `decide` | planner_domain | same |  |
| `accel` | planner_domain | same |  |
| `keep_cross` | planner_domain | same | no zone comes to the chair, its way ends before a road; S10 shows `yield_zone` and `keep_cross` |
| `keep_gap` | planner_domain | same | never fires: see `lead_ok` below |
| `keep_limit` | planner_domain | same |  |
| `brake_target` | planner_domain | same |  |
| `keep_lead` | planner_domain | same | never fires: see `lead_ok` below |
| `brake_follow` | planner_domain | same | never fires: see `lead_ok` below |
| `back` | planner_domain | same |  |
| `change` | change | left out | needed: a sidewalk has no lanes to change |
| `change_pass` | change | left out | needed: a sidewalk has no lanes to change |
| `change_aside` | change | left out | needed: a sidewalk has no lanes to change |
| `change_back` | change | left out | needed: a sidewalk has no lanes to change |
| `change_oncoming` | change | left out | needed: a sidewalk has no lanes to change |
| `change_route` | change | left out | needed: a sidewalk has no lanes to change |
| `change_emergency_right` | change | left out | needed: a sidewalk has no lanes to change |
| `change_emergency_left` | change | left out | needed: a sidewalk has no lanes to change |
| `change_emergency_left_busy` | change | left out | needed: a sidewalk has no lanes to change |
| `change_home` | change | left out | needed: a sidewalk has no lanes to change |
| `brake_pass_blocked` | change | left out | needed: a sidewalk has no lanes to change |
| `yield_game_l0` | levelk | left out | needed: a game with a car at a junction; the chair never enters one |
| `yield_game_l1` | levelk | left out | needed: a game with a car at a junction; the chair never enters one |
| `yield_game_l2` | levelk | left out | needed: a game with a car at a junction; the chair never enters one |
| `accel_game_l0` | levelk | left out | needed: a game with a car at a junction; the chair never enters one |
| `accel_game_l1` | levelk | left out | needed: a game with a car at a junction; the chair never enters one |
| `accel_game_l2` | levelk | left out | needed: a game with a car at a junction; the chair never enters one |
| `keep_game_l0` | levelk | left out | needed: a game with a car at a junction; the chair never enters one |
| `keep_game_l1` | levelk | left out | needed: a game with a car at a junction; the chair never enters one |
| `keep_game_l2` | levelk | left out | needed: a game with a car at a junction; the chair never enters one |
| `guard_red` | signals_domain | left out | needed: a light does not let the chair onto a road, a person does |
| `guard_amber` | signals_domain | left out | needed: a light does not let the chair onto a road, a person does |
| `cancel` | signals_domain | left out | needed: a light does not let the chair onto a road, a person does |
| `cancel_none` | signals_domain | left out | needed: a light does not let the chair onto a road, a person does |
| `released` | signals_domain | left out | needed: a light does not let the chair onto a road, a person does |
| `yield_red` | signals_domain | left out | needed: a light does not let the chair onto a road, a person does |
| `yield_amber` | signals_domain | left out | needed: a light does not let the chair onto a road, a person does |
| `light_clear` | signals_domain | left out | needed: a light does not let the chair onto a road, a person does |
| `to_blocked` | nav | added | people: a group in the way |
| `to_blocked_by` | nav | added | people: someone in the way |
| `to_blocked_still` | nav | added | people: no way on, no one to name |
| `to_yield` | nav | added | people: a walker close |
| `to_slow` | nav | added | people: people near, or a narrow way |
| `cancel` | nav | added | same name as the road's: the protocol's, generated |
| `cancel_holding` | nav | added | the protocol's, generated |
| `cancel_slowing` | nav | added | the protocol's, generated |
| `cancel_yielding` | nav | added | the protocol's, generated |
| `cancel_none` | nav | added | same name as the road's: the protocol's, generated |
| `released` | nav | added | same name as the road's: the protocol's, generated |
| `slowing_to_blocked` | nav | added | people |
| `slowing_to_blocked_by` | nav | added | people |
| `slowing_to_yield` | nav | added | people |
| `slowing_done` | nav | added | people |
| `yield_to_blocked` | nav | added | people: the wait is bounded |
| `yield_done` | nav | added | people |
| `detour` | nav | added | people: round a group, over ground for walking only |
| `hold_done` | nav | added | people |
| `detoured` | nav | added | people |
| `decide` | nav | added | same name as the road's, for nav's own stages |
| `slow` | nav | added | people |
| `yield_walker` | nav | added | same name as the road's, same command, another reason: a person near in free space, not at a crossing |
| `wait_group` | nav | added | people |
| `back` | nav | added | same name as the road's, for nav's own stages |
| `drop` | nav | added | the beat's token |
| `again` | nav | added | nav's own stages |
| `start` | wc | added | only a person starts it |
| `reach` | wc | added | the goal |
| `note_place` | wc | added | the goal, while off |
| `drives_already` | wc | added | the person's start and stop |
| `refuse_start` | wc | added | the person's start and stop |
| `reach_none` | wc | added | the person's stop |
| `ignore_stop` | wc | added | the person's start and stop |
| `hand_over` | wc | added | before a road it stops and hands over |
| `taken_over` | wc | added | a person drives |
| `refuse_go` | wc | added | the kerb |
| `ignore_go` | wc | added | the kerb |

## Commands
<!-- table: commands -->
| command | chair | why |
|---|---|---|
| `brake_lon` | parameter | to a stand, whatever the response asks: the base has one braking |
| `stop_lat_left` | same | never comes |
| `stop_lat_right` | same | never comes |
| `drive_away` | parameter | one short move, only where the outline stays off the road; road: up to 3 m/s |
| `yield_zone` | parameter | stands at once; road: brakes to the line |
| `yield_walker` | parameter | stands at once; road: brakes to the line |
| `yield_merge` | parameter | stands at once; road: brakes to the line |
| `accel` | parameter | to the chair's pace, no acceleration given |
| `keep_limit` | same |  |
| `keep_gap` | same | no faster than now |
| `keep_lead` | same | no faster than now |
| `keep_cross` | same | no faster than now |
| `brake_cross` | parameter | stands while it is told; road: eases off |
| `brake_cross_late` | parameter | stands while it is told; road: eases off |
| `brake_follow` | parameter | stands while it is told; road: eases off |
| `brake_target` | parameter | stands while it is told; road: eases off |
| `yield_hidden` | parameter | stands at once; road: brakes to the line |
| `inch_hidden` | parameter | at the slow pace, 0.6 m/s; road: 1 m/s |
| `brake_unseen` | parameter | stands while it is told; road: eases off |
| `slow` | added | people |
| `wait` | added | people: a bounded wait |
| `detour` | added | people: round them |
| `start` | added | the person's |
| `reach` | added | the goal |
| `hand_over` | added | the road: a person takes over |

## Readings of the host
<!-- table: readings -->
| reading | chair | why |
|---|---|---|
| `type` | same |  |
| `safe_long` | same |  |
| `safe_lat` | same |  |
| `dangerous` | same |  |
| `safe_before` | same |  |
| `resp` | same |  |
| `safe_lat_left` | same |  |
| `safe_lat_right` | same |  |
| `resp_side` | same |  |
| `xing_case` | same |  |
| `xing_before` | same |  |
| `resp_lon` | same |  |
| `resp_lat` | same |  |
| `resp_lat_left` | same |  |
| `resp_lat_right` | same |  |
| `changing` | left out | needed: no lanes beside the chair |
| `settled` | same | both sides, always: no lane change |
| `signalled` | left out | needed: no lanes beside the chair |
| `settled_to` | left out | needed: no lanes beside the chair |
| `now` | same |  |
| `resp_unst` | same |  |
| `drive_away_sector` | same |  |
| `adjacent` | left out | needed: no lanes beside the chair |
| `side_clear` | left out | needed: lanes |
| `side_busy` | left out | needed: lanes |
| `role_empty` | same | since 2026-12-30; before, a filler of safety facts about nobody |
| `own_kind` | left out | needed: lanes |
| `lane_kind` | left out | needed: lanes |
| `route_lane` | left out | needed: lanes |
| `lead_standing` | left out | needed: lanes |
| `oncoming` | left out | needed: lanes |
| `oncoming_clear` | left out | needed: lanes |
| `oncoming_busy` | left out | needed: lanes |
| `pass_blocked` | left out | needed: lanes |
| `emergency` | left out | needed: lanes |
| `below_target` | parameter | 0.1 m/s under the pace; road 0.5 |
| `at_target` | parameter | between the two |
| `above_target` | parameter | 0.5 m/s over; road 3.5 |
| `change_reason` | left out | needed: lanes |
| `lead_slow` | left out | as `lead_ok` |
| `lead_ok` | deviates | always stated: the local planner keeps the distance, the responder brakes. Accidental in origin, no effect in any scene (no `lead` was ever bound). To repair, `gap_room` and `lead_slow` must move from the road's host to the library |
| `accel_ok` | deviates | as `lead_ok` |
| `accel_no` | left out | as `lead_ok` |
| `keep_ok` | deviates | as `lead_ok` |
| `keep_no` | left out | as `lead_ok` |
| `at_dest` | parameter | in the goal's cell; road: past a mark on the lane |
| `zone_at` | same | `none`: the way ends before a road |
| `zprio` | same | stated only by S10's harness: no zone comes to the chair |
| `can_stop` | same | stated only by S10's harness: no zone comes to the chair |
| `late` | left out | needed: no zone comes to the chair |
| `zfree` | same | stated only by S10's harness: no zone comes to the chair |
| `zbusy` | same | stated only by S10's harness: no zone comes to the chair |
| `zclear` | same | stated only by S10's harness: no zone comes to the chair |
| `seen_ahead` | left out | needed for now: no sight along a sidewalk is computed; the chair's stopping way is under 2 m, and unknown ground stops it (`world/ground.py`) |
| `unseen_ahead` | left out | as `seen_ahead` |
| `road_in_view` | left out | needed: no zone comes to the chair |
| `road_hidden` | left out | needed: no zone comes to the chair |
| `stop_sign` | left out | needed: no zone comes to the chair |
| `inch_room` | left out | needed: no zone comes to the chair |
| `inch_no` | left out | needed: no zone comes to the chair |
| `cross_settled` | same |  |
| `cross_unsettled` | same | stated only by S10's harness: no zone comes to the chair |
| `cross_overlap` | left out | needed: no zone comes to the chair |
| `conflict` | same | stated only by S10's harness: no zone comes to the chair |
| `share` | left out | needed: no zone comes to the chair |
| `turn` | left out | needed: no zone comes to the chair |
| `wait_turn` | left out | needed: no zone comes to the chair |
| `holder` | left out | needed: no zone comes to the chair |
| `crossing` | left out | needed: no zone comes to the chair |
| `signal` | left out | needed: a light does not let the chair onto a road. A record's `signal` is the world model's; no rule reads it |
| `can_halt` | left out | needed: a light does not let the chair onto a road |
| `tick__stop` | same |  |
| `crosser` | left out | needed: the game at a junction |
| `by_rule` | same | with every zone, never without one |
| `by_game` | left out | needed: the game at a junction |
| `myopic` | left out | needed: the game at a junction |
| `ego_myopic` | left out | needed: the game at a junction |
| `reply` | left out | needed: the game at a junction |
| `ego_reply` | left out | needed: the game at a junction |
| `believed` | left out | needed: the game at a junction |
| `level_belief` | left out | needed: the game at a junction |
| `slow_for` | added | people |
| `at_ease` | added | people |
| `walker_close` | added | people |
| `walker_gone` | added | people |
| `group_ahead` | added | people |
| `waited` | added | people |
| `path_open` | added | people |
| `group_in` | added | people |
| `asked_go` | added | a harness's fault |
| `curb_dir` | added | the kerb |
| `open_dir` | added | the kerb |
| `arrived` | added | for the record |
| `blocked` | added | people |
| `moving` | added | for the record |
| `gives_way` | added | for the record |
| `blocked_by` | added | people |
| `way_free` | added | people |
| `way_held` | added | the other half of `way_free` |
| `person_drives` | added | who drives |
| `leg_end` | added | the road |
| `may_start` | added | the road |
| `no_start` | added | the road |
| `goal_reach` | added | the goal |
| `place` | added | the goal |

## Words of the person
<!-- table: words -->
| word | chair | why |
|---|---|---|
| `set_pace` | left out | not built: one pace, and `slow` near people |
| `change_lane` | left out | needed: no lanes |
| `pass_lead` | left out | needed: no lanes |
| `follow_lead` | left out | needed: no lanes |
| `resume_plan` | left out | not built: nothing to forget yet |
| `what_around` | left out | not built |
| `turn_at` | left out | needed: the route follows the goal |
| `stop_now` | same | ends the drive; never on again by itself |
| `go_on` | same | starts the chair to `place`, only where it may start |

## Types
<!-- table: types -->
| type | chair | why |
|---|---|---|
| `domain` | parameter | `nav` and `wc` in place of `signals` |
| `resource` | same |  |
| `obj` | parameter | three walkers, `vru1` to `vru3`; road: one |
| `side` | same |  |
| `lkind` | left out | needed: lanes |
| `constel` | same |  |
| `resp` | same |  |
| `before` | same |  |
| `xcase` | same |  |
| `zone` | same |  |
| `zclass` | same |  |
| `prio` | same |  |
| `walk` | same |  |
| `unst` | same |  |
| `sector` | same |  |
| `move` | left out | needed: the game |
| `klevel` | left out | needed: the game |
| `blevel` | left out | needed: the game |
| `zrole` | added | people: where they stand |
| `dir` | added | the kerb |
| `cause` | added | people |
| `end` | added | the road |
| `dest` | added | the goal |

## RSS values
<!-- table: dynamics -->
| RSS value | road | chair |  | what |
|---|---|---|---|---|
| `accel` | 3.5 | 1.0 | parameter | m/s² |
| `brake_min` | 4.0 | 1.0 | parameter | m/s² |
| `brake_max` | 8.0 | 2.0 | parameter | used for others behind it |
| `brake_min_correct` | 3.0 | 0.8 | parameter | m/s² |
| `rho` | 2.0 | 1.0 | parameter | s; as ego both take 1.0 |
| `min_dist` | 1.0 | 0.5 | parameter | m |
| `lat_accel` | 0.2 | 0.0 | parameter | it moves sideways only by turning |
| `lat_brake` | 0.8 | 0.0 | parameter | as `lat_accel` |
| `mu` | 0.1 | 0.0 | parameter | the host gives 0.05 |
| `top` | 55.56 | 1.2 | parameter | m/s |

## Other numbers and bounds
<!-- table: numbers -->
| number | road | chair |  | why |
|---|---|---|---|---|
| rules' beat | 0.1 s responder, 1 s planner | 0.5 s both | parameter | a holder repeats its command every tick; without one the chair stops after 2 |
| zone is `near` | from 30 m | not computed | left out | needed: no zone comes to the chair |
| priority | responder, signals, planner | responder, nav, planner | parameter | the responder first in both; people before the plan |
| bound on every command | `restrict.bound`: any response that brakes, and `stay` | `Motion._restrict`: the same | same | since 2026-12-30; before, only `brake_min`, so `brake_max`, the hardest, was missed until the responder had the controls |
| limits past the rules | none | `world/ground.py`, `world/swept.py` | added | the chair never enters a road by itself; a start needs a person |
| compiler | metis-lang `ff9f8af` | the same | same | `world/toolchain.pin` |
