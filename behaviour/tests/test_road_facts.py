"""The chair's host and the road's own (metis-worlds road/world/road_facts.py) on the same situations: the readings the road's planner takes
of the zone ahead and of a lead are the same, on real approaches, but for the distance from which a zone counts. The road's host is given the scene's truth and the net's own numbers, not
what the chair's host made of them."""
import os
import sys
from pathlib import Path

import pytest

semantic_world = pytest.importorskip("semantic_world")
if not os.environ.get("WC_ROAD_DOMAINS"):
    pytest.skip("no WC_ROAD_DOMAINS", allow_module_level=True)
ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(Path(semantic_world.__file__).resolve().parents[3] / "road" / "world")]

import road_facts  # noqa: E402  the road's
from semantic_world import lane, situation  # noqa: E402
from test_road import made, played  # noqa: E402
from world import host, live, motion, reader, roadview  # noqa: E402

READ = {"zone_at", "by_rule", "by_game", "zprio", "conflict", "can_stop", "late", "zfree", "zbusy", "zclear", "cross_settled", "cross_unsettled",
        "cross_overlap", "share", "turn", "wait_turn", "lead_ok", "lead_slow", "accel_ok", "accel_no", "keep_ok", "keep_no"}
NEAR = {"e_0": (0.0, 3.5), "w_0": (3.5, 7.0)}                    # the street's crossing xw, y 3 to 10, in the metres walked over it from the south


def of_the_road(facts):
    return {a for a in facts if a.split("(")[0] in READ}


def street(y, v, cars, walk, north):
    """(the lane map, the chair, the cars) for a chair at Y going over the crossing; CARS [(lane, s, speed)]; WALK: it has the way; NORTH: it goes north."""
    w = lane.Lane("w", 7.0)
    lanes = [w] + [lane.Lane(n, 120.0) for n in NEAR]
    zones = [lane.Zone("xw:" + n, {"w": span if north else (7.0 - span[1], 7.0 - span[0]), n: (60.0, 64.0) if n == "e_0" else (56.0, 60.0)},
                       priority="w" if walk else n) for n, span in NEAR.items()]
    front = (y - 3.0 if north else 10.0 - y) + 0.55
    ego = lane.Mover("ego", "w", front, dyn=lane.dynamics_for("wheelchair", v=v, ego=True), route=["w"], length=1.1, vclass="wheelchair")
    movers = [lane.Mover("car%d" % i, n, s, dyn=lane.dynamics_for("passenger", v=u)) for i, (n, s, u) in enumerate(cars)]
    return lane.LaneMap(lanes, zones), ego, movers


def roads(y, v, cars, walk, north):
    """The road's readings there."""
    lm, ego, movers = street(y, v, cars, walk, north)
    return of_the_road(road_facts.facts(lm, ego, v, movers, situation.Situation(), pace=1.2)[0])


CARS = {"nobody": [], "coming, slowly": [("e_0", 27.0, 3.0)], "coming, fast": [("e_0", 5.0, 11.0)], "far lane": [("w_0", 25.0, 6.0)],
        "standing at the line": [("e_0", 57.0, 0.0)], "on the crossing": [("e_0", 61.0, 1.0)], "gone": [("e_0", 72.0, 8.0)],
        "both lanes": [("e_0", 30.0, 8.0), ("w_0", 10.0, 8.0)]}


def approach(cars, walk, y, to):
    def change(s):
        s["chair"].update(at=[61.5, y])
        s["person"] = [{"t": 0, "atom": "goal_reach(%s)" % to}]
        s["signals"] = {"xw": [[0, "walk" if walk else "dont_walk"]]}
        s["ticks"] = 12
        s["actors"] = [{"id": "car%d" % i, "kind": "car", "vclass": "passenger", "lane": n, "s": at, "script": [{"t": 0, "v": v, "intent": "go"}]}
                       for i, (n, at, v) in enumerate(cars)]
    return change


@pytest.mark.parametrize("north", [True, False], ids=["north", "south"])
@pytest.mark.parametrize("walk", [True, False], ids=["walk", "dont_walk"])
@pytest.mark.parametrize("cars", CARS)
def test_the_zone_ahead_is_stated_as_the_roads_host_states_it(tmp_path, cars, walk, north):
    sc = reader.read(made(tmp_path, "S1", approach(CARS[cars], walk, 0.6 if north else 12.4, "c61_11" if north else "c61_1")))
    w, zones, was = motion.Motion(sc, str(tmp_path)), set(), sc.chair["y"]
    for k in range(10):
        w.read()
        now = [(b["lane"], b["s"], u["speed"]) for b in sc.states[k]["bodies"].values() for u in w.h.truth(k) if (u["x"], u["y"]) == (b["x"], b["y"])]
        mine, theirs = of_the_road(w.facts), roads(w.m.y, w.m.v, now, walk, north)
        if k:                                                    # at the first tick there is no goal yet, and no speed has been seen
            assert mine == theirs, (k, w.m.y, sorted(mine ^ theirs))
            zones |= {a for a in mine if a.startswith("zone_at")}
        w.tick([("start", "d0"), ("accel", None)])
    assert zones == {"zone_at(nextzone,at)"} and abs(w.m.y - was) > 0.5       # it has driven up to the road and stands
    assert w.moved is False


def test_at_a_real_approach_the_planner_yields(tmp_path):
    """The review's case: 3 m before the crossing, cars have the way and one comes. It stood no zone here, so the planner sped up."""
    _, rows = played(tmp_path, "S1", approach([("e_0", 27.0, 3.0)], False, 0.75, "c61_11"))            # its rear 0.20 m from the end of the map
    early = rows[1:next(t["tick"] for t in rows if t["said"])]
    assert all("by_rule(nextzone)" in t["read"] and "zbusy(nextzone)" in t["read"] for t in early)
    assert any(t["rule"] == "yield_zone" for t in early) and not any(t["rule"] == "accel" for t in early[1:])


