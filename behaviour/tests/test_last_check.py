"""The one check that every autonomous command passes (world/guard.py; DESIGN §18), each case alone: a wall longer than the eye of a filter, a lane
aslant, a post before the cells' mover, someone who stands ahead, a thing seen for one tick, someone who walks across, a step only the height
grid knows. Measured here by the scene's own numbers, not by the rules' ground. At random: tests/test_anywhere.py."""
import json
import math
import sys
from pathlib import Path

import pytest

pytest.importorskip("yaml")
pytest.importorskip("semantic_world")
ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tools"), str(ROOT / "tests"), str(ROOT)]

from test_guard import BENCH, played, world  # noqa: E402
from test_margin import path  # noqa: E402
from test_road import made  # noqa: E402
from world import ground, live, local, margin, motion  # noqa: E402
from world.shapes import Shape, apart, body as corners, box  # noqa: E402


def with_(**more):
    """S10 with 3 m of pavement, the chair at (45.5, 1) on its way east, and MORE of the scene."""
    def change(s):
        path(3.0)(s)
        s.pop("inject")
        s["chair"].update(at=[45.5, 1.0], **BENCH)
        for k, v in more.items():
            if k == "lane":
                s["net_data"]["lanes"].append(v)
            else:
                s[k] = v
    return change


def thing(x, y, length=0.1, width=0.1, heading=0.0):
    return [{"id": "o1", "x": x, "y": y, "heading": heading, "length": length, "width": width}]


def walker(*path, v=0.0, **more):
    return [{"id": "w1", "kind": "walker", "vclass": "pedestrian", "path": [list(p) for p in path], "script": [{"t": 0, "v": v, "intent": "walk"}], **more}]


def body(x, y, h, length=BENCH["length"], width=BENCH["width"]):
    return corners(x, y, h, length, width)


def least(poses, shape):
    return min(apart(body(*p), shape) for p in poses)


def poses(rec):
    return [(t["chair"]["x"], t["chair"]["y"], t["chair"]["heading"]) for t in rec]


def said(rec):
    return [x for t in rec for x in t["said"]]


# ── 1 ──
def test_a_wall_of_30_m_across_the_way(tmp_path):
    rec, m = played(tmp_path, "S10", with_(occluders=thing(47.02, 1.5, 30.0, 0.10, 90.0)), 0.0)
    assert least(m.m.base.poses, box(46.97, -13.5, 47.07, 16.5)) > 0.0
    assert max(p[0] for p in m.m.base.poses) > 45.6                                              # it did drive


# ── 2 ──
SLANT = {"id": "x_0", "from": [46.0, -1.0], "to": [50.0, 3.0], "width": 1.0, "speed": 8.0}


def test_a_lane_aslant_across_the_pavement(tmp_path):
    rec, m = played(tmp_path, "S10", with_(lane=SLANT), 0.0)
    n = 0.5 / math.sqrt(2)
    strip = [(46.0 + n, -1.0 - n), (50.0 + n, 3.0 - n), (50.0 - n, 3.0 + n), (46.0 - n, -1.0 + n)]
    assert least(m.m.base.poses, strip) > 0.0 and max(p[0] for p in m.m.base.poses) > 45.6
    assert said(rec)                                                                            # and it says that it cannot go on


@pytest.mark.parametrize("change", [
    lambda net: net["lanes"].append({**SLANT, "shape": [[46.0, -1.0], [48.0, 2.0], [50.0, 3.0]]}),
    lambda net: net["lanes"].append({**SLANT, "to": [46.0, -1.0]}),
    lambda net: net["lanes"].append({**SLANT, "width": 0.0}),
    lambda net: net["lanes"].append({**SLANT, "width": float("nan")}),
    lambda net: net["zones"][1].update(polygon=[[40, 3], [84, 3], [60, 9]]),
    lambda net: net["zones"][1].update(rect=[84, 3, 40, 9]),
], ids=["a bend", "no length", "no width", "no number", "a polygon", "inside out"])
def test_a_map_with_a_shape_it_cannot_read_is_refused_when_it_is_loaded(tmp_path, change):
    from world import reader
    sc = reader.read(made(tmp_path, "S10", with_()))
    sc.net = json.loads(json.dumps(sc.net))
    change(sc.net)
    with pytest.raises(ValueError, match="the map"):
        motion.Motion(sc, tmp_path)


