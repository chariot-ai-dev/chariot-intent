# chariot-intent

What the passenger wants and what the chair does about it: the behaviour rules, the chair intent service and the Nina Pocket capability.

| | |
|---|---|
| Boundary | L2 intent / L3 phone |
| Governing docs | [CH-DES-007-phone-and-nina](https://github.com/chariot-ai-dev/chariot-docs/blob/main/design/CH-DES-007-phone-and-nina.md), [ADR-001-personal-phone-and-nina](https://github.com/chariot-ai-dev/chariot-docs/blob/main/adr/ADR-001-personal-phone-and-nina.md) |
| Layout decision | [ADR-005](https://github.com/chariot-ai-dev/chariot-docs/blob/main/adr/ADR-005-repository-layout-and-locks.md), [CH-ARC-002](https://github.com/chariot-ai-dev/chariot-docs/blob/main/architecture/CH-ARC-002-platform-and-repositories.md) |
| Prototype provenance | metis-wheelchair (Metis and Nina stay external) |
| Status | The behaviour rules, migrated from the prototype ([MIGRATION.md](MIGRATION.md)); since then the chair, driving itself, enters no road ([the rule](behaviour/README.md#roads-the-rule-in-plain-words)). Tested on nine small drawn sidewalk scenes only. The service, the adapter to the chair's stack and the plugin do not exist yet. |

## Layout

| Path | Purpose |
|---|---|
| `chair/` | the rules as they run on the chair, in C++: what they read of the world, what their commands mean, and the permit that comes of it (`director.hh`); tested with g++ alone (`chair/check.sh`) |
| `system/rules/`, `src/rules/` | the node `ChairRules`, a thin layer over `chair/` (Bazel); its generated parts come from `tools/gen_code.sh` |
| `service/` | chair intent service: scoped, expiring requests, snapshot and events; no actuator authority |
| [`behaviour/`](behaviour/README.md) | the chair's behaviour rules, the scenes that check them, and what they do and do not show |
| `nina-plugin/` | Nina Pocket plugin (after R-22) |
| `test/` | unit and contract tests of the service (the rules' tests are in `behaviour/tests/`) |

## Test

```sh
behaviour/check.sh        # needs git, make, ocaml-nox and Python 3.12; fetches the pinned Metis sources, no account needed
```

It plays the scenes S1 to S9 and compares every record byte for byte. CI runs the same script.

## Rules

- Depends only on `chariot-contracts`, the pinned platform (Theia/Artheia), and libraries approved in `chariot/manifests/dependencies.yaml`. No production dependency on chariot-workbench, chariot-testing or chariot-learning.
- External and pinned by commit: the Metis toolchain and the shared road rules (`behaviour/world/*.pin`). None of their code is copied here.
- System compositions live in the `chariot` master, not here.
- No binaries, model weights, datasets or key material in Git: artefacts are referenced by id and hash.

## Licence and origin

Apache-2.0 ([LICENSE](LICENSE)), and [NOTICE](NOTICE) for the origins:

| What | Origin | Terms |
|---|---|---|
| `behaviour/` | metis-wheelchair, the prototype | Apache-2.0 |
| `behaviour/scenes/nets/sim_cafe_map.pgm`, and `sim_cafe.yaml` and `sim_cafe_mask.pgm` made from it | [hunav_gazebo_wrapper](https://github.com/robotics-upo/hunav_gazebo_wrapper), `maps/cafe.pgm`, byte-identical at `566cf24` | MIT (text in NOTICE) |

Used and not copied: metis-lang, metispy, metis-agent, metis-catalog (`domains/road`) and metis-worlds (`libs/semantic-world`, and `road/` in three tests), all Apache-2.0.
