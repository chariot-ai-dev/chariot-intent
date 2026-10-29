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

1. **Step 1 (this commit):** the six scenes as data, the generator, and CI.
2. **Step 2:** the mixed adapter in metis-worlds/libs/semantic-world, on the map query API. S1–S6 are played and
   their records written to `scenes/<S>/golden`.
3. **Step 3:** CI replays the goldens. S2's belief is plotted, and S6's revoke latency is measured against ρ.

## Running

```
python3 -m pip install pyyaml pytest
python3 tools/scene.py check            # every scene parses and is consistent
python3 tools/scene.py render           # rewrite the renders (CI checks that they match)
python3 tools/scene.py picture S2       # the net, the actors' paths, the timeline
python3 -m pytest -q tests
```

## License

Apache-2.0 (see LICENSE and NOTICE).
