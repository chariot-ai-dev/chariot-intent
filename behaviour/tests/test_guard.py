"""The last word on every movement (world/guard.py, world/motion.py `send`; DESIGN §18): whatever rule, line, keep or yield asks for it, from
the speed it has the chair crosses no road's edge and touches nothing. And the words of the room beside it (world/margin.py): it is never faster than
its band allows. First the cases of a review, as it gave them; then streets, starts, speeds, delays, traffic and commands at random, measured on the
street as it was drawn and not by the rules' own ground.

    python tests/test_guard.py N [SHARE [FIRST [ERR [NOISE]]]]     N random cases from seed FIRST; the chair brakes with SHARE of what is stated; the map
                                                                 the chair has puts every kerb up to ERR m off (negative: all of them so far out),
                                                                 and NOISE m more or less in each tick"""
import copy
import math
import random
import sys
import tempfile
from pathlib import Path

import pytest

pytest.importorskip("yaml")
pytest.importorskip("semantic_world")
ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tools"), str(ROOT / "tests"), str(ROOT)]

from scene import SceneError  # noqa: E402
from test_road import made  # noqa: E402
from world import assumed, base, live, local, motion, reader, swept  # noqa: E402
from world.shapes import Shape, box  # noqa: E402

LIMIT = 0.30                                                      # the owner's, and not read from the rules
PACE = ((0.35, 1.2), (0.25, 0.5), (0.15, 0.2), (0.0, 0.2))        # m to the road from which on, and m/s: the table's, with half a cell for the edge
BENCH = {"length": 1.007, "width": 0.64}                          # the workbench's chair (the chariot master's geometry)
AXLE = 0.3445


def drive(delay=assumed.DELAY, dt=0.1):
    return swept.Drive(AXLE, delay, 1.0, assumed.BRAKE, 0.7, 1.5, 0.6, 2.5, 0.8, dt)


def world(tmp_path, scene, change, degrees=90.0, d=None, share=1.0):
    """The motion side of the changed SCENE over a simulated chair."""
    sc = reader.read(made(tmp_path, scene, change))
    (tmp_path / "wd").mkdir()
    return motion.Motion(sc, tmp_path / "wd", base=base.DriveBase(float(sc.chair["x"]), float(sc.chair["y"]), sc.dt, d or drive(), math.radians(degrees), share))


def played(tmp_path, scene, change, degrees=90.0):
    """… and driven by the image. → (the chair's records, the motion side)."""
    w = []

    def remote(sc):
        (tmp_path / "wd").mkdir()
        w.append(motion.Motion(sc, tmp_path / "wd", base=base.DriveBase(float(sc.chair["x"]), float(sc.chair["y"]), sc.dt, drive(), math.radians(degrees))))
        return w[0]
    c, _, _ = live.play(made(tmp_path, scene, change), remote=remote)
    return c.rec, w[0]


# ── measured by itself ──
def apart(bad, pose, length, width):
    """Metres from the outline at POSE, a point every 2 cm, to the rectangles BAD."""
    x, y, h = pose
    c, s, p, q = math.cos(h), math.sin(h), length / 2, width / 2
    n, m = math.ceil(length / 0.02), math.ceil(width / 0.02)
    pts = [(-p + length * i / n, v) for i in range(n + 1) for v in (-q, q)] + [(u, -q + width * i / m) for i in range(1, m) for u in (-p, p)]
    pts = [(x + a * c - b * s, y + a * s + b * c) for a, b in pts]
    return min(math.hypot(max(r[0] - a, 0.0, a - r[2]), max(r[1] - b, 0.0, b - r[3])) for r in bad for a, b in pts)


def around(net):
    """All that is not pavement in a street of straight strips: what is drawn, and the outside."""
    walks = [z["rect"] for z in net["zones"] if z["kind"] == "sidewalk"]
    x0, x1 = min(r[0] for r in walks), max(r[2] for r in walks)
    y0, y1 = min(r[1] for r in walks), max(r[3] for r in walks)
    return [z["rect"] for z in net["zones"] if z["kind"] != "sidewalk"] + \
        [(x0 - 99, y0 - 99, x1 + 99, y0), (x0 - 99, y1, x1 + 99, y1 + 99), (x0 - 99, y0, x0, y1), (x1, y0, x1 + 99, y1)]