REACH = 1.2 * 1.0 + (1.2 * 1.0 + 1.2 ** 2 / (2 * 1.0)) + 1.1     # one plan's way at its pace, its delay's way and its braking way, its length


@pytest.mark.parametrize("v", [0.0, 1.2])
@pytest.mark.parametrize("cars", CARS)
def test_only_the_reach_is_the_chairs_own(cars, v):
    """Within its reach a zone reads as on the road; out of it, to a chair that stands and to no other, it is `far` and its traffic does not hold it.
    No other reading differs."""
    def both(front):
        y = 3.0 - 0.55 - front
        lm, ego, movers = street(y, v, CARS[cars], False, True)
        return set(roadview.zone(lm, ego, v, movers, 1.2)[0]), {a for a in roads(y, v, CARS[cars], False, True) if a.split("(")[0] not in ("lead_ok", "accel_ok", "keep_ok")}
    mine, theirs = both(REACH - 0.01)
    assert mine == theirs
    mine, theirs = both(REACH + 0.01)
    if v:
        assert mine == theirs
        return
    assert mine - theirs <= {"zone_at(nextzone,far)", "cross_settled(nextzone)"} and theirs - mine <= {"zone_at(nextzone,near)", "cross_unsettled(nextzone)"}
    assert {"zone_at(nextzone,far)", "cross_settled(nextzone)"} <= mine


SLOWLY = [("e_0", 22.0, 0.5), ("w_0", 20.0, 0.5)]                 # both lanes, on their way to the crossing as long as the test runs


@pytest.mark.parametrize("planned", [False, True], ids=["cells", "planner"])
@pytest.mark.parametrize("x,sets_off", [(46.5, True), (52.5, True), (56.5, False), (58.5, False)])
def test_traffic_at_a_crossing_holds_a_standing_chair_only_within_its_reach(tmp_path, x, sets_off, planned):
    """On the sidewalk, X metres along it, the crossing at 61.5: from far away it sets off and stands before the road; from near it does not start. It hands over in both."""
    def change(s):
        approach(SLOWLY, False, 1.5, "c61_11")(s)
        s["chair"]["at"], s["ticks"] = [x, 1.5], 70
    w, _, _ = live.play(made(tmp_path, "S1", change), planned=planned)
    rows = w.rec
    assert rows[-1]["read"] and w.scene.states[-1]["bodies"]["car0"]["s"] < 60.0      # the cars still come
    assert [x for t in rows for x in t["said"]] == [["hand_over", "crossing"]]
    if not sets_off:
        assert {t["chair"]["x"] for t in rows} == {x}
        return
    assert next(t["rule"] for t in rows if t["rule"]) == "accel" and rows[-1]["chair"]["x"] > 58.0
    assert all(t["chair"]["v"] == 0.0 for t in rows[-10:])
    for t in rows:
        c = t["chair"]
        assert w.world.ground.room(c["x"], c["y"], c["heading"]) >= 0.2, t["tick"]                  # 0.30 before: the cells' mover turns the corner in `close`, slowly


@pytest.mark.parametrize("v", [0.0, 0.6, 1.2])
@pytest.mark.parametrize("ahead", [1.0, 2.0, 3.0, 4.0, 6.0])
@pytest.mark.parametrize("theirs", [0.0, 0.5, 1.2])
def test_a_lead_is_stated_as_the_roads_host_states_it(v, ahead, theirs):
    lm = lane.LaneMap([lane.Lane("w", 80.0)], [])
    ego = lane.Mover("ego", "w", 20.0, dyn=lane.dynamics_for("wheelchair", v=v, ego=True), route=["w"], length=1.1, vclass="wheelchair")
    lead = lane.Mover("lead", "w", 21.1 + ahead, dyn=lane.dynamics_for("wheelchair", v=theirs), length=1.1, vclass="wheelchair")
    names = {"lead_ok", "lead_slow", "accel_ok", "accel_no", "keep_ok", "keep_no"}
    said = {a for a in road_facts.facts(lm, ego, v, [lead], situation.Situation(), pace=1.2)[0] if a in names}
    assert set(roadview.gap(lm.pairs(ego, [lead], role_of=lambda o: "lead"), ego.dyn, v, 1.2)) == said


def test_the_leads_readings_reach_the_planner(tmp_path, monkeypatch):
    """No scene has a lead: the pair is put into the world model, and the host's own readings and not a constant come out."""
    lm = lane.LaneMap([lane.Lane("w", 80.0)], [])

    def pairs(self, **_):
        v = self.load()["chair"]["speed"]
        ego = lane.Mover("ego", "w", 20.0, dyn=lane.dynamics_for("wheelchair", v=v, ego=True), route=["w"], length=1.1, vclass="wheelchair")
        return lm.pairs(ego, [lane.Mover("lead", "w", 23.1, dyn=lane.dynamics_for("wheelchair", v=0.0), length=1.1, vclass="wheelchair")], role_of=lambda o: "lead")
    monkeypatch.setattr(host.mixed.MixedMap, "pairs", pairs)
    w = motion.Motion(reader.read(ROOT / "scenes" / "S5" / "S5.atoms"), str(tmp_path))
    w.read()
    assert {"accel_no", "keep_ok"} <= set(w.facts) and not {"accel_ok", "keep_no"} & set(w.facts)
    w.m.v = 1.2
    w.read()
    assert "keep_no" in w.facts and "keep_ok" not in w.facts
