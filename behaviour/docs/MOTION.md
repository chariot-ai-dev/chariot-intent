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

## 2. The boundary: the mover's ports

The stand-in's one function (`standin.decide` → a command) becomes a port set of the WORLD, finite atoms only
(spec/17 §5.2), the bridge being a world endpoint in its own process (spec/17 amendment 2):

| direction | atom | meaning |
|---|---|---|
| world.in (behaviour → mover) | `mover_goto(Z)` | go to zone/cell Z of the route; the bridge maps Z to a pose from the net's table |
| | `mover_speed(slow)` / `mover_speed(keep)` | the speed limit (Nav2 SpeedLimit) |
| | `mover_stop` | cancel the current goal, hold |
| | `mover_resume` | re-send the last goal |
| | `mover_detour(Z)` | Z is blocked: keep-out around Z, replan to the same goal |
| | `mover_away(S)` | the responder's unstructured drive-away: a short move (about one body length) into declared sector S of the eight, then hold; Nav2's backup/drive-on-heading behaviour, not a planned goal |
| world.out (mover → behaviour) | `mover_state(idle \| moving \| arrived \| blocked \| failed)` | Nav2's result/feedback folded to five words |

Everything that is not an atom is PERCEPTION, and goes to the HOST, not into the tick: the chair's pose and the
people's poses (HuNavSim's agents) as the recorder's `states` record, one JSON line per tick, the same shape as
`scenes/<S>/<S>.states.jsonl` (`bodies: {name: {x, y, heading, length, width, v, vclass}}`, the chair's pose
beside). The host runs `mixed.perceive` on it, as it does on a scene, and the beliefs, levels and RSS readings
come out as atoms on the world's `out` as today. This is the user's "emulate it on two sockets and message to
atom parser".

## 3. Transport

One TCP socket pair between the behaviour process and the bridge, the §5.3 lines for atoms
(`M image=<h12> plan=<h12> from=bridge tick=<n>`, `+`/`-` atom lines, `.`), and one line per tick for the
perception record: `P tick=<n> <json>`. The bridge is the world endpoint named in the plan
(`processes: {runtime: [...], bridge: []}` with `world: [mover_goto, mover_speed, mover_stop, mover_resume,
mover_detour, mover_state]` under `bridge`), so the link derives the transport ports and L18 bounds the latency
with ρ = 2 at the scenes' tick of 0.5 s. Copy semantics (spec/17 amendment 4): the bridge samples the sim at its
tick and applies the commands it has at its tick; the behaviour reads the bridge's last message at its tick;
Nav2 runs at its own rate underneath. A missing message past the budget is the `stuck` report.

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
