"""base — what the motion side needs of a robot (wc-motion step 3; docs/MOTION.md §1, §6): the interface, and two
that need no ROS. A robot's own adapter is a third, not in this repository: a path tracker follows the path, a speed limit carries the
first speed, a cut path and a cancel hold, the collision monitor's stop is `floor_stopped`.

    bind(truth)             the host's own bodies, for a base with no sensing of its own
    pose()                  → {x, y, heading, v} of the outline's centre, and w, its turn rate in rad/s, if it has one between the ticks
    people(k)               → the bodies at tick k, the host's truth's shape
    global_path(goal)       → [(x, y)] on the metric map, or None; it may block for seconds
    ask_path(goal)          ask for that off the tick: never blocks
    path()                  → the last answer, or None: the planner keeps to the semantic route's cells
    follow(path, v, along)  go on along PATH: V, the plan's speed this tick; ALONG, the metres it plans this tick (a fake's only)
    hold()                  stop now
    away(sector, length)    one short move into SECTOR, then hold
    turn(by)                on the spot by BY rad, left if positive, then hold
    limit(rate)             no turn faster than RATE rad/s from now on, None: its own; the pace of a corner that swings out is the chair's pace too
    foresee(what, *args)    → (stated, weak), each [swept.Way]: every pose of the outline's centre if it is told that now, until it stands again: once
                            with a stop one tick later and once to the command's own end; STATED with the braking the chair is said to
                            have, WEAK with less (empty: no such doubt). It moves nothing.
                            WHAT: follow (path, v, along), away, turn. A real chair's is world/swept.py's
    coming()                (x, y, v) of the centre where a command given now takes effect: a plan begins there
    axle                    metres the outline's centre is ahead of the point it turns about
    terrain(k)              what semantic_world's TerrainMemory publishes of the ground around the chair, at the pose it has at tick k; None: it has no such sensor.
                            `epoch` in it: the pose's epoch it was gathered in, if it says so
    fix(k)                  Fix(state, bound, epoch): how well it knows its own place at tick k. STATE good, weak or lost; BOUND, metres the pose may be off; EPOCH, a
                            number that is another one when the place was found anew, so that what was remembered around the old one is worth nothing
    kerbs(k)                [((x, y), (x, y), height)]: the kerbs that something sees at tick k, each a line in the map's metres; HEIGHT in m, up or down, or None:
                            it sees that there is one and not how high
    floor_stopped()         the collision monitor stopped the chair this tick
    settle()                the tick is over: the next pose is what the robot did"""
import copy
import math
from collections import namedtuple

from . import swept

Fix = namedtuple("Fix", "state bound epoch")
SURE = Fix("good", 0.0, 0)             # until a robot says otherwise

SECTORS = 8
TURN = 1.0                             # rad a tick the fake chair turns in place or on the move (2 rad/s at the scenes' 0.5 s)
TURN_STOP = 0.8                        # rad off the path: it turns on the spot rather than moves