def nearest(net, poses, chair):
    """(the least distance over POSES and between them, the most by which it came back: under the most it has had, or under LIMIT if that is less)."""
    bad, way = around(net), []
    for a, b in zip(poses, poses[1:]):
        way += [tuple(p + (q - p) * i / 4 for p, q in zip(a, b)) for i in range(4)] if a != b else []
    least, fell, floor = math.inf, 0.0, 0.0
    for p in way + [poses[-1]]:
        d = apart(bad, p, chair["length"], chair["width"])
        floor = max(floor, min(d, LIMIT))
        fell = max(fell, floor - d)
        least = min(least, d)
    return least, fell


# ── the review's cases ──
def pavement_to_8_30(s):
    s["net_data"].update(zones=[{"id": "sw_s", "kind": "sidewalk", "highest_step": 0.02, "rect": [40, 0, 84, 8.3]}, {"id": "sw_n", "kind": "sidewalk", "highest_step": 0.02, "rect": [40, 16, 84, 19]},
                                {"id": "xw", "kind": "crossing", "rect": [60, 8.3, 64, 16], "lanes": ["e_0", "w_0"]},
                                {"id": "road", "kind": "lane", "rect": [40, 8.3, 84, 16], "lanes": ["e_0", "w_0"]}],
                         lanes=[{"id": "e_0", "from": [0, 10.4], "to": [120, 10.4], "width": 4.2, "speed": 13.9},
                                {"id": "w_0", "from": [120, 14.25], "to": [0, 14.25], "width": 3.5, "speed": 13.9}])
    s["chair"].update(at=[61.5, 0.70], **BENCH)             # the review had 0.65: 0.147 m from the map's edge, where the word is critical and no start is taken
    s.update(ticks=90, person=[{"t": 0, "atom": "goal_reach(c61_17)"}], signals={"xw": [[0, "dont_walk"]]}, actors=car(27.0, 0.5))


def car(s, v, lane="e_0", script=()):
    return [{"id": "car1", "kind": "car", "vclass": "passenger", "lane": lane, "s": s, "script": [{"t": 0, "v": v, "intent": "go"}, *script]}]


def test_1_it_does_not_set_off_into_a_busy_crossing(tmp_path):
    """The pavement ends at 8.30, inside a cell. The yield is a keep on to the line, and the line was the cell's, at 9."""
    rec, w = played(tmp_path, "S1", pavement_to_8_30)
    assert any(t["rule"] == "yield_zone" and t["chair"]["v"] > 0 for t in rec)
    roads = [z["rect"] for z in w.scene.net["zones"] if z["kind"] != "sidewalk"]
    assert LIMIT <= min(apart(roads, p, **BENCH) for p in w.m.base.poses) < 0.7
    assert nearest(w.scene.net, w.m.base.poses, BENCH)[1] < 1e-3                                       # it started 0.20 m from the map's edge
    assert [x for t in rec for x in t["said"]] == [["hand_over", "crossing"]]


def plan(way, v, first):
    return local.Plan(way, [v] * local.HORIZON, math.dist(way[0], way[-1]), 0.0, 0.0, first)


def test_2_the_last_word_alone_stops_it_at_the_edge(tmp_path):
    """0.30 m before the road and told, tick after tick, to go on into it: it goes as far as it can stop, and not over."""
    w = world(tmp_path, "S10", lambda s: s["chair"].update(at=[50.5, 2.20], **BENCH))
    w.read()
    p = plan([(50.5, 2.20), (50.5, 4.0)], 1.2, 0.6)
    assert not w.m._way_clear(p)
    for _ in range(12):
        w.m.send("follow", p.path, p.speeds[0], p.first)
        w.m.base.settle()
    assert 0.0 <= w.ground.room(*w.m.base.poses[-1]) == min(w.ground.room(*q) for q in w.m.base.poses) < 0.30               # 0.25 before: how far the edge may be off, 0.05, is taken off now


def test_2_a_thing_in_the_way_is_not_touched(tmp_path):
    """The same with a post: no rule, no plan, only the last word."""
    w = world(tmp_path, "S10", lambda s: s["chair"].update(at=[50.5, 0.8], **BENCH), 0.0)
    w.read()
    w.m._meet([])
    w.m.around = w.m.around + [Shape("object", box(52.0, 0.7, 52.1, 0.8))]
    for _ in range(12):
        w.m.send("follow", [(50.5, 0.8), (54.0, 0.8)], 1.2, 0.6)
        w.m.base.settle()
    assert 0.0 < 52.0 - (w.m.base.x + BENCH["length"] / 2) < 0.6


