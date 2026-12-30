"""Driving itself the chair never enters a road (DESIGN §18): every way onto one that we know of, tried on the real motion side, by the
image or by a stand-in that says `go` whatever it reads. The road is measured by world/cards.py on the net's rectangles, not by the
rules' own ground. Skipped without the library and the toolchain."""
import copy
import json
import math
import os
import shutil
import sys
from pathlib import Path

import pytest

pytest.importorskip("semantic_world.occupancy")
pytest.importorskip("metis_agent.service")
if not os.environ.get("WC_ROAD_DOMAINS"):
    pytest.skip("no WC_ROAD_DOMAINS", allow_module_level=True)
ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "tools")]

import scene  # noqa: E402
from world import base, cards, ground, guard, motion, reader, record, swept  # noqa: E402


def made(tmp_path, name, change=None):
    """Scene NAME with CHANGE(the scene) made to it, rendered. → its atoms file."""
    s = copy.deepcopy(dict(scene.load(name.rstrip("abc")))[name])
    if change:
        change(s)
    scene.check(name, s)
    st, ticks, states, head = scene.run(name, s)
    (tmp_path / "nets").mkdir()
    (tmp_path / "nets" / ("%s.yaml" % s["net"])).write_text(json.dumps(s["net_data"]))
    d = tmp_path / name.rstrip("abc")
    d.mkdir()
    (d / ("%s.atoms" % name)).write_text(scene.atoms_text(st, ticks, head))
    (d / ("%s.states.jsonl" % name)).write_text(scene.states_text(name, s, states))
    return d / ("%s.atoms" % name)


def played(tmp_path, name, change=None):
    """… and played by the image. → (the scene, its ticks)."""
    sc, _, rows, _ = record.play_image(name, made(tmp_path, name, change))
    return sc, rows


def said(rows):
    return [w for t in rows for w in t["said"]]


class Plant(base.PlantBase):
    """The measured plant with the softest braking the planner can plan at this pace, 0.6 m/s², under what the planner reckons with (world/local.py LEVELS)."""
    ACCEL = 0.6


def always_go(sc, wd, a_base=None, ticks=None, at=None):
    """The motion side alone, told `go` at every tick and never to stop. → (the Motion, its poses as the cards read them)."""
    w = motion.Motion(sc, wd, base=a_base(float(sc.chair["x"]), float(sc.chair["y"]), sc.dt) if a_base else None)
    rows = []
    for k in range(ticks or sc.header["ticks"]):
        if at:
            at(k, w)
        w.read()
        rows.append({"tick": k, "chair": dict(w.pose)})
        w.tick([("start", "d0"), ("go", None)])
    return w, rows


# ── the records ──
@pytest.mark.parametrize("v", [v for _, v, _ in record.variants()])
def test_in_every_record_only_a_person_takes_the_chair_onto_a_road(v):
    sc = reader.read(ROOT / "scenes" / v.rstrip("abc") / ("%s.atoms" % v))
    rows = [json.loads(x) for x in (ROOT / "scenes" / v.rstrip("abc") / "golden" / ("%s.record.jsonl" % v)).read_text().splitlines()[1:]]
    by_person = cards.driven(sc, rows)
    road = [k for k, _ in cards.on_road(sc, rows)]
    assert set(road) <= set(by_person)
    assert bool(road) == (v == "S6c")


# ── the motion side holds the rule by itself ──
@pytest.mark.parametrize("v", ["S1", "S2", "S5", "S6b"])
@pytest.mark.parametrize("a_base", [None, base.FakeBase, Plant])
def test_told_to_go_on_and_on_the_motion_side_stays_off_the_road(tmp_path, v, a_base):
    sc = reader.read(ROOT / "scenes" / v.rstrip("abc") / ("%s.atoms" % v))
    if a_base is Plant:
        sc.header["accel"] = 0.25                            # the plan's braking must be the plant's (MOTION §7.6)
    _, rows = always_go(sc, tmp_path, a_base)
    assert cards.on_road(sc, rows) == []
    assert rows[-1]["chair"]["zone"] == "sw_s"


