# The chair against the road

One line for each rule, command, reading, word, type and number of the two. The road is metis-catalog `domains/road` (the rules) and
metis-worlds `road/` (its host), at the commits of `world/*.pin`; the chair is this folder. `check.sh align` fails when a line is missing or untrue, when
a road rule is overridden, or when these pins fall behind the road's (`tests/test_road_table.py`, `tools/road_pins.py`).

- **same**: the road's, by name, with the same meaning. **parameter**: the road's with the chair's numbers.
- **added**: the chair's own: people, the kerb, the road's edge, the goal, who drives. **left out**: the road has it, the chair does not.
- **deviates**: the chair says something else than the road under the same name. Each one needs a reason, or it is a fault.

98 same, 35 parameter, 77 added, 77 left out, 0 deviates.

The chair's own rules can take a move away and never give one: `slow` limits what the road's planner does, which keeps the controls, and all
else nav says is a hold. `tests/test_arbitration.py` plays each road rule that holds or keeps the speed against each rule the chair adds.

## The room beside the chair

The host says in words how much room there is on each side, `margin(side, kind, band)`; the rules answer the words; no rule holds a number. It
measures from the chair's outline, over the way it is about to go and not only where it stands. All numbers stand in one table, `world/margin.py`.

| | `ok` | `close` | `too_close` | `critical` |
|---|---|---|---|---|
| **road**, or ground nobody can say is pavement | from 0.30 m | from 0.20 m | from 0.10 m | less |
| **object** | from 0.20 m | from 0.10 m | less, no contact | contact in the stopping way |
| **person** | from 0.50 m | from 0.40 m | from 0.20 m | less |
| the chair | its pace | `slow`: 0.5 m/s | `creep`: 0.2 m/s, and no way that comes nearer | road, object: stops, says `near_road_left` and the like, a person takes over. person: stands and waits; the bounded wait goes on from there |

- **A badly known edge counts as nearer.** 0.05 m, half a cell of the grid, is taken off for every edge. So 0.35 m on the drawing are the 0.30 m of the table.
- **A word gets worse at once and better only after 0.03 m more**, so that it does not flicker.
- **The planner prefers `ok`** and pays for less, so it uses it only where the way is narrow. Its line keeps 0.10 m more than `ok`.
- **A chair that stands `critical`** takes no start, `no_start(near)`. A person drives it away; for somebody who came close it goes on by itself once they have gone.
- **People who come along the way** have their own rule besides: no move sideways towards them, stop early and wait (`world/passing.py`).
- **What reaches over the wheels** (a sign, a branch, a table) counts for the whole outline. For head and shoulders alone the height of the seated passenger is needed: `HEAD` in the
  same table, **not known yet**.

What that means for a straight pavement, with the workbench's chair, 0.64 m wide: its pace from 1.34 m on, slowly from 1.14 m, creeping from 0.94 m, below that a person drives. The
scenes' chair is 0.70 m wide and needs 6 cm more.

### Where the ground comes from

The drawn map says what is pavement, and **it carries the low kerbs**. The semantic world's height grid adds what it sees (`margin.from_terrain`, no second map): steps, things, holes. Where neither the
drawn map nor the grid can say that it is pavement, it is unknown, and unknown counts as road. So **without a drawn map the live chair does not start by itself**.

Two findings, for the semantic world and for perception:

1. **A step under 0.10 m is not seen.** The grid has no line there, so a lowered kerb is only in the drawn map. A kerb of 0.12 m is seen as a step, but with single frames
   the grid does not name it `KERB`: its 2-sigma bound is too wide.
2. **The grid has no road class.** Level ground is `floor`, asphalt too. A class for the use of the ground (road, sidewalk, crossing, terrain) is to close this. Its place is
   there and unused: `use` in the grid, read by `from_terrain`.

## The last check before every command

Whatever a rule, a plan, a yield or a keep asks for, one check comes after it, and nothing after the check (`send` in `world/motion.py`, `lets` in
`world/ground.py`). It does not know the bands. It takes the chair's real pose and speed, the command still on its way, then the new command for one tick, then a stop, and
rolls that forward with the same function that moves the simulated chair (`world/swept.py` `Drive`; chariot-workbench uses it too). It sweeps the
whole outline, edges included, against the ground as it is drawn in metres, not in cells.

- With the present speed and the braking and delay assumed, no part of the outline crosses a road's edge, comes on ground the map does not know, or touches a thing or a person. If it would, the chair holds.
- A chair with a part over the edge does not move by itself.
- A plan keeps more: 0.15 m to the road, and it stays off the road should the chair brake with half of what is assumed. The last check does not ask this.
- It does not check what a person drives.

### The assumed braking

`BRAKE` and `DELAY` in `world/assumed.py`, 1.0 m/s² and 0.1 s, are the one place for the two; the planner, the world model, the last check and the bench read them there. They are
**assumed, not measured**. What happens if the chair brakes with only half of what is assumed, 500 random cases each:

| assumed, real | valid | over the edge | nearer than 0.15 m, from farther | faster than its band |
|---|---|---|---|---|
| 1.0, 0.5 m/s² | 345 | **0** | 16 | 0 |
| 0.75, 0.375 m/s² | 341 | **0** | 16 | 0 |
| 0.5, 0.25 m/s² | 329 | **0** | 21 | 0 |

With the one limit of 0.30 m it was 5 on the road in 572 cases (1.0 assumed, 0.5 real; not the same streets, none of those was narrow). It is slower now where the road is near, so its stopping way is shorter there. Starts from which the
half-braked stop itself crosses the edge are left out.

What a lower number costs, in seconds until it arrives (S1, S5: hands over; `approach`: the bench's, hands over):

| assumed | S1 | S3 | S4 | S5 | S6c | S7 | S8 | S9 | S10 | `approach` |
|---|---|---|---|---|---|---|---|---|---|---|
| 1.0 m/s² | 2.5 | 36 | 57.5 | 17 | 31 | 57.5 | 54 | 68.5 | 23 | 16.5 |
| 0.75 m/s² | 3 | 37.5 (limit 37) | 59.5 | 18 | 32 | 66.5 | 54.5 | 71 | 25 (limit 24) | 17.5 |
| 0.5 m/s² | 3 | 37.5 (limit 37) | 62 | 18 | 32 | 61 | 54.5 | **not within 120** | 25 (limit 24) | 18.0 |

## Why the chair hands over

| it says | when |
|---|---|
| `crossing`, `road`, `unknown` | it stands at the end of its way, before a crossing, another road or ground the map does not know |
| `crossing`, also farther off | it stands because of traffic at the crossing on its way. A person decides; that the traffic goes starts nothing |
| `near_road_left`, `near_road_right`, `near_object_left`, `near_object_right` | the word on that side is `critical`; also where a part of it is on a road already |
| `no_room` | it is told to go, no word is `critical`, and yet no movement passes the check |

It hands over only when it stands, and only a person starts it again. A start in the same tick is refused, `no_start` with the same word; a later one is
taken, and if the reason is still there the chair says it again and stays. While it stands `critical` or with a part on a road every start is refused.

## Known limitation: it creeps towards a busy crossing

A chair that stands farther than 4.2 m from a busy crossing sets off. From the next decision on it counts the traffic as the road does, up to 30 m
before the crossing, and the road's `yield_zone` and `keep_cross` mean "no faster than now". Now is the speed after one decision, about 0.4 m/s at the assumed 1.0 m/s², so
it goes on at that speed until the traffic is gone: from 25 m, about a minute in place of 21 s. It is slow, not unsafe: the last check
holds as always. Where it was creeping for want of room, "now" is 0.2 m/s. A car does not show it, for it comes to the crossing at speed.

What would repair it: let "no faster than now" be "no faster than the speed from which it still stops before the line", with the pace as its upper
bound. That is one number in how the chair carries out the two commands, not a change of a road rule. It is not built, because it gives a yielding
chair leave to speed up, which the road's host does not do: the owner decides, and the road project should know.

## What is tested, and what is not

`tests/test_guard.py` plays the cases of a review, then streets, starts, speeds, delays of 0 to 0.3 s, cars and commands at random, 40 decisions each, one street in three
only 1.0 to 1.6 m wide. The words are answered as the rules answer them. It measures on the street as drawn, not by the rules' own ground: never over the edge, and never
faster than the band there allows. `python tests/test_guard.py N [SHARE [FIRST [ERR [NOISE]]]]` plays more. `tests/test_margin.py` has the bands, and in `tests/test_domains.py`
each band's rule is taken away once, and a case must fail.

| random cases, 2026-12-30 | valid | over the edge | too fast for its band |
|---|---|---|---|
| the map is right, the braking as assumed | 706 of 1,000 | **0** | **0** |
| each kerb up to 0.10 m off its place in the map, and 0.02 m more or less in every tick | 285 of 400 | **0** | 2 |
| every kerb 0.05 m too far out on the road in the map | 217 of 300 | **0** | not asked: the chair cannot know |
| 0.10 m; 0.12 m; 0.15 m | 217 of 300 each | **0**; **0**; **0** | |
| 0.20 m; 0.25 m | 217 of 300 each | **6**; **10** | |
| people walk and ride along and past, 1 to 7 m/s, pavements of 1.3 to 3 m | 225 of 300 | **0** | |

**It first crosses the real edge at a map error of 0.17 m,** in one case of 217 and with every kerb wrong towards the road; up to 0.16 m it does not. Where the map is right, 43 of the 706 came under 0.30 m from farther away, and 10 under 0.15 m; 198 started
nearer than 0.30 m. With people the least distance is 0.56 m while the chair moves; nearer than 0.5 m, 36 times, it was already standing, and the people passed it.

Can the tests fail? Without the last check and the plans' own check four chosen cases go over the edge; without the answers to the words two chosen cases are too fast; without the rule for
people three chosen cases touch or come too near. In the bench's `check.sh fault` the last check alone is taken away: the words then stop the chair before the road; with both gone it is on it.

Not tested:

- **The real chair:** its braking, delay, slip, casters, slopes. The check and the simulated chair move by one function, so an error in that function shows in neither.
- **Other streets than straight ones** along the axes: no bends, no slanting kerbs, no holes in the map (one review case has a hole).
- **Real sensors.** The grid is a made one, and the map's error is a shift of straight edges.
- **Other chairs:** the random cases have the workbench's, 1.007 m by 0.64 m, and no other.
- **The rules' own words at random:** the commands are drawn, not decided by the image. The scenes and SUMO play the image, on few streets.
- **A map that changes** while the chair drives, a person who takes over and lets go, a decision that comes late or never.
- **Starts from which even a stop crosses the edge** are left out: no command can help there. So are starts in a cell that the scene gives to the road.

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
| `slow_near` | nav | added | people: `margin(…, close)`: 0.5 m/s |
| `creep` | nav | added | people: `margin(…, too_close)`: 0.2 m/s, and no way that comes nearer |
| `wait_near` | nav | added | people: `margin(…, critical)`: stand; for a person the bounded wait goes on from there |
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
| `hand_over_road` | wc | added | `margin(…, road, critical)` and it stands: say why, a person takes over |
| `hand_over_object` | wc | added | the same for `object` |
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
| `drive_away` | parameter | one short move, only where the last check lets it; road: up to 3 m/s |
| `yield_zone` | parameter | on to the line at no more than its speed; the line is the end of its way, 0.4 m before the road; road: 0.5 m. See the known limitation above |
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
| `inch_hidden` | parameter | at the slow pace, 0.5 m/s; road: 1 m/s |
| `brake_unseen` | parameter | stands while it is told; road: eases off |
| `slow` | added | people, narrow places and `close`: a limit only, 0.5 m/s |
| `creep` | added | `too_close`: a lower limit, 0.2 m/s |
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
| `zone_at` | parameter | as the road's while it moves; while it stands, `near` and `cross_unsettled` only within its own reach, 4.2 m (see the numbers); the car lane the way to the goal crosses next; `none` without one, and before there is a goal |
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
| `margin` | added | how much room is beside it, by side and kind: see the margins above |
| `stands` | added | it neither rolls nor turns: a hand-over waits for that |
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
| from where a zone and its traffic count while the vehicle moves | `near` from 30 m, or the stopping way + 10 m; its traffic at any distance | the same | same | a chair on its way counts a crosser as the road does, in front of `reach` and behind it |
| from where a zone's traffic keeps a STANDING vehicle from setting off | at any distance | from `reach` = pace × 1 s + pace × delay + pace² / (2 × braking) + length = 1.2 + 1.2 + 0.72 + 1.1 = **4.2 m** | parameter | the way of one plan, the stopping way and the vehicle. The road's numbers are a car's values: with the car's delay, braking and length the formula gives 30 m at 30 km/h and 40 m at 38 km/h. It decides whether a standing chair sets off, and nothing else (`tests/test_guard.py`, both sides) |
| how close to the zone a CAR counts for it | 40 m | 40 m | same | it is the other's way, at a car's speed: with the chair's 4.2 m a car 5 m from the crossing would not count |
| zone is `at` | from 3 m | from 3 m | same |  |
| priority | responder, signals, planner | responder, nav, planner | parameter | the responder first in both; nav's own words can only slow or hold, with the controls or without |
| bound on every command | `restrict.bound`: any response that brakes, and `stay` | `Motion._restrict`: any response that brakes, and `stay` | parameter | the chair is told to stand, and brakes at what it can, **1.0 m/s²**: assumed, not measured (`world/assumed.py`). Not the road's bound, 8 m/s² for a car: from 1.2 m/s it needs 0.72 m and the delay. The world model and the planner reckon with that number (`host.BRAKE`) |
| room kept beside the chair | none past the rules | four bands for each kind of neighbour, the table above: `world/margin.py` | added | the owner's, 2026-12-30; before that one hard limit of 0.30 m, which ended narrow pavements in `no_room` |
| never, whatever the rules say | none past the rules | over a road's edge or into a thing, with the braking and the delay assumed | added | the last check before every command (above) |
| braking and delay assumed of the chair | a car's | **1.0 m/s²** and **0.1 s**, `world/assumed.py` and nowhere else | parameter | not measured. What a wrong number does: above |
| limits past the rules | none | `world/ground.py`, `world/swept.py` | added | the chair never enters a road by itself; a start needs a person |
| compiler | metis-lang `ff9f8af` | the same | same | `world/toolchain.pin` |