def test_2_but_it_may_turn_away_and_move_off(tmp_path):
    w = world(tmp_path, "S10", lambda s: s["chair"].update(at=[50.5, 2.41], **BENCH), degrees=40.0)       # its left front corner is 0.02 m off
    w.read()
    assert 0.0 < w.ground.room(*w.m.base.poses[0]) < 0.05
    assert not w.m._refusal("turn", -1.0) and w.m._refusal("turn", 0.3) and w.m._refusal("away", 1, 0.6)
    w.m.send("turn", -1.0)
    for _ in range(3):
        w.m.base.settle()
    assert not w.m._refusal("away", 6, 0.1)


@pytest.mark.parametrize("delay", [0.0, 0.1, 0.2, 0.3])
def test_3_the_predicted_stop_is_the_stop(tmp_path, delay):
    w = world(tmp_path, "S10", lambda s: s["chair"].update(at=[45.0, 0.75], **BENCH), 0.0, drive(delay))
    b = w.m.base
    b.s, b.now, b.told = b.s._replace(v=1.2), swept.follow([(45.0, 0.75), (60.0, 0.75)], 1.2), swept.STOP
    b._read()
    foreseen = b.foresee("hold")[0][0]
    for _ in range(5):
        b.settle()
    assert foreseen[-1] == pytest.approx(b.poses[-1], abs=1e-9) and foreseen[-1][0] == pytest.approx(45.0 + 1.2 * delay + 0.72, abs=1e-6)
    b.s, b.now = drive().state(45.0, 0.75, 0.0, v=0.4), swept.follow([(45.0, 0.75), (60.0, 0.75)], 1.2)
    assert b.coming()[0] - 45.0 == pytest.approx(0.4 * delay + delay ** 2 / 2, abs=1e-9)                    # it speeds up until the plan begins


def test_4_a_hole_in_the_map_between_two_points_of_the_outline_is_seen(tmp_path):
    """The front's middle comes over a cell the map does not know, and none of its corners does."""
    f = made(tmp_path, "S10", lambda s: s["chair"].update(at=[44.62 - 0.6 / math.sqrt(2), 1.62 - 0.6 / math.sqrt(2)]))
    f.write_text("".join(ln for ln in f.read_text().splitlines(True) if ln != "I cell_zone(c45_2,sw_s) 1\n"))
    w = motion.Motion(reader.read(f), str(tmp_path))
    w.read()
    w.tick([("start", "d0")])
    w.read()
    w.r["fold"].update(resp_unst="drive_away", drive_away_sector=1)
    was = w.m.x, w.m.y
    assert w.tick([("drive_away", None)])["command"] == "wait" and (w.m.x, w.m.y) == was
    assert w.ground.off(44.62, 1.62, math.radians(45))


@pytest.mark.parametrize("v", [0.5, 3.0])
def test_5_a_chair_that_stands_for_traffic_at_a_crossing_says_so_and_hands_over(tmp_path, v):
    def change(s):
        s["chair"]["at"] = [61.5, 0.75]                      # the review had 0.6: 5 cm from the map's edge, where no start is taken
        s.update(ticks=60, signals={"xw": [[0, "dont_walk"]]}, actors=car(27.0, v, script=[{"t": 30, "v": 13.0}]))
    rec, w = played(tmp_path, "S1", change)
    assert [x for t in rec for x in t["said"]] == [["hand_over", "crossing"]]
    at = next(t["tick"] for t in rec if t["said"])
    held = next(t["tick"] for t in rec if t["rule"] == "yield_zone")
    assert at <= held + 4 and "leg_end(crossing)" in rec[at]["read"] and "no_start(crossing)" in rec[at]["read"]
    assert w.scene.states[-1]["bodies"].get("car1", {"s": 99})["s"] > 64                              # the car has gone
    assert {t["chair"]["y"] for t in rec[at:]} == {rec[at]["chair"]["y"]}                             # … and nothing starts it


def test_5_a_wait_for_something_else_hands_nothing_over(tmp_path):
    """S10's zone is on no way to a crossing."""
    rec, _ = played(tmp_path, "S10", lambda s: None, 0.0)
    assert any(t["rule"] == "yield_zone" for t in rec) and not any(t["said"] for t in rec)


