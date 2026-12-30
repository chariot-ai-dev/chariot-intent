"""The last check on every mover, at random (world/guard.py): walls up to 30 m, posts, lanes aslant, people who stand ahead or walk across, a thing or a
road seen for one tick only, steps that only the height grid knows. The commands come by the chair's own way in (world/chair.py), the fold's own
answers with them, and the words are answered as the rules answer them. Measured by this file's own geometry on what was drawn, not on what the rules
have read; people walk straight on and never give way.

    python tests/test_anywhere.py N [FIRST [KIND [MOVER]]]      N random cases from seed FIRST; what came of them, by kind"""
import math
import random
import sys
import tempfile
from pathlib import Path

import pytest

pytest.importorskip("yaml")
np = pytest.importorskip("numpy")
pytest.importorskip("semantic_world")
ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tools"), str(ROOT / "tests"), str(ROOT)]

from test_guard import BENCH, drive  # noqa: E402
from test_margin import path  # noqa: E402
from test_road import made  # noqa: E402
from world import base, chair, motion, reader  # noqa: E402

KINDS = ("wall", "post", "slant", "stands", "crosses", "blink", "step")
LOW = ("drawn", "kerb", "pose", "unclaimed")                                            # besides, by name: a step of 5 to 120 mm that only the map draws, or that is only seen as a kerb, there also with no height;
                                                                   # and a place it knows worse by 2 to 10 cm a metre driven, and at times not at all
WRONG = "wrong"                                                    # a step of 21 to 99 mm that nothing shows, on a map that claims there is none: the known gap, counted apart
MOVERS = ("drive", "drive", "fake", "plant", "cells")              # half of them the one with a delay and an axle, as the bench has it
TICKS = 36


# ── measured by itself ──
def body(x, y, h, length=BENCH["length"], width=BENCH["width"]):
    c, s, p, q = math.cos(h), math.sin(h), length / 2, width / 2
    return np.array([(x + a * c - b * s, y + a * s + b * c) for a, b in ((p, q), (-p, q), (-p, -q), (p, -q))])


def _to(points, poly):
    """The least distance of POINTS to the convex POLY; 0.0 for one inside it."""
    a, b = poly, np.roll(poly, -1, axis=0)
    d = b - a
    at = points[:, None, :] - a[None]
    t = np.clip((at * d).sum(-1) / (d * d).sum(-1), 0.0, 1.0)
    side = d[:, 0] * at[..., 1] - d[:, 1] * at[..., 0]
    inside = (side > 0).all(-1) | (side < 0).all(-1)
    return 0.0 if inside.any() else float(np.hypot(*np.moveaxis(at - t[..., None] * d, -1, 0)).min())


def gap(one, other):
    """Metres between two convex polygons, a point every 2 cm of the first one's edge."""
    ends = np.roll(one, -1, axis=0)
    pts = np.concatenate([p + (q - p) * np.linspace(0.0, 1.0, max(2, math.ceil(np.hypot(*(q - p)) / 0.02)))[:, None] for p, q in zip(one, ends)])
    return min(_to(pts, other), _to(other, one))


def quad(cx, cy, h, length, width):
    return body(cx, cy, h, length, width)


# ── what is there ──
def learn(ground, rect):
    """The map has one road more, in this tick."""
    from world.shapes import Shape, box
    ground.bad = ground.bad + [Shape("road", box(*rect), 0.05, "map")]


def terrain(m, high):
    """The published grid of ground HIGH(x, y) cm as the semantic world's TerrainMemory has it, seen from where M is: a function of the tick."""
    from semantic_world import terrain as tm
    n, res, mem = 90, 0.10, tm.TerrainMemory(p=tm.Params(size=90))
    o = -0.5 * n * res + 0.5 * res
    gy = (o + np.arange(n) * res)[:, None] * np.ones((1, n))
    gx = gy.T

    def grid(k):
        x, y, h = m.x, m.y, m.heading or 0.0
        f = {"observed": np.zeros((n, n), int), "class": np.ones((n, n), int), "class_conf": np.full((n, n), 255), "height_band": np.ones((n, n), int),
             "elevation": high(x + gx * math.cos(h) - gy * math.sin(h), y + gx * math.sin(h) + gy * math.cos(h)), "sigma_z": np.full((n, n), 2), "res": res, "ox": o, "oy": o}
        for i in range(3 if k == 0 else 1):
            mem.update(f, (x, y, h), 0.5 * k + 0.1 * i)
        return mem.publish((x, y, h))
    return grid