class FakeBase:
    """A differential drive in one process: it follows the plan exactly, after turning to it. Stands for Nav2 on the bench."""
    axle = 0.0

    def __init__(self, x, y, dt):
        self.x, self.y, self.heading, self.v, self.dt = x, y, None, 0.0, dt
        self.truth = None

    def bind(self, truth):
        """The scene's own bodies, which this bench has for people."""
        self.truth = truth

    def pose(self):
        return {"x": self.x, "y": self.y, "heading": self.heading, "v": self.v}

    def coming(self):
        p = self.pose()
        return p["x"], p["y"], p["v"]

    def people(self, k):
        return self.truth(k)

    def fix(self, k):
        return SURE

    def kerbs(self, k):
        return []

    def terrain(self, k):
        return None

    def global_path(self, goal):
        return None

    def ask_path(self, goal):
        pass

    def path(self):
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

    def turn(self, by):
        self.heading += max(-TURN, min(TURN, by))
        self.v = 0.0

    def limit(self, rate):
        """It turns in no time."""

    def foresee(self, what, *args):
        h = self.heading or 0.0
        if what == "follow" and self.heading is None and len(args[0]) > 1:
            h = math.atan2(args[0][1][1] - self.y, args[0][1][0] - self.x)
        here, me = (self.x, self.y, h), copy.copy(self)
        getattr(me, what)(*args)
        me.settle()
        once = [here, (me.x, me.y, me.heading or 0.0)]
        me.hold()
        while me.v > 0.0 and len(once) < 100:
            me.settle()
            once.append((me.x, me.y, me.heading or 0.0))
        if what == "turn":
            return [swept.ticks(once, self.dt), [(self.x, self.y, h + args[0] * i / 63) for i in range(64)]], []
        if what != "follow":
            return [swept.ticks(once, self.dt)], []
        whole = [here]
        for x, y in args[0][1:]:
            if math.dist((x, y), whole[-1][:2]) > 1e-6:
                whole.append((x, y, math.atan2(y - whole[-1][1], x - whole[-1][0])))
        return [swept.ticks(once, self.dt), swept.between(whole)], []

    def floor_stopped(self):
        return False

    def settle(self):
        self.x, self.y = round(self.x, 6), round(self.y, 6)
        if self.heading is not None:
            self.heading = round(self.heading, 6)


class PlantBase(FakeBase):
    """FakeBase with the measured plant under it (PMB2 in Gazebo, MOTION §7.6): the speed comes at the base's acceleration, a hold slides
    (about 0.46 m from top speed), a turn takes time and the chair turns on the spot past TURN_STOP, as RPP's rotate to heading does.
    The bench's stand-in for the tracker, so that a plan a real base cannot do shows offline. The adapter's gain is taken as done."""
    ACCEL, YAW = 0.5, 0.68             # m/s2, rad/s

    def __init__(self, x, y, dt):
        super().__init__(x, y, dt)
        self.goal_v, self.track = 0.0, None

    def follow(self, path, v, along):
        if len(path) < 2 or v <= 0.0:
            return self.hold()
        self.goal_v, self.track = v, [tuple(p) for p in path]

    def hold(self):
        self.goal_v = 0.0              # the track is kept: the chair slides on along it

    def settle(self):
        v0 = self.v
        self.v = min(self.goal_v, v0 + self.ACCEL * self.dt) if self.goal_v > v0 else max(self.goal_v, v0 - self.ACCEL * self.dt)
        left = (v0 + self.v) / 2 * self.dt
        if self.track:
            i = 1
            while i < len(self.track) and (math.hypot(self.track[i][0] - self.x, self.track[i][1] - self.y) < 0.05 or self._passed(self.track[i])):
                i += 1
            if i < len(self.track):
                want = math.atan2(self.track[i][1] - self.y, self.track[i][0] - self.x)
                err = 0.0 if self.heading is None else _wrap(want - self.heading)
                turn = max(-self.YAW * self.dt, min(self.YAW * self.dt, err))
                self.heading = want if self.heading is None else self.heading + turn
                if abs(err) > TURN_STOP and self.goal_v > 0.0:
                    self.v, left = 0.0, 0.0
            while left > 1e-9 and i < len(self.track):
                dx, dy = self.track[i][0] - self.x, self.track[i][1] - self.y
                d = math.hypot(dx, dy)
                u = min(left, d)
                if d > 1e-9:
                    self.x += dx / d * u
                    self.y += dy / d * u
                left -= u
                i += 1
            if left > 1e-9 and self.goal_v > 0.0:              # the track has ended under it: a real base stops at its goal
                self.v = 0.0
            elif left > 1e-9:                                  # told to hold later than that: it slides on straight
                self.x += left * math.cos(self.heading or 0.0)
                self.y += left * math.sin(self.heading or 0.0)
        super().settle()

    def _passed(self, p):
        """Sliding on a hold, it does not turn back to a point of the track behind it."""
        h = self.heading or 0.0
        return self.goal_v == 0.0 and (p[0] - self.x) * math.cos(h) + (p[1] - self.y) * math.sin(h) <= 0.0