@pytest.mark.parametrize("x,sets_off", [(55.5, True), (56.5, False)])
def test_6_the_reach_decides_only_whether_a_standing_chair_sets_off(tmp_path, x, sets_off):
    def change(s):
        s["chair"]["at"] = [x, 1.5]
        s.update(ticks=40, signals={"xw": [[0, "dont_walk"]]}, actors=car(27.0, 0.5))
    rec, w = played(tmp_path, "S1", change, 0.0)
    assert (rec[2]["rule"] == "accel") == sets_off and any(t["chair"]["v"] > 0 for t in rec) == sets_off
    for t in rec[1:]:
        if "zone_at(nextzone,none)" not in t["read"]:
            far = sets_off and t["chair"]["v"] <= 0.1 and t["chair"]["x"] < x + 0.1
            assert ("cross_settled(nextzone)" in t["read"], "zone_at(nextzone,far)" in t["read"]) == (far, far), t["tick"]
    assert [y for t in rec for y in t["said"]] == [["hand_over", "crossing"]]


# ── at random ──
def street(r):
    """A street whose pavements end anywhere, not at a cell's edge, now and then cut by a driveway; one in three is narrow."""
    a, road, b = r.uniform(1.0, 1.6) if r.random() < 0.33 else r.uniform(2.0, 9.0), r.uniform(4.0, 9.0), r.uniform(2.0, 6.0)
    y1, y2, y3 = a, a + road, a + road + b
    cx, w = r.uniform(12.0, 24.0), r.uniform(2.5, 5.0)
    zones = [{"id": "sw_s", "kind": "sidewalk", "highest_step": 0.02, "rect": [0.0, 0.0, 36.0, y1]}, {"id": "sw_n", "kind": "sidewalk", "highest_step": 0.02, "rect": [0.0, y2, 36.0, y3]}]
    links = [{"kind": "ramp", "a": "sw_s", "b": "xw"}, {"kind": "ramp", "a": "sw_n", "b": "xw"}, {"kind": "curb", "a": "sw_s", "b": "road"}, {"kind": "curb", "a": "sw_n", "b": "road"}]
    if r.random() < 0.3:
        d0 = r.choice([r.uniform(3.0, 7.0), r.uniform(29.0, 31.0)])
        d1 = d0 + r.uniform(2.0, 4.0)
        zones[0]["rect"] = [0.0, 0.0, d0, y1]
        zones += [{"id": "cut", "kind": "lane", "rect": [d0, 0.0, d1, y1], "lanes": []}, {"id": "sw_e", "kind": "sidewalk", "highest_step": 0.02, "rect": [d1, 0.0, 36.0, y1]}]
        links += [{"kind": "join", "a": "sw_s", "b": "cut"}, {"kind": "join", "a": "cut", "b": "sw_e"}, {"kind": "curb", "a": "sw_e", "b": "road"}, {"kind": "ramp", "a": "sw_e", "b": "xw"}]
    zones += [{"id": "xw", "kind": "crossing", "rect": [cx, y1, cx + w, y2], "lanes": ["e_0", "w_0"]},
              {"id": "road", "kind": "lane", "rect": [0.0, y1, 36.0, y2], "lanes": ["e_0", "w_0"]}]
    half = road / 2
    lanes = [{"id": "e_0", "from": [-40, y1 + half / 2], "to": [80, y1 + half / 2], "width": half, "speed": 13.9},
             {"id": "w_0", "from": [80, y2 - half / 2], "to": [-40, y2 - half / 2], "width": half, "speed": 13.9}]
    return {"net": "street", "cell": 1.0, "seg": 5.0, "zones": zones, "lanes": lanes, "links": links}


def answers(facts):
    """What the rules say to the words of the room beside it (tests/test_margin.py compares it with the image, word by word)."""
    out = []
    for a in sorted(f for f in facts if f.startswith("margin(")):
        side, kind, band = a[len("margin("):-1].split(",")
        if band == "critical" and kind != "person" and "stands" in facts:
            out.append(("hand_over", "near_%s_%s" % (kind, side)))
        if band != "ok":
            out.append(({"close": "slow", "too_close": "creep", "critical": "wait_near"}[band], None))
    return out


def shifted(net, r, err):
    """The street as the chair's map has it: every kerb up to ERR metres off its place; ERR negative: each just so far out on the road."""
    net, by = copy.deepcopy(net), lambda: -err if err < 0 else r.uniform(-err, err)
    zs = {z["id"]: z["rect"] for z in net["zones"]}
    a, b = by(), by()
    zs["sw_s"][3] += a
    zs["sw_n"][1] -= b
    for z in ("xw", "road"):
        zs[z][1], zs[z][3] = zs[z][1] + a, zs[z][3] - b
    if "cut" in zs:
        c, d = by(), by()
        zs["sw_e"][3], zs["cut"][3] = zs["sw_s"][3], zs["sw_s"][3]
        zs["sw_s"][2] = zs["cut"][0] = zs["cut"][0] + c
        zs["sw_e"][0] = zs["cut"][2] = zs["cut"][2] - d
    y1, y2 = zs["road"][1], zs["road"][3]
    half = (y2 - y1) / 2
    for ln, y in zip(net["lanes"], (y1 + half / 2, y2 - half / 2)):
        ln["from"][1] = ln["to"][1] = y
        ln["width"] = half
    return net


