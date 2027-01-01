"""The room beside the chair as words (world/margin.py): every band and every change between two, per side and kind; no flicker; which side is which;
the way ahead and not only the place; and the map's unknown ground is road. The numbers are written out here: a changed table must change a test."""
import math
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tools"), str(ROOT / "tests"), str(ROOT)]

from world import margin  # noqa: E402
from world.shapes import Shape, box  # noqa: E402

INSIDE = {"road": (0.31, 0.25, 0.15, 0.02), "object": (0.21, 0.15, 0.07, 0.0), "person": (0.31, 0.25, 0.15, 0.02)}      # m, one in each band
EDGE = {"road": (0.30, 0.20, 0.10), "object": (0.20, 0.10, 0.0), "person": (0.30, 0.20, 0.10)}
EACH = [(s, k) for s in ("left", "right") for k in EDGE]
BANDS = ("ok", "close", "too_close", "critical")


def outline(x, y, h, length=1.1, width=0.7):
    c, s = math.cos(h), math.sin(h)
    return [(x + a * c - b * s, y + a * s + b * c) for a, b in ((length / 2, width / 2), (-length / 2, width / 2), (-length / 2, -width / 2), (length / 2, -width / 2))]


def roads(rects, off=0.05):
    return [Shape("road", box(*r), off) for r in rects]


@pytest.mark.parametrize("side,kind", EACH)
def test_every_band_and_every_change(side, kind):
    for i, a in enumerate(INSIDE[kind]):
        for j, b in enumerate(INSIDE[kind]):
            m = margin.Margins()
            assert m.read({(side, kind): a})[side, kind] == BANDS[i]
            assert m.read({(side, kind): b})[side, kind] == (BANDS[j] if j > i or b - 0.03 >= (EDGE[kind] + (-1.0,))[j] else BANDS[min(i, j + 1)])
            for _ in range(3):
                words = m.read({(side, kind): b + 0.04 if j < i else b})
            assert words[side, kind] == BANDS[j]
            assert all(w == "ok" for key, w in words.items() if key != (side, kind))


@pytest.mark.parametrize("side,kind", EACH)
def test_on_a_bound_it_does_not_flicker(side, kind):
    for i, edge in enumerate(e for e in EDGE[kind] if e):
        m, said = margin.Margins(), []
        for n in range(20):
            said.append(m.read({(side, kind): edge + (0.01 if n % 2 else -0.01)})[side, kind])
        assert set(said) == {BANDS[i + 1]}                                  # the worse one, from the first
        assert m.read({(side, kind): edge + 0.029})[side, kind] == BANDS[i + 1]
        assert m.read({(side, kind): edge + 0.031})[side, kind] == BANDS[i]


def test_exactly_one_word_for_each_side_and_kind():
    m = margin.Margins()
    m.read({("left", "road"): 0.25, ("right", "road"): 0.15})
    assert sorted(m.facts()) == ["margin(left,object,ok)", "margin(left,person,ok)", "margin(left,road,close)",
                                 "margin(right,object,ok)", "margin(right,person,ok)", "margin(right,road,too_close)"]


@pytest.mark.parametrize("degrees", [0, 37, 90, 180, -120])
def test_left_is_the_chairs_left(degrees):
    h = math.radians(degrees)

    def there(ahead, left):                                  # a post of 0.2 m, in the chair's own axes
        return [(3 + a * math.cos(h) - b * math.sin(h), 2 + a * math.sin(h) + b * math.cos(h)) for a, b in box(ahead - .1, left - .1, ahead + .1, left + .1)]
    for left, side in ((0.65, "left"), (-0.65, "right")):
        got = margin.gaps([(3, 2, h)], outline, [Shape("object", there(0.0, left))])
        assert got == {(side, "object"): pytest.approx(0.2)}
    got = margin.gaps([(3, 2, h)], outline, [Shape("object", there(0.85, 0.0))])                                   # before it: both
    assert got == {("left", "object"): pytest.approx(0.2), ("right", "object"): pytest.approx(0.2)}


