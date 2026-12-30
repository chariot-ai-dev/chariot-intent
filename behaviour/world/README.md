# world/: the chair's world, the mixed host, the recorder

The image plays S1–S6 on py Live. The recorder is wc-world step 2's, from DESIGN amendment 1.1: a mixed
exerciser, the chair on cells plus the crosswalk lane, built on the semantic-world library's exerciser pattern. It plays S1–S6 through the
mixed adapter (metis-worlds `libs/semantic-world`, `semantic_world.mixed`) and writes the records to
`scenes/<S>/golden`.

```
python -m world.record                    # record every scene (S1 … S5, S6a, S6b)
python -m world.record S2                 # one scene
python -m world.record --check            # record into a scratch directory, compare with the goldens (exit 1 on a difference)
```

## Running the image

`python -m world.record` plays S1–S6 by the image; it needs `metis` and `metis_agent` importable, `metisc`, and
`WC_ROAD_DOMAINS` at metis-catalog `domains/road` at the pin; `../check.sh` sets all of it up. `world/toolchain.pin` names the commits of all three.

## What it reads

It reads step 1's renders as they are committed:

- `<V>.atoms`: the static atoms, and the person's and the harness's atoms per tick.
- `<V>.states.jsonl`: the bodies' poses. A static body is an occluder. `driven`: the way a person drives the chair in this tick.
- `scenes/nets/<net>.yaml`, for the lane centre lines. The atoms name the segments but not the lines they lie on.

A body's speed is its displacement over the tick. Since step 3 the states' `v` is also 0 once a body has reached its
path's end. That changed no golden: the reader never used `v`.

## What runs

| part | what it does | whose |
|---|---|---|
| `host.py` | Builds the MixedMap from the renders: the cells, the zones and the links (join is the adapter's `open`), the vehicle lanes, and a crosswalk lane per crossing zone with its conflict zones. Each tick it senses (`mixed.perceive`, the parked car as a body), runs the cycle, the projection (vru roles), meets and the levels, and the RSS pairs, fold and facts. | the adapter's computation |
| `chair.py` | The world the IMAGE drives (wc-member): the host's readings bound to the members' roles, the restrictor, and the MOVER, faked by the stand-in's route and motion. `Mover.interpret` is the whole boundary: one function that takes the image's own commands; the bridge takes its place in wc-motion (docs/MOTION.md). |
| `mixed_host.py`, `live.py` | A member's host over that world, and the runner: a scene on py Live with no model, one scene tick a Live tick. | |
| `standin.py` | The route and the motion of wc-world's stand-in driver, kept for the fake mover. Its decisions are gone: the image decides. | |
| `cards.py` | Checks each scene's `expect` bounds against the record and names each card's owner. Played by the image, every card but wc-split's is checked. | |
| `record.py` | Plays each scene and writes the goldens. | |

Parameters (each one is stated in its module):

- `LEVELS` (0.02, 0.5) quantise meets into low, mid or high. They were fitted on the scenes (amendment 1.5): the birth
  prior's mass of 0.2 makes S2's unseen walker about 0.03. At wc-member they become the wc manifest's `at:`.
- `path_width(Z, narrow)` holds under the chair's width × 2 + `NARROW_MARGIN` (0.5 m): 1.9 m for the scenes.
- `group_at(Z)` holds on a narrow Z where two tracks stand within `GROUP_BAND` (2 m) of each other. Sensing sees only
  the front of a group along a path.
- The chair's speed is the scene's (`chair.speed`, 1.2 m/s, from the states header); the mover's meets band is
  8 route cells and their neighbours.
- Strips (DESIGN amendment 4): each sidewalk, path and bike zone is also lanes, from its net `rect` and its width. Two
  halves unless the zone is narrow; then one lane for both ways. The axis runs east or north; keep right. A cyclist on
  them is a mover (`opp_dir` in the other half, lemma 4 deciding); a walker stays unstructured. The chair's vClass is
  `wheelchair`: a differential drive, its lateral dynamics neglected.
- Chair to bicycle (the user's numbers): `LAT_LIMIT` 0.5 m, `LAT_COMFORT` 1 m, `CHAIR_MU` 0.05. `cyclist_gap(R, L)` reads
  the bodies' lateral gap: `tight` under the limit (RSS dangerous once it is close along the way too), `near` under
  comfort (item 6's `slow`), else `clear`. `CHAIR_MU` makes lemma 4's need the limit; `Host` refuses numbers that don't.
- The fake mover keeps its half's centre line on a two-half strip, closing on it at `LINE_SLOPE` (0.2 m across per m) and
  leaving it `LINE_LEAVE` (3) route cells before the strip's end or the goal.

## The goldens

Each variant V gets two files in `scenes/<S>/golden/`:

- `<V>.record.jsonl`: a header (`driver: wc-member`, `image`, `adapter: metis-worlds@<commit>`, the parameters, the static
  zone readings), then one line per tick, with the zone roles' binding (`roles`), the holder and the rules fired.
- `<V>.cards.json`: one entry per card, with its owner. A wc-split card has `ok: null`: it is not played here.

The header's `image` must equal `domains/image.golden`.

## The motion side (wc-motion, docs/MOTION.md)

`motion.py` is the semantic world, the route, the restrictor and the mover behind one function, `Motion.tick`. `ground.py` is where the chair may be
while it drives itself (DESIGN §18), `margin.py` the words of the room beside it, `shapes.py` the one list of what is around, `guard.py` the last check on every move. `chair.py` is the behaviour
side: the person's atoms, the fired rules turned into the tick's commands, the record. `local.py` is the semantic local planner, stdlib
only. `base.py` is what the planner needs of a robot, with a fake differential drive for the bench and a replay of a recorded run.

    python -m world.record           S1-S6 on the cell mover, and PLANNED under the planner (scenes/<S>/golden/planned/)
    python -m world.replay S4        the recorded motion log through Motion: readings and plans byte for byte, no image, no ROS