def unsteady(g, r, noise):
    """The ground G, its edges NOISE metres more or less off in each tick, all the same way: the chair's place is not sure either."""
    real, kept = g.refresh, {}

    def refresh():
        real()
        if g.bad is not kept.get("off"):
            kept["still"] = g.bad
        dx, dy = r.uniform(-noise, noise), r.uniform(-noise, noise)
        g.bad = kept["off"] = [Shape(s.kind, [(x + dx, y + dy) for x, y in s.points], s.off, s.name) for s in kept["still"]]
    g.refresh = refresh


def too_fast(net, poses, dt, grace, share):
    """The most, in m/s, by which it was faster than the room it had allows; it begins as it is, and after GRACE seconds it must be braking."""
    bad, worst, may = around(net), 0.0, 9.0
    for i in range(1, len(poses)):
        (x0, y0, h0), (x1, y1, h1) = poses[i - 1], poses[i]
        h = (h0 + h1) / 2
        v = abs((x1 - x0) * math.cos(h) + (y1 - y0) * math.sin(h)) / dt          # the wheels' speed: in a bend the outline's centre, ahead of them, also goes sideways
        room = apart(bad, poses[i], **BENCH) if v > 0.2 else 9.0
        limit = next((p for m, p in PACE if room >= m - 1e-3), 0.2)
        if i == 1:
            may = max(v, limit)
        elif i * dt > grace:
            may = max(limit, may - assumed.BRAKE * share * dt)
        worst = max(worst, v - max(may, limit))
    return worst


def case(seed, share=1.0, err=0.0, noise=0.0):
    """One street, chair and traffic, and 40 decisions of whatever the rules could say, with their answers to the room beside it. → {least: metres to
    the road at the nearest, came: the most by which it came nearer than it was, metres: driven, start: metres at the start, fast: m/s over what the
    room allows}, or None: a start from which even a hold comes on the road, that is not on the pavement, or in a cell the scene gives to the road."""
    r = random.Random(seed)
    net, delay = street(r), r.choice([0.0, 0.05, 0.1, 0.15, 0.2, 0.25, 0.3])
    side = r.choice([z for z in net["zones"] if z["kind"] == "sidewalk"])["rect"]
    x, y, h, v = r.uniform(side[0], side[2]), r.uniform(side[1], side[3]), r.uniform(-math.pi, math.pi), r.choice([0.0, r.uniform(0.0, 1.2)])
    slim = side[3] - side[1] < 1.8
    if slim:                                                       # anywhere else it could not even start
        y, h = (side[1] + side[3]) / 2 + r.uniform(-0.08, 0.08), r.choice([0.0, math.pi]) + r.uniform(-0.05, 0.05)
    d = drive(delay, 0.05)
    s = d.state(x, y, h, v)
    now = swept.follow([(x, y), (x + 3 * math.cos(h), y + 3 * math.sin(h))], v)
    bad, first = around(net), d.roll(s, now, swept.STOP)
    room = apart(bad, first[0], **BENCH)
    if room <= 0.0 or nearest(net, first, BENCH)[0] <= 0.0 or share < 1.0 and nearest(net, d.roll(s, now, swept.STOP, share=share), BENCH)[0] <= 0.0:
        return None
    has = shifted(net, r, err) if err else net

    def change(sc):
        sc.pop("signals", None)
        cells = [(i, j) for z in net["zones"] if z["kind"] == "sidewalk" for i in range(int(z["rect"][0]), int(z["rect"][2])) for j in range(math.ceil(z["rect"][1]), int(z["rect"][3]))]
        across = [c for c in cells if (c[1] > net["zones"][0]["rect"][3]) != (y > net["zones"][0]["rect"][3])]
        sc["net_data"] = has
        sc["chair"].update(at=[x, y], **BENCH)
        sc.update(ticks=41, signals={"xw": [[0, r.choice(["walk", "dont_walk"])]]}, person=[{"t": 0, "atom": "goal_reach(c%d_%d)" % r.choice(across if r.random() < (0.2 if slim else 0.7) else cells)}],
                  actors=[a for i in range(r.randrange(3)) for a in [dict(car(r.uniform(5.0, 50.0), r.uniform(0.3, 12.0), r.choice(["e_0", "w_0"]))[0], id="car%d" % i)]])
    with tempfile.TemporaryDirectory() as t:
        try:
            w = world(Path(t), "S1", change, math.degrees(h), d, share)
        except SceneError as e:
            if "off the walkable cells" in str(e):
                return None
            raise
        if noise:
            unsteady(w.ground, r, noise)
        b = w.m.base
        b.s, b.now, b.told = s, now, now
        b._read()
        w.m._sync()
        say = "accel"
        for k in range(40):
            w.read()
            if r.random() < 0.3:
                say = r.choice(["accel", "accel", "keep_limit", "keep_cross", "yield_zone", "inch_hidden", "drive_away", None])
            if say == "drive_away":
                w.r["fold"].update(resp_unst="drive_away", drive_away_sector=r.randrange(8))
            told = answers(w.facts)
            w.tick(([("start", "d0")] if k == 0 or r.random() < 0.05 else []) + ([("slow", None)] if r.random() < 0.1 else []) + told + ([(say, None)] if say else []))
    least, came = nearest(net, b.poses, BENCH)
    return {"least": least, "came": came, "metres": sum(math.dist(p[:2], q[:2]) for p, q in zip(b.poses, b.poses[1:])), "start": room,
            "fast": too_fast(net, b.poses, d.dt, w.scene.dt + delay + d.dt, share)}


