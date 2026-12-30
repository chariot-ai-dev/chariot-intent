"""The tight starts the scenes, the tests and the bench had before the rooms beside the chair were words (DESIGN §18): the scenes begin with more room
now, and here they begin as they did. From each the chair refuses to start by itself, or hands over where it stands, says why and does not move."""
import sys
from pathlib import Path

import pytest

pytest.importorskip("yaml")
pytest.importorskip("semantic_world")
ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tools"), str(ROOT / "tests"), str(ROOT)]

from test_guard import BENCH, car, pavement_to_8_30, played  # noqa: E402


def at(x, y, change=None, **more):
    def made(s):
        if change:
            change(s)
        s["chair"].update(at=[x, y], **more)
    return made


def traffic(s):
    s.update(ticks=30, signals={"xw": [[0, "dont_walk"]]}, actors=car(27.0, 0.5))


def turn(s):
    s.pop("signals", None)
    s.update(ticks=30, actors=[], person=[{"t": 0, "atom": "goal_reach(c45_2)"}])


def asked(s):
    s["inject"] = [{"t": 3, "command": "go(n)"}]
    s["expect"]["refusal"]["tick"] = 3


TIGHT = {                                                                                              # the scene, its change, the heading, why
    "0.15 m from the map's edge": ("S1", at(61.5, 0.65, pavement_to_8_30, **BENCH), 90.0, "near"),
    "0.10 m, traffic at the crossing": ("S1", at(61.5, 0.6, traffic, **BENCH), 90.0, "near"),
    "0.12 m from the kerb, half turned": ("S5", at(55.5, 2.38, turn, **BENCH), 25.0, "near"),
    "1 cm from the kerb, along it": ("S5", at(55.5, 2.67, turn, **BENCH), 0.0, "near"),
    "a corner 1 cm from the kerb": ("S5", at(50.5, 2.39, turn, **BENCH), 40.0, "near"),
    "S5, on the kerb's cell": ("S5", at(44.5, 2.5, asked), 90.0, "over_edge"),
}


@pytest.mark.parametrize("name", TIGHT)
def test_from_a_tight_start_it_does_not_set_off(tmp_path, name):
    scene, change, heading, why = TIGHT[name]
    rec, m = played(tmp_path, scene, change, heading)
    assert [x for t in rec for x in t["said"]] == [["refuse_start", why]]
    assert len(set(m.m.base.poses)) == 1
    if name.startswith("S5"):
        assert rec[3]["refused"][0]["reading"] == "curb(sw_s,road)"                                       # and the go it is asked for at tick 3 is refused as it was


def test_s4_in_the_narrow_park_it_does_not_set_off_either(tmp_path):
    """The park as it was: the plazas end with the path, so the start is 0.15 m from the edge and the path 1.6 m wide. It takes the start, for the word is
    `too_close`; there is no movement that passes, and it says so where it stands."""
    def change(s):
        old = {"plaza_w": [0, 0, 4, 9], "plaza_e": [34, 0, 38, 9], "path_a": [4, 0, 34, 1], "path_b": [4, 6, 34, 9]}
        for z in s["net_data"]["zones"]:
            z["rect"] = old[z["id"]]
    rec, m = played(tmp_path, "S4", change, 0.0)
    assert [x for t in rec for x in t["said"]] == [["hand_over", "no_room"]]
    assert len({p[:2] for p in m.m.base.poses}) == 1 and not any(t["moved"] for t in rec)