# ── 3 ──
def test_the_cells_mover_and_a_post(tmp_path):
    w, _, _ = live.play(made(tmp_path, "S10", with_(occluders=thing(46.97, 1.0))))
    assert least(poses(w.rec), box(46.92, 0.95, 47.02, 1.05)) > 0.0
    assert max(p[0] for p in poses(w.rec)) > 45.6


# ── 4 ──
def test_someone_who_stands_right_ahead_is_waited_for(tmp_path):
    """The world model asks to drive away from them, and the word is critical: it stands, until they have gone."""
    away = {"script": [{"t": 0, "v": 0.0, "intent": "stay"}, {"t": 14, "v": 1.3, "intent": "leave"}]}
    rec, m = played(tmp_path, "S10", with_(actors=walker((46.4, 1.0), (46.4, 2.8), (41.0, 2.8), **away)), 0.0)
    near = [t for t in rec if any("person,critical" in a for a in t["read"])]
    assert len(near) >= 8 and {(t["chair"]["x"], t["chair"]["y"], t["chair"]["heading"]) for t in near} == {(45.5, 1.0, 0.0)}
    assert any(f.startswith("drive_away") for t in near for _, f in t["fired"])                 # it was asked for
    assert not said(rec) and max(p[0] for p in m.m.base.poses) > 47.0                            # no hand-over, no second start


# ── 5 ──
@pytest.mark.parametrize("kind", ["road", "object"])
@pytest.mark.parametrize("tick", [4, 5, 6])
def test_a_thing_seen_for_one_tick_only(tmp_path, monkeypatch, kind, tick):
    real, real_things, at = ground.Ground.refresh, motion.Planned.things, {"k": -1}
    strip = box(47.0, 1.37, 52.0, 1.6)

    def refresh(self):
        real(self)
        at["k"] += 1
        if kind == "road":
            at.setdefault("still", self.bad)
            self.bad = at["still"] + ([Shape("road", strip, 0.05)] if at["k"] == tick else [])
    monkeypatch.setattr(ground.Ground, "refresh", refresh)
    if kind == "object":
        monkeypatch.setattr(motion.Planned, "things", lambda self: real_things(self) + ([strip] if at["k"] == tick else []))
    rec, _ = played(tmp_path, "S10", with_(), 0.0)
    if any("%s,critical" % kind in a for a in rec[tick]["read"]):
        assert said(rec) == [["hand_over", "near_%s_left" % kind]]
        v = [t["chair"]["v"] for t in rec[tick:]]
        assert all(b <= a for a, b in zip(v[1:], v[2:])) and v[-1] == 0.0                         # slower and slower, and it stays there
    else:
        assert tick == 4


# ── 6 ──
@pytest.mark.parametrize("y,heading,v", [(2.0, -90.0, 1.0), (0.0, 90.0, 1.0), (2.6, -90.0, 3.0), (2.0, -60.0, 1.0)])
def test_someone_who_walks_across_before_it(tmp_path, y, heading, v):
    """Only the check: no rule, no plan, no word."""
    w = world(tmp_path, "S10", with_(), 0.0)
    w.read()
    h = math.radians(heading)
    x = 46.4 - (1.0 - y) / math.tan(h)                                                           # they cross the chair's line at 46.4
    p = local.Person("w1", x, y, h, v, 0.65, 0.5, [[] for _ in range(local.HORIZON)], seen=True)
    p.half = (0.3, 0.3)
    b = w.m.base
    n = 0
    for k in range(6):
        now = local.Person("w1", x + v * math.cos(h) * 0.5 * k, y + v * math.sin(h) * 0.5 * k, h, v, 0.65, 0.5, p.soft, seen=True)
        now.half = p.half
        w.m._meet([now])
        w.m.send("follow", [(45.5, 1.0), (50.0, 1.0)], 1.2, 0.6)
        b.settle()
        w.m._sync()
        for i, pose in enumerate(b.poses[n + 1:], 1):
            there = body(now.x + v * math.cos(h) * 0.1 * i, now.y + v * math.sin(h) * 0.1 * i, h, 0.6, 0.6)
            moves = pose != b.poses[n + i - 1]
            assert not moves or apart(body(*pose), there) > 0.0, (k, i, pose)
        n = len(b.poses) - 1


