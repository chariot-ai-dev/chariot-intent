"""People who come along the pavement (world/passing.py): cyclists and walkers, from ahead and from behind, at 1 to 7 m/s, on either side of pavements
of 1.3 to 3 m, while the chair is told whatever the rules could say. They go straight on and brake for one thing only: a chair that stands in
their way. So a chair that moves gets no help from them.

    python tests/test_passing.py N [FIRST]     N random cases from seed FIRST; what came of them"""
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

from test_guard import BENCH, answers, apart, drive, nearest, world  # noqa: E402
from world import motion, passing, swept  # noqa: E402

ROOM = 0.5                             # the owner's, and not read from the rules
LENGTH = 120.0


def pavement(w):
    zones = [{"id": "sw_s", "kind": "sidewalk", "highest_step": 0.02, "rect": [0.0, 0.0, LENGTH, w]}, {"id": "sw_n", "kind": "sidewalk", "highest_step": 0.02, "rect": [0.0, w + 6.0, LENGTH, w + 9.0]},
             {"id": "xw", "kind": "crossing", "rect": [114.0, w, 118.0, w + 6.0], "lanes": ["e_0", "w_0"]},
             {"id": "road", "kind": "lane", "rect": [0.0, w, LENGTH, w + 6.0], "lanes": ["e_0", "w_0"]}]
    links = [{"kind": "ramp", "a": "sw_s", "b": "xw"}, {"kind": "ramp", "a": "sw_n", "b": "xw"}, {"kind": "curb", "a": "sw_s", "b": "road"}, {"kind": "curb", "a": "sw_n", "b": "road"}]
    lanes = [{"id": "e_0", "from": [-40, w + 1.5], "to": [160, w + 1.5], "width": 3.0, "speed": 13.9}, {"id": "w_0", "from": [160, w + 4.5], "to": [-40, w + 4.5], "width": 3.0, "speed": 13.9}]
    return {"net": "street", "cell": 1.0, "seg": 5.0, "zones": zones, "lanes": lanes, "links": links}


