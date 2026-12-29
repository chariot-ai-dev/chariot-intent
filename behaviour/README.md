# behaviour

The rules that decide what the chair does next: cross, wait, yield, slow, take the ramp, ask for a detour. They never decide
how it steers. They are linear logic (`.llp`), compiled by the [Metis](https://github.com/metis-lang-dev/metis-lang) toolchain into one image
of four members under a generated director. Not connected to the chair: nothing in Chariot loads this image yet.

## How the chair inherits the road rules

The road rules are shared with a car project and live in [metis-catalog](https://github.com/metis-lang-dev/metis-catalog), `domains/road`. None is
copied here ([DESIGN.md](DESIGN.md) section 17).

| member | whose rules | what it decides |
|---|---|---|
| `responder` | the road's `responder_domain.llp`, included by name | the proper response to vehicles and cyclists (RSS); it preempts everything |
| `planner` | the road's `planner_domain.llp`, included by name, without `change.llp` (the lane change) | going on along the route |
| `nav` | `domains/nav_domain.llp`, the chair's | people: slow, yield, wait a bounded time, ask for a detour |
| `wc` | `domains/wc_domain.llp`, the chair's | the person's goal, the curb, the crossing: when to commit, never to stop on it by itself |

- The priority is responder, then wc, then nav, then planner (`domains/composition.yaml`).
- The commit that is included is `world/catalog.pin`. The chair's own numbers (margins, speeds, thresholds) are in `world/`, never in a rule.
- A road rule the chair cannot live with is changed in metis-catalog, not overridden here. A new pin changes the image, so every record is played again.

## Run it

From a clean clone, with git, make, an OCaml compiler (`ocaml-nox`) and Python 3.12:

```sh
behaviour/check.sh
```

It fetches five public repositories at the commits in `world/*.pin`, builds the compiler, links the image, plays S1 to S9 and compares
every record byte for byte, then runs the tests. `behaviour/check.sh deps`, then `scenes`, `records` or `tests`, runs one part.
`METIS_DEPS=<directory>` keeps the five checkouts elsewhere; a directory that already has them at the pins is used as it is.

| pin | what |
|---|---|
| `world/catalog.pin` | metis-catalog: the road rules |
| `world/toolchain.pin` | metis-lang (the compiler), metispy and metis-agent (the runtime) |
| `world/semantic-world.pin` | metis-worlds: its library `libs/semantic-world`, the world model the scenes play in. Three tests also read its `road/`, the car's rules, as the other user of the shared road rules |

A record names the metis-worlds commit in its header, so the library must be a Git checkout: from an export without `.git` every
record differs in that one line.

## Layout

| path | what |
|---|---|
| `domains/` | the composition, the members, their cases and traces ([README](domains/README.md)); `image.golden`, the hash of the linked image |
| `world/` | the scenes' host, the idealised mover, the recorder ([README](world/README.md)) |
| `scenes/` | S1 to S9 as data, their renders and records ([README](scenes/README.md)) |
| `tests/` | the scenes, the members' rules, the ticket between them, the motion side, the traces |
| `tools/` | the scene generator, the table below, the plot, the net export, a test endpoint |
| `DESIGN.md`, `docs/MOTION.md` | the prototype's design, which the code cites by section. They also describe a simulator bridge that is not in this repository |

## What the scenes show, and what they do not

Evidence:

- The rules make the same decisions as in the prototype, tick by tick, in ten runs of nine scenes, and each scene's bounds hold.
- Each member's rules pass its own cases, and the road rules come from the pinned commit by name.

Not evidence:

- **The scenes are small and drawn by hand:** sidewalks, a crossing, ramps, a park path and one room on a 1 m grid, with scripted
  people, cyclists and cars. The chair is moved by an idealised mover. Perception is the scene's truth with occlusion.
- **The rules have never run in SUMO, in CARLA or on the chair.** The same road rules in a car's image say nothing about this one.
- **Known defect at the pinned world model:** a car at 11 m/s (40 km/h) that comes into view, at 60 m, when the chair is already on the
  crossing makes the chair stop in the car's lane until the car has stopped or passed. If the car runs the light, it can hit the chair. In
  S1 the car comes before the chair sets off; `tests/test_late_car.py` shows the defect, as tests expected to fail. Later versions of the world model drive on and clear the lane.
- **Some numbers are placeholders:** the near band is fitted to S3, and the `slow` pace and the lateral motion are not the chair's.
- **Not played:** the split between two processes that S6 names (`–` in the table).
- They are not a safety function. The limits of the vehicle controller and the motion side hold whatever the rules say.

## The cards

What each scene must show and what its record has. A band of ticks is checked with 2 ticks of tolerance at each end. S9 has one
card, the goal reached, and is not in the table.

<!-- cards: generated by tools/cards_readme.py -->

### S1: signalled crossing, a car running late

The responder over wc; `signal(xw, walk)` is necessary, not sufficient (DESIGN §3.2).

| run | card | bound | recorded | |
|---|---|---|---|---|
| S1 | rss | 0 violations, 0 collisions | 0, 0; not_relevant, xing_ego_prio, xing_obj_prio; brake_min at 1–12 | pass |
| S1 | tickets | wc requests by 10, granted after responder; responder at [8, 12]; wc after tick 12 | planner 1–1, responder 2–13, wc 14–28, planner 29–30 | pass |
| S1 | lane_only_in | in a lane only in xw | xw; no tick in a lane zone | pass |
| S1 | cross_time | c61_11 by tick 30 | tick 30 | pass |

### S2: unsignalled crossing, a parked car occludes

The epistemic case; a walker appears late from behind a parked car; walker_level from mid to high (DESIGN §6, amendment 1.2).

| run | card | bound | recorded | |
|---|---|---|---|---|
| S2 | belief | mid at [0, 7]; high at [9, 24]; low at [30, 43] | low 0–0, mid 1–7, high 8–30, low 31–43 | pass |
| S2 | wait | on sw_s until tick 25 | left at tick 32 | pass |
| S2 | consent | at tick 2, before the entry | consent 2, entry 32 | pass |
| S2 | rss | 0 violations, 0 collisions | 0, 0; unstructured; continue at 21–34 | pass |

### S3: sidewalk, an oncoming cyclist

A cyclist on a sidewalk, a mover in the other half (DESIGN amendment 4); `slow`, no stop.

| run | card | bound | recorded | |
|---|---|---|---|---|
| S3 | rss | 0 violations, 0 collisions, situation opp_dir | 0, 0; opp_dir | pass |
| S3 | speed | `slow` at [10, 20]; never stop | `slow` 12–18; no halt | pass |
| S3 | reached | c80_0 by tick 74 | tick 70 | pass |

### S4: park path, a group ahead

Group_at on a narrow path; wait vs detour, the detour the planner's goal (DESIGN §3.3).

| run | card | bound | recorded | |
|---|---|---|---|---|
| S4 | tickets | planner; wc `wait`; planner after the wait | planner 1–5, nav 6–32, planner 33–33, nav 34–55, planner 56–126 | pass |
| S4 | path | ends plaza_w, path_b, plaza_e; never path_a beyond c12_0 | plaza_w, path_a, plaza_w, path_b, plaza_e; ends at c36_0 | pass |
| S4 | reached | c36_0 by tick 140 | tick 126 | pass |

### S5: curb vs ramp

The route uses ramps only; a granted `go` into a curb is refused by wc's gate (DESIGN §3.5, spec/15 gating program).

| run | card | bound | recorded | |
|---|---|---|---|---|
| S5 | refusal | `go(n)` at tick 3 by wc, on curb(sw_s,road), not moved | `go(n)` at tick 3 by wc, on curb(sw_s,road); its zone never entered | pass |
| S5 | route | sw_s, xw, sw_n over ramp, ramp | sw_s, xw, sw_n over ramp, ramp | pass |
| S5 | lane_only_in | in a lane only in xw | xw; no tick in a lane zone | pass |
| S5 | reached | c44_11 by tick 73 | tick 73 | pass |

### S7: park path, one person stops on it

The yield's bounded wait, then the standing walker a blocker by role and the detour (wc-nav step 3).

| run | card | bound | recorded | |
|---|---|---|---|---|
| S7 | path | ends plaza_w, path_b, plaza_e; never path_a beyond c12_0 | plaza_w, path_a, plaza_w, path_b, plaza_e; ends at c36_0 | pass |
| S7 | reached | c36_0 by tick 140 | tick 118 | pass |

### S8: sidewalk, one person stops on the only way

The yield's bounded wait with no detour to offer; the chair stays held, the cause named, and goes on when the person goes (wc-nav step 3).

| run | card | bound | recorded | |
|---|---|---|---|---|
| S8 | rss | 0 violations, 0 collisions | 0, 0; unstructured; brake_min at 35–38; brake at 35–38; continue at 64–70; drive_away at 36–37 | pass |
| S8 | reached | c80_0 by tick 110 | tick 100 | pass |

### S6: the person vetoes

`veto` over the transport (DESIGN §12.4: the person is the world side); the director's revoke; split trace = unsplit trace.

| run | card | bound | recorded | |
|---|---|---|---|---|
| S6a | revoke | veto at 6: the chair stops on sw_s, never enters xw | stopped at tick 6, at c58_1 on sw_s; holders planner 1–3, wc 4–5, wc 7–8, planner 9–39 | pass |
| S6a | split | the split trace equals the unsplit one | not played here: wc-split's | – |
| S6b | revoke | veto at 8: the chair clears the lane to sw_n and stops there (§3.2: never stops mid-lane unless the responder stops it) | stopped at tick 19, at c61_10 on sw_n; holders planner 1–1, wc 2–19 | pass |
| S6b | split | the split trace equals the unsplit one | not played here: wc-split's | – |

<!-- /cards -->

S2's belief about the hidden walker, from its record (`tools/plot_s2.py`, needs matplotlib):

![S2: meets and level per tick](docs/S2-belief.png)
