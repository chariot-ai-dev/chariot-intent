"""Where the chair goes until it stands (world/swept.py), and what the motion side makes of it (DESIGN §18): the outline turns about the
driven axle, runs on after a stop, and none of that may come over a road."""
import math
import sys
from pathlib import Path

import pytest

pytest.importorskip("yaml")
pytest.importorskip("semantic_world")
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))

from test_road import made  # noqa: E402
from world import base, ground, motion, reader, swept  # noqa: E402

DRIVE = swept.Drive(axle=0.35, delay=0.1, accel=1.0, decel=1.0, rate=0.7, turn=1.5, look=0.6, gain=2.5, first=0.8)


def test_a_turn_on_the_spot_moves_the_middle_of_the_outline_and_runs_on():
    for poses, share in zip(DRIVE.roll(0.0, 0.0, 0.0, 0.0, 0.0, swept.Stop(), swept.Turn(math.pi), lasts=1.0), (1.0, swept.WEAK)):
        x, y, h = poses[-1]
        assert math.dist((x, y), (-0.35, 0.0)) == pytest.approx(0.35, abs=1e-6)      # round the axle
        told = next(p for i, p in enumerate(poses) if i * swept.DT >= 1.1 - 1e-9)[2]
        assert h - told == pytest.approx(0.7 ** 2 / (2 * 1.5 * share), abs=0.03)     # what it turns after the stop


@pytest.mark.parametrize("v", [0.6, 1.2])
def test_a_stop_takes_the_delay_and_the_braking_way(v):
    full, weak = DRIVE.roll(0.0, 0.0, 0.0, v, 0.0, swept.Follow([(0, 0), (9, 0)], v), swept.Stop())
    assert full[-1][0] == pytest.approx(0.1 * v + v * v / 2, abs=0.04)
    assert weak[-1][0] == pytest.approx(0.1 * v + v * v, abs=0.04)


def test_the_way_round_is_kept():
    poses = DRIVE.roll(0.0, 0.0, 0.2, 0.0, 0.0, swept.Stop(), swept.Turn(0.2 - 1.5 * math.pi))[0]
    assert poses[-1][2] == pytest.approx(0.2 - 1.5 * math.pi, abs=0.03)


class Real(base.FakeBase):
    """A chair with its axle behind the outline's middle that does what DRIVE says, to the letter; STEPS poses a tick are kept."""
    delay = DRIVE.delay

    def __init__(self, x, y, dt, heading):
        super().__init__(x, y, dt)
        self.heading, self.w, self.now, self.told, self.poses = heading, 0.0, swept.Stop(), swept.Stop(), [(x, y, heading)]

    def pose(self):
        return {"x": self.x, "y": self.y, "heading": self.heading, "v": self.v, "w": self.w}

    def _as(self, what, *args):
        if what == "follow":
            return swept.Follow(args[0], args[1]) if args[1] > 0.0 and len(args[0]) > 1 else swept.Stop()
        if what == "turn":
            return swept.Turn(self.heading + args[0])
        h = args[0] * math.pi / 4
        return swept.Follow([(self.x, self.y), (self.x + args[1] * math.cos(h), self.y + args[1] * math.sin(h))], 1.2, abs(swept.wrap(h - self.heading)) > math.pi / 2)

    def follow(self, *args):
        self.told = self._as("follow", *args)

    def turn(self, by):
        self.told = self._as("turn", by)

    def away(self, sector, length):
        self.told = self._as("away", sector, length)

    def hold(self):
        self.told = swept.Stop()

    def foresee(self, what, *args):
        ask = (self.x, self.y, self.heading, self.v, self.w, self.now, self._as(what, *args))
        return tuple(zip(DRIVE.roll(*ask, lasts=self.dt), DRIVE.roll(*ask)))

    def settle(self):
        n = int(round(self.dt / swept.DT))
        way = DRIVE.roll(self.x, self.y, self.heading, self.v, self.w, self.now, self.told, lasts=9.0)[0][:n + 1]
        way += [way[-1]] * (n + 1 - len(way))
        self.poses += way[1:]
        (x0, y0, h0), (x, y, h) = way[-2:]
        axle = [(p[0] - 0.35 * math.cos(p[2]), p[1] - 0.35 * math.sin(p[2])) for p in way[-2:]]
        self.v, self.w = math.dist(*axle) / swept.DT, (h - h0) / swept.DT
        self.x, self.y, self.heading, self.now = x, y, h, self.told


