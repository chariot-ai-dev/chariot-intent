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
from world.shapes import apart, box  # noqa: E402

DRIVE = swept.Drive(axle=0.35, delay=0.1, accel=1.0, decel=1.0, rate=0.7, turn=1.5, look=0.6, gain=2.5, first=0.8)


def test_a_turn_on_the_spot_moves_the_middle_of_the_outline_and_runs_on():
    for share in (1.0, swept.WEAK):
        poses = DRIVE.roll(DRIVE.state(0.0, 0.0, 0.0), swept.STOP, swept.turn(math.pi), 1.0, share)
        x, y, h = poses[-1]
        assert math.dist((x, y), (-0.35, 0.0)) == pytest.approx(0.35, abs=1e-6)      # round the axle
        assert h - poses[11][2] == pytest.approx(0.7 ** 2 / (2 * 1.5 * share), abs=0.03)     # what it turns after the stop, 1.1 s on


@pytest.mark.parametrize("v", [0.6, 1.2])
def test_a_stop_takes_the_delay_and_the_braking_way(v):
    for share in (1.0, swept.WEAK):
        poses = DRIVE.roll(DRIVE.state(0.0, 0.0, 0.0, v), swept.follow([(0, 0), (9, 0)], v), swept.STOP, None, share)
        assert poses[-1][0] == pytest.approx(0.1 * v + v * v / (2 * share), abs=1e-6)


def test_the_way_round_is_kept():
    poses = DRIVE.roll(DRIVE.state(0.0, 0.0, 0.2), swept.STOP, swept.turn(0.2 - 1.5 * math.pi))
    assert poses[-1][2] == pytest.approx(0.2 - 1.5 * math.pi, abs=0.03)


def test_a_way_behind_it_is_turned_to_and_not_shunned():
    """Exactly behind, the side to turn to changed with every step, and it shook without end."""
    poses = DRIVE.roll(DRIVE.state(0.0, 0.0, 0.0), swept.STOP, swept.follow([(0.0, 0.0), (-3.0, 0.0)], 0.5))
    assert len(poses) < 150 and math.hypot(poses[-1][0] + 3.0, poses[-1][1]) < 0.1 and abs(abs(poses[-1][2]) - math.pi) < 0.1


def beside(tmp_path, degrees, y=2.3, goal="c45_1", ticks=30, x=55.5):
    def change(s):
        s.update(actors=[], ticks=ticks, person=[{"t": 0, "atom": "goal_reach(%s)" % goal}])
        s["chair"].update(at=[x, y], length=1.0, width=0.64)
    sc = reader.read(made(tmp_path, "S1", change))
    (tmp_path / "wd").mkdir()
    b = base.DriveBase(x, y, sc.dt, DRIVE, math.radians(degrees))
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


@pytest.mark.parametrize("x,y,degrees", [(61.5, 0.8, 90), (61.5, 1.5, 90), (57.0, 0.75, 0), (57.0, 1.5, 0), (54.5, 1.9, 0)])
def test_a_chair_with_a_delay_keeps_its_distance_before_the_road(tmp_path, x, y, degrees):
    """Straight at the crossing and by the turn to it: a plan takes effect 0.1 s late, and made as if it did not it lets the chair run past the
    place it was to stand. In every pose, the stop included, the whole distance is kept."""
    w, b, ends = beside(tmp_path, degrees, y, "c61_11", 30, x)
    road = [z["rect"] for z in w.scene.net["zones"] if z["id"] in ("xw", "road")]
    assert min(apart(w.ground.outline(*p), box(*r)) for p in b.poses for r in road) >= ground.KEEP
    assert [e[0] for e in ends] == ["leg_end(crossing)"]


@pytest.mark.parametrize("degrees", [0, 10, 15, 25, 180])
def test_beside_a_kerb_no_turn_brings_the_front_over_it(tmp_path, degrees):
    """The review's case: the goal behind it on the same sidewalk, the front to swing out over the road. It turns the other way round."""
    w, b, ends = beside(tmp_path, degrees)
    assert min(w.ground.room(*p) for p in b.poses) >= min(0.30, w.ground.room(*b.poses[0])) - 1e-6
    assert "arrived(here)" in w.facts and not ends


def test_nearer_than_its_line_it_moves_off_and_comes_no_nearer(tmp_path):
    """0.23 m from the kerb with its rear to it: it used to stay and say no_room; a corner that swings out by 2 mm does not hold it now."""
    w, b, ends = beside(tmp_path, 340)
    assert min(w.ground.room(*p) for p in b.poses) > w.ground.room(*b.poses[0]) - 0.005 and 0.2 < w.ground.room(*b.poses[0]) < ground.KEEP
    assert "arrived(here)" in w.facts and not ends


def test_with_no_way_to_turn_it_stays_and_takes_no_start(tmp_path):
    """Along the kerb and 1 cm from it: the word is critical, and it takes no start; whichever way it turned, a corner would swing out by 3 cm."""
    w, b, ends = beside(tmp_path, 0, y=3.0 - 0.32 - 0.01)
    assert len(set(b.poses)) == 1 and not ends and "no_start(near)" in w.facts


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
    b = base.DriveBase(61.5, 1.85, sc.dt, DRIVE, math.pi / 2)
    b.s, b.now = b.s._replace(v=0.9), swept.follow([(61.5, 1.85), (61.5, 3.8)], 0.9)
    b._read()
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
    b = base.DriveBase(61.5, 1.85, sc.dt, DRIVE, math.pi / 2)
    w = motion.Motion(sc, tmp_path / "wd", base=b)
    w.read()
    w.r["fold"].update(resp_unst="drive_away", drive_away_sector=6)
    assert w.tick([("start", "d0"), ("drive_away", None)])["command"] == "away" and b.y < 1.85
