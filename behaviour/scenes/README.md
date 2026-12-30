# The scenes S1–S6

These are the six scenes of DESIGN §6, kept as data. `tools/scene.py` renders each one into a fixed input for the
mixed adapter (wc-world step 2):

- `<S>.atoms`: the flat atom form;
- `<S>.states.jsonl`: the poses in metres. A body that has reached its path's end stands, with `v` 0;
- `picture.txt`: an ASCII picture with a timeline.

S6 has three variants, S6a, S6b and S6c. The renders are committed, and CI checks that the generator still writes them byte
for byte.

| scene | net | ticks | what is in it |
|---|---|---|---|
| S1 | street | 40 | The goal is across the street. The leg ends at the kerb and the chair hands over. Walk from tick 8 changes nothing; car1 runs the light through the crosswalk at ticks 11–12. |
| S2 | street | 44 | Unsignalled. parked1 at the north curb hides walker w1 from the chair's start until tick 8. w1 crosses at x 62.5 and leaves west behind the chair, which has handed over at the kerb. Birth prior 0.2. |
| S3 | street | 84 | The chair keeps sw_s's south half. Cyclist cy1 rides west at 4.5 m/s on the far half's centre line (1.1 m between the bodies; DESIGN §14.1). `reached` by tick 74: 63 ticks of travel at the chair's 1.2 m/s, plus the slow band [10, 20] held whole. |
| S4 | park | 150 | A group of three (g1) stands on the 1.6 m path_a. The 3 m path_b is the detour, 12 m longer. |
| S5 | street | 84 | The goal is straight across the curb. An injected `go(n)` at tick 3 must be refused by wc's gate. The route leads to the ramp, where the leg ends. |
| S6a | street | 40 | `veto(reach)` at tick 6 while the chair is still on its way on the sidewalk. |
| S6b | street | 40 | Walk from the start. The chair hands over at the kerb all the same; `veto(reach)` at tick 8 finds nothing to stop. |
| S6c | street | 70 | The whole way over a road: hand-over, a person drives across at ticks 10–31 while car1 comes and stops for the light, `start` at tick 34, and the chair drives itself on along sw_n. |
| S7 | park | 140 | one person stops on the narrow path: the yield's bounded wait, then the detour around a blocker by role (wc-nav step 3) |
| S8 | street | 120 | one person stops on the only way: no detour to offer, the chair held with the cause named, on when the person goes (wc-nav step 3) |
| S9 | sim_cafe | 240 | a person up and down the corridor at x -1.5 across the chair's way, not reacting: the live run's forced encounter on the simulator's own map, at PMB2's speed and braking (wc-motion step 4; the chair's own held and detoured, on the plant bench) |
| S10 | street | 60 | a zone the harness states to the planner: another's and busy (`yield_zone`), the chair's but unsettled (`keep_cross`), another's and free. Without `by_rule` it would speed up there |

**S6's revoke latency against ρ is wc-split's.** Here the veto is the director's stop (DESIGN §14.4) in one process, and
the `revoke` card checks where the chair stops. The latency against ρ, and the split trace equal to the unsplit one, are
wc-split's cards (`ok: null` here).

## The schema

A net (`nets/<net>.yaml`) has these keys:

- `cell` and `seg`: the sizes of a cell and of a lane segment, in metres.
- `zones`: each has an `id`, a `kind` (sidewalk, crossing, lane, path or plaza), a `rect` [x0, y0, x1, y1], and
  optionally `width`, `lanes` and `highest_step`: the claim, in metres, that no step on it or on its joined borders is higher. There is no default: ground for walking
  without the claim, or with more than 0.02, is unknown ground to the chair, and it does not drive there by itself. A cell belongs to the first zone listed whose rect holds it.
- `lanes`: each has an `id`, `from` and `to` (the centre line), a `width` and a `speed`.
- `links`: each has a `kind` (curb, ramp or join) and the two zones `a` and `b`; optionally `height`, the step between them in metres, up or down.
  Without it a ramp and a join are level, and a curb is a step of unknown height.

A scene (`<S>/<S>.yaml`) has these keys:

| key | what |
|---|---|
| `scene`, `title`, `exercises` | its name, and what it exercises (DESIGN §6) |
| `net`, `dt`, `ticks` | the net, the seconds per tick, and the number of ticks |
| `params` | the scene's parameters, written into the atoms file's header (S2's `birth_prior`) |
| `chair` | `at` [x, y] (the start; the chair then moves by the domains), `width`, `length`, `speed` (m/s; 1.2 in every scene, read by the stand-in) |
| `signals` | `{zone: [[tick, walk \| dont_walk], ...]}`: the phases |
| `occluders` | static bodies: `id`, `x`, `y`, `heading` (degrees), `length`, `width`, `vclass` |
| `person` | `[{t, atom}]`. `goal_reach(X)` holds from its tick until another place is named, and only the first one starts the chair; `start` (go to the place last named, after a hand-over or a stop) and `veto(K)` last one tick. These are the world side of the person (DESIGN §12.4). |
| `drives` | `[{from, until, path, v}]`: a person has the chair in these ticks and drives this way; the vehicle controller says so (`person_drives`) |
| `inject` | the test harness's: `{t, command}`, a fault (S5's `go(n)`), or `{t, until, zone: {at, prio, who}}`, a zone ahead stated to the planner (S10) |
| `groups` | `[{id, members}]` |
| `actors` | Each has an `id`, a `kind` (walker, cyclist or car) and a `vclass`. It has either a `lane` and an `s`, or a `path` [[x, y], ...]. Its `script` is `[{t \| at, v?, brake?, to?, intent?}]`: `t` is a tick, and `at` is the index of a waypoint once it is reached. The intents are the TRUTH the belief is scored against. |
| `expect` | The expected record, per the design's table. `cards` lists which records the scene produces; each card's bounds follow. Step 2 writes the actual records to `<S>/golden`. |
| `variants` | `{name: overrides}`. Each variant is rendered as `<S><name>`. |

The atoms, the files' line formats and the commands are in the docstring of `tools/scene.py`.
