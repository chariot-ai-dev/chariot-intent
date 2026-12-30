"""The motion side (wc-motion step 3; docs/MOTION.md §1, §2, §5-§7): the local planner on its own, then over the semantic
world, then with the image above it. The first group needs nothing; the rest are skipped without the library or the toolchain."""
import json
import math
import os
import sys
import tempfile
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from world import local  # noqa: E402

LINE = [(float(x), 0.0) for x in range(0, 21)]
WIDE = staticmethod(lambda x, y: -3.0 <= y <= 3.0 and 0.0 <= x <= 20.0)
NARROW = staticmethod(lambda x, y: -0.5 <= y <= 0.5 and 0.0 <= x <= 20.0)


def plan(x=0.0, y=0.0, v=0.0, allowed=WIDE.__func__, cap=1.2, people=(), prefer=0.0):
    return local.search(x, y, v, LINE, allowed, cap, 1.2, 0.5, people, prefer)


def standing(x, y):
    return local.Person("p", x, y, 0.0, 0.0, 0.75, 0.5, [[(x, y, 1.0)]] * local.HORIZON)


def crossing(x, y, v=1.2):
    """A walker going north through the line, its mass on its true path."""
    return local.Person("w", x, y, math.pi / 2, v, 0.75, 0.5, [[(x, y + v * (k + 1) * 0.5, 1.0)] for k in range(local.HORIZON)])


def test_with_no_one_it_goes_at_the_cap_on_the_line():
    p = plan(v=1.2)
    assert p.speeds == [1.2] * local.HORIZON and p.offset == 0.0 and abs(p.distance - 4.8) < 1e-6


def test_it_keeps_to_the_cap():
    assert max(plan(v=0.6, cap=0.6).speeds) == 0.6


def test_it_moves_to_the_preferred_lateral():
    assert plan(prefer=0.75).offset > 0.0 and plan(y=0.75, prefer=0.75).offset == 0.75


def test_it_goes_round_a_standing_person_where_there_is_room():
    p = plan(x=2.0, v=1.2, people=[standing(5.0, 0.0)])
    assert abs(p.offset) >= 1.0 and p.distance > 4.0


def test_it_stops_short_of_a_standing_person_where_there_is_none():
    p = plan(x=2.0, v=1.2, allowed=NARROW.__func__, people=[standing(5.0, 0.0)])
    assert 2.0 + p.distance <= 5.0 - 0.75


def test_it_slows_early_for_a_crossing_walker_and_does_not_stop_dead():
    free = plan(v=1.2)
    p = plan(v=1.2, people=[crossing(4.0, -4.0)])                    # it would be on the line as the chair gets there
    assert p.distance < free.distance - 0.3 or p.offset != 0.0
    assert min(p.speeds[:2]) > 0.0


def test_a_plan_can_stop_inside_its_allowed_length():
    end = staticmethod(lambda x, y: x <= 2.0).__func__
    p = plan(x=0.5, v=1.2, allowed=end)
    assert p is not None and 0.5 + p.distance <= 2.0 and p.speeds[-1] == 0.0
    assert plan(x=1.4, v=1.2, allowed=end) is None                   # too late to stop inside it: no plan, and the base holds


def test_it_is_deterministic():
    a = plan(v=0.6, people=[crossing(4.0, -2.5), standing(9.0, 1.0)]).to_dict()
    assert a == plan(v=0.6, people=[crossing(4.0, -2.5), standing(9.0, 1.0)]).to_dict()


def test_no_line_no_plan():
    assert local.search(0.0, 0.0, 0.0, [(0.0, 0.0)], WIDE.__func__, 1.2, 1.2, 0.5) is None


# ── over the semantic world, with no image ──
def go_always(v, ticks=None):
    pytest.importorskip("semantic_world.occupancy")
    from world import base, motion
    from world.reader import read
    sc = read(ROOT / "scenes" / v.rstrip("abc") / ("%s.atoms" % v))
    with tempfile.TemporaryDirectory() as wd:
        w = motion.Motion(sc, wd, base=base.FakeBase(float(sc.chair["x"]), float(sc.chair["y"]), sc.dt))
        goal = [("start", "d0")]
        for _ in range(ticks or sc.header["ticks"]):
            w.read()
            w.tick(goal + [("go", None)])
            goal = []
    return w


