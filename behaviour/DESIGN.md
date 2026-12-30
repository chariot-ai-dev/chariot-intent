<!-- The prototype's design, imported with its history. The code cites it by section. What runs today: README.md. The simulator
     path (§8, §11) and the bridge are not in this repository. -->

# The wheelchair behaviour manager — design (architect, 2026-10-28; wheelchair-design step 3)

From the user's framing (2026-10-28), a motivation document, spec/15 (tick
tree), spec/16 (belief), spec/17 (image, plans, transport), the road world (metis-worlds/road) and the nav world
(metis-worlds/minihack hier). The simulator survey (step 1) is the reference for §8 and does not gate this.

## 1. What it is

A semi-autonomous wheelchair's BEHAVIOUR MANAGER: the layer between perception (the sensor suite, the user's
hardware project) and motion (the drive), deciding WHAT the chair does next — cross, wait, yield, slow, take the
ramp — never HOW it steers. It is one metis image (spec/17) of four members under the generic director, loaded
by two processes (spec/17 §5): the domain runtime and the metis agent (the user's voice and the LLM's
narration, the person in the chair). Its first target is a simulator behind ROS 2 later; its first PROOF is
the two processes over sockets on recorded scenes. The real wheelchair and its sensor suite stay the user's
separate project; this design is the project's behaviour layer and its repo.

Two things it exercises at once, which no world of ours has yet: RSS's worst-case bounds (no belief: a car is
assumed to do anything reasonable) and the nav world's belief levels (a person's intent is unobserved and
spread); one semantic world feeds both.

## 2. The composition

```
capacity: capacity.llp               # type domain {responder planner nav wc}; type resource {drive}
protocol: iface/protocol_domain.llp
specialists: [responder, planner, nav, wc]
direct: wc_director                  # GENERATED at link (spec/17 §3.3)
planner: planner
priority: [[responder, wc], [wc, nav], [wc, planner], [nav, planner]]   # the drive ticket's order
response: 2
world:
  out: [<the road world's RSS readings as today>, zone_kind, curb, ramp, signal, walker_level, walker_at,
        cyclist_level, group_at, path_width, at_dest, tick__stop]
  in:  [brake_lon, stop_lat_*, yield_zone, yield_walker, change, accel, keep_*, go, turn, wait, take_ramp, slow]
```