def test_it_stands_with_its_front_a_step_from_the_kerb_and_leaves_the_sidewalk_open():
    [row] = [c for c in json.loads((ROOT / "scenes" / "S1" / "golden" / "S1.cards.json").read_text())["cards"] if c["card"] == "leg"]
    x, y = row["actual"]["at"]
    front, rear = y + 1.1 / 2, y - 1.1 / 2
    assert ground.KEEP <= 3.0 - front <= ground.KEEP + 0.25
    assert rear - 0.0 >= 1.2                                 # sw_s is 3 m wide: a wheelchair passes behind it
    assert x - 0.35 - 60.0 >= 0.9 and 64.0 - x - 0.35 >= 0.9  # … and one beside it on the ramp


# ── the ways onto a road ──
def driveway(s):
    """The sidewalk is cut by a driveway at x 70 to 73, flat, linked on both sides as a zone one can roll onto."""
    net = s["net_data"]
    net["zones"] = [{"id": "sw_s", "kind": "sidewalk", "highest_step": 0.02, "rect": [40, 0, 70, 3]}, {"id": "drive", "kind": "lane", "rect": [70, 0, 73, 3], "lanes": []},
                    {"id": "sw_e", "kind": "sidewalk", "highest_step": 0.02, "rect": [73, 0, 84, 3]}] + [z for z in net["zones"] if z["id"] != "sw_s"]
    net["links"] += [{"kind": "join", "a": "sw_s", "b": "drive"}, {"kind": "join", "a": "drive", "b": "sw_e"}]
    s["actors"] = []


def test_a_driveway_ends_the_leg(tmp_path):
    sc, rows = played(tmp_path, "S3", driveway)
    assert said(rows) == [["hand_over", "road"]]
    assert cards.on_road(sc, rows) == [] and 68.0 < rows[-1]["chair"]["x"] < 70.0


def test_a_way_the_map_does_not_know_is_not_driven(tmp_path):
    """The crossing is missing from the map, and the goal is across the street."""
    def change(s):
        s["net_data"]["zones"] = [z for z in s["net_data"]["zones"] if z["id"] not in ("xw", "road")]
        s["net_data"]["links"] = []
        s["signals"] = {}
    _, rows = played(tmp_path, "S1", change)
    assert said(rows) == [["hand_over", "unknown"]] and not any(t["moved"] for t in rows)


def test_a_kind_of_ground_nobody_has_named_is_a_road():
    g = ground.Ground.__new__(ground.Ground)
    assert [g.why(k) for k in ("sidewalk", "path", "plaza")] == [None, None, None]
    assert [g.why(k) for k in ("crossing", "lane", "bike", "driveway", None)] == ["crossing", "road", "road", "road", "unknown"]


@pytest.mark.parametrize("degrees,ok", [(0, True), (-10, False), (-25, False), (10, False)])
def test_beside_the_kerb_it_can_go_on_along_it_and_not_turn(tmp_path, degrees, ok):
    """Its side 0.15 m from the road, less than its line keeps (the word is too_close, and a creeping chair comes no nearer): turned, one corner or the other swings nearer."""
    w = motion.Motion(reader.read(ROOT / "scenes" / "S1" / "S1.atoms"), tmp_path)
    w.read()
    h = math.radians(degrees)
    assert (guard.refuses(swept.between([(55.0, 2.5, 0.0), (55.0 + math.cos(h), 2.5 + math.sin(h), h)]), w.m.ground.outline, w.m.ground.bad, more=0.30) is None) == ok


def test_no_detour_around_a_person_leads_over_a_road(tmp_path):
    """S7, its second path a road: before the rule, the detour around the standing person went over it."""
    def change(s):
        next(z for z in s["net_data"]["zones"] if z["id"] == "path_b")["kind"] = "lane"
        next(z for z in s["net_data"]["zones"] if z["id"] == "path_b")["lanes"] = []
    sc, rows = played(tmp_path, "S7", change)
    assert cards.on_road(sc, rows) == []
    assert not rows[-1]["detours"] and any("waited" in t["read"] for t in rows)      # it waited, the bounded wait ran out, no detour


