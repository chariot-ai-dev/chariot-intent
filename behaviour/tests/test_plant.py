"""The motion side on the measured plant (docs/MOTION.md §7.6), with no simulator: the line the local planner keeps to, a diagonal's open side,
the plant's acceleration and slide."""
import math
import pathlib
import sys
import tempfile

import pytest

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from world import base  # noqa: E402

ATOMS = ROOT / "scenes" / "S9" / "S9.atoms"


def test_the_line_is_the_global_path_inside_the_allowed_cells_and_the_route_otherwise():
    pytest.importorskip("semantic_world.occupancy")
    from world import motion
    from world.reader import read
    sc = read(ATOMS)

    class Fixed(base.PlantBase):
        way = None

        def path(self):
            return self.way
    with tempfile.TemporaryDirectory() as wd:
        b = Fixed(float(sc.chair["x"]), float(sc.chair["y"]), sc.dt)
        w = motion.Motion(sc, wd, base=b)
        route = ["c0_0", "c-1_0", "c-2_0", "c-3_0"]
        inside = lambda x, y: x > -2.0                         # noqa: E731  (a gate at x -2)
        cells = w.m._line(route, route[:3], inside)
        assert cells == [(1.5, 0.5), (0.5, 0.5), (-0.5, 0.5), (-1.5, 0.5)]        # from a cell back and w.m.gpath is None
        b.way = [(-0.05 * i, 0.3) for i in range(60)]
        line = w.m._line(route, route[:3], inside)
        assert line[0] == (-0.0, 0.3) and all(x > -2.0 for x, _ in line) and line[-1][0] < -1.5 and w.m.gpath
        assert all(0.2 <= math.hypot(a[0] - c[0], a[1] - c[1]) <= 0.3 for a, c in zip(line, line[1:]))
        b.way = [(-0.05 * i, 0.3) for i in range(6)]            # a path too short to follow is no line
        assert w.m._line(route, route[:3], inside) == cells


def test_a_diagonal_goes_by_its_open_side():
    pytest.importorskip("semantic_world.occupancy")
    from world import motion
    from world.reader import read
    sc = read(ATOMS)
    with tempfile.TemporaryDirectory() as wd:
        w = motion.Motion(sc, wd, base=base.PlantBase(0.0, 0.0, sc.dt))
        closed = lambda x, y: not (x == -1.5 and y == -5.5)    # noqa: E731
        assert w.m._round_corners(["c-2_-7", "c-3_-6"], closed)[1] == (-2.5, -6.5)


def test_the_plant_slides_on_a_hold_and_comes_up_at_its_acceleration():
    b = base.PlantBase(0.0, 0.0, 0.5)
    path = [(0.0, 0.0), (10.0, 0.0)]
    v = []
    for _ in range(4):
        b.follow(path, 0.68, 0.0)
        b.settle()
        v.append(b.v)
    assert v == pytest.approx([0.25, 0.5, 0.68, 0.68])
    x = b.x
    b.hold()
    for _ in range(4):
        b.settle()
    assert b.v == 0.0 and b.x - x == pytest.approx(0.46, abs=0.03)     # MOTION §7 item 7: about 0.46 m from top speed