def draw(r, kind):
    """→ (the pavement's width, the chair's x, y, heading, where to: +1 or -1, the scene's change, [what must not be touched, as polygons], the height)."""
    w, to = r.uniform(1.5, 3.0) if r.random() < 0.3 else r.uniform(3.0, 7.0), r.choice([1, -1])
    x, y = 62.0 - to * r.uniform(4.0, 10.0), r.uniform(0.5, w - 0.5)
    h = (0.0 if to > 0 else math.pi) + (r.uniform(-0.2, 0.2) if r.random() < 0.7 else r.uniform(-math.pi, math.pi))
    more, still, high, ahead = {}, [], None, r.uniform(0.7, 6.0)
    if kind in ("stands", "crosses") and r.random() < 0.6:         # right before it, as it sets off
        w, h, ahead = max(w, 2.0), (0.0 if to > 0 else math.pi) + r.uniform(-0.1, 0.1), BENCH["length"] / 2 + 0.3 + r.uniform(0.06, 0.9)
    cx = x + to * ahead
    if kind in ("wall", "post"):
        at = []
        for i in range(1 if kind == "wall" else r.choice([1, 1, 2, 3])):
            if kind == "wall":
                a, long, wide = r.choice([math.pi / 2, r.uniform(0.0, math.pi)]), r.uniform(2.0, 30.0), r.uniform(0.05, 0.4)
                off = r.uniform(-long / 2, long / 2)
                o = cx + off * math.cos(a), y + r.uniform(-0.5, 0.5) + off * math.sin(a)
            else:
                a, long, wide = r.uniform(0.0, math.pi), r.uniform(0.05, 0.3), r.uniform(0.05, 0.3)
                o = cx + r.uniform(-0.5, 2.0) * i, y + r.uniform(-0.6, 0.6)
            at.append({"id": "o%d" % i, "x": o[0], "y": o[1], "heading": math.degrees(a), "length": long, "width": wide})
            still.append(quad(o[0], o[1], a, long, wide))
        more["occluders"] = at
    elif kind == "slant":
        a, wide = r.uniform(0.15, math.pi - 0.15), r.uniform(0.5, 3.0)
        ends = [(cx - 12.0 * math.cos(a), y - 12.0 * math.sin(a)), (cx + 12.0 * math.cos(a), y + 12.0 * math.sin(a))][::r.choice([1, -1])]
        more["lane"] = {"id": "x_0", "from": list(ends[0]), "to": list(ends[1]), "width": wide, "speed": 8.0}
        still.append(quad(cx, y, a, 24.0, wide))
    elif kind == "stands":
        more["actors"] = [walker("p%d" % i, [(cx + r.uniform(0.65, 1.5) * i, min(w - 0.1, max(0.1, y + r.uniform(-0.7, 0.7))))], 0.0, r) for i in range(r.choice([1, 1, 2]))]
    elif kind == "crosses":
        up, v = r.choice([1, -1]), r.uniform(0.4, 2.5)
        ends, on = [(cx + r.uniform(-0.6, 0.6), 0.1), (cx + r.uniform(-0.6, 0.6), w - 0.1)][::up], ahead / 1.2 + 1.0       # s: about when the chair comes there …
        more["actors"] = [walker("p0", ends, v, r, wait=max(0, round((on - abs(ends[0][1] - y) / v + r.uniform(-1.5, 1.0)) / 0.5)))]         # … and they too
    elif kind == "kerb":
        a, d = r.uniform(-1.2, 1.2), r.choice([None, r.uniform(-0.020, 0.020), r.choice([-1, 1]) * r.uniform(0.021, 0.120)])
        nx, ny = to * math.cos(a), math.sin(a)
        more["kerb"] = (cx - 20.0 * ny, y + 20.0 * nx), (cx + 20.0 * ny, y - 20.0 * nx), d
        if d is None or abs(d) > 0.020:
            still.append(quad(cx + 20.0 * nx, y + 20.0 * ny, math.atan2(ny, nx), 40.0, 40.0))
    elif kind in ("unclaimed", WRONG):                             # the map does not say how flat the rest of the pavement is, or says it wrongly
        cx = x + to * max(ahead, 0.7)
        still.append(np.array([(cx, 0.0), (cx + to * 25.0, 0.0), (cx + to * 25.0, w), (cx, w)][::to]))
        more["split"] = cx, 0.0
    elif kind == "drawn":
        cx, d = x + to * max(ahead, 0.7), r.choice([-1, 1]) * r.choice([r.uniform(0.005, 0.020), r.uniform(0.021, 0.120)])
        more["split"] = cx, d
        if abs(d) > 0.020:
            still.append(np.array([(cx, 0.0), (cx + to * 25.0, 0.0), (cx + to * 25.0, w), (cx, w)][::to]))
    elif kind == "step":
        a, d = r.choice([0.0, 0.0, math.pi / 2, r.uniform(-1.2, 1.2)]), r.choice([-1, 1]) * r.uniform(12.0, 20.0)
        nx, ny = (to * math.cos(a), math.sin(a)) if a != math.pi / 2 else (0.0, r.choice([1, -1]))
        px, py = (cx, y) if a != math.pi / 2 else (x, y + ny * r.uniform(0.36, 0.9))
        still.append(quad(px + 20.0 * nx, py + 20.0 * ny, math.atan2(ny, nx), 40.0, 80.0))

        def high_at(gx, gy):
            return np.where((gx - px) * nx + (gy - py) * ny > 0.0, round(d), 0)
        high = high_at
    return w, x, y, h, to, more, still, high


