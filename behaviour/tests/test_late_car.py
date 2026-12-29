"""A car that comes into view when the chair is already on the crossing: S1 with car1 standing at the edge of view (58 m
before the crosswalk) and setting off at 11 m/s in the walk phase. The chair must neither be hit nor stop in the car's lane.

At the pinned world model it does stop there: README, "What the scenes show, and what they do not", the known defect. A
car first seen at 60 m and 11 m/s cannot surely stop, so the pair is dangerous from its first tick, and the pin's
`situation.respond` then asks a brake also of a chair inside the zone. These tests are expected to fail, strictly: a pin
that cures the defect turns them red, and then the marks and the README's line go."""
import copy
import os
import shutil
import sys
from pathlib import Path

import pytest

pytest.importorskip("semantic_world.mixed")
pytest.importorskip("metis_agent.service")
if not os.environ.get("WC_ROAD_DOMAINS"):
    pytest.skip("no WC_ROAD_DOMAINS", allow_module_level=True)
ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "tools")]

import scene  # noqa: E402
from world import cards, record  # noqa: E402

defect = pytest.mark.xfail(strict=True, raises=AssertionError, reason="known defect at the pinned world model: the chair stops in the "
                                                                      "car's lane (behaviour/README.md, \"Not evidence\")")


def played(tmp_path, script):
    """S1 with car1 on SCRIPT [(tick, speed)], played by the image. → (the scene, its ticks)."""
    [(name, s)] = scene.load("S1")
    s = copy.deepcopy(s)
    s["actors"][0]["script"] = [{"t": t, "v": v, "intent": "yield" if script[-1][1] == 0.0 else "run_light"} for t, v in script]
    scene.check(name, s)
    st, ticks, states, head = scene.run(name, s)
    shutil.copytree(scene.SCENES / "nets", tmp_path / "nets")
    d = tmp_path / name
    d.mkdir()
    (d / "S1.atoms").write_text(scene.atoms_text(st, ticks, head))
    (d / "S1.states.jsonl").write_text(scene.states_text(name, s, states))
    sc, _, rows, _ = record.play_image(name, d / "S1.atoms")
    return sc, rows


def crossed(rows):
    """The chair went over the crossing. → its ticks there."""
    on = [x for x in rows if x["chair"]["zone"] == "xw"]
    if not on or rows[-1]["chair"]["zone"] != "sw_n":
        raise RuntimeError("the chair did not cross: the run shows nothing about the car")
    return on


# the tick car1 sets off: the chair is on the crossing from tick 9; at 18 it has left the car's lane, the control
@pytest.mark.parametrize("sets_off", [pytest.param(t, marks=defect) for t in (10, 12, 14)] + [18])
def test_a_car_that_runs_the_light_does_not_hit_the_chair(tmp_path, sets_off):
    sc, rows = played(tmp_path, [(0, 0.0), (sets_off, 11.0)])
    crossed(rows)
    assert cards.collisions(sc, rows) == []


@defect
def test_a_car_that_stops_at_the_light_does_not_stop_the_chair_in_its_lane(tmp_path):
    _, rows = played(tmp_path, [(0, 0.0), (12, 11.0), (18, 5.0), (22, 0.0)])     # it stands 13.5 m before the crosswalk
    assert [x["tick"] for x in crossed(rows) if x["chair"]["v"] == 0.0] == []