# ── 7 ──
def grids(m, high, post=None):
    """What the semantic world's own TerrainMemory publishes of ground HIGH(x, y) cm, seen from the chair M has: a function of the tick."""
    np = pytest.importorskip("numpy")
    from semantic_world import terrain as tm
    n, res, mem = 90, 0.10, tm.TerrainMemory(p=tm.Params(size=90))
    o = -0.5 * n * res + 0.5 * res
    gy = (o + np.arange(n) * res)[:, None] * np.ones((1, n))
    gx = gy.T

    def grid(k):
        x, y, h = m.x, m.y, m.heading or 0.0
        mx, my = x + gx * math.cos(h) - gy * math.sin(h), y + gx * math.sin(h) + gy * math.cos(h)
        there = np.zeros((n, n), bool) if post is None else (abs(mx - post[0]) < 0.11) & (abs(my - post[1]) < 0.11)
        hidden = np.zeros((n, n), bool)
        for cx, cy in ((0.36, 0.28), (0.36, -0.28), (0.05, 0.24), (0.05, -0.24)) if post else ():        # the cameras (terrain.Rig) see no ground through it
            px, py = (post[0] - x) * math.cos(h) + (post[1] - y) * math.sin(h), (post[1] - y) * math.cos(h) - (post[0] - x) * math.sin(h)
            d = math.hypot(px - cx, py - cy)
            along, off = ((gx - cx) * (px - cx) + (gy - cy) * (py - cy)) / d, ((gx - cx) * (py - cy) - (gy - cy) * (px - cx)) / d
            hidden |= (along > d) & (abs(off) < 0.25 * along / d) & ~there
        f = {"observed": np.where(hidden, 255, 0), "class": np.where(there, 6, 1), "class_conf": np.full((n, n), 255), "height_band": np.where(there, 2 | 4, 1),
             "elevation": high(mx, my), "sigma_z": np.full((n, n), 2), "res": res, "ox": o, "oy": o}
        for i in range(3 if k == 0 else 1):
            mem.update(f, (x, y, h), 0.5 * k + 0.1 * i)
        return mem.publish((x, y, h))
    return grid


@pytest.mark.parametrize("what", ["step", "post"])
def test_what_only_the_height_grid_knows(tmp_path, what):
    """A step of 0.12 m down across drawn pavement at 47.5, or a post there that no map has."""
    import numpy as np
    m = []

    def remote(sc):
        (tmp_path / "wd").mkdir()
        from test_guard import drive
        from world import base
        m.append(motion.Motion(sc, tmp_path / "wd", base=base.DriveBase(45.5, 1.0, sc.dt, drive(), 0.0)))
        m[0].m.base.terrain = grids(m[0].m, lambda x, y: np.where((x > 47.5) & (what == "step"), -12, 0), (47.5, 1.0) if what == "post" else None)
        return m[0]
    w, _, _ = live.play(made(tmp_path, "S10", with_()), remote=remote)
    shape = box(47.5, 0.0, 55.0, 3.0) if what == "step" else box(47.45, 0.95, 47.55, 1.05)
    ps = m[0].m.base.poses
    assert least(ps, shape) > 0.0 and max(p[0] for p in ps) > 45.6
    kind = "road" if what == "step" else "object"
    assert any(",%s," % kind in a and not a.endswith("ok)") for t in w.rec for a in t["read"])      # the words know it too
    if what == "step":
        assert said(w.rec)


