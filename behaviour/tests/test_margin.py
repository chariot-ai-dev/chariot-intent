"""The room beside the chair as words (world/margin.py): every band and every change between two, per side and kind; no flicker; which side is which;
the way ahead and not only the place; and the map's unknown ground is road. The numbers are written out here: a changed table must change a test."""
import math
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tools"), str(ROOT / "tests"), str(ROOT)]

from world import margin  # noqa: E402

INSIDE = {"road": (0.31, 0.25, 0.15, 0.02), "object": (0.21, 0.15, 0.07, 0.0), "person": (0.51, 0.45, 0.25, 0.10)}      # m, one in each band
EDGE = {"road": (0.30, 0.20, 0.10), "object": (0.20, 0.10, 0.0), "person": (0.50, 0.40, 0.20)}
EACH = [(s, k) for s in ("left", "right") for k in EDGE]
BANDS = ("ok", "close", "too_close", "critical")


def outline(x, y, h, length=1.1, width=0.7):
    c, s = math.cos(h), math.sin(h)
    return [(x + a * c - b * s, y + a * s + b * c) for a, b in ((length / 2, width / 2), (-length / 2, width / 2), (-length / 2, -width / 2), (length / 2, -width / 2))]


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
        return [(3 + a * math.cos(h) - b * math.sin(h), 2 + a * math.sin(h) + b * math.cos(h)) for a, b in margin.box(ahead - .1, left - .1, ahead + .1, left + .1)]
    for left, side in ((0.65, "left"), (-0.65, "right")):
        got = margin.gaps([(3, 2, h)], outline, {"object": [(there(0.0, left), 0.0)]})
        assert got == {(side, "object"): pytest.approx(0.2)}
    got = margin.gaps([(3, 2, h)], outline, {"object": [(there(0.85, 0.0), 0.0)]})                                   # before it: both
    assert got == {("left", "object"): pytest.approx(0.2), ("right", "object"): pytest.approx(0.2)}


def test_a_narrow_path_is_near_on_both_sides_and_before_the_chair_is_in_it():
    walls = margin.drawn([(2.0, -1.0, 9.0, 0.0), (2.0, 1.1, 9.0, 2.0)], 0.0)
    assert margin.gaps([(0.0, 0.55, 0.0)], outline, {"road": walls}) == {}
    way = [(0.1 * n, 0.55, 0.0) for n in range(30)]
    assert margin.gaps(way, outline, {"road": walls}) == {("left", "road"): pytest.approx(0.2), ("right", "road"): pytest.approx(0.2)}


def test_a_turn_beside_a_kerb_counts_its_corners():
    kerb = {"road": margin.drawn([(-5.0, -2.0, 5.0, 0.0)], 0.0)}
    assert margin.gaps([(0.0, 0.70, 0.0)], outline, kerb)["right", "road"] == pytest.approx(0.35)
    turn = [(0.0, 0.70, math.radians(5 * n)) for n in range(19)]
    assert min(margin.gaps(turn, outline, kerb).values()) == pytest.approx(0.70 - math.hypot(0.55, 0.35), abs=0.002)


def test_a_way_that_crosses_the_edge_is_critical():
    m, kerb = margin.Margins(), {"road": margin.drawn([(1.0, -5.0, 5.0, 5.0)])}
    stop = [(0.05 * n, 0.0, 0.0) for n in range(12)]                       # 0.55 m to stop, and 0.45 m to the edge
    assert m.read(margin.gaps(stop, outline, kerb))["left", "road"] == "critical"
    assert margin.Margins().read(margin.gaps(stop, outline, kerb), {})["left", "road"] == "too_close"        # it leads there, and the chair can still stop


def test_an_edge_badly_seen_is_nearer():
    at = [(0.0, 0.70, 0.0)]                                                 # 0.35 m
    said = [margin.Margins().read(margin.gaps(at, outline, {"road": margin.drawn([(-5.0, -2.0, 5.0, 0.0)], off)}))["right", "road"] for off in (0.05, 0.10, 0.20, 0.30)]
    assert said == ["ok", "close", "too_close", "critical"]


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
    return margin.gaps([(0.0, 0.0, 0.0)], outline, margin.from_terrain(grid))


def test_the_semantic_worlds_grid_gives_the_kerb_the_post_and_the_unknown():
    got = seen(terrain())
    assert got["right", "road"] == pytest.approx(0.35 - 0.05, abs=0.051) and ("left", "road") not in got
    got = seen(terrain(kerb=0.0, unseen=-0.80))
    assert 0.20 < got["right", "road"] < 0.45
    got = seen(terrain(kerb=0.0, post=(0.0, 0.75)))
    assert 0.10 < got["left", "object"] < 0.30 and ("right", "object") not in got


def test_unknown_ground_is_road():
    from types import SimpleNamespace as O

    from world import ground
    cells = {"c%d_0" % i: (i + 0.5, 0.5, "walk") for i in range(4)}
    zone = {"id": "walk", "kind": "sidewalk", "rect": [0.0, 0.0, 4.0, 1.0]}
    h = O(scene=O(header={"cell": 1.0}, chair={"length": 1.1, "width": 0.7}, net={"zones": [zone], "lanes": []}),
          m=O(load=lambda: {"cells": cells, "zones": {"walk": {}}}, zone_kind=lambda z: "sidewalk"))
    g = ground.Ground(h)
    g.refresh()
    got = margin.gaps([(2.0, 0.55, 0.0)], g.outline, {"road": margin.drawn(g.bad, 0.0)})
    assert got == {("left", "road"): pytest.approx(0.10), ("right", "road"): pytest.approx(0.20)}


def test_a_kerb_the_map_is_not_sure_of_still_counts_and_a_low_one_is_not_seen():
    """12 cm in camera frames: under the map's own bound for a kerb (2 sigma), and it names none. The step itself is there. Under 10 cm nothing says
    kerb, neither the map nor this port: a known gap, not a promise."""
    grid = terrain(kerb=0.12)
    assert not (grid["class"][55:80, 70:90] == margin.KERB).any() and ("right", "road") in seen(grid)
    assert ("right", "road") not in seen(terrain(kerb=0.08))
