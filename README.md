# chariot-intent

Chair intent service, behaviour adapter and the Nina Pocket capability.

| | |
|---|---|
| Boundary | L2 intent / L3 phone |
| Governing docs | [CH-DES-007-phone-and-nina](https://github.com/chariot-ai-dev/chariot-docs/blob/main/design/CH-DES-007-phone-and-nina.md), [ADR-001-personal-phone-and-nina](https://github.com/chariot-ai-dev/chariot-docs/blob/main/adr/ADR-001-personal-phone-and-nina.md) |
| Layout decision | [ADR-005](https://github.com/chariot-ai-dev/chariot-docs/blob/main/adr/ADR-005-repository-layout-and-locks.md), [CH-ARC-002](https://github.com/chariot-ai-dev/chariot-docs/blob/main/architecture/CH-ARC-002-platform-and-repositories.md) |
| Prototype provenance | metis-wheelchair (Metis and Nina stay external) |
| Status | Skeleton. No code migrated yet; each move is its own PR with a [migration record](https://github.com/chariot-ai-dev/chariot-docs/blob/main/migration/README.md). |

## Layout

| Path | Purpose |
|---|---|
| `service/` | chair intent service: scoped, expiring requests, snapshot and events; no actuator authority |
| `behaviour/` | chair behaviour adapter |
| `nina-plugin/` | Nina Pocket plugin (after R-22) |
| `test/` | unit and contract tests |

## Rules

- Depends only on `chariot-contracts`, the pinned platform (Theia/Artheia), and libraries approved in `chariot/manifests/dependencies.yaml`. No production dependency on chariot-workbench, chariot-testing or chariot-learning.
- System compositions live in the `chariot` master, not here.
- No binaries, model weights, datasets or key material in Git: artefacts are referenced by id and hash.