class DriveBase(FakeBase):
    """A chair as world/swept.py DRIVE has it, its delay, its axle and its limits included. SHARE: of the stated braking it has, which the
    rules do not know. `poses`: of the outline's centre, a step each."""

    def __init__(self, x, y, dt, drive, heading=0.0, share=1.0):
        super().__init__(x, y, dt)
        self.drive, self.share, self.axle = drive, share, drive.axle
        self.s, self.now, self.told = drive.state(x, y, heading), swept.STOP, swept.STOP
        self.poses, self.rate = [(x, y, heading)], math.inf
        self._read()

    def limit(self, rate):
        self.rate = rate or math.inf

    def _read(self):
        (self.x, self.y), self.heading, self.v, self.w = self.drive.centre(self.s), swept.wrap(self.s.turned), abs(self.s.v), self.s.w

    def pose(self):
        return {"x": self.x, "y": self.y, "heading": self.heading, "v": self.v, "w": self.w}

    def _as(self, what, *args):
        if what == "follow":
            return swept.follow(args[0], args[1], rate=self.rate)
        if what == "turn":
            return swept.turn(self.s.turned + args[0], self.rate)
        if what == "away":
            h = args[0] * 2 * math.pi / SECTORS
            way = [(self.x, self.y), (self.x + args[1] * math.cos(h), self.y + args[1] * math.sin(h))]
            return swept.follow(way, args[1] / self.dt, abs(swept.wrap(h - self.heading)) > math.pi / 2, self.rate)
        return swept.STOP

    def follow(self, path, v, along):
        self.told = self._as("follow", path, v)

    def hold(self):
        self.told = swept.STOP

    def away(self, sector, length):
        self.told = self._as("away", sector, length)

    def turn(self, by):
        self.told = self._as("turn", by)

    def coming(self):
        s = self.s
        for _ in range(int(round(self.drive.delay / self.drive.dt))):
            s = self.drive.step(s, self.now)
        return self.drive.centre(s) + (abs(s.v),)

    def foresee(self, what, *args):
        told = self._as(what, *args)
        return tuple([self.drive.roll(self.s, self.now, told, lasts, share) for lasts in (self.dt, None)] for share in (1.0, swept.WEAK))

    def settle(self):
        late = int(round(self.drive.delay / self.drive.dt))
        for i in range(int(round(self.dt / self.drive.dt))):
            if i == late:
                self.now = self.told
            self.s = self.drive.step(self.s, self.now, self.share)
            self.poses.append(self.drive.centre(self.s) + (self.s.turned,))
        self._read()


class ReplayBase:
    """A recorded run's poses and people (a <V>.motion.jsonl log): the commands and plans are what is checked against it."""
    axle = 0.0

    def __init__(self, log):
        self.log, self.i = log, 0

    def bind(self, truth):
        pass

    def pose(self):
        return dict(self.log[self.i]["pose"])

    def coming(self):
        p = self.pose()
        return p["x"], p["y"], p["v"]

    def people(self, k):
        return self.log[k]["people"]

    def fix(self, k):
        return SURE

    def kerbs(self, k):
        return []

    def terrain(self, k):
        return None

    def global_path(self, goal):
        return None

    def ask_path(self, goal):
        pass

    def path(self):
        return self.log[self.i].get("gpath")

    def follow(self, path, v, along):
        pass

    def hold(self):
        pass

    def away(self, sector, length):
        pass

    def turn(self, by):
        pass

    def limit(self, rate):
        pass

    def foresee(self, what, *args):
        """The records are the fake chair's (world/record.py --planned)."""
        p = self.log[self.i]["pose"]
        me = FakeBase(p["x"], p["y"], 0.5)
        me.heading, me.v = p["heading"], p["v"]
        return me.foresee(what, *args)

    def floor_stopped(self):
        return bool(self.log[self.i].get("floor"))

    def settle(self):
        self.i = min(self.i + 1, len(self.log) - 1)


def _wrap(a):
    return (a + math.pi) % (2 * math.pi) - math.pi