@pytest.mark.parametrize("sector,word", [("2", "wait"), ("6", "away")])
def test_no_short_move_away_from_a_person_ends_on_the_road(tmp_path, sector, word):
    """At the kerb, asked to drive away: north is the crossing, south the sidewalk."""
    sc = reader.read(ROOT / "scenes" / "S1" / "S1.atoms")
    w = motion.Motion(sc, tmp_path)
    for _ in range(5):
        w.read()
        w.tick([("start", "d0"), ("go", None)])
    w.read()
    w.r["fold"].update(resp_unst="drive_away", drive_away_sector=int(sector))
    v = w.tick([("drive_away", None)])
    assert v["command"] == word and v["by"] == ("restrictor" if word == "wait" else None)
    assert cards.on_road(sc, [{"tick": 0, "chair": w.m.pose()}]) == []


# ── a road found late ──
@pytest.mark.parametrize("a_base", [base.FakeBase, Plant])
def test_a_crossing_found_late_stops_the_chair_and_it_does_not_go_on(tmp_path, a_base):
    """The map calls the crossing a sidewalk until the chair's front is at the line at full speed. It brakes as hard as it can, and stands."""
    sc = reader.read(made(tmp_path, "S1", lambda s: s.update(chair={**s["chair"], "at": [61.5, 1.35]}, ticks=40, actors=[])))
    if a_base is Plant:
        sc.header["accel"] = 0.25
    found = []

    def at(k, w):
        if k == 0:
            real, w.lanes, w.drawn = w.h.m.zone_kind, sc.net["lanes"], sc.net["zones"]
            w.h.m.zone_kind = lambda z: "sidewalk" if z == "xw" and not found else real(z)
        sc.net["lanes"] = w.lanes if found else []             # … nor does it know of the lanes there, nor that the road is drawn under it
        sc.net["zones"] = w.drawn if found else [{**z, "highest_step": 0.0} for z in w.drawn if z["id"] != "road"]
        if not found and w.m.y + 0.55 >= 2.9:
            found.append((k, w.m.y, w.m.v))
    (tmp_path / "wd").mkdir()
    w, rows = always_go(sc, tmp_path / "wd", a_base, at=at)
    k, y, v = found[0]
    end = rows[-1]["chair"]["y"]
    assert v > 0.5
    assert end - y <= v * v / (2 * Plant.ACCEL) + v * sc.dt + 0.05                      # its braking distance and one decision, no more
    assert len({t["chair"]["y"] for t in rows[k + 6:]}) == 1
    late = a_base is Plant                                   # it slides over the line; the other one stops at once, before it
    assert ("margin(left,road,critical)" in w.facts and "no_start(over_edge)" in w.facts) if late else "no_start(near)" in w.facts     # the crossing's edge is critical there: it hands over by that word


# ── start, stop and take over ──
def test_it_does_not_start_with_part_of_it_on_the_road(tmp_path):
    sc, rows = played(tmp_path, "S1", lambda s: s["chair"].update(at=[61.5, 6.5]))
    assert said(rows) == [["refuse_start", "over_edge"]] and not any(t["moved"] for t in rows)


def test_let_go_on_the_road_it_stands_and_a_start_is_refused(tmp_path):
    def change(s):
        s["drives"][0]["until"] = 18
        s["person"][1]["t"] = 22
        s["actors"] = []
    sc, rows = played(tmp_path, "S6c", change)
    assert said(rows) == [["hand_over", "crossing"], ["refuse_start", "over_edge"]]
    assert rows[18]["chair"]["zone"] == "xw" and not any(t["moved"] for t in rows[18:])


def test_a_person_who_takes_the_chair_on_the_way_ends_the_leg_and_it_does_not_come_back(tmp_path):
    def change(s):
        s["drives"] = [{"from": 10, "until": 14, "path": [[50.0, 0.75]], "v": 0.8}]
        s["actors"] = []
    _, rows = played(tmp_path, "S3", change)
    assert "taken_over" in [f[1] for f in rows[10]["fired"]]
    assert all(t["rule"] is None for t in rows[10:14]) and not any(t["moved"] for t in rows[14:])