def walker(name, way, v, r, wait=0):
    return {"id": name, "kind": "walker", "vclass": "pedestrian", "path": [list(p) for p in way], "script": [{"t": 0, "v": 0.0 if wait else v, "intent": "walk"}] + ([{"t": wait, "v": v, "intent": "walk"}] if wait else [])}


def flash(r, m):
    """A thing or a road that is there for one tick, just beyond where the chair stands if it is told to stop now: the least it can do."""
    ends = m.base.foresee("hold")[0][0] if hasattr(m, "base") else [(m.x, m.y, m.heading or 0.0)]
    x, y, h = ends[-1]
    away = r.uniform(0.02, 0.4)
    if r.random() < 0.5:                                          # beside it, along its way
        side, long = r.choice([1, -1]), r.uniform(0.2, 4.0)
        a, b, size = r.uniform(-0.5, 0.5) + long / 2, side * (BENCH["width"] / 2 + away + 0.1), (long, 0.2)
    else:
        a, b, size = BENCH["length"] / 2 + away + 0.1, r.uniform(-0.3, 0.3), (0.2, r.uniform(0.1, 3.0))
    return quad(x + a * math.cos(h) - b * math.sin(h), y + a * math.sin(h) + b * math.cos(h), h, *size), ends


class Rules:
    """What the four members say, as their rules have it: on and off, the words' answers, the fold's drive_away, and any word of the road's planner."""

    def __init__(self, r):
        self.r, self.on, self.say, self.ended = r, False, "accel", None

    def speak(self, c):
        """→ what it handed over for, or None."""
        r, f, over = self.r, c.facts, None
        near = [a[len("margin("):-1].split(",") for a in sorted(f) if a.startswith("margin(") and not a.endswith("ok)")]
        end = next((a[len("leg_end("):-1] for a in f if a.startswith("leg_end(")), None)
        if self.on and end:
            over = end
            c.command("wc", "hand_over[C=%s]" % end.upper())
        elif self.on and "stands" in f:
            for side, kind, word in near:
                if word == "critical" and kind != "person" and not over:
                    over = "near_%s" % kind
                    c.command("wc", "hand_over_%s[S=%s]" % (kind, side.upper()))
        if over:
            self.on = False
        elif not self.on and "may_start" in f and (self.ended is None or r.random() < 0.1):
            self.on, self.ended = True, 0
            c.command("wc", "start[D=D0]")
        for side, kind, word in near:
            c.command("nav", "%s[S=%s,K=%s]" % ({"close": "slow_near", "too_close": "creep", "critical": "wait_near"}[word], side.upper(), kind.upper()))
        if r.random() < 0.2:
            self.say = r.choice(["accel", "accel", "accel", "keep_limit", "yield_zone", "inch_hidden", None])
        if self.say:
            c.command("planner", self.say)
        if c.world.r["fold"].get("resp_unst") == "drive_away" or r.random() < 0.02:
            if c.world.r["fold"].get("resp_unst") != "drive_away":
                c.world.r["fold"].update(resp_unst="drive_away", drive_away_sector=r.randrange(8))
            c.command("responder", "drive_away[S=%d]" % (c.world.r["fold"].get("drive_away_sector") or 0))
        return over