def beside(tmp_path, degrees, y=2.3, goal="c45_1", ticks=30, x=55.5):
    def change(s):
        s.update(actors=[], ticks=ticks, person=[{"t": 0, "atom": "goal_reach(%s)" % goal}])
        s["chair"].update(at=[x, y], length=1.0, width=0.64)
    sc = reader.read(made(tmp_path, "S1", change))
    (tmp_path / "wd").mkdir()
    b = Real(x, y, sc.dt, math.radians(degrees))
    w = motion.Motion(sc, tmp_path / "wd", base=b)
    ends = []
    w.read()
    for k in range(ticks - 1):
        end, p = [a for a in w.facts if a.startswith("leg_end(")], b.pose()
        w.tick([("start", "d0")] * (k == 0) + ([("hand_over", end[0][8:-1])] if end else [("go", None)]))
        if end:
            ends.append((end[0], p["v"], p["w"]))
        w.read()
    return w, b, ends


@pytest.mark.parametrize("x,y,degrees", [(61.5, 0.8, 90), (61.5, 1.5, 90), (57.0, 0.56, 0), (57.0, 1.5, 0), (54.5, 1.9, 0)])
def test_a_chair_with_a_delay_keeps_its_distance_before_the_road(tmp_path, x, y, degrees):
    """Straight at the crossing and by the turn to it: a plan takes effect 0.1 s late, and made as if it did not it lets the chair run past the
    place it was to stand. In every pose, the stop included, the whole of FRONT is kept."""
    w, b, ends = beside(tmp_path, degrees, y, "c61_11", 30, x)
    assert not any(w.ground.at(*q) not in (None, "unknown") for p in b.poses for q in w.ground.outline(*p, ground.FRONT - 1e-6, -1e-6))
    assert [e[0] for e in ends] == ["leg_end(crossing)"]


@pytest.mark.parametrize("degrees", [0, 10, 15, 25, 90, 180, 340])
def test_beside_a_kerb_no_turn_brings_the_front_over_it(tmp_path, degrees):
    """The review's case: the goal behind it on the same sidewalk, the front to swing out over the road. It turns the other way round."""
    w, b, ends = beside(tmp_path, degrees)
    assert min(w.ground.room(*p) for p in b.poses) > 0.05
    assert "arrived(here)" in w.facts and not ends


def test_with_no_way_to_turn_it_stays_says_so_and_hands_over(tmp_path):
    """Along the kerb and 1 cm from it: whichever way it turns, a corner swings out by 3 cm."""
    w, b, ends = beside(tmp_path, 0, y=3.0 - 0.32 - 0.01)
    assert len(set(b.poses)) == 1 and ends == [("leg_end(no_room)", 0.0, 0.0)]


def test_it_hands_over_only_once_it_no_longer_turns(tmp_path):
    w, b, _ = beside(tmp_path, 0, ticks=4)
    w.m.tight, w.still = True, motion.STILL
    w.m.v, w.m.w = 0.0, 0.1
    assert w._leg_end() is None
    w.m.w = 0.0
    assert w._leg_end() == "no_room"


def test_a_short_move_is_checked_to_its_end_and_a_stop_is_better(tmp_path):
    """The review's case: rolling to the kerb at 0.9 m/s, asked to drive away north. The way itself ends before the road; the chair, with the
    command before it and its braking way, does not."""
    def change(s):
        s.update(actors=[])
        s["chair"].update(at=[61.5, 1.85], length=1.0, width=0.64)
    sc = reader.read(made(tmp_path, "S1", change))
    (tmp_path / "wd").mkdir()
    b = Real(61.5, 1.85, sc.dt, math.pi / 2)
    b.v, b.now = 0.9, swept.Follow([(61.5, 1.85), (61.5, 3.8)], 0.9)
    w = motion.Motion(sc, tmp_path / "wd", base=b)
    w.read()
    w.r["fold"].update(resp_unst="drive_away", drive_away_sector=2)
    said = w.tick([("start", "d0"), ("drive_away", None)])
    for _ in range(6):
        w.read()
        w.tick([("wait", None)])
    assert said["rule"] == "no room to drive away"
    assert b.v == 0.0 and min(w.ground.room(*p) for p in b.poses) > 0.1


def test_the_way_back_from_there_is_open(tmp_path):
    """… and south, away from the road, it goes: in reverse."""
    sc = reader.read(made(tmp_path, "S1", lambda s: s["chair"].update(at=[61.5, 1.85], length=1.0, width=0.64)))
    (tmp_path / "wd").mkdir()
    b = Real(61.5, 1.85, sc.dt, math.pi / 2)
    w = motion.Motion(sc, tmp_path / "wd", base=b)
    w.read()
    w.r["fold"].update(resp_unst="drive_away", drive_away_sector=6)
    assert w.tick([("start", "d0"), ("drive_away", None)])["command"] == "away" and b.y < 1.85
