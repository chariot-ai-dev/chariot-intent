"""A car that comes into view late. By itself the chair is not on the road then: S1 with car1 standing at the edge of view (58 m before the
crosswalk) and setting off at 11 m/s in the walk phase. With a person driving (S6c), the world model asks no brake of a chair that moves in
the car's lane, where stopping is the worst it could do. It does ask one of a chair that stands over the line and cannot be across before the
car comes; that one nobody passes on, because the person has the chair."""
import copy
import json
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


def played(tmp_path, script, variant="S1", drives=None):
    """VARIANT with car1 on SCRIPT [(tick, speed)] and the person's DRIVES, played by the image. → (the scene, its ticks)."""
    [(name, s)] = [x for x in scene.load(variant.rstrip("abc")) if x[0] == variant]
    s = copy.deepcopy(s)
    s["actors"][0]["script"] = [{"t": t, "v": v, "intent": "yield" if script[-1][1] == 0.0 else "run_light"} for t, v in script]
    if drives:
        s["drives"] = drives
    scene.check(name, s)
    st, ticks, states, head = scene.run(name, s)
    shutil.copytree(scene.SCENES / "nets", tmp_path / "nets")
    d = tmp_path / variant.rstrip("abc")
    d.mkdir()
    (d / ("%s.atoms" % name)).write_text(scene.atoms_text(st, ticks, head))
    (d / ("%s.states.jsonl" % name)).write_text(scene.states_text(name, s, states))
    sc, _, rows, _ = record.play_image(name, d / ("%s.atoms" % name))
    return sc, rows


RUNS, STOPS = [[(0, 0.0), (t, 11.0)] for t in (10, 12, 14, 18)], [(0, 0.0), (12, 11.0), (18, 5.0), (22, 0.0)]


@pytest.mark.parametrize("script", RUNS + [STOPS], ids=["runs-10", "runs-12", "runs-14", "runs-18", "stops"])
def test_the_chair_is_not_on_the_road_when_the_car_comes(tmp_path, script):
    sc, rows = played(tmp_path, script)
    assert [w for t in rows for w in t["said"]] == [["hand_over", "crossing"]]
    assert cards.on_road(sc, rows) == [] and cards.collisions(sc, rows) == []
    assert max(b["x"] for t in sc.states for i, b in t["bodies"].items() if i == "car1") > 40.0      # the car did come


def test_a_chair_in_the_cars_lane_is_asked_no_brake():
    """S6c: car1 comes into view when the person has driven the chair into its lane. The pair is dangerous, and the answer is to go on."""
    rows = [json.loads(x) for x in (ROOT / "scenes" / "S6" / "golden" / "S6c.record.jsonl").read_text().splitlines()[1:]]
    lane = [t for t in rows if 3.0 - 0.55 < t["chair"]["y"] < 6.5 + 0.55 and "person_drives" in t["read"]]
    assert any(p["dangerous"] for t in lane for p in t["pairs"])
    assert all(t["fold"]["resp_lon"] == "none" and t["moved"] and t["chair"]["v"] > 0.9 for t in lane)


def test_the_brake_asked_of_a_chair_that_waits_over_the_line_is_not_passed_on(tmp_path):
    """S6c: the person stops with the front 0.6 m over the line, lets car1 pass, and drives on."""
    sc, rows = played(tmp_path, [(0, 0.0), (8, 11.0)], "S6c", [{"from": 10, "until": 20, "path": [[61.5, 3.05]], "v": 1.0},
                                                               {"from": 20, "until": 32, "path": [[61.5, 11.5]], "v": 1.0}])
    asked = [t for t in rows if t["fold"]["resp_lon"] == "brake_min"]
    assert asked and all("person_drives" in t["read"] and t["command"] == "person" and t["rule"] is None and t["by"] is None for t in asked)
    assert all(t["moved"] for t in rows if 20 <= t["tick"] < 28) and cards.collisions(sc, rows) == []