FAST = (28, 82)                                   # there it is, when nothing answers the words


def sample(seeds, **how):
    got = [(n, c) for n, c in ((n, case(n, **how)) for n in seeds) if c]
    return got, [(n, c) for n, c in got if c["least"] <= 0.0], [(n, c) for n, c in got if c["fast"] > 0.03]


def test_at_random_it_is_never_over_the_edge_and_never_faster_than_its_band_allows():
    got, over, fast = sample(FAST + tuple(range(18)))
    assert not over and not fast
    assert len(got) > 7 and sum(c["metres"] > 1.0 for _, c in got) > len(got) / 3                       # it did drive


def test_with_a_map_a_tenth_of_a_metre_off_and_unsteady_it_is_never_over_the_edge():
    got, over, _ = sample(range(100, 112), err=0.10, noise=0.02)
    assert not over and len(got) > 4


def test_without_the_answers_to_the_words_it_is_too_fast(monkeypatch):
    monkeypatch.setitem(globals(), "answers", lambda facts: [])
    assert len(sample(FAST)[2]) == len(FAST)


def blind(monkeypatch):
    """A planner that knows nothing of roads, and nobody but the last word to ask."""
    real = local.search
    monkeypatch.setattr(local, "search", lambda *a: real(*a[:11], None, *a[12:]))
    for f in ("_way_clear", "_clear"):
        monkeypatch.setattr(motion.Planned, f, lambda self, *a: True)
    monkeypatch.setitem(globals(), "answers", lambda facts: [])


BLIND = (16, 68, 90, 113)                      # there that planner takes the chair to the road


def test_the_last_word_holds_a_planner_that_knows_nothing_of_roads(monkeypatch):
    blind(monkeypatch)
    got, over, _ = sample(BLIND)
    assert len(got) == len(BLIND) and not over


def test_without_the_last_word_that_planner_goes_there(monkeypatch):
    blind(monkeypatch)
    monkeypatch.setattr(motion.Planned, "send", lambda self, what, *args: getattr(self.base, what)(*args))
    assert len(sample(BLIND)[1]) == len(BLIND)


if __name__ == "__main__":
    n, share, first, err, noise = [f(v) for f, v in zip((int, float, int, float, float), sys.argv[1:] + ["1.0", "0", "0", "0"][len(sys.argv) - 2:])]
    got, over, fast = sample(range(first, first + n), share=share, err=err, noise=noise)
    print({"drawn": n, "valid": len(got), "started_nearer": sum(c["start"] < LIMIT for _, c in got), "metres": round(sum(c["metres"] for _, c in got)),
           "least": min([c["least"] for _, c in got], default=9.0), "over": [(k, round(c["start"], 3)) for k, c in over], "fast": [(k, round(c["fast"], 3)) for k, c in fast],
           "nearer": sum(c["least"] < 0.15 - 1e-3 and c["start"] >= 0.15 for _, c in got), "under_30": sum(c["least"] < LIMIT <= c["start"] for _, c in got)})