# ── steps: 20 mm by itself, up or down ──
def stepped(link=None, ends=False):
    """The pavement in two at x 48, LINK {kind, height} between them, or none; ENDS: the map ends there."""
    def change(s):
        with_()(s)
        net = s["net_data"]
        net["zones"] = [{"id": "sw_s", "kind": "sidewalk", "highest_step": 0.02, "rect": [40, 0, 48, 3]}] + ([] if ends else [{"id": "sw_e", "kind": "sidewalk", "highest_step": 0.02, "rect": [48, 0, 84, 3]}]) + net["zones"][1:]
        net["links"] += [dict(link, a="sw_s", b="sw_e")] if link else []
        if ends:
            s["person"] = [{"t": 0, "atom": "goal_reach(c47_0)"}]
    return change


def over(tmp_path, change, metres, kerbs=()):
    """Played by the image, with a height grid of the step, METRES up at x 48, and KERBS that something sees, on a base with a delay. → (how far its front came, what it said, the motion side)."""
    import numpy as np
    m = []

    def remote(sc):
        (tmp_path / "wd").mkdir()
        from test_guard import drive
        from world import base
        m.append(motion.Motion(sc, tmp_path / "wd", base=base.DriveBase(45.5, 1.0, sc.dt, drive(), 0.0)))
        m[0].m.base.terrain = grids(m[0].m, lambda x, y: np.where(x > 48.0, round(100 * metres), 0))
        m[0].m.base.kerbs = lambda k: kerbs
        return m[0]
    w, _, _ = live.play(made(tmp_path, "S10", change), remote=remote)
    return max(p[0] for q in m[0].m.base.poses for p in body(*q)), said(w.rec), m[0]


@pytest.mark.parametrize("up", [1, -1])
@pytest.mark.parametrize("height,takes", [(0.015, True), (0.025, False), (0.060, False), (0.120, False)])
def test_a_step_that_is_drawn_is_an_edge_from_20_mm_on(tmp_path, height, takes, up):
    front, words, m = over(tmp_path, stepped({"kind": "join", "height": up * height}), up * height)
    assert front > 49.0 and not words if takes else 46.5 < front < 48.0 and words == [["hand_over", "road"]]
    if not takes:                                                # and the last check alone, whatever leads there
        assert guard_says(m, 48.0) == ("road", "step")


@pytest.mark.parametrize("height,takes", [(0.015, True), (0.025, True), (0.060, True), (0.120, False)])
def test_a_step_that_is_not_drawn_is_seen_from_100_mm_on(tmp_path, height, takes):
    """KNOWN GAP: 25 and 60 mm are too high, the drawn map claims that there is no such step, wrongly, and the grid cannot tell them. The chair drives over them."""
    front, words, _ = over(tmp_path, with_(), height)
    assert front > 49.0 and not words if takes else 46.5 < front < 48.0 and words


@pytest.mark.parametrize("name,link", [("a kerb with no height", {"kind": "curb"}), ("a join whose height nobody knows", {"kind": "join", "height": None}), ("no link", None)])
def test_a_step_of_unknown_height_is_too_high(tmp_path, name, link):
    front, words, _ = over(tmp_path, stepped(link), 0.0)
    assert front < 48.0 and words


@pytest.mark.parametrize("height,takes", [(None, False), (0.015, True), (0.060, False), (-0.060, False)])
def test_a_kerb_that_something_sees_blocks_unless_it_says_that_it_is_low(tmp_path, height, takes):
    """No map draws it, and the height grid cannot tell it. Slanting, so that the last check has it as it lies."""
    line = (47.5, -0.5), (48.5, 3.5)
    front, words, m = over(tmp_path, with_(), height or 0.060, [line + (height,)])
    if takes:
        assert front > 49.0 and not words
    else:
        assert least(m.m.base.poses, line) > 0.0 and front > 46.0 and words
        assert (why := m.m._refusal("follow", [(45.5, 1.0), (52.0, 1.0)], 1.2, 5.0)) and (why.kind, why.name) == ("road", "kerb")


def test_a_low_kerb_that_is_seen_does_not_lift_what_the_map_says(tmp_path):
    front, _, _ = over(tmp_path, stepped({"kind": "curb"}), 0.0, [((48.0, 0.0), (48.0, 3.0), 0.015)])
    assert front < 48.0


