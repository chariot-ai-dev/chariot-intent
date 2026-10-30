"""base — what the motion side needs of a robot (wc-motion step 3; docs/MOTION.md §1, §6): the interface, and two
that need no ROS. the simulator side's adapter over rclpy is the third: Nav2 tracks the path (`FollowPath`), `/speed_limit` carries the
first speed, a cut path and a cancel hold, the collision monitor's stop is `floor_stopped`.

    bind(truth)             the host's own bodies, for a base with no sensing of its own
    pose()                  → {x, y, heading, v}
    people(k)               → the bodies at tick k, the host's truth's shape
    global_path(goal)       → [(x, y)] on the metric map, or None: the planner keeps to the semantic route's cells
    follow(path, v, along)  go on along PATH: V, the plan's speed this tick; ALONG, the metres it plans this tick (a fake's only)
    hold()                  stop now
    away(sector, length)    one short move into SECTOR, then hold
    floor_stopped()         the collision monitor stopped the chair this tick
    settle()                the tick is over: the next pose is what the robot did"""
import math

SECTORS = 8
TURN = 1.0                             # rad a tick the fake chair turns in place or on the move (2 rad/s at the scenes' 0.5 s)
TURN_STOP = 0.8                        # rad off the path: it turns on the spot rather than moves


class FakeBase:
    """A differential drive in one process: it follows the plan exactly, after turning to it. Stands for Nav2 on the bench."""

    def __init__(self, x, y, dt):
        self.x, self.y, self.heading, self.v, self.dt = x, y, None, 0.0, dt
        self.truth = None

    def bind(self, truth):
        """The scene's own bodies, which this bench has for people."""
        self.truth = truth

    def pose(self):
        return {"x": self.x, "y": self.y, "heading": self.heading, "v": self.v}

    def people(self, k):
        return self.truth(k)

    def global_path(self, goal):
        return None

    def follow(self, path, v, along):
        if len(path) < 2 or along <= 0.0:
            self.v = 0.0
            return
        left, moved, i = along, 0.0, 1
        hx, hy = path[1][0] - self.x, path[1][1] - self.y
        want = math.atan2(hy, hx)
        err = 0.0 if self.heading is None else _wrap(want - self.heading)
        if abs(err) > TURN_STOP:
            self.heading += max(-TURN, min(TURN, err))
            self.v = 0.0
            return
        while left > 1e-9 and i < len(path):
            dx, dy = path[i][0] - self.x, path[i][1] - self.y
            d = math.hypot(dx, dy)
            if d < 1e-9:
                i += 1
                continue
            u = min(left, d)
            self.x += dx / d * u
            self.y += dy / d * u
            self.heading = math.atan2(dy, dx)
            left -= u
            moved += u
            i += 1
        self.v = v

    def hold(self):
        self.v = 0.0

    def away(self, sector, length):
        h = sector * 2 * math.pi / SECTORS
        self.x += length * math.cos(h)
        self.y += length * math.sin(h)
        self.heading, self.v = h, length / self.dt

    def floor_stopped(self):
        return False

    def settle(self):
        self.x, self.y = round(self.x, 6), round(self.y, 6)
        if self.heading is not None:
            self.heading = round(self.heading, 6)


class ReplayBase:
    """A recorded run's poses and people (a <V>.motion.jsonl log): the commands and plans are what is checked against it."""

    def __init__(self, log):
        self.log, self.i = log, 0

    def bind(self, truth):
        pass

    def pose(self):
        return dict(self.log[self.i]["pose"])

    def people(self, k):
        return self.log[k]["people"]

    def global_path(self, goal):
        return None

    def follow(self, path, v, along):
        pass

    def hold(self):
        pass

    def away(self, sector, length):
        pass

    def floor_stopped(self):
        return bool(self.log[self.i].get("floor"))

    def settle(self):
        self.i = min(self.i + 1, len(self.log) - 1)


def _wrap(a):
    return (a + math.pi) % (2 * math.pi) - math.pi
