# Migration record

## 2026-12-29: the wheelchair behaviour rules from metis-wheelchair@8d18f9b

| Field | Content |
|---|---|
| Source | metis-lang-dev/metis-wheelchair (private), branch `main`, `8d18f9bb8c0e1f63b3add663f89dbe8a1cb118f7`. |
| Destination | `behaviour/`, with the source's folders under it: `domains/`, `world/`, `scenes/`, `tests/`, `tools/`, `docs/`, `DESIGN.md`. |
| Split method | One `git filter-repo` pass on a fresh clone of `main`, 88 of 102 commits kept, merged with `--allow-unrelated-histories`. Authors and dates are unchanged. In the messages the subject (work item ids, names of agents and hosts removed) and the `Co-Authored-By` lines are kept, the bodies dropped. The same names and ids are replaced in the files through the history. Rules and old-to-new map: [`.paths`](docs/migration/metis-wheelchair-8d18f9b.paths), [`.replace-text`](docs/migration/metis-wheelchair-8d18f9b.replace-text), [`.commit-callback.py`](docs/migration/metis-wheelchair-8d18f9b.commit-callback.py), [`.commit-map`](docs/migration/metis-wheelchair-8d18f9b.commit-map) (a new id of zeros: not imported). |
| Left behind | The bridge to a robot simulator (`tools/sim`, `tools/bridge` but for two files, `tests/test_bridge_motion.py`) with its robot model and third-party configuration, `docs/SIM.md`, `docs/evidence`: simulation belongs to chariot-workbench. `docs/PERCEPTION*.md`: frozen copies of documents kept elsewhere. The source's CI, `LICENSE` and `.gitignore`: this repository has its own. |
| Unchanged | The import commit differs from the source in comments, docstrings and Markdown only (and the `exercises` text of S9). The linked image has the same hash, `749f6a5392ba`, and all record files are byte-identical. |
| Changed after the import | `check.sh` and `requirements.txt` are new. The tests look for the pinned sources in `behaviour/.deps`, not in a neighbouring checkout. `tools/bridge/skeleton.py` runs on the fake robot only. The READMEs are rewritten. |
| Pins | The commits of `world/*.pin` are the source's: metis-catalog `72fd984` (the road rules), metis-lang `09494cb`, metispy `f35a73d`, metis-agent `eb60572`, metis-worlds `005ef61` (the library `semantic-world`; three tests also read its `road/`, the car's side). None of their code is copied. |
| Compatibility | The composition, its ports, the plan and the scene format are unchanged. No Chariot message or module uses them yet. |
| Tests | `behaviour/check.sh`: the scenes and their renders, the image's hash, the records of S1 to S9 byte for byte, two motion logs, the test suite with no test skipped. Of the eight tests of the simulator bridge, the three that need no bridge are in `tests/test_plant.py`; the other five did not move. |
| Licence | Apache-2.0 at the source and here; its notice is in [NOTICE](NOTICE). The first version of `nav` in the history began as a copy of a metis-worlds package (Apache-2.0, the same copyright holder). One third-party map (MIT): README, "Licence and origin". |
| Secrets and privacy | Every blob, path, commit message and identity of the imported history: no keys, tokens, passwords, private addresses, host names, home or data paths. Most patterns were first shown to find a planted example (not those for links, MAC addresses and e-mails); a second scan with other patterns was made before publishing. The commits keep the prototype's author identities, as in the earlier imports. |
| Archive pointer | metis-lang-dev/metis-wheelchair stays as is until migration acceptance. |

Gaps:

- **Not built by Bazel.** Metis has no Bazel module, so this repository has none, and the image is not part of the system build. `check.sh` fetches the pinned commits and builds the compiler with `make`.
- **Not pinned:** the OCaml compiler, Python 3.12, git and make come from the host or the CI image. The four direct Python packages have exact versions, without hashes; what they pull in has none.
- **Two places for the pins** until the master's source lock lists these five sources: `behaviour/world/*.pin` and that lock would have to agree, as chariot-firmware's `build/inputs.lock` does.
- **No run beyond the scenes:** not in SUMO, not in CARLA, not on the chair. See [behaviour/README.md](behaviour/README.md), "What the scenes show, and what they do not".
