"""The chair's trace (metis.trace; trace-replay): every scene played by the image under the reader. The goldens stay
byte for byte, each member replays alone from what it applied, with no world, and the golden's `fired` column is the replay's,
tick by tick, member by member: the recorder is the oracle."""
import json
import os
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
pytest.importorskip("metis.trace")
pytest.importorskip("metis_agent")
if not os.environ.get("WC_ROAD_DOMAINS"):
    pytest.skip("no WC_ROAD_DOMAINS", allow_module_level=True)
sys.path.insert(0, str(ROOT))

from metis import trace  # noqa: E402
from world import live, record  # noqa: E402

VARIANTS = sorted(v for _, v, _ in record.variants())


def golden(v):
    lines = (ROOT / "scenes" / v[:2] / "golden" / ("%s.record.jsonl" % v)).read_text().splitlines()
    return [json.loads(x) for x in lines[1:]]


def program(img, m):
    """The member's source: its package, or the image's bundle for the generated director."""
    d = img.member_dir(m)
    f = d / ("%s.llp" % m) if d else None
    return f if f and f.is_file() else img.bundle(m) / ("%s.llp" % m)


@pytest.mark.parametrize("v", VARIANTS)
def test_the_trace_replays_to_the_goldens_fired_column(v, tmp_path):
    world, img, _ = live.play(ROOT / "scenes" / v[:2] / ("%s.atoms" % v), trace=tmp_path / "t")
    rows = golden(v)
    assert world.rec == rows, "the reader moved the run"
    head = trace.read(tmp_path / "t")[0].header
    assert head["image"] == img.hash and head["composition"] == "chair"
    reps = {m: trace.replay(tmp_path / "t", m, program(img, m)) for m in head["members"]}
    for m, r in reps.items():
        assert r.ok, (v, m, r.divergence)
    specialists = [m for m in head["members"] if m != img.direct]
    for t in rows:
        for m in specialists:
            want = [rule for who, rule in t["fired"] if who == m]
            assert reps[m].fired.get(t["tick"], []) == want, (v, t["tick"], m)
    assert sum(len(t["fired"]) for t in rows) == sum(len(x) for m in specialists for x in reps[m].fired.values())
    assert reps[img.direct].rules


def test_a_command_says_the_rule_and_its_bindings(tmp_path):
    live.play(ROOT / "scenes" / "S1" / "S1.atoms", trace=tmp_path / "t")
    cmds = [o for s in trace.read(tmp_path / "t") for t in s.ticks for o in t["members"].get("wc", {}).get("out", ()) if isinstance(o, dict)]
    assert {"rule": "reach[D=d0]", "kind": "reach", "args": ["d0"]} in cmds


def test_a_checkpoint_says_the_scene_and_its_tick(tmp_path):
    live.play(ROOT / "scenes" / "S1" / "S1.atoms", trace=tmp_path / "t")
    segs = trace.read(tmp_path / "t")
    assert [s.k0 for s in segs] == [0, 20]
    assert segs[1].checkpoint["world"] == {"scene": "S1", "tick": 20, "t": 10.0}