def test_where_neither_the_map_nor_the_grid_knows_it_does_not_drive(tmp_path):
    """The map ends at 48, and the grid sees level floor beyond, for it cannot tell 60 mm."""
    front, _, m = over(tmp_path, stepped(ends=True), 0.060)
    assert front < 48.0 and guard_says(m, 48.5) == ("road", "map")


def guard_says(m, x):
    from world import guard, swept
    return tuple(guard.refuses(swept.between([(46.0, 1.0, 0.0), (x, 1.0, 0.0)]), m.ground.outline, m.ground.bad)[:2])


@pytest.mark.parametrize("claim,takes", [(0.02, True), (0.0, True), (0.021, False), (None, False)])
def test_a_pavement_is_driven_only_where_the_map_says_that_it_is_flat_enough(tmp_path, claim, takes):
    """Drawn, level, joined, and seen by the grid as floor: without the claim it is ground nobody knows, and there is no default."""
    def change(s):
        stepped({"kind": "join"})(s)
        z = next(z for z in s["net_data"]["zones"] if z["id"] == "sw_e")
        z.pop("highest_step")
        if claim is not None:
            z["highest_step"] = claim
    front, words, m = over(tmp_path, change, 0.0)
    assert front > 49.0 and not words if takes else front < 48.0 and words == [["hand_over", "unknown"]] and guard_says(m, 48.5) == ("road", "map")


def test_every_net_of_ours_makes_the_claim():
    import yaml
    nets = [yaml.safe_load(p.read_text()) for p in sorted((ROOT / "scenes" / "nets").glob("*.yaml"))]
    walks = [z for n in nets for z in n.get("zones") or () if z["kind"] in ground.WALK]
    assert len(walks) == 21 and all(z["highest_step"] <= margin.STEP_ALONE for z in walks)


def test_the_owners_numbers():
    assert (margin.STEP_ALONE, margin.STEP_RIDER) == (0.020, 0.040)


# ── how well it knows its place ──
def driven(tmp_path, change, fix, degrees=0.0, high=None):
    """Played by the image; FIX(k, motion side) → base.Fix. HIGH(k) → (epoch, ground's height) for the height grid's memory. → (the records, the motion side)."""
    from world import base
    m, mem = [], {}

    def remote(sc):
        (tmp_path / "wd").mkdir()
        from test_guard import drive
        b = base.DriveBase(float(sc.chair["x"]), float(sc.chair["y"]), sc.dt, drive(), math.radians(degrees))
        m.append(motion.Motion(sc, tmp_path / "wd", base=b))
        b.fix = lambda k: fix(k, m[0])
        if high:
            def terrain(k):
                epoch, ground_ = high(k)
                if epoch not in mem:
                    mem[epoch] = grids(m[0].m, ground_)
                return {**mem[epoch](0 if k == 0 else k), "epoch": epoch}
            b.terrain = terrain
        return m[0]
    w, _, _ = live.play(made(tmp_path, "S10", change), remote=remote)
    return w.rec, m[0]


def way(m):
    ps = m.m.base.poses
    return sum(math.dist(p[:2], q[:2]) for p, q in zip(ps, ps[1:]))


def far(s):
    with_()(s)
    s.update(ticks=110, person=[{"t": 0, "atom": "goal_reach(c80_1)"}])


def test_a_place_known_worse_and_worse_slows_it_and_stops_it_before_the_edge(tmp_path):
    """5 cm more in every metre driven: wherever in that it really is, it is on the pavement."""
    from world import base
    bound = []

    def fix(k, m):
        bound.append((0.05 * way(m), m.ground.room(m.m.x, m.m.y, m.m.heading or 0.0)))
        return base.Fix("weak", bound[-1][0], 0)
    rec, m = driven(tmp_path, far, fix)
    assert all(b < room for b, room in bound) and bound[-1][0] > 0.3
    words = [w for w in ("close", "too_close", "critical") if any("road,%s)" % w in a for t in rec for a in t["read"])]
    assert words == ["close", "too_close", "critical"] and said(rec)[0][0] == "hand_over" and "near_road" in said(rec)[0][1]
    assert rec[-1]["chair"]["v"] == 0.0 and rec[-1]["chair"]["x"] < 75.0
    assert max(t["chair"]["v"] for t in rec) > 1.0 and any(t["command"] == "slow" for t in rec)


