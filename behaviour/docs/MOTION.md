# Behaviour and motion: the wheelchair's policy with Nav2 (design v1, 2026-10-30)

The user's word: the simulator host already has the motion model (Nav2 on the simulator) and experiments with it; the
behaviour policy is the wc-member composition; a cross-area subject coordinates the two. This is the design
of that boundary. It supersedes DESIGN §9 item 4's "later" for the bridge; the ROS 2 carrier for the image's
own ports stays later.

## 1. The split

- **Behaviour** = the image (responder, planner, nav, wc, the director) over the semantic world, in py Live:
  on the behaviour host first, on the simulator host when one host is wanted. It decides WHAT: go on, slow, wait, commit to a
  crossing, detour, stop. Its route is SEMANTIC: zones, crossings, ramps, strips, over the zone graph the host
  builds from the net (the stand-in's route today).
- **Motion** = Nav2 on the simulator host: global planner, controller, costmaps, recoveries. It decides HOW: the metric
  path inside a zone and between waypoints, the velocity profile under a limit, obstacle avoidance at the
  controller's rate.
- Neither reasons in the other's terms. The behaviour never plans in metres; Nav2 never decides whether to
  cross. The semantic map lives with the behaviour; Nav2's costmap is the motion's own and is never a port.

## 2. The boundary: the image's own commands cross (v2, after the library's spec/17 review)

The world's COMMAND side is hosted by the bridge process; its READING side by the behaviour's host. The link
derives the transport ports from the plan (spec/17 §5.2, amendment 2); nothing is translated into a second
vocabulary. What crosses, runtime → bridge, is the image's `world.in` as the members fire it: road's verbs
(`brake_lon`, `stop_lat_*`, `yield_zone`, `yield_walker`, `change`, `accel`, `keep_*`, `go`, `turn`, `wait`,
`take_ramp`, `slow`, the responder's `drive_away(S)`) and wc-member's `detour(Z)`. The bridge is the mover:
it holds the SEMANTIC ROUTE over the exported net (DESIGN amendment 4 item 3: geometry in the host) and the
zone → pose table, and interprets each command against them: `go` = the next zone of the route as a Nav2
goal, `slow` = a speed limit, `wait`/`brake_lon`/`stop_lat_*` = cancel and hold, `take_ramp` = the ramp's
pose at `slow`, `detour(Z)` = a keep-out around Z and a replan, `drive_away(S)` = one body length into
sector S then hold (Nav2's backup / drive-on-heading, not a planned goal).

What crosses, bridge → runtime, are the mover's readings as world `out` atoms KEYED BY ZONE, so a stale copy
cannot be mistaken for a new one (the library's finding 7): `arrived(Z)`, `blocked(Z)`, `moving(Z)`; `at_dest`
stays. A missing message past the budget is folded by the endpoint into `blocked(Z)` (a world peer has no
member for `tick__stuck`; a sentence in spec/17 closes it). Z ranges over ZONE ROLES (`here`, `ahead`, …: the capacity's finite type, bound per tick), never over a
net's zone names, so the scenes and the sim share one image (the step 2 finding). The host binds the roles
from the route and the chair's pose; the bridge, holding the same route and pose, binds them by the SAME
deterministic rule, and both write the binding (role → zone name) per tick into the trace, so a replay checks
they agree. Cells and poses live in the bridge's table (finding 6).

**The dead-man.** A Nav2 goal is latched and would outlive a revoke or a socket loss. So motion continues
only while the holder's command is refreshed every tick (a holder fires its command each tick as it does
today; a committed crossing keeps its grant under a stop, amendment 9, so it keeps refreshing); the bridge
cancels the goal when no refresh arrives within the budget: the stop is bounded by budget + 1 ticks, 1 s at
dt 0.5, about 1.2 m at 1.2 m/s before Nav2's own braking. A socket loss mid-crossing therefore STOPS the
chair in the lane: the responder is blind either way, and a blind chair clearing a crossing is no safer (the
architect's ruling, for the user to overturn).

Perception is not a port: the chair's pose and the people's poses (HuNavSim's agents) go to the HOST on a
SEPARATE connection as the recorder's `states` record, one JSON line per tick, `P tick=<n> <json>`, the shape
of `scenes/<S>/<S>.states.jsonl`. The host runs `mixed.perceive` on it as on a scene, and beliefs, levels and
RSS readings come out as atoms on the world's `out` as today. §8's rule holds: the transport carries only
finite atoms.

## 3. Transport and plan

```yaml
processes:
  runtime: [responder, planner, nav, wc, wc_director]
  bridge:  {world: [brake_lon, stop_lat_left, stop_lat_right, yield_zone, yield_walker, change, accel,
                    keep_speed, keep_lane, go, turn, wait, take_ramp, slow, drive_away, detour,
                    arrived, blocked, moving]}
transport: {carrier: socket, budget: 1}
```

`world:` sits INSIDE the process entry (a top-level key is ignored by the linker, deriving no ports). The
composition carries `response: 3` from wc-member step 2 on: ρ ≥ 2 + budget (L18), and `response` is in the
image hash, so the scenes and the sim share one image. The §5.4 handshake is the bridge's first line,
`H image= plan= lock= process=bridge`, so the bridge is started with the three hashes and refuses a mismatch.
The carrier is a PAIR of connections per direction pair: the bridge both listens and connects (the library's
loopback facts, steps/step0-carrier-facts.md on the subject), so "server" above means the bridge's
listening side only. The perception connection is SEPARATE and REQUIRED: a `P` line on the carrier's stream
kills its reader silently. A world port left out of the plan's list never crosses and raises no error, while
a name that is not a world port is refused: the list is kept in step with the composition by a test in
wc-member (and a linker warning, the library's follow-up). The host sees a command under its RULE'S NAME, so wc's
`detour(Z)` is a rule named `detour` or `detour_*` with Z bound. The atoms travel as §5.3 messages (`M … from=bridge tick=<n>`, `+`/`-` lines, `.`); the BEHAVIOUR CLOCKS:
the bridge answers tick n when it receives tick n (the carrier's lockstep receive), Nav2 free underneath.
Copy semantics (amendment 4): the bridge applies tick n's commands after its own tick n−1; the behaviour
reads the bridge's message for tick n at its tick n+1. L18 bounds the transport's latency plan-wide; the
command → Nav2 reaction latency is NOT bounded by the link and is step 3's measured card.

## 4. The semantic map of a simulated world

The sim world's geometry (walls, paths, plazas, a street if the world has one) is exported once to the scene
generator's net format, `scenes/nets/sim_<world>.yaml` (zones as polygons with kinds, strips with width and
direction, links curb/ramp/join, cell size). Both sides read it: the host builds the mixed map from it; the
bridge takes the pose of a zone or cell from it. No second map format.

## 5. Stages

1. **The bridge**: a ROS 2 Humble node `wc_bridge` (python, ~300 lines): the TCP server;
   per tick a `P` line (robot pose from tf/odom, agents from HuNavSim's state topic, vclass pedestrian) and
   an `M` line with `mover_state`; the five commands onto Nav2 (NavigateToPose, SpeedLimit, cancel, a keep-out
   costmap filter + replan). A scripted loopback client (no metis) drives goto/speed/stop/detour on the
   HuNavSim example world and prints what comes back; the geometry export of that world to
   `scenes/nets/sim_<world>.yaml`. Idempotent install, evidence, nothing left running.
2. **The sim endpoint**: `world/sim.py`: the recorder's world replaced by the socket (`P`
   lines in place of `states.jsonl`; the mover's commands out through the one function; `mover_state` in);
   the same mixed map from the exported net; a RECORDED run (the `P`/`M` log) replays offline as a scene with
   `driver: wc-member`, `world: sim`, so CI never needs the simulator host.
3. **The run**: behaviour on the behaviour host, Nav2 on the simulator host over the LAN. First scene: a group on a
   narrow path in the HuNavSim world (S4's point: `group_at`, wait, `detour`, the planner on the new route);
   second: an occluded walker (S2's belief), if the world has an occluder. Cards: the bounds, the latency
   command → Nav2 reaction and tick → `P` against ρ, the split trace equal to a py-only replay of the same
   log. The log is committed as a scene golden.

Prerequisites: wc-sim step 2 (HuNavSim up), wc-member step 2 (the wc package and the planner/mover boundary).
Later, at the user's word: the behaviour on the simulator host itself; the ROS 2 carrier (one topic per transport port).
