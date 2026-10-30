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
        assert head["driver"] == "stand-in" and head["adapter"].startswith("metis-worlds@"), v
        cards = json.loads((ROOT / "scenes" / s / "golden" / ("%s.cards.json" % v)).read_text())["cards"]
        for c in cards:
            if c["owner"] in ("wc-member", "wc-split"):
                assert c["ok"] is None, (v, c["card"])