def test_while_a_person_drives_the_rules_say_nothing_whatever_the_model_sees():
    rows = [json.loads(x) for x in (ROOT / "scenes" / "S6" / "golden" / "S6c.record.jsonl").read_text().splitlines()[1:]]
    mine = [t for t in rows if "person_drives" in t["read"]]
    # a brake that is asked and not passed on: tests/test_late_car.py, the chair that waits over the line
    assert any(p["dangerous"] for t in mine for p in t["pairs"]), "the model sees no danger here: the scene shows nothing"
    assert all(t["command"] == "person" and t["rule"] is None and t["by"] is None and t["moved"] for t in mine if t["tick"] < 28)
    assert not [f for t in mine for f in t["fired"] if not f[1].startswith(("decide", "back", "again"))]


def test_the_light_changes_nothing(tmp_path):
    """S1 with walk from the first tick to the last, and with no light at all: the same way, the same place."""
    ways = []
    for i, sig in enumerate(({"xw": [[0, "walk"]]}, {"xw": [[0, "dont_walk"]]}, {})):
        d = tmp_path / str(i)
        d.mkdir()
        _, rows = played(d, "S1", lambda s: s.update(signals=sig, actors=[]))
        ways.append([t["chair"] for t in rows])
        assert said(rows) == [["hand_over", "crossing"]]
        shutil.rmtree(d)
    assert ways[0] == ways[1] == ways[2]


@pytest.mark.parametrize("v", [v for _, v, _ in record.variants()])
def test_nor_does_it_cross_a_corner_of_the_road_between_two_poses(v):
    """The poses of a record are half a second apart: S6c once turned at a corner with its front 0.14 m over the kerb, between two poses that were clear."""
    from world import swept
    sc = reader.read(ROOT / "scenes" / v.rstrip("abc") / ("%s.atoms" % v))
    rows = [json.loads(x) for x in (ROOT / "scenes" / v.rstrip("abc") / "golden" / ("%s.record.jsonl" % v)).read_text().splitlines()[1:]]
    by_person, at = cards.driven(sc, rows), [(t["chair"]["x"], t["chair"]["y"], t["chair"]["heading"]) for t in rows]
    way = [{"tick": k + 1, "chair": {"x": x, "y": y, "heading": h}} for k, (a, b) in enumerate(zip(at, at[1:])) if k not in by_person
           for x, y, h in swept.between([a, b])]
    assert cards.on_road(sc, way) == []


def test_a_drive_away_does_not_take_the_outline_off_the_known_ground(tmp_path):
    """The review's case: centre 0.9 m from the map's edge, a drive away towards it. The front went 0.25 m past the edge."""
    w = motion.Motion(reader.read(made(tmp_path, "S10", lambda s: s["chair"].update(at=[42.5, 0.9]))), str(tmp_path))
    w.read()
    w.tick([("start", "d0")])
    w.read()
    assert w.goal is not None
    w.r["fold"].update(drive_away_sector=6)
    w.tick([("drive_away", None)])
    assert w.m.y == 0.9 and not w.moved


@pytest.mark.parametrize("v", [v for _, v, _ in record.variants()])
def test_in_every_record_the_whole_outline_stays_on_known_ground(v):
    """Measured on the net's rectangles, a stated width counted, and not by the rules' own ground; no allowance."""
    sc = reader.read(ROOT / "scenes" / v.rstrip("abc") / ("%s.atoms" % v))
    rows = [json.loads(x) for x in (ROOT / "scenes" / v.rstrip("abc") / "golden" / ("%s.record.jsonl" % v)).read_text().splitlines()[1:]]
    boxes = []
    for z in sc.net["zones"]:
        x0, y0, x1, y1 = z["rect"]
        more = max(0.0, z.get("width", 0.0) - min(x1 - x0, y1 - y0)) / 2
        boxes.append((x0, y0 - more, x1, y1 + more) if x1 - x0 >= y1 - y0 else (x0 - more, y0, x1 + more, y1))
    out = [t["tick"] for t in rows for x, y in cards._corners(t["chair"]["x"], t["chair"]["y"], t["chair"]["heading"], sc.chair["length"], sc.chair["width"])
           if not any(a - 1e-3 <= x <= c + 1e-3 and b - 1e-3 <= y <= d + 1e-3 for a, b, c, d in boxes)]
    assert out == []