def test_a_narrow_path_is_near_on_both_sides_and_before_the_chair_is_in_it():
    walls = roads([(2.0, -1.0, 9.0, 0.0), (2.0, 1.1, 9.0, 2.0)], 0.0)
    assert margin.gaps([(0.0, 0.55, 0.0)], outline, walls) == {}
    way = [(0.1 * n, 0.55, 0.0) for n in range(30)]
    assert margin.gaps(way, outline, walls) == {("left", "road"): pytest.approx(0.2), ("right", "road"): pytest.approx(0.2)}


def test_a_turn_beside_a_kerb_counts_its_corners():
    kerb = roads([(-5.0, -2.0, 5.0, 0.0)], 0.0)
    assert margin.gaps([(0.0, 0.70, 0.0)], outline, kerb)["right", "road"] == pytest.approx(0.35)
    turn = [(0.0, 0.70, math.radians(5 * n)) for n in range(19)]
    assert min(margin.gaps(turn, outline, kerb).values()) == pytest.approx(0.70 - math.hypot(0.55, 0.35), abs=0.002)


def test_a_way_that_crosses_the_edge_is_critical():
    m, kerb = margin.Margins(), roads([(1.0, -5.0, 5.0, 5.0)])
    stop = [(0.05 * n, 0.0, 0.0) for n in range(12)]                       # 0.55 m to stop, and 0.45 m to the edge
    assert m.read(margin.gaps(stop, outline, kerb))["left", "road"] == "critical"
    assert margin.Margins().read(margin.gaps(stop, outline, kerb), {})["left", "road"] == "too_close"        # it leads there, and the chair can still stop


def test_an_edge_badly_seen_is_nearer():
    at = [(0.0, 0.70, 0.0)]                                                 # 0.35 m
    said = [margin.Margins().read(margin.gaps(at, outline, roads([(-5.0, -2.0, 5.0, 0.0)], off)))["right", "road"] for off in (0.05, 0.10, 0.20, 0.30)]
    assert said == ["ok", "close", "too_close", "critical"]


def everywhere(x, y):
    """A drawn map that says pavement of every place."""
    return True


def terrain(kerb=0.12, sigma=2, unseen=None, post=None):
    """TerrainMemory's grid after three frames: ground at 0, at -KERB beyond 0.70 m on the right; SIGMA cm; UNSEEN: no ground right of this y."""
    np = pytest.importorskip("numpy")
    from semantic_world import terrain as tm
    n, res = 160, 0.10
    o = -0.5 * n * res + 0.5 * res
    y = (o + np.arange(n) * res)[:, None] * np.ones((1, n))
    x = y.T
    f = {"observed": np.where((unseen is not None) & (y < (unseen or 0.0)), 255, 0), "class": np.ones((n, n), int), "class_conf": np.full((n, n), 255),
         "height_band": np.ones((n, n), int), "elevation": np.where(y < -0.70, round(-100 * kerb), 0), "sigma_z": np.full((n, n), sigma), "res": res, "ox": o, "oy": o}
    if post:
        there = (abs(x - post[0]) < 0.11) & (abs(y - post[1]) < 0.11)
        f["class"], f["height_band"] = np.where(there, 6, f["class"]), np.where(there, 2 | 4, f["height_band"])
    m = tm.TerrainMemory()
    for k in range(3):
        m.update(f, (0.0, 0.0, 0.0), 0.1 * k)
    return m.publish((0.0, 0.0, 0.0))


def seen(grid):
    return margin.gaps([(0.0, 0.0, 0.0)], outline, margin.from_terrain(grid, walk=everywhere))


def test_the_semantic_worlds_grid_gives_the_kerb_the_post_and_the_unknown():
    got = seen(terrain())
    assert got["right", "road"] == pytest.approx(0.35 - 0.05, abs=0.051) and ("left", "road") not in got
    assert seen(terrain(kerb=0.0, unseen=-0.80)) == {}                       # the drawn map says pavement there, and the grid nothing against it …
    got = margin.gaps([(0.0, 0.0, 0.0)], outline, margin.from_terrain(terrain(kerb=0.0, unseen=-0.80), walk=lambda x, y: y > -0.80))
    assert 0.20 < got["right", "road"] < 0.51                                # … and here neither says it (the grid alone was asked before, so drawn pavement it had not seen was road)
    got = seen(terrain(kerb=0.0, post=(0.0, 0.75)))
    assert 0.10 < got["left", "object"] < 0.30 and ("right", "object") not in got


