# world/: the mixed host, the stand-in driver, the recorder

These are wc-world step 2's recorder, from DESIGN amendment 1.1. It is a new mixed exerciser: the chair
on cells plus the crosswalk lane, built on the semantic-world library's exerciser pattern. It plays S1–S6 through the
mixed adapter (metis-worlds `libs/semantic-world`, `semantic_world.mixed`) and writes the records to
`scenes/<S>/golden`.

```
pip install -e <metis-worlds>/libs/semantic-world    # or PYTHONPATH=<metis-worlds>/libs/semantic-world
python -m world.record                    # record every scene (S1 … S5, S6a, S6b)
python -m world.record S2                 # one scene
python -m world.record --check            # record into a scratch directory, compare with the goldens (exit 1 on a difference)
```

## What it reads

It reads step 1's renders as they are committed:

- `<V>.atoms`: the static atoms, and the person's and the harness's atoms per tick.
- `<V>.states.jsonl`: the bodies' poses. A static body is an occluder.
- `scenes/nets/<net>.yaml`, for the lane centre lines. The atoms name the segments but not the lines they lie on. The
  architect ruled that reading the committed input is fine (2026-10-30); no format changes.

A body's speed is its displacement over the tick. The states' `v` is the scripted speed, and it stays at that value
after a path's end, where the body no longer moves (S2's walker, S3's cyclist). This is noted on the subject.

## What runs

| part | what it does | whose |
|---|---|---|
| `host.py` | Builds the MixedMap from the renders: the cells, the zones and the links (join is the adapter's `open`), the vehicle lanes, and a crosswalk lane per crossing zone with its conflict zones. Each tick it senses (`mixed.perceive`, the parked car as a body), runs the cycle, the projection (vru roles), meets and the levels, and the RSS pairs, fold and facts. | the adapter's computation |
| `standin.py` | The STAND-IN driver: DESIGN §3 items 2, 5 and 7 as a script, and of items 3, 4 and 6 only the stop. It is deterministic: a shortest route over the cells, ties by cell id. | the architect's ruling (A); replaced by the wc member at wc-member |
| `cards.py` | Checks each scene's `expect` bounds against the record and names each card's owner. | |
| `record.py` | Plays each scene and writes the goldens. | |

Parameters (each one is stated in its module):

- `LEVELS` (0.02, 0.5) quantise meets into low, mid or high. They were fitted on the scenes (amendment 1.5): the birth
  prior's mass of 0.2 makes S2's unseen walker about 0.03. At wc-member they become the wc manifest's `at:`.
- `NARROW` = 2 m sets `path_width(Z, narrow)`. `GROUP` = 3 sets `group_at`.
- The stand-in's `SPEED` is 1.2 m/s; its meets band is 8 route cells and their neighbours.

## The goldens

Each variant V gets two files in `scenes/<S>/golden/`:

- `<V>.record.jsonl`: a header (`driver: stand-in`, `adapter: metis-worlds@<commit>`, the parameters, the static
  zone readings), then one line per tick.
- `<V>.cards.json`: one entry per card, with its owner:
  - `adapter`: checked;
  - `stand-in`: checked, and re-recorded with the wc member;
  - `wc-member` or `wc-split`: not played here, so `ok` is null.

A replay keys on the header: wc-member's re-recording changes `driver` and adds the member's cards.