def case(seed, kind=None, mover=None):
    """→ {kind, mover, metres: driven, met: it came within 1.5 m of what is there, bad: [what went wrong]}, or None: a start that is not free."""
    r = random.Random(seed)
    kind, mover = kind or KINDS[seed % len(KINDS)], mover or r.choice(MOVERS)
    w, x, y, h, to, more, still, high = draw(r, kind)
    delay = r.choice([0.0, 0.1, 0.1, 0.2, 0.3])
    roads = [np.array(p, float) for p in ([(30, -9), (90, -9), (90, 0), (30, 0)], [(30, w), (90, w), (90, w + 9), (30, w + 9)])]
    here = body(x, y, h)
    if min(gap(here, p) for p in roads + still) <= 0.05 or any(gap(here, quad(*a["path"][0], 0.0, 0.6, 0.6)) <= 0.05 for a in more.get("actors", ())):
        return None

    def change(s):
        path(w)(s)
        s.pop("inject")
        s["chair"].update(at=[x, y], **BENCH)
        s.update(ticks=TICKS + 1, person=[{"t": 0, "atom": "goal_reach(c%d_%d)" % (int(x + to * r.uniform(9.0, 16.0)), r.randrange(int(w)))}])
        for key, v in more.items():
            if key == "lane":
                s["net_data"]["lanes"].append(v)
            elif key == "kerb":
                continue
            elif key == "split":
                z = s["net_data"]["zones"][0]
                s["net_data"]["zones"][:1] = [{**z, "rect": [40, 0, v[0], w]}, {**z, "id": "sw_e", "rect": [v[0], 0, 84, w]}]
                if kind == "unclaimed":
                    del s["net_data"]["zones"][to > 0]["highest_step"]
                s["net_data"]["links"].append({"kind": "join", "a": "sw_s", "b": "sw_e", "height": v[1]})
            else:
                s[key] = v
    out = {"kind": kind, "mover": mover, "metres": 0.0, "met": False, "late": False, "bad": []}
    with tempfile.TemporaryDirectory() as t:
        sc, wd = reader.read(made(Path(t), "S10", change)), Path(t) / "wd"
        wd.mkdir()
        b = {"drive": lambda: base.DriveBase(x, y, sc.dt, drive(delay, 0.05), h), "fake": lambda: base.FakeBase(x, y, sc.dt), "plant": lambda: base.PlantBase(x, y, sc.dt), "cells": lambda: None}[mover]()
        if b:
            b.heading = h
        mo = motion.Motion(sc, wd, base=b)
        m, k0, seen = mo.m, r.randrange(2, 14), {}
        m.heading = h
        if high:
            (b or m).terrain = terrain(m, high)
        if kind == "kerb":
            (b or m).kerbs = lambda k: [more["kerb"]]
        worse, gone = r.uniform(0.02, 0.10), r.choice([99, r.randrange(3, 20)])
        if kind == "pose":
            where = lambda k: base.Fix("lost" if gone <= k < gone + 3 else "weak", worse * out["metres"], 0)  # noqa: E731
            setattr(b or m, "fix" if b else "place_known", where)
        if kind == "blink":
            real, things, asphalt = mo.ground.refresh, m.things, r.random() < 0.5

            def refresh():
                real()
                mo.ground.bad = seen.setdefault("map", mo.ground.bad) if mo.ground.bad is not seen.get("with") else seen["map"]
                if mo.k == k0:
                    shape, ends = flash(r, m)
                    if min(gap(body(*p), shape) for p in ends) > 0.01:
                        seen["shape"] = shape
                        if asphalt:
                            lo, hi = shape.min(axis=0), shape.max(axis=0)
                            seen["shape"] = np.array([(lo[0], lo[1]), (hi[0], lo[1]), (hi[0], hi[1]), (lo[0], hi[1])])
                            if min(gap(body(*p), seen["shape"]) for p in ends) <= 0.01:
                                del seen["shape"]
                                return
                            learn(mo.ground, (lo[0], lo[1], hi[0], hi[1]))
                            seen["with"] = mo.ground.bad
            mo.ground.refresh = refresh
            if not asphalt:
                m.things = lambda: things() + ([[tuple(p) for p in seen["shape"]]] if mo.k == k0 and "shape" in seen else [])
        c, rules = chair.Chair(sc, world=mo), Rules(r)
        late = set()                                               # who sets off so near that it cannot stop any more when it first sees them walk; until it stands, clear of them
        fast, due = 0.0, None
        held = None                                          # a road or thing was critical and nothing handed over yet; the speed when critical was read, and whether it stood
        for k in range(TICKS):
            critical = [a for a in c.facts if a.startswith("margin(") and a.endswith("critical)")]
            on, was, n = rules.on, pose(m), len(b.poses) if mover == "drive" else 0
            said = rules.speak(c)
            if said:
                due = None
            if on and not said and due is None and any("person" not in a for a in critical):
                due = k
            late = {n for n in late if not m.stands() or gap(body(*was), quad(*place(sc, n, k), 0.0, 0.6, 0.6)) <= 0.0}
            late |= {name for name in sc.states[k]["bodies"] if surprised(sc, m, name, k)}
            excused = late | {name for name in sc.states[k]["bodies"] if k and sets_off(sc, name, k)}
            c.step()
            way = b.poses[n - 1:] if mover == "drive" else [was, pose(m)]
            steps = 10 if mover != "drive" else 1
            sum_before = out["metres"]
            pts = [tuple(p + (q - p) * i / steps for p, q in zip(u, near(u, v))) for u, v in zip(way, way[1:]) for i in range(1, steps + 1)]
            out["metres"] += sum(math.dist(p[:2], q[:2]) for p, q in zip(way, way[1:]))
            for i, p in enumerate(pts):
                q = pts[i - 1] if i else was
                if math.dist(p[:2], q[:2]) < 5e-4 and abs(math.remainder(p[2] - q[2], 2 * math.pi)) < 5e-4:          # it stands; who walks into it then is not its doing
                    continue
                me, part = body(*p), (i + 1) / len(pts)
                for what, shape in [("road", s) for s in roads] + [(kind, s) for s in still] + ([(kind, seen["shape"])] if k == k0 and "shape" in seen else []) + \
                        [("person", quad(*f, 0.0, 0.6, 0.6)) for f in folk(sc, k, part, excused)]:
                    if out["met"] and np.hypot(*(shape.mean(axis=0) - me.mean(axis=0))) > 40.0:
                        continue
                    d = gap(me, shape)
                    out["met"] |= what != "road" and d < 1.5
                    if d <= (worse * sum_before if kind == "pose" else 0.0):
                        out["bad"].append("touches %s" % what)
                out["late"] |= any(gap(me, quad(*place(sc, n, k + part), 0.0, 0.6, 0.6)) <= 0.0 for n in excused)
            if kind == "pose" and gone <= k < gone + 3 and on and (m.v > fast + 1e-3 or m.v > 0.0 and k > gone + 1 + delay and m.v > fast - 0.2):       # at rest, or braking: some bases take several decisions
                out["bad"].append("moves on when lost")
            fast = m.v
            faster = m.v > held[0] + 1e-3 if held is not None else False
            if critical and held is not None and (faster or held[1] and math.dist(was[:2], pose(m)[:2]) > 1e-3):
                out["bad"].append("moves on critical")                # told in the tick before too, so that the command on its way was a hold
            if due is not None and k > due and (faster or k - due >= 8):
                out["bad"].append("forgot critical")
            held = (m.v, m.stands()) if critical or due is not None else None
        if kind == WRONG:
            out["over"], out["bad"] = "touches wrong" in out["bad"], [w for w in out["bad"] if w != "touches wrong"]
        out["bad"] = sorted(set(out["bad"]))
    return out