- **responder** (road, unchanged): the proper response to vehicles (RSS); fast; priority over everything.
- **planner** (road, unchanged in shape): the route over the lane/crossing graph; slow; emits `want`-goals.
- **nav** (from the minihack hierarchy, re-bound): free-space motion among people; reads the intent LEVELS
  of walkers and cyclists (spec/16 level ports, bound by the semantic world's sensing); evaluates `risk`
  within a horizon.
- **wc** (new): the wheelchair's own rules, the one place the domain knowledge of §3 lives. It holds the
  `drive` resource's grant when it acts and yields it by the priority order.

Arbitration IS the ticket protocol: every member that wants to move requests `drive` (`tick__want`); the
director grants by `priority`; the responder's grant is a stop of the holder (director-first, one tick). No
arbitrator member exists (the user's "maybe" answered: no).

## 3. The wc member: what the wheelchair knows that a car and a dungeon agent do not

Rules in the shape of the road world's (world facts on the left, a command on the right, weights from counts),
grouped by the situation. Each group is a card in §6.

1. **Zones.** `zone_kind(Z, K)`: sidewalk | crossing | lane | path | plaza. The chair may be IN a lane only
   while crossing; a lane entered otherwise is a violation (the RSS record's structured case, metis §RSS).
2. **The crossing.** Signalled: `signal(Z, walk)` is necessary and not sufficient — `yield_zone` from the
   responder still wins (a car running the light is the responder's case, not ours). Unsignalled: the chair
   crosses only when `safe_long`/`safe_lat` hold for every approaching vehicle under RSS AND the crossing is
   `zfree` of cyclists; it commits (`crossing`) and never stops mid-lane unless the responder stops it.
3. **People.** A walker's intent is a LEVEL (`walker_level(W, L)`, L ∈ {low, mid, high} = the belief that W's
   path meets ours within the horizon). `yield_walker` at high; `slow` at mid near; nothing at low. The
   wheelchair is also YIELDED TO: a walker who stops for us is a `settled` reading, and we proceed. A
   `group_at` blocks a path narrower than `path_width` × 2: wait or detour (planner's goal).
4. **Cyclists.** Faster than people, slower than cars: on a sidewalk a cyclist is a vehicle for RSS's
   longitudinal rule (the responder sees it as `type(C, cyclist)`), and a walker for the lateral one.
5. **Curb and ramp.** `curb(Z1, Z2)` between zones is impassable; `ramp(Z1, Z2)` is passable at `slow`;
   the planner's route uses only ramps and crossings; the wc member refuses a `go` into a curb even if
   granted (its gate reads the world, spec/15 `gating: program`).
6. **Speed.** `slow` whenever a person is within the near band, on a ramp, in a crossing, or on a path
   narrower than the band; `keep_*` otherwise; never `accel` toward a `walker_level high`.
7. **The person in the chair.** The agent process asks (`say`) and is told (`tick__status`), and may
   `cancel` any goal: a goal the person vetoes is a `revoke` through the transport. The chair never crosses
   without the person's `go` when the crossing is unsignalled (a rule, weight 1).

Everything in 1–7 is a finite atom: zones, levels, signals, curbs. The beliefs stay in the semantic world.

## 4. The semantic world: one map, two layers

The library (metis-worlds/libs/semantic-world) gains a MIXED adapter, from its gap list:

- the SUMO net reader keeps `crossing` and `walkingarea` edges (net.py:182-183 skips them today), so
  crosswalks and sidewalks reach the map as zones;
- free-space CELLS for sidewalks, paths and plazas (the grid adapter), lane SEGMENTS for roads (the lane
  adapter), and curb/ramp LINKS between a cell and a segment: one graph, one role binding (`zone_at(E, Z)`
  for every entity, whatever the layer);
- intents for people: the Bayesian predict/update already used for monsters (nav-belief), with a walker
  model (social-force heading + the crossing prior) and a cyclist model (lane-following at speed); the
  level ports quantise them (`walker_level` at the thresholds the nav world settled, [0.05, 0.4] over a
  spread, re-fitted on the scenes);
- the RSS situation layer stays worst-case for vehicles and cyclists; the unstructured check (min-distance,
  situation.py:187) becomes ad-rss-lib's drive-away response within allowed headings, which fits a chair that
  turns in place;
- sensing: the sim's ground truth through a sensing model (occlusion by parked cars at the crossing is the
  epistemic case that matters most: a walker or a car we cannot see yet).

## 5. The two processes (spec/17 §5)

```
plans/chair.yaml
processes:
  runtime: [responder, planner, nav, wc, wc_director]    # py Live now; the Rust runtime (track B) later
  agent:   []                                            # metis agent + LLM: statuses in, goals/cancels out
transport: {carrier: socket, budget: 1}
```

Transport ports derived by the link: `tick__status`, `tick__done`, the goal tokens and `cancel`/`revoke`,
`say` — all finite. The level atoms stay inside `runtime` (the host that binds the semantic world sits there,
spec/17 §10). The agent process holds no member: it is the person's side of the protocol, and the LLM
narrates statuses and turns the person's words into goals or vetoes (the dog console's pattern). Two sockets,
the `M` message of spec/17 §5.3, the handshake on the image hash; ROS 2 is the same contract on topics when
a simulator needs it. Determinism: the runtime process is the only one that ticks the domains; the agent's
messages are latched at beats like any transport port, so a recorded scene replays with the agent's messages
recorded.

## 6. Scenes and cards

| scene | what it exercises | the card |
|---|---|---|
| S1 signalled crossing, a car running late | responder over wc; `signal walk` necessary not sufficient | RSS record (no violation), ticket trace (responder's stop, wc resumes), ticks to cross |
| S2 unsignalled crossing, parked car occludes | the epistemic case: a walker/car appears late; `walker_level` from mid to high | belief record (level per tick), the wait, the person's `go` |
| S3 sidewalk, oncoming cyclist | cyclist as vehicle longitudinally, walker laterally | RSS record (lateral), `slow`, no stop |
| S4 park path, a group ahead | `group_at` on a narrow path: wait vs detour (planner's goal) | ticket trace (planner's goal granted after wc's wait), path taken |
| S5 curb vs ramp | the route uses ramps only; a granted `go` into a curb refused by wc's gate | the refusal, the replan |
| S6 the person vetoes | `cancel` over the transport mid-crossing (unsignalled before commit; signalled after) | the revoke's latency vs ρ, the split trace = unsplit trace |

Each scene is a recorded world (the road world's recorder + the mixed adapter), replayed in py Live first;
the cards are the release demo's content. S6 is the proof of the split (spec/17's kitchen_pot split is the
unit test; S6 the behaviour test).

## 7. The project

A separate repo, `metis-wheelchair` (the user: separate project; the behaviour layer only):

```
domains/{responder,planner,nav,wc}/   # road's and nav's as package copies? NO: by name from the catalogs
                                       # (spec/17 places: root = this repo, METIS_HOME; road and nav from
                                       # metis-worlds as fetched/path-referenced packages); wc here
composition.yaml, capacity.llp, plans/chair.yaml
world/   the mixed-adapter host over semantic-world (installed), the scene recorder, the socket carrier's agent side
scenes/  S1–S6 recordings + goldens (image hash, trace)
docs/    ROAD.md, road-framework.md, road-ruling-6.md (recovered from .handoff into git), RSS notes, this design
```

The `wc` member and the scenes are the repo's own code; road and nav are consumed by name, not copied
(dependency hygiene). The semantic-world library is installed into the repo's venv.

## 8. The simulator path

Sockets first (§5), on recorded scenes: no simulator is needed for S1–S6's cards beyond the road world's
recorder and the mixed adapter's own scene generator (the dungeon exerciser's pattern). ROS 2 (Jazzy, on this
host already) when a behaviour test on a crowd simulator is wanted: HuNavSim 2.0 or Arena 5.0 per the planner's
survey; the same image, the `ros2` carrier (one topic per transport port, the same lines). Nothing in §2–§7
changes between the two.

## 9. Implementation subjects (after the user's gate)

1. **wc-world**: the mixed adapter in semantic-world (net reader, cells + segments + links, walker/cyclist
   intents, the unstructured response), the scene generator, S1–S6 recorded.
2. **wc-member**: the `wc` package, the composition linked (needs the linker, A2 step 1), the cards on py Live
  .
3. **wc-split**: the agent process over sockets, S6 (after A2 step 5).
4. **wc-ros2** (later, at the user's word): the carrier and a simulator.
Order: 1 ∥ A2; 2 after A2 step 1; 3 after A2 step 5.

## 10. Amendment 1 (the review, 2026-10-28; the architect's rulings)

1. **No road recorder exists.** road_world is a car-ego exerciser on lanes. S1–S5 are recorded by a NEW MIXED
   EXERCISER (the chair on cells + the crosswalk lane), in the wheelchair repo's `world/`, built on the
   semantic-world library's exerciser pattern. No simulator for the cards.
2. **S2's occlusion** needs an occluder in the scene, `semantic_world.sensing` in the mixed host (today only
   the SUMO host uses it), and a BIRTH PRIOR for a never-seen walker at the occlusion boundary — without it
   `walker_level` jumps low → high and `mid` never occurs. Ruled: the birth prior is part of the walker
   intent model (§4), its mass a scene parameter on the card.
3. **New readings** the mixed host produces (none exist in road or nav): `zone_kind`, `curb`, `ramp`,
   `path_width`, `group_at`, `walker_level`, `cyclist_level`, `walker_at`, `signal` (lights feed only `zprio`
   today). A cyclist is `vclass bicycle` in the responder's constellation, not a `type` reading: the
   responder treats it by vclass, unchanged.
4. **The chair's lane projection.** Ruled: the responder and planner act on LANE SEGMENTS only — the
   crosswalk lane while crossing, and a virtual sidewalk lane where cyclists ride; the mixed adapter projects
   the chair as the ego of the lane it is in or about to enter, and the responder is idle elsewhere. The
   `wc` and nav members act on cells. One role binding, two projections.
5. **Thresholds.** nav's own `cross_risk` thresholds [0.1, 0.3] stay; `walker_level`'s thresholds are fitted
   on the scenes ([0.05, 0.4] was alfworld_view's and is not carried over).
6. **Name collisions** with road (`zone_at`, `crossing`, `settled`): ruled — `zone_at` IS road's (one
   binding); the chair's own atoms are `crossing_now` and `yielded`, and `zone_kind` is new. The resource is
   road's `controls`, not `drive` (§2 corrected).
7. **Road by name** binds its own `road_host` through the `METIS_ROAD_WORLD` shim. Ruled: the composition
   REBINDS the host — spec/17 amendment 1: `hosts: {member: binding}` in `composition.yaml` overrides a
   member's manifest `host:` for this image (the world belongs to the composition, not the member); the shim
   gets no special case. The mixed host serves road's readings for the lane layer.
8. **There is no nav package**: mh_hier generates one per level. Ruled: the chair's `nav` is the wheelchair
   repo's OWN package, produced once from the hier generator's nav template with the people-intent levels
   (§4), committed; not consumed by name.

## 11. Simulator reference (the survey, 2026-10-28)

No social-navigation simulator supports ROS 2 Jazzy / Ubuntu 24.04 officially; HuNavSim 2.0 ("under
development") and Arena 5.0 target Humble / 22.04; none has a wheelchair model, cyclists or vehicles. When a
simulator is wanted (§8): hunavsim_containers (Humble + Gazebo Classic + Nav2 in Docker) with a chair URDF,
about 2–4 hours; the socket carrier keeps the Humble↔Jazzy DDS gap out of the image. Native Jazzy would be
1–3 days. Arena (80 GB, ROS from source) and CARLA (the whole 8 GB GPU) are avoided. SUMO stays the
complement for cyclists and vehicles.

## 12. Amendment 2 — four architectural positions (revised 2026-10-28 at the user's word)

A review reported four facts about the code as it is. The first form of
this section turned them into rulings by least resistance; the user objected, rightly. These are the
positions, with the reasoning, and the user's decision on the first.

1. **ONE semantic map for every domain that runs** (the user: "we are back to single semantic map for all
   domain running"). Today `LaneMap` sits outside `core.SemanticMap` with its own roles and no belief; the
   least-resistance wrapper would freeze the lane layer outside belief. Cars will need intent (turning,
   yielding), and the chair needs one belief store and one role binding over cells and lane segments. So the
   lane adapter is REFACTORED into the core abstraction: one `SemanticMap` with two geometries (cells, lane
   segments) and curb/ramp links; `net.py` keeps crossing and walkingarea edges; people's intents from
   `intent.py` / `bayes.py`. Library work in the wheelchair world subject, not a composite.
2. **Cyclists by RSS's own unstructured case.** `type(C, cyclist)` was a type error (type's second argument
   is the constellation); a pseudo-lane along the sidewalk would invent geometry. RSS §3.8 defines the
   unstructured road for pedestrian and park space with the drive-away response inside allowed headings
   (ad-rss-lib). The responder gets the UNSTRUCTURED constellation for cells as a real situation type; a lane
   mover of vclass bicycle keeps the longitudinal treatment. A road domain change, in the wheelchair world
   subject.
3. **Role counts are capacity.** `yield_walker`, `crossing(obj, walk)` and `zone_at` are the planner's; it
   reads one vru role. The chair's capacity file declares the role types (`type vru {vru1 vru2 vru3}`), as
   spec 15 has it; no parameters block (spec/17 amendment 2 revised). wc's `zone_kind` / `curb` / `ramp` /
   `signal` / levels / `group_at` / `path_width` are new readings of the mixed host.
4. **The person is the world side, not a member.** A process with no member derived no transport port
   because §5.1 of spec/17 made the world belong to one process; that line was the error. Spec 15 makes the
   world a peer with directions, so the agent process HOSTS a share of the world (spec/17 amendment 2
   revised): the person's goals, `veto(K)` and `consent(cross)` are `world.out`, the statuses and `say` are
   `world.in`, and they cross to the runtime as transport ports. The director consumes the veto and issues
   the `revoke` (one writer, I4). `go` stays the world command. The agent remains the user-communication
   side with the intent interface as its channel; §5's plan reads
   `agent: {world: [veto, consent, goal_*, tick__status, say]}`.

L18 with ρ = 2 and a transport budget of 1 gives member periods ≤ 1; level hosts stay in the py process
under a Go/Rust runtime later (spec/17 §10). Both consistent.

## 13. Amendment 3 — crossing entry (the user's ruling, 2026-10-30, after wc-world step 2 finding 4)

**Superseded by §18:** driving itself the chair enters no crossing. §16.1 and the commit of §16's amendment 7 went with it.

A crossing commit is a different act from driving on a sidewalk, and its entry rule is stricter than §3
item 3:

- **Unsignalled**: the chair enters only with the person's `consent(cross)`, `safe_long`/`safe_lat` for
  every approaching vehicle under RSS, `zfree` of cyclists, AND no walker at `walker_level` mid or high
  whose path meets the crossing. The birth prior's never-seen walker at an occlusion boundary (§10 item 2)
  is at mid, so the chair waits until the walker is seen and resolved (S2); without this rule it enters
  before the walker appears.
- **Signalled**: `walk`, every crosswalk pair safe, and no walker at high (a walker already in the crossing
  is yielded to).
- **On a sidewalk** §3 item 3 stands: `slow` at mid near, `yield_walker` at high, nothing at low.

The stand-in driver of wc-world step 2 scripted this rule; the `wc` member states it as rules (wc-member).

## 14. Amendment 4 — road semantics, not road geometry (the user, 2026-10-30; the architect's rulings on wc-member step 2's plan)

1. **A sidewalk, a shared path or a bike lane IS A LANE** (replaces §3 item 4). It is a strip with a direction
   convention (keep right, two halves), an s-coordinate and lateral bins; a cyclist on it is a mover in a
   lane, and so is the chair. The road's structured RSS applies unchanged: an oncoming cyclist in the other
   half is laterally safe (lemma 4), so no longitudinal constraint, as two cars pass in adjacent lanes; the
   same half head-on is the opposite-direction rule and the responder's lateral response. A bike lane beside
   the sidewalk is an adjacent lane the chair never enters. Walkers stay unstructured (they keep no lane).
   In a lane the chair is a lane keeper with its OWN vehicle class `wheelchair` (differential drive, 1.2 m/s),
   not `pedestrian`. The user's numbers (2026-10-30): a differential drive moves laterally only by turning, so
   at this speed its lateral dynamics are the longitudinal ones and are NEGLECTED (lateral accel 0, the
   margin μ small); RSS's 2.6 m lateral need is a car's. Chair to bicycle: 1 m is the comfortable margin,
   0.5 m the acceptable limit. So the pair's lateral reading is a level: under 0.5 m dangerous (the
   responder's lateral response), 0.5–1 m `slow` (the near band of §3 item 6), over 1 m nothing; the
   cyclist's lane-keeping term plus μ is sized to the 0.5 m limit. The halves come from the zone's width; a scene whose clearance is below lemma 4's need gets
   RSS's honest answer, a brake, and its bound restates. A path narrower than two chairs is a one-lane
   bidirectional strip: `group_at` is a blocked lane, and wait-or-detour follows from lane capacity.
2. **nav** (replaces §10 item 8): a COPY, committed in this repo and then modified, of the worlds catalog's
   room-tree nav (metis-worlds alfworld, over roles, on the tick protocol), not consumed by name; no
   `evaluate` instrument until a scene card reads one.
3. **The planner decides, a mover moves** (amends §2 and §10 item 4): road's planner provides the behaviour
   decision (its commands) on lanes and on cells alike; a SEPARATE chair mover executes them along the host's
   route (framework rule 2: geometry in the host) with a short-horizon local planner. For now the mover is
   FAKED by the stand-in's route and motion in `world/`, below the behaviour layer, not a member. The target
   is behaviour in the semantic world. The real mover is the ROS 2 Nav2 stack of the simulator (wc-sim on
   the simulator host): the split between the behaviour decision and the motion becomes definite when the policy runs
   with Nav2's planner (the user, 2026-10-30); the behaviour commands (`go`, `slow`, `wait`, `detour`,
   the stop) map onto Nav2's actions, speed limits and cancel. S4's first ticket row reads `holder: planner`. `detour` is a world
   command: wc waits a bounded time at a blocked lane, issues it, the host replans, the planner goes on.
4. **The veto stays at the director** (§12 item 4 holds): `veto(K)` is the person's stop. A holder with a
   DECLARED COMMITTED ACTION (`committed(D, R)`, a finite atom the member emits while its action is atomic:
   the crossing) is not revoked by a person's stop until it yields; the responder's preemption still beats it.
   This is spec/15 amendment 9 and a change of the standard director unit, both runtimes, goldens.
   The goal is cancelled at once (stop_cancel), the commitment completes (S6b clears to sw_n), the revoke's
   latency is measured to the director's revoke. wc does not produce `tick__stop`.

## 15. Amendment 5 — the motion boundary (the user, 2026-10-30)

The simulator host has the motion model (Nav2 on the simulator) and the behaviour policy is wc-member's composition; the
boundary between them is designed in `docs/MOTION.md` (the mover's ports, the perception line to the host, one
socket pair, the exported net of the sim world, three stages) and built under the subject wc-motion. §9 item 4's
bridge is no longer "later"; the ROS 2 carrier for the image's own ports still is.

## 16. Amendment 6 — speed in a crossing; Z as a role (wc-member step 2, 2026-10-30)

1. §3 item 6 read "`slow` in a crossing". A committed crossing under a signal's deadline must clear the lane
   (S1: walk ends at tick 30); so in a crossing the speed is `keep` unless a person is within the near band
   or the chair is on a ramp, where `slow` stands. Item 6 is amended accordingly.
2. The zone argument of `detour`, `arrived`, `blocked`, `moving` is a zone ROLE of the capacity (`here`,
   `ahead`), bound per tick by the host and, in wc-motion, by the bridge by the same rule (docs/MOTION.md §2).
3. S1's first ticket row reads "wc requests by tick 10, granted when the responder stands down": the fold
   asks a brake from tick 0 for the car running the light, so the responder holds first by priority.
4. The levels' thresholds stay the host's (`world/host.py`) in this subject, rules reading the host's folded
   `walker_top(L)`; the spec/16 level-port form of `walker_level` is a follow-up once the host exposes the
   belief as a wire port.

## 16. Amendment 7 — nav is the people member, wc the chair's own (the architect's review of the original intent; the user, 2026-10-31: "1-5 completely in line")

The intent of §1 was four members over one perception and one semantic world: road's responder (the proper
response), road's planner (the route), nav (free-space motion among people, with the belief levels) and the
arbitration (the drive ticket, §2). The responder, the planner and the ticket held through S1–S6. nav did not:
the copy of §14.2 holds two rules and no scene has fired it, because the people reasoning moved into `wc`
(walker levels, groups, a blocker's role, the yield, the bounded wait and the detour: about half of wc's
rules) and the geometric avoidance moved to the motion side (MOTION §2, the semantic local planner). So the
chair is three members and a stub, and `wc` is two domains in one package, which §11 of the specialist-tree
design forbids for testing: a people rule cannot be exercised without the crossing machinery around it.

Rulings:

1. **nav takes the people rules out of wc.** On the road's vocabulary (a sidewalk is a lane, a plaza a cell
   region, §14.1), nav reads the belief levels and the zone kinds (`walker_top`, `walker_close`, `walker_gone`,
   `slow_for`, `at_ease`, `group_ahead`, `group_in`, `blocked(Z)`, `blocked_by(R)`, `way_free`, `path_open`,
   `waited`, `person_clear`) and emits `slow`, `wait`, `yield_walker`, `detour`, `go` on its own states
   (`slowing`, `yielding`, `holding`, `detouring`). Its resource stays the controls. The two plaza rules of
   §14.2 are subsumed.
2. **wc keeps the chair's own concerns**: the person's goal and veto (`reach`, `reach_none`), consent, the
   curb refusal (`refuse_go`, `ignore_go`), the crossing (approach, the edge, `commit_*`, the committed
   action, `entered`, `cleared`) and the rules that hold while the chair is ON a crossing (`go_on_crossing`,
   `slow_on_crossing`: the committed holder is not replaced mid-crossing, spec/15 amendment 9).
3. **Responder and planner stay road's, by name, unchanged.** The responder covers vehicles and cyclists in
   lanes, where RSS belongs (the user: RSS is for cars and an inspiration for the road semantics).
4. **The priority stays** `[[responder, wc], [wc, nav], [wc, planner], [nav, planner]]`: a commit on a crossing
   outranks a yield, a yield outranks the route.
5. **The local planner stays geometric and below all of this** (MOTION §2): nav decides that the chair gives
   way, slows, waits or detours; the planner decides where the body goes.

The cost: wc re-cut into two packages, the goldens re-recorded, the image hash moves. The gain: the member of
§1, testable on its own atoms (nav's cases run nav alone), and a wc small enough to read. S1–S6's cards keep
their numbers; the ticket rows name nav where a people decision was wc's. Subject: wc-nav.

As built (wc-nav step 1):

- nav's rules read `slow_for`, `walker_close`, `walker_gone`, `group_ahead`, `group_in`, `blocked`, `blocked_by`, `way_free`,
  `path_open` and `waited`, and emit `slow`, `yield_walker`, `wait` and `detour`. Ruling 1's `walker_top` and `person_clear` stay wc's
  alone (the commit, the on-crossing rules), and nav gives no `go`: no moved rule reads or emits them.
- `slowing_to_crossing` is gone: its state is nav's and its target wc's, so `to_crossing` and the director's preempt do it.
- A preempt is a revoke: nav keeps its goal and state and goes on when the controls come back. A cancel comes only from the stop.
- wc asks for a crossing and goes on to its edge only with `way_free`. With its complement `way_held` short of the edge, wc gives `wait`
  and releases, so nav can yield or detour there; at the edge it holds (wc-nav step 3). nav's yield is bounded like its hold.
- §13's signalled entry also reads `can_clear(Z)`: the chair, at its cap, leaves the crossing before the walk ends. With no countdown it
  commits only on a fresh walk, against a host parameter (the signal's minimum walk interval, `min_walk`).
- §16.1's ramp clause gives way to that deadline: the chair slows on a ramp only with time to spare (`on_ramp` / `off_ramp`, wc's alone,
  decided once on entering the crossing). S1 keeps its pace; S5's bound is restated for the ramps.
- Ruling 4's list stands as written. The generated director now runs on its closure, as spec/17 amendment 2 says, so the responder
  preempts nav and the planner directly (the fix is metis-lang's).

## 17. Amendment 8 — the chair derives from the road FAMILY (road-family; metis-lang spec/18; the user, 2026-11-01)

The platform-neutral road semantics live in metis-catalog `domains/road` (the family: roles, the proper response, the planner's safety and progress stages, the protocol types), pinned at `world/catalog.pin` and found through `METIS_HOME`. The chair DERIVES from it, by spec/18's mechanisms and no other: (1) the family's units by name, nothing copied; (2) its own members as packs over the family's vocabulary (nav, wc); (3) the lane change left out by UNIT CHOICE (the chair's planner includes `planner_domain.llp`, never `change.llp`: the sidewalk has no lanes to change), never by hiding a stage and never by override, which the user rejected; (4) its prices in the projection's parameters (`libs/semantic-world`, the mixed host: the chair's margins, speeds and responses) and the rules' weights, never in a rule. A family rule the chair cannot live with is a family bug or a missing port, fixed in the family under the family's, the road world's and this repo's goldens (the two-consumer gate, trace-replay). The image hash moves with the family's pin: a bump re-links the composition and replays S1–S8 and the motion logs on the image (CI); the recorded cards must not change.

## 18. Amendment 9 — no road without a person (the owner, 2026-12-29)

The owner: a crossing, with or without a light, is not the chair's to handle. It stops, and the passenger or a remote helper takes it over the road.

- **The leg.** The route is cut at its last place for walking (`Motion._leg`). That is the end of what the chair drives itself, for the planner,
  the projection on the crosswalk, the people's band and the zone roles alike, so no pair with a car in the road brakes a chair that
  will not go there. At the end, standing, the motion side reads out `leg_end(why)`, and wc fires `hand_over`.
- **On and off.** wc holds one token, `on` or `off`. Only `go_on`, a person's word, with `may_start` turns it on. The person's stop, a
  person driving (`person_drives`) and `leg_end` turn it off. wc asks for no controls: `start`, `reach` and `hand_over` go past the ticket.
- **A wish is not a start.** `goal_reach` names a place, for one tick: on, the chair goes there instead (`reach`); off, it is noted
  (`note_place`). The behaviour side keeps the place last named and states it in every tick as `place`, where the next `go_on` goes. Every word of the person's is an
  event of its tick, taken or refused, and never comes again. In the tick of an end `no_start` stands in place of `may_start`, so the order in
  which rules fire cannot matter. The motion side keeps the tick of the last start and of the last end, and moves only if the start is newer.
- **The swept outline.** A movement is allowed as a whole: `Base.foresee` gives every pose from now to the standstill, for each braking the
  chair may have, and `guard.refuses` asks whether the outline stays off the road over all of them (`world/swept.py`, `world/guard.py`). The motion side
  asks once for the plan to its end; and last, in `send`, for every command, one tick of it with a stop after: a stop at the next tick is then
  always clear.
- **Steps** (the owner, 2026-12-30). By itself at most 20 mm up or down; a higher one, or one of unknown height, is one more shape in the list, an edge like the road's. The map's links, a kerb that is
  seen (`Base.kerbs`, its height optional) and the height grid can each tell of one, and none of them can lift what another says.
- **One check, one list.** Every mover's every command passes that one function, and it reads one list of shapes: roads in any direction, things, what the height grid sees, and whoever
  moves with the way they go (`world/shapes.py`). There were several lists and two checks before, and each finding of the review was something one of them did not have.
- **The room beside it is a word** (2026-12-30, in place of one hard 0.30 m). The host states `margin(side, kind, band)` over the way the chair is about to go; `slow_near`, `creep` and
  `wait_near` (nav) and `hand_over_road` and `hand_over_object` (wc) answer, one rule a band. The closed types stand by themselves in `domains/margin_types.llp`, so that a car's host can state the same
  words with its own numbers. The numbers are `world/margin.py`'s table and nowhere in a rule. `send` does not read the words: it holds the physical limit alone. `wait_near` is
  a veto on every move, `drive_away` too, and `critical` is said on until the chair stands and has handed over, or the person has gone.
- **What went out:** the commits, the approach and the edge, the ramps' pace, `consent`, `can_clear`, `min_walk` and the signal's readings. The
  history has them. A crossing keeps its zone, its lanes and its light in the nets: the world model still sees them.
- **A list of what is allowed.** `world/ground.py` names the ground for walking. The old gate named the crossing, so a zone of kind lane that was
  linked to a sidewalk (a driveway) was open to it.
- **Who drives.** While a person does, the motion side reads out nobody to respond to and no beat, so every member gives its ticket back and
  fires nothing. What the model saw stays in the record.
