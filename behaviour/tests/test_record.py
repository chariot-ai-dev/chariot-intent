"""The recorder (wc-world step 2e): the goldens are what the stand-in and the mixed adapter make of the
committed renders, byte for byte; the adapter's and the stand-in's cards hold their bounds. Skipped where the
semantic-world library is not installed (step 3 pins it in CI)."""
import json
import sys
import tempfile
from pathlib import Path

import pytest

pytest.importorskip("semantic_world.mixed")
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from world import record  # noqa: E402


@pytest.mark.parametrize("v", ["S1", "S2", "S5", "S6a", "S6b"])
def test_the_golden_is_the_recorders(v):
    s = v[:2]
    with tempfile.TemporaryDirectory() as t:
        record.record([v], t)
        for f in ("%s.record.jsonl" % v, "%s.cards.json" % v):
            assert (Path(t) / s / f).read_text() == (ROOT / "scenes" / s / "golden" / f).read_text(), f


def test_every_golden_is_of_the_pinned_library():
    pin = (ROOT / "world" / "semantic-world.pin").read_text().strip()
    assert len(pin) == 40
    for _, v, _ in record.variants():
        head = json.loads((ROOT / "scenes" / v[:2] / "golden" / ("%s.record.jsonl" % v)).read_text().splitlines()[0])
        assert pin.startswith(head["adapter"].split("@")[1]), (v, head["adapter"], pin)


def test_every_golden_says_its_driver_and_its_adapter():
    for _, v, _ in record.variants():
        s = v[:2]
        head = json.loads((ROOT / "scenes" / s / "golden" / ("%s.record.jsonl" % v)).read_text().splitlines()[0])
        assert head["adapter"].startswith("metis-worlds@"), v
        cards = json.loads((ROOT / "scenes" / s / "golden" / ("%s.cards.json" % v)).read_text())["cards"]
        if v in record.WC_MEMBER:
            assert head["driver"] == "wc-member" and len(head["image"]) == 12, v
            assert all(c["ok"] is not None for c in cards if c["owner"] != "wc-split"), v
        else:
            assert head["driver"] == "stand-in", v
            assert all(c["ok"] is None for c in cards if c["owner"] in ("wc-member", "wc-split")), v


def test_s4_reads_the_group_on_its_narrow_path():
    lines = (ROOT / "scenes" / "S4" / "golden" / "S4.record.jsonl").read_text().splitlines()
    head, ticks = json.loads(lines[0]), [json.loads(x) for x in lines[1:]]
    assert head["narrow"] == 1.9 and "path_width(path_a,narrow)" in head["zones"]
    assert "path_width(path_b,wide)" in head["zones"]
    assert all("group_at(path_a)" in t["facts"] for t in ticks)


def test_s3_passes_the_cyclist_as_a_mover_without_a_brake():
    lines = (ROOT / "scenes" / "S3" / "golden" / "S3.record.jsonl").read_text().splitlines()
    ticks = [json.loads(x) for x in lines[1:]]
    assert {p["type"] for t in ticks for p in t["pairs"]} == {"opp_dir"}
    assert "brake" not in {t["command"] for t in ticks}
    bound = [t for t in ticks if t["pairs"] and t["binding"].get("vru1")]
    assert all("cyclist_half(vru1,other)" in t["facts"] for t in bound)
    passing = [t for t in ticks if 5 <= t["tick"] <= 20]                  # on its half's centre line: 0.85 m, near
    assert all(t["chair"]["y"] == 0.75 and "cyclist_gap(vru1,near)" in t["facts"] for t in passing)
