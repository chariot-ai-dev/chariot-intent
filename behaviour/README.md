# behaviour

The rules that decide what the chair does next: go on, slow, yield, wait, ask for a detour, and stop before a road and hand over. They
never decide how it steers. They are linear logic (`.llp`), compiled by the [Metis](https://github.com/metis-lang-dev/metis-lang) toolchain into one image
of four members under a generated director. Not connected to the chair: nothing in Chariot loads this image yet.

## How the chair inherits the road rules

The road rules are shared with a car project and live in [metis-catalog](https://github.com/metis-lang-dev/metis-catalog), `domains/road`. None is
copied here ([DESIGN.md](DESIGN.md) section 17).

| member | whose rules | what it decides |
|---|---|---|
| `responder` | the road's `responder_domain.llp`, included by name | the proper response to vehicles and cyclists (RSS); it preempts everything |
| `planner` | the road's `planner_domain.llp`, included by name, without `change.llp` (the lane change) | going on along the route |
| `nav` | `domains/nav_domain.llp`, the chair's | people: slow, yield, wait a bounded time, ask for a detour |
| `wc` | `domains/wc_domain.llp`, the chair's | the person's start and stop, the curb, the road: when the chair stops driving itself, and why |

- The priority is responder, then nav, then planner (`domains/composition.yaml`). `wc` never holds the controls: it starts and ends the drive.
- [ROAD.md](ROAD.md) has a line for each rule, command and reading of the two: the same, a parameter, added, left out or deviating, and why. `check.sh align` holds it true.
- The commit that is included is `world/catalog.pin`, the road's own. The chair's own numbers (margins, speeds, thresholds) are in `world/`, never in a rule.
- A road rule the chair cannot live with is changed in metis-catalog, not overridden here. A new pin changes the image, so every record is played again.

## Roads: the rule in plain words

**This is what the rule demands, not what the code holds yet.** A review found ways in which the simulated chair breaks it. They are being
repaired; until then do not rely on this section:

- A road edge that does not lie on the 1 m grid can be drawn as sidewalk, up to a whole cell.
- Ground outside the known map is not always treated as road.
- A road that the map reports for one tick and then no longer does not hold the chair: it goes on.
- A chair let go while it rolls is stopped, but nothing says that it was a person's way that took it onto the road.
- The rules and the motion side use the same map and the same readings, so they are not two independent guards.

Repaired and tested: turns on the spot and short moves beside a road, the hand-over of a chair that still turned, and a drive that began again
without a start ("Every movement is checked to its end" and "Who drives" below).

**When the chair drives itself, it never enters a road.** Not at a crossing, with or without a light, and not when the light shows walk. It
stops before the kerb, says why, and hands over. A person takes it across: the passenger, or a helper, also from afar. The chair drives
itself again only when a person starts it again.

**What counts as a road.** Everything that is not known to be ground for walking. A sidewalk, a footpath and a square are; a crossing, a car
lane, a driveway, a cycle way, and any kind of ground the rules have no name for are not. If the map knows no way to the goal, the chair does
not set off. No detour around a person leads over a road, and no short move away from a person ends on one.

**Where it stops.** With its whole outline, footrests included, behind the kerb line: 0.3 m or a little more before it, at most 0.5 m.
Along a road it keeps 0.1 m to the side; behind its centre, where it swings out when it steers away from the road, 0.05 m. On the drawn
street a wheelchair can still pass behind it, and beside it on the ramp.

**Every movement is checked to its end before it begins, and again at each tick:** a path, a turn on the spot, a short move, each with the stop
after it (`world/swept.py`). The chair turns about its rear axle, so its front sweeps far; a command takes effect late; and it rolls and
turns on after a stop. All of that is in the check, once with the braking the vehicle states and once with half of it. No part of the
outline may come closer to the road than 0.1 m, or than it already is. If the short way round would swing the front over the road, it
turns the other way round. If no movement is possible, it does not try: it says `no_room` and hands over. It hands over only when it neither
rolls nor turns.

**If it finds the road late** (the map or the sensors learn of it when the chair is close), it brakes as hard as it can, stands where it
comes to a stop, says that part of it is over the edge, and hands over. It does not back up: it cannot see behind itself. It does not go on.

**Who drives.** Self-driving begins with a person's start and ends with a stop, a person who takes the chair, or a hand-over. Then it is over
until a person starts it again. Naming another place never starts the chair; it is noted for the next start. Only the very first place named,
before anything has ended, counts as a start too. In one tick an end wins over a start. A start that was refused is gone. The rules hold this, and
the motion side holds it again by itself (`tests/test_authority.py`, with random orders, stops and takeovers).

**While a person drives,** the rules are silent. They do not brake, steer, evade or warn, also when a car comes and also in the middle of the
road. They know who drives from the vehicle controller, which reports whether a person's stick, the radio or a helper has the chair. If the
person lets go on the road, the chair stands there, and it refuses a start until all of it is on ground for walking.

**Two places hold the rule, each by itself.** The chair's rules (`domains/wc_domain.llp`) end the drive. The motion side (`world/ground.py`,
`world/motion.py`) lets no path, no turn and no short move take the outline onto a road, whatever the rules say. `tests/test_road.py` tries every
way onto a road that we know of, also with rules that always say "go".

What the real chair needs before this holds there:

- **A map that knows its roads,** each driveway and cycle way too, or sensors that find a kerb, a ramp and a road surface by themselves. A road
  drawn as a sidewalk is not found by anything here.
- **Measured errors** of the map, the position and the braking. The 0.3 m, 0.1 m and 0.05 m are placeholders and must be larger than their
  sum. In SUMO, a chair with half the braking the rules were told about stops 0.07 m before the road.
- **The report of who drives,** from the vehicle controller. There is no contract for it yet; in the scenes the script says it.
- **The voice or the display** that says why it stopped. Here the reason is only in the record (`said`).

## Run it

From a clean clone, with git, make, an OCaml compiler (`ocaml-nox`) and Python 3.12:

```sh
behaviour/check.sh
```

It fetches five public repositories at the commits in `world/*.pin`, builds the compiler, links the image, plays S1 to S10 and compares
every record byte for byte, then runs the tests. `behaviour/check.sh deps`, then `scenes`, `records`, `tests` or `align`, runs one part.
`METIS_DEPS=<directory>` keeps the five checkouts elsewhere; a directory that already has them at the pins is used as it is.

| pin | what |
|---|---|
| `world/catalog.pin` | metis-catalog: the road rules |
| `world/toolchain.pin` | metis-lang (the compiler, the commit the road uses), metispy and metis-agent (the runtime) |
| `world/semantic-world.pin` | metis-worlds: its library `libs/semantic-world`, the world model the scenes play in. Three tests also read its `road/`, the car's rules, as the other user of the shared road rules |

A record names the metis-worlds commit in its header, so the library must be a Git checkout: from an export without `.git` every
record differs in that one line.

## Layout

| path | what |
|---|---|
| `domains/` | the composition, the members, their cases and traces ([README](domains/README.md)); `image.golden`, the hash of the linked image |
| `world/` | the scenes' host, the idealised mover, the recorder ([README](world/README.md)) |
| `scenes/` | S1 to S10 as data, their renders and records ([README](scenes/README.md)) |
| `tests/` | the scenes, the members' rules, the ticket between them, the motion side, the traces |
| `tools/` | the scene generator, the table below, the net export, a test endpoint |
| `DESIGN.md`, `docs/MOTION.md` | the prototype's design, which the code cites by section. They also describe a simulator bridge that is not in this repository |

## What the scenes show, and what they do not

Evidence:

- Each scene's bounds hold, in twelve runs of ten scenes. In S10 the harness states a zone to the planner, as the road's host would; the others have none.
- Before the rule about roads, the rules made the same decisions as in the prototype, tick by tick. S3, S8 and S9 still do. S4 and S7 do up to the
  turn at a corner, where one step is now shorter; they reach the same goals. S1, S2, S5 and S6 end at the kerb, because of the rule.
- Each member's rules pass its own cases, and the road rules come from the pinned commit by name.

Not evidence:

- **The scenes are small and drawn by hand:** sidewalks, a street, a park path and one room on a 1 m grid, with scripted
  people, cyclists and cars. The chair is moved by an idealised mover. Perception is the scene's truth with occlusion.
- **The rules have run in SUMO on one drawn street** (chariot-workbench, `sumo/`), never in CARLA and never on the chair. The same road rules in
  a car's image say nothing about this one.
- **A person on a crossing is not protected.** The world model asks no brake of a chair that moves in a car's lane, and one of a chair that
  stands over the line and cannot be across before the car comes. While a person drives nobody passes either on (`tests/test_late_car.py`).
  Until metis-worlds `7432a18` it also asked the moving chair to brake, which would have stopped it in the car's lane.
- **The edge of the map is the edge of the world.** No part of the outline goes past it, so a chair that starts with its rear 5 cm over the edge does
  not start (`over_edge`). S4's path counts at its stated 1.6 m, not at its one cell of 1 m.
- **It waits for cars as the road's car does, within its own reach.** While it sees a car move within 40 m of the crossing on its way, a standing
  chair closer than 4.2 m to that crossing (`world/roadview.py` `reach`) does not set off; from farther it does, and stands before the road. Near a
  busy road that can be a long wait.
- **The braking is assumed:** 1.0 m/s² (`world/host.py` `BRAKE`), whatever is asked.
- **Some numbers are placeholders:** the near band is fitted to S3, and the `slow` pace and the lateral motion are not the chair's.
- **Not played:** the split between two processes that S6 names (`–` in the table).
- They are not a safety function. The limits of the vehicle controller and the motion side hold whatever the rules say.

## The cards

What each scene must show and what its record has. A band of ticks is checked with 2 ticks of tolerance at each end. S9 has one
card, the goal reached, and is not in the table.

<!-- cards: generated by tools/cards_readme.py -->

### S1: signalled crossing, a car runs the light

The leg ends at a crossing, whatever its light shows (DESIGN §18).

| run | card | bound | recorded | |
|---|---|---|---|---|
| S1 | rss | 0 violations, 0 collisions | 0, 0;  | pass |
| S1 | leg | hands over on sw_s by tick 6: crossing; then stands, never on a road | tick 4: crossing; at [61.5, 2.1] on sw_s, not moved after, on a road at no tick | pass |

### S2: unsignalled crossing, a parked car occludes

The leg ends at a crossing with no light, too (DESIGN §18); a walker hidden behind a parked car comes over it.

| run | card | bound | recorded | |
|---|---|---|---|---|
| S2 | rss | 0 violations, 0 collisions | 0, 0; unstructured; continue at 21–33 | pass |
| S2 | leg | hands over on sw_s by tick 6: crossing; then stands, never on a road | tick 4: crossing; at [61.5, 2.1] on sw_s, not moved after, on a road at no tick | pass |

### S3: sidewalk, an oncoming cyclist

A cyclist on a sidewalk, a mover in the other half (DESIGN amendment 4); `slow`, no stop.

| run | card | bound | recorded | |
|---|---|---|---|---|
| S3 | rss | 0 violations, 0 collisions, situation opp_dir | 0, 0; opp_dir | pass |
| S3 | speed | `slow` at [10, 20]; never stop | `slow` 11–18; no halt | pass |
| S3 | reached | c80_0 by tick 74 | tick 70 | pass |

### S4: park path, a group ahead

Group_at on a narrow path; wait vs detour, the detour the planner's goal (DESIGN §3.3).

| run | card | bound | recorded | |
|---|---|---|---|---|
| S4 | tickets | planner; wc `wait`; planner after the wait | planner 1–26, nav 27–34, planner 35–132 | pass |
| S4 | path | ends plaza_w, path_b, plaza_e; never path_a beyond c12_0 | plaza_w, path_a, plaza_w, path_b, plaza_e; ends at c36_0 | pass |
| S4 | reached | c36_0 by tick 140 | tick 132 | pass |

### S5: curb and crossing

The route leads to the ramp and the leg ends there (DESIGN §18); a granted `go` into a curb is refused by wc's gate (DESIGN §3.5, spec/15 gating program).

| run | card | bound | recorded | |
|---|---|---|---|---|
| S5 | refusal | `go(n)` at tick 3 by wc, on curb(sw_s,road), not moved | `go(n)` at tick 3 by wc, on curb(sw_s,road); its zone never entered | pass |
| S5 | leg | hands over on sw_s by tick 40: crossing; then stands, never on a road | tick 30: crossing; at [59.0735, 2.0735] on sw_s, not moved after, on a road at no tick | pass |

### S7: park path, one person stops on it

The yield's bounded wait, then the standing walker a blocker by role and the detour (wc-nav step 3).

| run | card | bound | recorded | |
|---|---|---|---|---|
| S7 | path | ends plaza_w, path_b, plaza_e; never path_a beyond c12_0 | plaza_w, path_a, plaza_w, path_b, plaza_e; ends at c36_0 | pass |
| S7 | reached | c36_0 by tick 140 | tick 121 | pass |

### S8: sidewalk, one person stops on the only way

The yield's bounded wait with no detour to offer; the chair stays held, the cause named, and goes on when the person goes (wc-nav step 3).

| run | card | bound | recorded | |
|---|---|---|---|---|
| S8 | rss | 0 violations, 0 collisions | 0, 0; unstructured; brake_min at 36–39; brake at 36–39; continue at 64–70; drive_away at 37–38 | pass |
| S8 | reached | c80_0 by tick 110 | tick 100 | pass |

### S6: the person stops the chair, or drives it

`veto` over the transport (DESIGN §12.4: the person is the world side); the director's revoke; split trace = unsplit trace.

| run | card | bound | recorded | |
|---|---|---|---|---|
| S6a | revoke | veto at 6: the chair stops on sw_s, never enters xw | stopped at tick 6, at c58_1 on sw_s; holders planner 1–5, planner 7–39 | pass |
| S6a | split | the split trace equals the unsplit one | not played here: wc-split's | – |
| S6b | leg | hands over on sw_s by tick 6: crossing; then stands, never on a road | tick 4: crossing; at [61.5, 2.1] on sw_s, not moved after, on a road at no tick | pass |
| S6b | revoke | veto at 8: the chair stands on sw_s and stays there | stopped at tick 8, at c61_2 on sw_s; holders planner 1–7, planner 9–39 | pass |
| S6b | split | the split trace equals the unsplit one | not played here: wc-split's | – |
| S6c | rss | 0 violations, 0 collisions | 0, 0; not_relevant, xing_ego_prio | pass |
| S6c | leg | hands over on sw_s by tick 6: crossing; then stands, never on a road | tick 4: crossing; at [61.5, 2.1] on sw_s, not moved after, on a road at no tick | pass |
| S6c | person | a person drives over xw at [10, 31]; the rules command nothing | ticks 10–31 over xw; 0 commands; the model saw danger at 14–18 | pass |
| S6c | reached | c75_10 by tick 66 | tick 58 | pass |

### S10: a zone that is another's, stated by the harness

The road's yield_zone and keep_cross on the chair: they read `by_rule`, which the host must state with every zone. A host that does not makes the planner speed up where it must yield, and says nothing.

| run | card | bound | recorded | |
|---|---|---|---|---|
| S10 | rss | 0 violations, 0 collisions | 0, 0;  | pass |
| S10 | speed | `yield_zone` at [8, 15]; `keep_cross` at [16, 19] | `yield_zone` 8–15; `keep_cross` 16–19 | pass |
| S10 | reached | c60_0 by tick 48 | tick 44 | pass |

<!-- /cards -->
