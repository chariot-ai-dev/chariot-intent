# Behaviour and motion: the wheelchair's policy with Nav2 (design v1, 2026-10-30)

<!-- The prototype's design, imported with its history. The code cites it by section. The simulator bridge, its tools and the
     measurements it names (tools/sim, docs/evidence, most of tools/bridge) are not in this repository. -->

The user's word: the simulator host already has the motion model (Nav2 on the simulator) and experiments with it; the
behaviour policy is the wc-member composition; a cross-area subject coordinates the two. This is the design
of that boundary. It supersedes DESIGN §9 item 4's "later" for the bridge; the ROS 2 carrier for the image's
own ports stays later.

## 1. The split (v3, the user's remarks 2026-10-31)

Four parts, not two:

- **Behaviour** = the image (responder, planner, nav, wc, the director) over the semantic world's READINGS.
  It decides WHAT: go on, slow, wait, commit to a crossing, detour, drive away, stop. Its route is semantic
  (zones, crossings, ramps, strips).
- **The semantic world** = the dynamic model, ONE object on the MOTION side: the zones, cells and strips of
  the map, bijective with the metric map (§4); the tracks of people and vehicles with their beliefs over
  cells, intents, the predict step, `meets`, and the RSS structured and unstructured envelopes. It hosts the
  world's reading side (levels, RSS readings, zone facts) and renders, over a short horizon, a TIME-INDEXED
  occupancy for the local planner. It is fed by the simulator's truth now (the HuNavSim agents' state topic,
  vehicles when the world has them, through the occlusion model) and by a tracker on the real chair later.
- **The semantic local planner** = HOW over moving things, ours, python on the motion side. Every tick it
  chooses a short local path and velocity profile within the behaviour's constraints, against the semantic
  world's predicted occupancy, preferring Nav2's global path: keep right, slow early for a crossing walker,
  let a group pass, never freeze. The user's rule: moving objects from the start; Nav2 alone sees a person as
  a static cell and anything cooperative bolted on later fights that snapshot.
- **Nav2** = what it is good at: the global path on the metric map (within the semantic mask), path tracking
  of the local planner's path (`FollowPath`), the sensor costmaps and localisation on the real chair, the
  recoveries, and the COLLISION MONITOR as the safety floor under everything.

The robot model is PAL's PMB2 in both simulators (HuNavSim now, Arena 5.0 next): differential drive like
the chair; the chair's footprint and speeds are parameters of the semantic world and the local planner.

## 2. The mapping from decision to motion

The behaviour's commands are the image's own `world.in` (road's verbs, `drive_away(S)`, wc's `detour(Z)`),
crossing to the motion process by the plan (spec/17 §5.2, amendment 2). There they are CONSTRAINTS on the
local planner's search, as geometry, and nothing else:

| decision | constraint on the local planner |
|---|---|
| go | the leg's zones: the route as far as it is ground for walking, the whole outline inside (DESIGN §18) |
| hand_over(why) | no destination: hold until a person starts it again |
| slow / keep | the speed cap (on top of the per-zone speeds: ramp, narrow path, crossing by amendment 6) |
| wait, brake_lon, stop_lat_* | zero velocity, hold |