def test_lost_in_the_middle_of_a_turn_it_stops_at_once_and_says_why(tmp_path):
    """The goal is behind it. Lost for two ticks only: it stays with the person."""
    from world import base
    at = {}

    def fix(k, m):
        ps = m.m.base.poses
        if "k" not in at and abs(ps[-1][2] - ps[0][2]) > 0.8:
            at.update(k=k, turned=ps[-1][2])
        return base.Fix("lost" if "k" in at and k < at["k"] + 2 else "good", 0.0, 0)

    def change(s):
        with_()(s)
        s["chair"].update(at=[60.5, 1.5])
        s.update(ticks=30, person=[{"t": 0, "atom": "goal_reach(c50_1)"}])
    rec, m = driven(tmp_path, change, fix)
    assert abs(m.m.base.poses[-1][2] - at["turned"]) < 0.6                   # its turning and the delay, 0.7 rad/s braked: less than half of what was left
    t = rec[at["k"]]
    assert (t["command"], t["by"], t["rule"]) == ("hold", "last check", "pose lost")
    assert said(rec) == [["hand_over", "lost"]] and len({q["chair"]["heading"] for q in rec[at["k"] + 4:]}) == 1


def test_lost_it_takes_no_start(tmp_path):
    from world import base
    rec, m = driven(tmp_path, with_(), lambda k, m: base.Fix("lost", 0.0, 0))
    assert said(rec) == [["refuse_start", "lost"]] and len(set(m.m.base.poses)) == 1


def test_a_place_found_anew_empties_the_grid(tmp_path):
    """Epoch 0's memory has a step of 0.12 m at x 52 that is not there; from tick 8 the place is another one. While the sensors still give the old memory, and
    when they give a new one, the old step counts for nothing, and one at 56 that the new memory has does."""
    import numpy as np
    from world import base
    fake, true = (lambda x, y: np.where(x > 52.0, -12, 0)), (lambda x, y: np.where(x > 56.0, -12, 0))

    def run(name, change_at, new_at):
        (tmp_path / name).mkdir()
        rec, m = driven(tmp_path / name, far, lambda k, m: base.Fix("good", 0.0, int(k >= change_at)), high=lambda k: (1, true) if k >= new_at else (0, fake))
        return max(p[0] for q in m.m.base.poses for p in body(*q)), said(rec)
    front, words = run("never", 99, 99)
    assert 50.0 < front < 52.0 and words                                     # the memory it has counts
    front, words = run("anew", 8, 10)
    assert 53.0 < front < 56.0 and words


def test_how_far_an_edge_may_be_off_is_taken_before_a_far_one_is_left_out():
    """1.1 m clear, and up to 0.95 m off."""
    got = margin.gaps([(0.0, 0.0, 0.0)], lambda x, y, h: body(x, y, h), [Shape("person", box(-0.3, 0.32 + 1.1, 0.3, 2.0), 0.95)])
    assert got["left", "person"] == pytest.approx(0.15) and margin.Margins().read(got)["left", "person"] == "critical"


def test_nothing_else_moves_the_chair():
    """In world/motion.py the base is told to move, and the cell mover moves, in `send` alone; besides it, a person's stick and the look ahead, which goes back."""
    import ast
    found = set()
    for cls in [n for n in ast.parse((ROOT / "world" / "motion.py").read_text()).body if isinstance(n, ast.ClassDef)]:
        for f in [n for n in cls.body if isinstance(n, ast.FunctionDef)]:
            for c in [n for n in ast.walk(f) if isinstance(n, ast.Call)]:
                name = ast.unparse(c.func)
                if name.split(".")[-1] in ("follow", "turn", "away", "move") or name.startswith("getattr(") or name == "getattr" and "base" in ast.unparse(c.args[0]):
                    found.add((cls.name, f.name))
    assert found == {("Mover", "send"), ("Mover", "_way"), ("Planned", "send"), ("Planned", "_stick")}