def pose(m):
    return m.x, m.y, m.heading or 0.0


def near(u, v):
    """V with its heading within half a turn of U's."""
    return v[0], v[1], u[2] + math.remainder(v[2] - u[2], 2 * math.pi)


def place(sc, name, when):
    """Where NAME is at tick WHEN, which need not be a whole one."""
    a, b = (sc.states[min(i, len(sc.states) - 1)]["bodies"][name] for i in (int(when), int(when) + 1))
    return a["x"] + (b["x"] - a["x"]) * (when % 1), a["y"] + (b["y"] - a["y"]) * (when % 1)


def folk(sc, k, part, but):
    return [place(sc, name, k + part) for name, p in sc.states[k]["bodies"].items() if not p.get("static") and name not in but]


def sets_off(sc, name, k):
    """They stood until tick K and walk after it: only at the next tick can this be seen."""
    return not sc.states[k]["bodies"][name].get("static") and place(sc, name, k + 1) != place(sc, name, k) and (k == 0 or place(sc, name, k) == place(sc, name, k - 1))


def surprised(sc, m, name, k):
    """They set off in the last tick, and even a stop from now on touches them."""
    if k < 2 or not sets_off(sc, name, k - 1):
        return False
    way = m.base.foresee("hold")[0][0] if hasattr(m, "base") else [pose(m)]
    ends = getattr(way, "ends", [0.05 * i for i in range(len(way))])
    return any(gap(body(*p), quad(*place(sc, name, k + at / sc.dt), 0.0, 0.6, 0.6)) <= 0.0 for p, at in zip(way, ends))


@pytest.mark.parametrize("kind", KINDS + LOW)
def test_whatever_is_there_no_mover_touches_it_and_critical_is_kept(kind):
    got = [(n, c) for n, c in ((n, case(n, kind)) for n in range(8)) if c]
    assert not [(n, c) for n, c in got if c["bad"]] and len(got) >= 4 and (sum(c["met"] for _, c in got) >= 2 or kind == "pose")       # there is nothing but the road there


SPREAD = (2015, 2932, 3170, 2134)                                 # the grid smears a step over two cells, neither of them a step by itself: there it went over


def test_a_step_that_the_grid_smears_is_a_step():
    assert not [c for c in map(case, SPREAD) if c["bad"]]


if __name__ == "__main__":
    n, first = int(sys.argv[1]), int(sys.argv[2]) if len(sys.argv) > 2 else 0
    for seed in range(first, first + n):
        c = case(seed, *sys.argv[3:5])
        if c:
            print(seed, c["kind"], c["mover"], "%.1f" % c["metres"], "met" if c["met"] else "-", "BAD " + ", ".join(c["bad"]) if c["bad"] else "late" if c["late"] else "over" if c.get("over") else "ok", flush=True)
