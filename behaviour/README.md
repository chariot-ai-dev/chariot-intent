# metis-wheelchair

This repo is the behaviour layer of a semi-autonomous wheelchair. It sits between perception and the drive, and it
decides what the chair does next: cross, wait, yield, slow, or take the ramp. It never decides how the chair steers.
It is one metis image of four members (responder, planner, nav, wc) under the generic director. Two processes load
it: the domain runtime, and the agent, which is the person in the chair (their voice, their consent, their veto).
The design is [DESIGN.md](DESIGN.md), approved 2026-10-29.

## What it is not

- **Not hardware.** The real chair and its sensor suite are a separate project. This repo is the behaviour layer
  only.
- **Not ROS 2, yet.** The first proof is the two processes over sockets on recorded scenes (DESIGN §5, §8). A ROS 2
  carrier and a crowd simulator come later, as their own subject (wc-ros2).
- **Not a simulator.** The scenes are scripted worlds, rendered as data. The mixed adapter of the semantic-world
  library plays them.

## Layout (DESIGN §7)

| path | what |
|---|---|
| `DESIGN.md` | the approved design, v5, with the four architectural positions (§12) |
| `scenes/` | S1–S6 as data (yaml), the nets they share, and their renders: the flat atom form, the poses, a picture. See [scenes/README.md](scenes/README.md). |
| `tools/scene.py` | the scene generator: `check`, `render`, `sizes`, `picture S` |
| `domains/` | placeholders for `wc`, plus the composition sketch (wc-member fills them) |
| `world/` | (step 2 onwards) the mixed host over semantic-world, the recorder, and the socket carrier's agent side |
| `tests/` | each scene holds the situation the design names for it |

## Status (wc-world)

1. **Step 1:** the six scenes as data, the generator, and CI.
2. **Step 2:** the mixed adapter in metis-worlds/libs/semantic-world, and `world/`: the mixed host, the stand-in
   driver, and the recorder. S1–S6 are recorded in `scenes/<S>/golden`.
3. **Step 3:** CI replays the goldens. CI installs the library from metis-worlds at the one pin,
   `world/semantic-world.pin`, then requires `python -m world.record --check` to reproduce the goldens byte for byte.
   S2's belief is plotted below. S6's revoke latency against ρ moves to wc-split (see scenes/README.md).

### S2: the belief behind the parked car

![S2: meets and level per tick](docs/S2-belief.png)

- Ticks 0–7: the walker is unseen. The birth prior at the parked car's shadow holds it at **mid** (meets about 0.04,
  above the low | mid threshold of 0.02).
- Tick 8: it is first seen. From then until it has crossed, it is **high**, and the chair waits on sw_s.
- Tick 31: it is **low**, and the chair goes.

The plot is drawn by `tools/plot_s2.py` from `scenes/S2/golden/S2.record.jsonl`.

## Running

```
python3 -m pip install pyyaml pytest
python3 tools/scene.py check            # every scene parses and is consistent
python3 tools/scene.py render           # rewrite the renders (CI checks that they match)
python3 tools/scene.py picture S2       # the net, the actors' paths, the timeline
python3 -m pytest -q tests
# the replay, with the library at the pin:
git -C <metis-worlds> checkout "$(cat world/semantic-world.pin)"
python3 -m pip install -e <metis-worlds>/libs/semantic-world
python3 -m world.record --check         # the goldens, byte for byte
python3 tools/plot_s2.py                # docs/S2-belief.png (needs matplotlib)
```

## License

Apache-2.0 (see LICENSE and NOTICE).
