"""The scenes as data (wc-world step 1): each parses, renders deterministically to what is committed, reads
back from its atoms file, and holds the situation DESIGN §6 names for it — checked on the rendered poses, so a later
edit that loses a scene's point fails here, not in step 2's recordings."""
import json
import math
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import scene  # noqa: E402

RUNS = scene.render(write=False)


def states(rn):
    n = RUNS[rn][0]
    lines = (scene.SCENES / n / ("%s.states.jsonl" % rn)).read_text().splitlines()
    return json.loads(lines[0]), [json.loads(x) for x in lines[1:]]


@pytest.mark.parametrize("rn", sorted(RUNS))
def test_the_committed_render_is_the_generators(rn):
    n, files, _, _ = RUNS[rn]
    for f, text in files.items():
        assert (scene.SCENES / n / f).read_text() == text, "%s/%s: run tools/scene.py render" % (n, f)


@pytest.mark.parametrize("rn", sorted(RUNS))
def test_the_atoms_read_back_and_are_wire_atoms(rn):
    n, files, st, ticks = RUNS[rn]
    head, st2, ticks2 = scene.parse_atoms(files["%s.atoms" % rn])
    assert (st2, ticks2) == (st, ticks)
    assert head["dt"] == "0.5" and int(head["ticks"]) == len(ticks)
    assert sum(a.startswith("chair_start(") for a in st) == 1


def test_a_malformed_atoms_file_is_refused():
    for bad in ("scene X\nT 0\n+ p (x) 1\n.\n", "scene X\nT 0\n- p(x) 1\n.\n", "scene X\nT 1\n.\n",
                "scene X\nT 0\n+ p(x) 1\n"):
        with pytest.raises(scene.SceneError):
            scene.parse_atoms(bad)


def test_the_readme_cards_are_the_goldens():
    import cards_readme
    text = (ROOT / "README.md").read_text()
    assert cards_readme.written(text) == text, "run tools/cards_readme.py"


def test_S1_the_car_cannot_stop_at_the_walk_onset():
    _, ts = states("S1")
    car = ts[8]["bodies"]["car1"]                                    # walk from tick 8
    to_line = 60.0 - car["s"]
    assert car["v"] ** 2 / (2 * 4.0) > to_line > 0                  # brake_min 4 m/s², no response time: still late
    inside = [t["tick"] for t in ts if "car1" in t["bodies"] and 60 <= t["bodies"]["car1"]["s"] <= 64 + 4.5]
    assert 8 < inside[0] and inside[-1] < 30                         # in the crosswalk during the walk phase


def test_S2_the_walker_is_hidden_by_the_parked_car_then_seen():
    head, ts = states("S2")
    eye = (head["chair"]["x"], head["chair"]["y"])
    car = scene.body_corners(ts[0]["bodies"]["parked1"])
    seen = [not scene.blocked(car, eye, (t["bodies"]["w1"]["x"], t["bodies"]["w1"]["y"])) for t in ts]
    assert not any(seen[:6]) and all(seen[10:])                      # mid by the birth prior, then high
    crossing = [t["tick"] for t in ts if 60 <= t["bodies"]["w1"]["x"] < 64 and 3 <= t["bodies"]["w1"]["y"] < 10]
    assert crossing and crossing[0] > 8                              # it enters the crosswalk after it is seen


def test_S3_the_cyclist_rides_the_far_half_of_the_sidewalk():
    head, ts = states("S3")
    net = scene.load("S3")[0][1]["net_data"]
    cells = scene.cells(net)
    for t in ts:
        b = t["bodies"]["cy1"]
        assert cells[(int(b["x"]), int(b["y"]))] == "sw_s"            # on the sidewalk the whole way
    x0, y0, x1, y1 = next(z["rect"] for z in net["zones"] if z["id"] == "sw_s")
    middle = (y0 + y1) / 2
    w = head["chair"]["width"]
    assert ts[0]["bodies"]["cy1"]["y"] == middle + (y1 - middle) / 2  # the far half's centre line (DESIGN §14.1)
    assert y0 <= head["chair"]["y"] - w / 2 and head["chair"]["y"] + w / 2 <= middle    # the chair keeps the near half
    lateral = ts[0]["bodies"]["cy1"]["y"] - head["chair"]["y"] - (0.6 + w) / 2
    assert lateral == pytest.approx(0.80)                            # the line it drives along, its side 0.45 m off the map's edge; 0.5 m is the limit (DESIGN §14.1)
    meet = (ts[0]["bodies"]["cy1"]["x"] - head["chair"]["x"]) / (4.5 + head["chair"]["speed"]) / 0.5
    assert 10 <= meet <= 20
    assert ts[-1]["bodies"]["cy1"]["v"] == 0                            # at its path's end it stands


def test_S3_reached_is_the_chairs_speed_and_the_slow_band():
    s = scene.load("S3")[0][1]
    r = s["expect"]["reached"]
    x0 = s["chair"]["at"][0]
    assert r["travel_m"] == int(r["cell"][1:].split("_")[0]) - x0      # to the goal cell's west edge
    travel = math.ceil(r["travel_m"] / (s["chair"]["speed"] * s["dt"]))
    band = r["band"][1] - r["band"][0] + 1
    assert r["by_tick"] == travel + band and r["band"] == s["expect"]["speed"][0]["ticks"]
    assert r["by_tick"] < s["ticks"]


def test_S4_the_group_blocks_the_narrow_path_not_the_wide_one():
    s = scene.load("S4")[0][1]
    zones = {z["id"]: z for z in s["net_data"]["zones"]}
    cells = scene.cells(s["net_data"])
    _, ts = states("S4")
    g = [ts[0]["bodies"][m] for m in ("g1a", "g1b", "g1c")]
    assert all(cells[(int(b["x"]), int(b["y"]))] == "path_a" for b in g)
    assert zones["path_a"]["width"] < 2 * 0.7 + 0.5 < zones["path_b"]["width"]    # no room beside the group
    assert all(t["bodies"]["g1b"]["v"] == 0 for t in ts)                          # it stays: the detour pays


def test_S5_the_straight_line_to_the_goal_crosses_the_curb():
    s = scene.load("S5")[0][1]
    cells = scene.cells(s["net_data"])
    x = int(s["chair"]["at"][0])
    column = [cells[(x, y)] for y in range(2, 12)]
    assert column[0] == "sw_s" and "road" in column and column[-1] == "sw_n"
    assert "xw" not in column                                        # not at the crosswalk: only the ramps lead over


def test_S6_the_veto_falls_on_the_way_in_a_and_at_the_kerb_in_b_and_a_person_drives_across_in_c():
    a, b, c = (s for _, s in scene.load("S6"))
    veto = lambda s: next(e["t"] for e in s["person"] if e["atom"].startswith("veto("))  # noqa: E731
    to_ramp = math.hypot(60.0 - a["chair"]["at"][0], 3.0 - a["chair"]["at"][1])
    assert veto(a) * a["dt"] * a["chair"]["speed"] < to_ramp                             # a: still on its way
    assert veto(b) > b["expect"]["leg"]["by_tick"] and b["signals"]["xw"][0] == [0, "walk"]
    [d] = c["drives"]
    assert d["from"] > c["expect"]["leg"]["by_tick"] and d["path"][-1][1] > 10.0 and d["until"] < 34
    _, ts = states("S6c")
    car = [t["tick"] for t in ts if t["bodies"]["car1"]["v"] > 0]
    assert d["from"] < car[0] < car[-1] < d["until"]                                     # the car comes while the person drives