| detour(Z) | Z's cells forbidden; the host re-routes on the zone graph; Nav2's global path replanned |
| drive_away(S) | one body length into sector S, then hold (Nav2's backup / drive-on-heading behaviour); not at all where the outline would come onto a road |

What flows back, as world readings keyed by zone role (`arrived(Z)`, `blocked(Z)`, `moving(Z)`) and by
track role (`yielding(R)`, `blocked_by(R)`), is the COLLISION-AVOIDANCE PROPAGATION: the local planner says
what it is doing about a moving thing, and the wc domain decides wait, detour or drive-away over it, beside
the levels and RSS readings it already reads. The planner never decides to cross; the domain never decides a
path. Z ranges over zone ROLES bound per tick by the same route on both sides (§2 v2), never a net's names.

The dead-man stands: motion continues only while the holder's command is refreshed each tick; a missed
refresh past the budget is a cancel and hold; a socket loss mid-crossing stops the chair in the lane (the
architect's ruling, for the user to overturn).

## 3. Transport and plan

One socket pair between the behaviour process and the motion process; the §5.3 lines; the behaviour clocks
(lockstep receive); `response: 3`; the `H` handshake first; the plan names the motion process as the world
endpoint hosting the command side AND the reading side (`motion: {world: [<commands>, <readings>]}`); the
plan list kept in step with the composition by a test; a command rule named for its command. Perception
never crosses: it is the motion process's own input. The `P` lines on their own connection are the REPLAY TRACE, not perception: nothing reads them (wc-motion step 1 ruling). The behaviour may run on the behaviour host (py Live) or on
the simulator host; the split that matters is behaviour ↔ motion through the semantic world, and the LLM agent remote
(wc-split) stays as designed.

## 4. The two maps: bijective, and from discovery

The sim world's geometry is exported once to the scene generator's net format in Nav2's `map` frame (the
map_server's origin), semantic cells on a coarse grid aligned to the metric grid by an integer factor. The
INVARIANT, a test: every semantic zone cell is free in the metric map, and every free metric cell the chair
may use belongs to a zone; unzoned free space is not drivable (the semantic mask). The semantic map is the
authority on WHERE the chair may go, Nav2 on HOW to get there. Both maps come, in the end, from a discovery
process (metric SLAM plus zone extraction into the semantic world): a later subject. In the simulator both
are prepopulated, and this step teaches the non-road geometry (sidewalks, plazas, paths, a crossing) and the
tracking of the simulator's people and vehicles into the semantic world, with changes of the world tracked
as they happen.

## 5. Measuring rigid against cooperative

The first scenes: a walker crossing the chair's path (S2's point) and a group on a path (S4's point), each run
twice: Nav2 alone, people as obstacles; and the semantic local planner. Cards: collisions, freezes (ticks at
zero velocity with a free route), path deviation, time to goal, the person's minimum distance. The difference
is a number.

## 6. Stages and owners

1. **The motion base**: Nav2 on the Roomba in the HuNavSim world: map_server, AMCL or
   ground-truth localisation, global planner, `FollowPath`, the collision monitor; the people state topic;
   the geometry export to `scenes/nets/sim_<world>.yaml` in the map frame and the bijection test; the socket
   endpoint skeleton (listen + connect, `H`, §5.3 lines). Then Arena 5.0 beside it (wc-sim).
2. **The predicted occupancy** (semantic-world): the predict step rendered over a horizon as a
   time-indexed grid on the map's cells (per track: belief × intent × dynamics; the RSS unstructured sets as
   the hard envelope); a rasteriser of zones and kinds to a grid; nothing Nav2-shaped in the library; tests on
   S2 and S4's recordings.
3. **The semantic local planner and the endpoint** (python, motion side): constraints from the commands,
   the predicted occupancy, Nav2's global path; a short local path + velocity profile each tick to
   `FollowPath`; the readings back; `world/motion.py` as the endpoint; an offline replay of a recorded run as a
   scene in CI (no simulator needed).
4. **The run**: the §5 comparison in the HuNavSim world; the LAN split (behaviour on
   the behaviour host) once; the log committed as a scene golden; the latencies.

Discovery between the three implementers is expected to reshape 2–3; the architect folds what they find into
this document before each step is briefed. Later: the real chair's tracker in place of the simulator's truth;
the discovery process for the maps; the ROS 2 carrier for the image's own ports.

## 7. Rulings on the step 3 and step 2 designs (the architect, 2026-10-31)

1. **The commit crosses as a command.** wc's crossing commit is its own state; the motion side needs the gate
   opened. So wc fires `commit(Z)` (a rule named `commit_*`, Z the crossing's role) when it commits, and the
   gate closes on its yield; the image hash moves, the goldens are re-recorded with that reason.
2. **The person's atoms.** `stop_now` (once `veto(K)`) and `consent(cross)` stay hosted with wc's process (the agent's world
   share in wc-split; the scene file or the console before that): nothing of them crosses, as spec/17 §5.3
   allows no non-port atom in a message. The GOAL crosses as wc's commands `start(dest)` and, while it drives, `reach(dest)`: wc turns the person's
   `go_on` with `place(X)` and `goal_reach(X)` into the mover's destination, and a veto's cancel reaches the mover in tick order through
   the stop path (the dead-man and `wait`), never as an injected line.
3. **`gives_way(R)`**, not `yielding(R)`, for the planner's reading: `yield_*` is wc's own vocabulary.
4. **`take_ramp` dropped** from the table in §2: a ramp is a zone kind with its speed in the mask; `go` suffices.
5. **The occupancy per track** (`occ.tracks[t]` with pose and class) and a 1 m cell for the sim nets (the
   track's pose gives the sub-cell offset; 0.5 m measured at 4.4x the cost for nothing, withdrawn).
   **The hard floor is the bodies' discs plus the fold's own response** (the restrictor's hold on an unstable
   response), NOT the RSS set as a wall out to ρ (the deviation, the user's acceptance 2026-10-31: RSS is
   for cars and an inspiration for the road semantics; its set is the condition for a proper response, not a
   region never entered). Measured through the planner on S2: the wall arrives at tick 38 against 20, stops
   19 ticks against 2, and is not safer (min gap 0.557 m against 0.696 m), because inside the set nothing is
   feasible. The wall stays a measured variant (`wall=True`) for step 4's comparison. Soft risk beyond the
   floor is a cost. The hard floor never grows with time (the measurement on S4's group). `blocked` is read
   from realised motion, not from the plan.
6. **A sixth card**: floor stops, the collision monitor's interventions, counted per run; the target is zero.
7. For the tracker, from the planner's design: a pure tracker (RPP, no obstacle critics) under the local planner's path;
   `/speed_limit` for the cap, a plain cancel for hold (wc-motion step 1 measured: the cut path buys nothing, the base's 0.5 m/s2 sets the distance, about 0.46 m from top speed); the collision monitor's stop as a reading;
   python 3.10 on the simulator host against metispy's 3.12 is a packaging fact to settle in step 1.

### 7.6 The plant, measured (wc-motion step 1, 2026-10-31)

The plant, measured on PMB2 in Gazebo Classic (wc-motion step 1): about 0.8 x the commanded linear speed (about 0.6 x near 0.1 m/s); no reverse beyond about -0.15 m/s; 0.5 m/s2 and 1.05 rad/s2; commanded yaw rate at or below 0.16 rad/s gives no motion, and the edge may lie as high as about 0.23 rad/s (a straight line through 0.5 → 0.24 and 1.0 → 0.68 reaches zero there; not measured between 0.16 and 0.5; the follow-ups, docs/evidence/wc-motion-followup/). The smoother ramps through that dead zone, and RPP's max_angular_accel is 20 so that it never commands inside it. A caller's speed cap is therefore an upper bound and not a setpoint. The tracker is `tools/sim/nav2-tracker.yaml` (RPP, progress checker 0.25 m in 15 s, the smoother at the measured limits); the control run (DWB with only the measured limits: 7/8 and 2/8 against RPP's 8/8 and 8/8) shows the controller matters, by the dead zone at the goal heading. The floor: the collision monitor's static U round the body (the laser's edge rays hit the body itself, so a circle never clears); a second zone of the `approach` type (time_before_collision = v/a + latency, about 1.6 s at 0.68 m/s) is the ruling for the margin that grows with speed, the policy's own cap near people the first line (§7.5). `/speed_limit` 0 means no limit, so V <= 0 is a hold and never sent. The endpoint's wait is the caller's tick (0.5 s), not a constant (step 4). The evidence: `docs/evidence/wc-motion-step1/`.

The follow-ups (2026-10-31, `docs/evidence/wc-motion-followup/followups.md`): the approach zone (`FootprintApproach`, 1.6 s) needs the scan self-filter node (`tools/sim/scan_self_filter.py`: the 37 edge rays that hit the body) and brings the robot from 0.68 m/s down to 0.49-0.64 at 1.1 m from a walking person, with 6 monitor stops against 51 and faster legs; a NON-reacting person crossing the corridor reached 0.54 m of a robot already stopped by the floor (a chair's card gap -0.21): the floor cannot answer a person who walks into a stopped chair, and the laser is blind behind, so that case is the policy's (yield, a lane choice) and, on the real chair, a rear sensor's. The early FollowPath stall on the stock file is the base sticking, not the pose: wheels at 0.000 rad, DWB from a standstill asks 0.16 or 0.05 rad/s, inside the dead zone, the same deadlock as RPP's ramp. AMCL drifted up to 0.76 m on those bad legs (and the TF pose jumped 0.25 m once in a stuck leg; the stick itself is the wheels): step 4's first policy run reads ground truth (`/ground_truth_odom`), AMCL after. `/joint_states` velocity is NaN on PMB2 (position interface only). Three bridge bugs fixed: the monitor's lifecycle set can fail silently (the runner loops until active), an aborted goal was never re-sent, `floor_stopped` ignored a stop during a turn.