@pytest.mark.parametrize("high,blocks", [(130, True), (155, True), (175, False), (None, True)])
def test_a_branch_over_the_way_blocks_below_the_head_and_its_room(high, blocks):
    """HEAD and HEADROOM are 1.60 m. The grid has one band from 1.20 to 2.20 m: where it says no height, it blocks."""
    np = pytest.importorskip("numpy")
    assert (margin.HEAD, margin.HEADROOM) == (1.40, 0.20)
    grid = terrain(kerb=0.0)
    n = len(grid["observed"])
    at = np.s_[n // 2 + 7:n // 2 + 9, n // 2 - 1:n // 2 + 1]               # 0.70 to 0.90 m to the left
    grid["height_band"] = np.array(grid["height_band"])
    grid["height_band"][at] |= margin.OVERHANG
    assert seen(grid)["left", "object"] == pytest.approx(0.30, abs=0.051)      # as published today: no height at all
    grid["clear"] = np.full((n, n), -32768)
    if high:
        grid["clear"][at] = high
    assert (("left", "object") in seen(grid)) == blocks
    grid["height_band"][at] |= margin.BODY                                  # and what also stands there blocks at any height
    assert ("left", "object") in seen(grid)


def test_unknown_ground_is_road():
    from types import SimpleNamespace as O

    from world import ground
    cells = {"c%d_0" % i: (i + 0.5, 0.5, "walk") for i in range(4)}
    zone = {"id": "walk", "kind": "sidewalk", "highest_step": 0.02, "rect": [0.0, 0.0, 4.0, 1.0]}
    h = O(scene=O(header={"cell": 1.0}, chair={"length": 1.1, "width": 0.7}, net={"zones": [zone], "lanes": []}),
          m=O(load=lambda: {"cells": cells, "zones": {"walk": {}}}, zone_kind=lambda z: "sidewalk"))
    g = ground.Ground(h)
    g.refresh()
    got = margin.gaps([(2.0, 0.55, 0.0)], g.outline, [Shape(s.kind, s.points) for s in g.bad])
    assert got == {("left", "road"): pytest.approx(0.10), ("right", "road"): pytest.approx(0.20)}


def test_a_kerb_the_map_is_not_sure_of_still_counts_and_a_low_one_is_not_seen():
    """12 cm in camera frames: under the map's own bound for a kerb (2 sigma), and it names none. The step itself is there. Under 10 cm nothing says
    kerb, neither the map nor this port: a known gap, not a promise."""
    grid = terrain(kerb=0.12)
    assert not (grid["class"][55:80, 70:90] == margin.KERB).any() and ("right", "road") in seen(grid)
    assert ("right", "road") not in seen(terrain(kerb=0.08))


def test_what_neither_the_drawn_map_nor_the_grid_vouches_for_is_road():
    """The grid sees floor everywhere, and floor is no pavement: with no drawn map every word is critical, and a chair that near takes no start."""
    def words(grid, walk=None):
        return margin.Margins().read(margin.gaps([(0.0, 0.0, 0.0)], outline, margin.from_terrain(grid, walk=walk)))
    grid = terrain(kerb=0.0)
    assert words(grid)["left", "road"] == words(grid)["right", "road"] == "critical"
    half = words(grid, lambda x, y: y > -0.70)                                                           # drawn to 0.70 m on the right
    assert half["left", "road"] == "ok" and half["right", "road"] in ("close", "ok") and words(grid, lambda x, y: y > -0.6)["right", "road"] == "too_close"


def test_the_slot_for_the_ground_use_class():
    """Unused until perception gives it: then the grid can vouch for pavement by itself, and says road where the road is level with it."""
    np = pytest.importorskip("numpy")
    grid = terrain(kerb=0.0)
    n = len(grid["observed"])
    y = ((-0.5 * n + 0.5) + np.arange(n)) * 0.10
    grid["use"] = [["sidewalk" if v > -0.70 else "road"] * n for v in y]
    got = margin.gaps([(0.0, 0.0, 0.0)], outline, margin.from_terrain(grid))
    assert got["right", "road"] == pytest.approx(0.30, abs=0.051) and ("left", "road") not in got


# ── the words in the running chair ──
def test_the_random_tests_answers_are_the_rules():
    """tests/test_guard.py answers the words by itself; the rules' own cases say the same, word by word."""
    import re

    from test_guard import answers
    from world.chair import port_of
    for f in sorted((ROOT / "domains").glob("*/cases/margin_*.yaml")):
        member = f.parent.parent.name
        on, drives = set(), member == "nav"
        for words, fired in re.findall(r"world: \[(.*?)\]\n    expect: \{status: \w+, fired: \[(.*?)\]", f.read_text()):
            said_now = re.findall(r"([a-z_]+(?:\([^)]*\))?)( 0)?", words)
            on = {a for a in on | {a for a, gone in said_now if not gone} if (a, " 0") not in said_now} if member == "wc" else {a for a, _ in said_now}     # nav uses each word up
            mine = [n for n, _ in answers(on) if drives and (n == "hand_over") == (member == "wc")][:1 if member == "wc" else None]      # one hand-over ends it
            drives = "start" in fired.split(", ") or drives and "hand_over" not in fired
            said = ["hand_over" if x.startswith("hand_over") else port_of(x) for x in fired.split(", ") if x and x not in ("start", "refuse_start")]
            assert sorted(mine) == sorted(said), (f.name, words)


def path(w):
    """S10's pavement W metres wide, a road along it, the chair on its middle."""
    def change(s):
        s["net_data"].update(zones=[{"id": "sw_s", "kind": "sidewalk", "highest_step": 0.02, "rect": [40, 0, 84, w]}, {"id": "road", "kind": "lane", "rect": [40, w, 84, w + 6.0], "lanes": ["e_0"]}],
                             lanes=[{"id": "e_0", "from": [0, w + 3.0], "to": [120, w + 3.0], "width": 6.0, "speed": 13.9}], links=[{"kind": "curb", "a": "sw_s", "b": "road"}])
        s["chair"].update(at=[45.5, w / 2], length=1.007, width=0.64)
        s.pop("signals", None)
        s.update(ticks=70, actors=[], person=[{"t": 0, "atom": "goal_reach(c50_0)"}])
        s["expect"] = {"cards": ["rss"], "rss": {"violations": 0, "collisions": 0}}
    return change


@pytest.mark.parametrize("w,band,pace", [(1.5, None, 1.2), (1.3, "close", 0.5), (1.1, "too_close", 0.2), (1.02, "too_close", 0.2)])
def test_a_narrow_pavement_is_driven_and_slowly(tmp_path, w, band, pace):
    """Both sides at once, by the image. 1.0 to 1.3 m used to end in no_room."""
    from test_guard import played
    rec, m = played(tmp_path, "S10", path(w), 0.0)
    assert any(t["command"] == "arrived" for t in rec) and not any(t["said"] for t in rec)
    on = [t for t in rec if t["goal"] and t["command"] != "arrived"]
    assert max(t["chair"]["v"] for t in on) <= pace + 1e-6 and max(t["chair"]["v"] for t in on) > pace * 0.8
    if band:
        assert any({"margin(left,road,%s)" % band, "margin(right,road,%s)" % band} <= set(t["read"]) for t in on)
    assert min(m.ground.room(*p) for p in m.m.base.poses) >= (w - 0.64) / 2 - 0.05


def test_a_pavement_too_narrow_even_for_that_is_a_persons(tmp_path):
    from test_guard import played
    rec, m = played(tmp_path, "S10", path(0.9), 0.0)
    assert [x for t in rec for x in t["said"]][:1] in ([["refuse_start", "near"]], [["hand_over", "near_road_left"]], [["hand_over", "near_road_right"]])
    assert max(p[0] for p in m.m.base.poses) - 45.5 < 0.05


@pytest.mark.parametrize("y,turns", [(2.0, True), (2.35, True), (2.45, False), (2.62, False)])
def test_turning_on_the_spot_beside_a_kerb(tmp_path, y, turns):
    """Along the kerb, the goal behind it. Its front swings out by 0.27 m: with room for that it turns, slowly where it is close; else it says so
    (at 2.45 it turned to and fro, came nearer and said nothing, before turns were counted)."""
    from test_guard import played

    def change(s):
        s["chair"].update(at=[55.5, y], length=1.007, width=0.64)
        s.pop("signals", None)
        s.update(ticks=80, actors=[], person=[{"t": 0, "atom": "goal_reach(c45_1)"}])
        s["expect"] = {"cards": ["rss"], "rss": {"violations": 0, "collisions": 0}}
    rec, m = played(tmp_path, "S10", change, 0.0)
    assert any(t["command"] == "arrived" for t in rec) == turns
    assert min(m.ground.room(*p) for p in m.m.base.poses) >= min(0.15, m.ground.room(*m.m.base.poses[0])) - 1e-3
    if y == 2.35:                                              # `close` all the while it turns: its corner is no faster than 0.5 m/s
        poses = m.m.base.poses[15:80]
        assert 0.3 < max(abs(b[2] - a[2]) for a, b in zip(poses, poses[1:])) / m.m.base.drive.dt * m.m.swing <= 0.51
    if not turns:
        assert [x for t in rec for x in t["said"]] == [["hand_over", "no_room"] if y < 2.5 else ["refuse_start", "near"]]


def test_someone_right_beside_it_holds_it_and_once_they_have_gone_it_goes_on_by_itself(tmp_path):
    """They stand 0.1 m from it as it is started, and walk off after 5 s: no hand-over, no second start."""
    from test_guard import played

    def change(s):
        path(3.0)(s)
        s["chair"].update(at=[45.5, 1.0])
        s["actors"] = [{"id": "w1", "kind": "walker", "vclass": "pedestrian", "path": [[45.5, 1.0 + 0.32 + 0.1 + 0.3], [44.0, 2.7], [41.0, 2.7]],
                        "script": [{"t": 0, "v": 0.0, "intent": "stay"}, {"t": 10, "v": 1.3, "intent": "leave"}]}]
    rec, m = played(tmp_path, "S10", change, 0.0)
    near = [t for t in rec if "margin(left,person,critical)" in t["read"]]
    assert len(near) >= 8 and all(t["chair"]["v"] == 0.0 for t in near) and not any(t["said"] for t in rec)
    assert any("wait_near" in f for t in near for _, f in t["fired"]) and any(t["command"] == "arrived" for t in rec)


@pytest.mark.parametrize("kind", ["road", "object"])
def test_a_road_or_a_thing_that_near_stops_it_and_only_a_person_starts_it_again(tmp_path, monkeypatch, kind):
    """The map learns of it late, 0.05 m beside the chair as it drives by, and forgets it again. It stops first and says why when it stands."""
    from test_guard import played
    from world import ground
    from world import motion
    real, real_things, at = ground.Ground.refresh, motion.Planned.things, {"k": 0}
    strip = (47.0, 1.0 + 0.32 + 0.05, 52.0, 1.6)

    def refresh(self):
        real(self)
        at["k"] += 1
        if kind == "road":
            at.setdefault("still", self.bad)
            self.bad = at["still"] + (roads([strip]) if 6 <= at["k"] < 20 else [])
    monkeypatch.setattr(ground.Ground, "refresh", refresh)
    if kind == "object":
        x0, y0, x1, y1 = strip
        monkeypatch.setattr(motion.Planned, "things", lambda self: real_things(self) + ([[(x0, y0), (x1, y0), (x1, y1), (x0, y1)]] if 6 <= at["k"] < 20 else []))

    def change(s):
        path(3.0)(s)
        s["chair"].update(at=[45.5, 1.0])
    rec, m = played(tmp_path, "S10", change, 0.0)
    said = [(t["tick"], x) for t in rec for x in t["said"]]
    assert [x for _, x in said] == [["hand_over", "near_%s_left" % kind]]
    assert rec[said[0][0]]["chair"]["v"] == 0.0 and max(t["chair"]["v"] for t in rec) > 0.3
    assert len({t["chair"]["x"] for t in rec[said[0][0]:]}) == 1 and "may_start" in rec[-1]["read"]             # it is clear again, and it stands
