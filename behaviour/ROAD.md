# The chair against the road

One line for each rule, command, reading, word, type and number of the two. The road is metis-catalog `domains/road` (the rules) and
metis-worlds `road/` (its host), at the commits of `world/*.pin`; the chair is this folder. `check.sh align` fails when a line is missing or untrue, when
a road rule is overridden, or when these pins fall behind the road's (`tests/test_road_table.py`, `tools/road_pins.py`).

- **same**: the road's, by name, with the same meaning. **parameter**: the road's with the chair's numbers.
- **added**: the chair's own: people, the kerb, the road's edge, the goal, who drives. **left out**: the road has it, the chair does not.
- **deviates**: the chair says something else than the road under the same name. Each one needs a reason, or it is a fault.

97 same, 34 parameter, 67 added, 77 left out, 0 deviates.

The chair's own rules can take a move away and never give one: `slow` limits what the road's planner does, which keeps the controls, and all
else nav says is a hold. `tests/test_arbitration.py` plays each road rule that holds or keeps the speed against each rule the chair adds.

Removed on 2026-12-30, all accidental: the older pins; the restrictor that knew only `brake_min`; `inch_hidden`, which would have stopped the
program; `keep_*`, which made a standing chair start; `slow` as a move of its own, which won over the road's yield; the zone ahead, stated as none on
every real approach; `lead_ok`, `accel_ok` and `keep_ok` stated without looking; a `go` no rule gives; the names `asked_start` and `veto`.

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
| `yield_zone` | planner_domain | same | at a crossing on the way to the goal, though the chair will not enter it: on to the line at no more than its speed, and no start |
| `yield_hidden` | planner_domain | same | never fires: see `road_hidden` |
| `inch_hidden` | planner_domain | same | never fires: see `road_hidden` |
| `brake_cross` | planner_domain | same |  |
| `brake_cross_late` | planner_domain | same |  |
| `brake_unseen` | planner_domain | same | never fires: the host does not state `unseen_ahead` |
| `yield_walker` | planner_domain | same | never fires: `crossing` is left out |
| `yield_merge` | planner_domain | same | never fires: no merge |
| `decide` | planner_domain | same |  |
| `accel` | planner_domain | same |  |
| `keep_cross` | planner_domain | same | as `yield_zone` |
| `keep_gap` | planner_domain | same | behind a lead; no scene has one |
| `keep_limit` | planner_domain | same |  |
| `brake_target` | planner_domain | same |  |
| `keep_lead` | planner_domain | same | never fires: see `lead_slow` |
| `brake_follow` | planner_domain | same | behind a lead; no scene has one |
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
| `cancel` | nav | added | same name as the road's: the protocol's, generated |
| `cancel_holding` | nav | added | the protocol's, generated |
| `cancel_yielding` | nav | added | the protocol's, generated |
| `cancel_none` | nav | added | same name as the road's: the protocol's, generated |
| `released` | nav | added | same name as the road's: the protocol's, generated |
| `yield_to_blocked` | nav | added | people: the wait is bounded |
| `yield_done` | nav | added | people |
| `detour` | nav | added | people: round a group, over ground for walking only |
| `hold_done` | nav | added | people |
| `detoured` | nav | added | people |
| `decide` | nav | added | same name as the road's, for nav's own stages |
| `decide_yield` | nav | added | nav's own stages |
| `decide_wait` | nav | added | nav's own stages |
| `slow` | nav | added | people: a limit on what the holder of the controls does, never a move: `tests/test_arbitration.py` |
| `yield_walker` | nav | added | same name as the road's, same command, another reason: a person near in free space, not at a crossing |
| `wait_group` | nav | added | people |
| `back` | nav | added | same name as the road's, for nav's own stages |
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
| `brake_lon` | parameter | to a stand, whatever the response asks, at what the chair can do: see the bound below |
| `stop_lat_left` | same | never comes |
| `stop_lat_right` | same | never comes |
| `drive_away` | parameter | one short move, only where the outline stays off the road; road: up to 3 m/s |
| `yield_zone` | parameter | on to the line at no more than its speed; the line is the end of its way, 0.3 m before the road; road: 0.5 m |
| `yield_walker` | parameter | stands at once; road: brakes to the line |
| `yield_merge` | parameter | stands at once; road: brakes to the line |
| `accel` | parameter | to the chair's pace, no acceleration given |
| `keep_limit` | same | no faster than now |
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
| `slow` | added | people: a limit only |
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
| `below_target` | parameter | 0.1 m/s under the pace, or a tenth of it if less; road 0.5 |
| `at_target` | parameter | between the two |
| `above_target` | parameter | 0.5 m/s over; road 3.5 |
| `change_reason` | left out | needed: lanes |
| `lead_slow` | same | never comes: it needs a lead 2 m/s slower than the chair's own 1.2 |
| `lead_ok` | same | `world/roadview.py`, compared with the road's host |
| `accel_ok` | same | as `lead_ok` |
| `accel_no` | same | as `lead_ok` |
| `keep_ok` | same | as `lead_ok` |
| `keep_no` | same | as `lead_ok` |
| `at_dest` | parameter | in the goal's cell; road: past a mark on the lane |
| `zone_at` | parameter | `near` from the chair's own reach, 4.2 m (see the numbers), as is `cross_unsettled`; the car lane the way to the goal crosses next; `none` without one, and before there is a goal |
| `zprio` | same | compared with the road's host on real approaches (`tests/test_road_facts.py`) |
| `can_stop` | same | compared with the road's host on real approaches (`tests/test_road_facts.py`) |
| `late` | same | compared with the road's host on real approaches (`tests/test_road_facts.py`) |
| `zfree` | same | compared with the road's host on real approaches (`tests/test_road_facts.py`) |
| `zbusy` | same | compared with the road's host on real approaches (`tests/test_road_facts.py`) |
| `zclear` | same | compared with the road's host on real approaches (`tests/test_road_facts.py`) |
| `seen_ahead` | left out | needed for now: no sight along a sidewalk is computed; the chair's stopping way is under 2 m, and unknown ground stops it (`world/ground.py`) |
| `unseen_ahead` | left out | as `seen_ahead` |
| `road_in_view` | left out | needed for now: how far the chair sees into the road is not computed; it does not go on there, a person looks and drives |
| `road_hidden` | left out | needed for now: how far the chair sees into the road is not computed; it does not go on there, a person looks and drives |
| `stop_sign` | left out | needed: no signs and no merges for a chair |
| `inch_room` | left out | needed for now: how far the chair sees into the road is not computed; it does not go on there, a person looks and drives |
| `inch_no` | left out | needed for now: how far the chair sees into the road is not computed; it does not go on there, a person looks and drives |
| `cross_settled` | same |  |
| `cross_unsettled` | same | compared with the road's host on real approaches (`tests/test_road_facts.py`) |
| `cross_overlap` | same | compared with the road's host on real approaches (`tests/test_road_facts.py`) |
| `conflict` | same | compared with the road's host on real approaches (`tests/test_road_facts.py`) |
| `share` | left out | needed: no signs and no merges for a chair |
| `turn` | left out | needed: no signs and no merges for a chair |
| `wait_turn` | left out | needed: no signs and no merges for a chair |
| `holder` | left out | no rule the two share reads it |
| `crossing` | left out | people are nav's, near the chair and not at a zone |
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
| `brake_max` | 8.0 | 1.0 | parameter | m/s²; `host.BRAKE`, the library's wheelchair has 2.0 |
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
| from where a zone counts for the vehicle itself: `near`, and its traffic holds a standing one | `near` from 30 m, or the stopping way + 10 m; its traffic at any distance | both from `reach` = pace × 1 s + pace × delay + pace² / (2 × braking) + length = 1.2 + 1.2 + 0.72 + 1.1 = **4.2 m** | parameter | the way of one plan, the stopping way and the vehicle. The road's numbers are a car's values: with the car's delay, braking and length the formula gives 30 m at 30 km/h and 40 m at 38 km/h. The rules are the same; for the chair a zone is `far` until 4.2 m |
| how close to the zone a CAR counts for it | 40 m | 40 m | same | it is the other's way, at a car's speed: with the chair's 4.2 m a car 5 m from the crossing would not count |
| zone is `at` | from 3 m | from 3 m | same |  |
| priority | responder, signals, planner | responder, nav, planner | parameter | the responder first in both; nav's own words can only slow or hold, with the controls or without |
| bound on every command | `restrict.bound`: any response that brakes, and `stay` | `Motion._restrict`: any response that brakes, and `stay` | parameter | the chair is told to stand, and brakes at what it can, **1.0 m/s²**: assumed, not measured (the workbench's `chair_assumptions.yaml`). Not the road's bound, 8 m/s² for a car: from 1.2 m/s it needs 0.72 m and the delay. The world model and the planner reckon with that number (`host.BRAKE`) |
| limits past the rules | none | `world/ground.py`, `world/swept.py` | added | the chair never enters a road by itself; a start needs a person |
| compiler | metis-lang `ff9f8af` | the same | same | `world/toolchain.pin` |