def test_s4_held_to_go_it_never_touches_the_group_and_names_it():
    w = go_always("S4", 60)
    assert w.log[-1]["pose"]["x"] < 14.4 - 0.75                      # the nearest member's disc
    named = [f for t in w.log for f in t["facts"] if f.startswith("blocked_by(")]
    assert named, "held at the group and no reading says who"
    assert all("way_free" not in t["facts"] for t in w.log[-5:])


def test_s3_it_says_it_gives_way_and_keeps_moving():
    w = go_always("S3", 30)
    assert any(f.startswith("gives_way(") for t in w.log for f in t["facts"])
    assert not [t["tick"] for t in w.log[3:] if not t["moved"]]


def test_a_command_past_the_dead_man_holds():
    pytest.importorskip("semantic_world.occupancy")
    from world import base, motion
    from world.reader import read
    sc = read(ROOT / "scenes" / "S4" / "S4.atoms")
    with tempfile.TemporaryDirectory() as wd:
        w = motion.Motion(sc, wd, base=base.FakeBase(float(sc.chair["x"]), float(sc.chair["y"]), sc.dt))
        seq = [[("start", "d0"), ("go", None)]] + [[]] * 8
        for cmds in seq:
            w.read()
            w.tick(cmds)
    assert w.log[-1]["told"] is False and w.log[-1]["moved"] is False
    assert w.log[1]["moved"] is True


@pytest.mark.parametrize("v", ["S2", "S4"])
def test_the_recorded_run_replays_byte_for_byte(v):
    pytest.importorskip("semantic_world.occupancy")
    from world import replay
    assert replay.replay(v, replay.load(v)) == []


def test_a_replay_catches_a_changed_plan():
    pytest.importorskip("semantic_world.occupancy")
    from world import replay
    log = replay.load("S4")[:12]
    log[6]["plan"]["distance"] += 1.0
    assert replay.replay("S4", log) == [(6, "plan")]


@pytest.mark.parametrize("v,to_goal", [("S4", 115)])       # 140 before: the wider plaza lets it turn on its way, and it no longer waits for room
def test_the_cards_of_a_planned_run(v, to_goal):
    c = json.loads((ROOT / "scenes" / v.rstrip("abc") / "golden" / "planned" / ("%s.cards.json" % v)).read_text())["motion"]
    assert c["collisions"] == 0 and c["freezes"] == [] and c["floor_stops"] == 0 and c["time_to_goal"] == to_goal


def test_s2_planned_hands_over_at_the_crossing_as_the_cell_mover_does():
    c = json.loads((ROOT / "scenes" / "S2" / "golden" / "planned" / "S2.cards.json").read_text())
    assert c["motion"]["collisions"] == 0 and c["motion"]["freezes"] == []
    assert all(x["ok"] is True for x in c["cards"])


# ── with the image above it ──
needs_image = pytest.mark.skipif(not os.environ.get("WC_ROAD_DOMAINS"), reason="no WC_ROAD_DOMAINS")
# The scenes' bounds that are the cell mover's, instant to 1.2 m/s, and how they fare on a chair that accelerates (MOTION §5).
@needs_image
@pytest.mark.parametrize("v", ["S1", "S3", "S5", "S6a", "S6b", "S6c", "S7", "S8"])
def test_the_scenes_cards_hold_under_the_planner(v):
    pytest.importorskip("metis_agent.service")
    from world import cards, live, record
    w, _, _ = live.play(ROOT / "scenes" / v.rstrip("abc") / ("%s.atoms" % v), planned=True)
    cs = cards.evaluate(w.scene, record.expect_of(ROOT / "scenes" / v.rstrip("abc"), v, planned=True), w.rec, "wc-member")
    assert [c["card"] for c in cs if c["ok"] is False] == []
    m = cards.motion_cards(w.world.log)
    assert m["collisions"] == 0 and m["freezes"] == []


@needs_image
def test_s3_the_bodies_pass_nearly_a_metre_apart():
    """1.1 m before: the chair now keeps 0.40 m to the map's edge, and that is what the cyclist loses. The limit is 0.5 m."""
    pytest.importorskip("metis_agent.service")
    from world import live
    w, _, _ = live.play(ROOT / "scenes" / "S3" / "S3.atoms", planned=True)
    apart = [abs(b["y"] - t["pose"]["y"]) - 0.35 - 0.3 for t in w.world.log for b in t["people"] if b["class"] == "bicycle" and abs(b["x"] - t["pose"]["x"]) < 3.0]
    assert min(apart) == pytest.approx(0.80, abs=0.03)


def _ports():
    import yaml
    return yaml.safe_load((ROOT / "domains" / "plans" / "chair.yaml").read_text())["processes"]["motion"]["world"]