def case(seed, words=True):
    """→ {what: metres or a count}, or None: a start from which even a hold comes too near the road. WORDS: any rule's; else it is told to go."""
    r = random.Random(seed)
    w, dt = r.uniform(1.3, 3.0), 0.5
    net, d = pavement(w), drive(r.choice([0.0, 0.1, 0.2, 0.3]), 0.05)
    east = r.random() < 0.5
    x, y, h, v = r.uniform(45.0, 70.0), r.uniform(0.3, w - 0.3), (0.0 if east else math.pi) + r.uniform(-0.2, 0.2), r.choice([0.0, r.uniform(0.0, 1.2)])
    s, now = d.state(x, y, h, v), swept.follow([(x, y), (x + 3 * math.cos(h), y + 3 * math.sin(h))], v)
    first = d.roll(s, now, swept.STOP)
    if nearest(net, first, BENCH)[0] <= 0.0 or int(y) >= int(w):
        return None
    folk = []
    for i in range(r.choice([1, 1, 2])):
        bike, side = r.random() < 0.5, r.choice([-1, 1])             # SIDE: they start on this side of the chair and ride to the other
        fast = r.uniform(2.0, 7.0) if bike else r.uniform(1.0, 3.0)
        far = (fast + 1.2) * 4.5 + 2.0 + r.uniform(0.0, 15.0)
        folk.append({"id": "p%d" % i, "bike": bike, "x": x + side * far, "y": r.uniform(0.3, w - 0.3), "u": -side, "v": fast, "top": fast})
    folk = [p for p in folk if 1.0 < p["x"] < LENGTH - 1.0]
    folk = folk[:1] + [p for p in folk[1:] if abs(p["y"] - folk[0]["y"]) >= 0.7]        # they do not ride through each other

    def body(p):
        long, wide = (1.8, 0.6) if p["bike"] else (0.6, 0.6)
        return {"x": p["x"], "y": p["y"], "heading": 0.0 if p["u"] > 0 else math.pi, "length": long, "width": wide, "v": p["v"], "vclass": "bicycle" if p["bike"] else "pedestrian"}

    def change(sc):
        sc.pop("signals", None)
        sc["net_data"] = net
        sc["chair"].update(at=[x, y], **BENCH)
        sc.update(ticks=52, signals={"xw": [[0, "dont_walk"]]}, person=[{"t": 0, "atom": "goal_reach(c%d_0)" % int(x + (35 if east else -35))}], actors=[])
    out = {"moving": math.inf, "standing": math.inf, "people stopped": 0, "level": 0, "after": 0.0}
    with tempfile.TemporaryDirectory() as t:
        m = world(Path(t), "S1", change, math.degrees(h), d)
        b = m.m.base
        b.s, b.now, b.told = s, now, now
        b._read()
        m.m._sync()
        states, say = m.scene.states, "accel"
        states[0]["bodies"] = {p["id"]: body(p) for p in folk}
        for k in range(50):
            was = {p["id"]: p["x"] for p in folk}
            for p in folk:                                            # what they do until the next tick, by what they see now
                half = 0.9 if p["bike"] else 0.3
                tip = m.m.ground.outline(b.x, b.y, b.heading)
                gap = min((q[0] - p["x"]) * p["u"] for q in tip) - half
                inway = min(q[1] for q in tip) < p["y"] + 0.35 and max(q[1] for q in tip) > p["y"] - 0.35
                stop = inway and b.v < 0.01 and max((q[0] - p["x"]) * p["u"] for q in tip) > -half and gap < 1.0 + p["v"] * dt + p["v"] ** 2 / 4.0
                if stop and p["v"] > 0.0:
                    p["v"] = max(0.0, p["v"] - 2.0 * dt)
                elif not stop and (p["v"] == p["top"] or gap > 2.0 or not inway):
                    p["v"] = min(p["top"], p["v"] + 1.0 * dt)
                p["x"] += p["u"] * p["v"] * dt
                p["x"] = min(max(p["x"], 1.0), LENGTH - 1.0)
                out["people stopped"] += p["v"] == 0.0
            states[k + 1]["bodies"] = {p["id"]: body(p) for p in folk}
            m.read()
            if words and r.random() < 0.3:
                say = r.choice(["accel"] * 5 + ["keep_limit", "yield_zone", "drive_away", None])
            if say == "drive_away":
                m.r["fold"].update(resp_unst="drive_away", drive_away_sector=r.randrange(8))
            n = len(b.poses)
            m.tick(([("start", "d0")] if k == 0 or r.random() < 0.05 else []) + ([(say, None)] if say else []) + answers(m.facts))
            steps = b.poses[n - 1:]
            for i, (p0, p1) in enumerate(zip(steps, steps[1:])):
                moves = math.dist(p0[:2], p1[:2]) > 5e-4 or abs(p1[2] - p0[2]) > 5e-4
                for p in folk:
                    px, half = was[p["id"]] + (p["x"] - was[p["id"]]) * (i + 1) / (len(steps) - 1), 0.9 if p["bike"] else 0.3
                    gap = apart([(px - half, p["y"] - 0.3, px + half, p["y"] + 0.3)], p1, **BENCH)
                    if p["v"] >= 0.3 or not moves:
                        out["moving" if moves else "standing"] = min(out["moving" if moves else "standing"], gap)
                    else:
                        out["after"] = min(out["after"] or math.inf, gap)       # it moves past one who stands
                    out["level"] += abs(px - p1[0]) < 0.05
        out.update(road=nearest(net, b.poses, BENCH)[0], metres=sum(math.dist(p[:2], q[:2]) for p, q in zip(b.poses, b.poses[1:])), width=w)
    return out


def bad(c):
    return c["moving"] < ROOM - 1e-3 or c["standing"] <= 0.0 or 0.0 < c["after"] < 0.01 or c["road"] <= 0.0


FOUND = (3, 10, 12, 14, 18)            # from these, without the rule, the chair comes too near


def test_someone_who_comes_has_half_a_metre_or_a_chair_that_stands():
    got = [(n, c) for n, c in ((n, case(n)) for n in FOUND + tuple(range(5))) if c]
    assert len(got) > 5 and not [(n, c) for n, c in got if bad(c)]


def test_without_the_rule_the_same_cases_find_it(monkeypatch):
    real = motion.Planned._meet

    def meet(self, people):
        real(self, people)
        self.coming = []
    monkeypatch.setattr(motion.Planned, "_meet", meet)
    assert all(bad(c) for c in map(case, FOUND[:3]))


def test_a_cyclist_leaves_no_room_and_the_chair_stands_where_it_is():
    """1.6 m of path: it stops well before they are level, no nearer to either side, and does not back up."""
    p = passing.Passer("b", 20.0, 0.5, math.pi, 5.0, 0.3, 0.9)
    box = [(x, y) for x in (0.0, 1.0) for y in (0.3, 0.95)]
    assert passing.coming([p], box, (1.2, 0.0), ((1.0, 0.0),)) == [p] and passing.waits([p], box) is p
    assert not passing.coming([passing.Passer("b", 40.0, 0.5, math.pi, 5.0, 0.3, 0.9)], box, (1.2, 0.0), ((1.0, 0.0),))


if __name__ == "__main__":
    n, first = int(sys.argv[1]), int(sys.argv[2]) if len(sys.argv) > 2 else 0
    for seed in range(first, first + n):
        c = case(seed)
        if c:
            print(seed, "BAD" if bad(c) else "ok", " ".join("%s=%.3f" % (k.replace(" ", "_"), v) for k, v in c.items()), flush=True)
