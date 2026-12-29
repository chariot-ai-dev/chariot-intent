"""A car that comes into view late: S1 with car1 standing at the edge of view (58 m before the crosswalk) and setting off at 11 m/s in the
walk phase. Before DESIGN §18 the chair was on the crossing then, and the pinned world model made it stop in the car's lane. That can
no longer happen: driving itself the chair is not on the road. The world model still asks the brake there, of a chair a person drives
(S6c); what must hold then is that nobody passes it on."""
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


RUNS, STOPS = [[(0, 0.0), (t, 11.0)] for t in (10, 12, 14, 18)], [(0, 0.0), (12, 11.0), (18, 5.0), (22, 0.0)]


@pytest.mark.parametrize("script", RUNS + [STOPS], ids=["runs-10", "runs-12", "runs-14", "runs-18", "stops"])
def test_the_chair_is_not_on_the_road_when_the_car_comes(tmp_path, script):
    sc, rows = played(tmp_path, script)
    assert [w for t in rows for w in t["said"]] == [["hand_over", "crossing"]]
    assert cards.on_road(sc, rows) == [] and cards.collisions(sc, rows) == []
    assert max(b["x"] for t in sc.states for i, b in t["bodies"].items() if i == "car1") > 40.0      # the car did come


def test_a_person_in_the_cars_lane_is_not_braked():
    """The defect's own situation, a person driving: the model asks the brake while the chair is in car1's lane, and it goes on."""
    import json
    rows = [json.loads(x) for x in (ROOT / "scenes" / "S6" / "golden" / "S6c.record.jsonl").read_text().splitlines()[1:]]
    asked = [t for t in rows if t["fold"]["resp_lon"] != "none" and 3.0 - 0.55 < t["chair"]["y"] < 6.5 + 0.55]
    assert asked and all(t["moved"] and t["by"] is None and t["chair"]["v"] > 0.9 for t in asked)