def _carriers():
    import socket
    transport = pytest.importorskip("metis.transport")
    socks = [socket.socket() for _ in range(2)]
    for s in socks:
        s.bind(("127.0.0.1", 0))
    a, b = (("127.0.0.1", s.getsockname()[1]) for s in socks)
    for s in socks:
        s.close()
    return transport.SocketCarrier("runtime", a, b), transport.SocketCarrier("motion", b, a)


@needs_image
@pytest.mark.parametrize("v", ["S2", "S4"])
def test_the_split_over_a_socket_is_the_one_process_run(v):
    """Behaviour and motion over the one socket pair on loopback: the motion side's log is the unsplit run's golden, byte for byte."""
    pytest.importorskip("metis_agent.service")
    import threading
    from world import base, endpoint, live, motion
    from world.reader import read
    run, mot = _carriers()
    atoms = ROOT / "scenes" / v.rstrip("abc") / ("%s.atoms" % v)
    sc = read(atoms)
    img = live.image()
    box = {}

    def motion_side():
        with tempfile.TemporaryDirectory() as wd:
            mot.hello(img.hash, "p" * 12, "l" * 12)
            box["world"] = motion.Motion(sc, wd, base=base.FakeBase(float(sc.chair["x"]), float(sc.chair["y"]), sc.dt))
            endpoint.serve(mot, box["world"], _ports(), wait=5.0)
    t = threading.Thread(target=motion_side)
    t.start()
    run.hello(img.hash, "p" * 12, "l" * 12)
    live.play(atoms, remote=lambda s: endpoint.Remote(run, s, wait=5.0))
    t.join(timeout=60)
    run.close()
    mot.close()
    mine = [json.dumps(x, sort_keys=True, separators=(",", ":")) for x in box["world"].log]
    assert mine == (ROOT / "scenes" / v.rstrip("abc") / "golden" / "planned" / ("%s.motion.jsonl" % v)).read_text().splitlines()


def test_only_the_plans_ports_cross_and_a_lost_socket_holds():
    pytest.importorskip("semantic_world.occupancy")
    pytest.importorskip("metis.transport")
    from metis.transport import Stuck
    from world import base, endpoint, motion
    from world.reader import read
    sc = read(ROOT / "scenes" / "S4" / "S4.atoms")

    class Fake:
        closed = False

        def __init__(self):
            self.sent, self.n = [], 0

        def receive(self, tick, beat, wait=None, lines=False):
            self.n += 1
            if self.n == 1:
                return {}, []
            if self.n == 2:
                return {}, [("start(d0)", 1), ("go", 1)]
            self.closed = True
            raise Stuck("runtime", tick, 2)

        def send(self, tick, diff, sequence=()):
            self.sent.append(diff)
    c = Fake()
    with tempfile.TemporaryDirectory() as wd:
        w = motion.Motion(sc, wd, base=base.FakeBase(float(sc.chair["x"]), float(sc.chair["y"]), sc.dt))
        assert endpoint.serve(c, w, _ports()) == 2
    names = {a.split("(")[0] for d in c.sent for a in d}
    assert names and names <= set(_ports()) and "group_at" not in names
    assert w.m.mode == "hold"


# ── the stay of a standing crossing (semantic_world.situation.respond_standing): the restrictor holds the chair ──
def test_a_stay_in_the_fold_holds_the_chair_from_starting():
    from world import host as whost, motion as wmotion
    row = whost.fold_row({"resp_lon": "none", "dangerous": True, "lon_range": [-1.0, 0.0]})
    assert row["stay"] is True and row["resp_lon"] == "none"
    assert "stay" not in whost.fold_row({"resp_lon": "none", "dangerous": False, "lon_range": [-1.0, 1.0]})
    assert "stay" not in whost.fold_row({"resp_lon": "none", "dangerous": False})
    m = wmotion.Motion.__new__(wmotion.Motion)
    m.r = {"fold": row}
    m.goal, m.route, m.person, m._over = "b", ["a"], False, lambda: None
    m.begun, m.ended = 0, -1                                 # a person has started it
    m.m = type("M", (), {"there": lambda self, goal: False})()
    assert m._restrict("drive") == ("wait", "restrictor", "stay")
    rule = next(iter(wmotion.GO))
    assert m._restrict(rule) == ("wait", "restrictor", "stay")
    m.r = {"fold": {"resp_lon": "none", "resp_unst": None}}
    assert m._restrict(rule) == (wmotion.GO[rule], None, None)
