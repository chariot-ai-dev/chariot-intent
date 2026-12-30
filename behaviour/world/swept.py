"""swept — where a chair with two driven wheels goes on a command, until it stands (DESIGN §18): the poses its outline sweeps.

`Drive.step` is the one integration there is: a simulated chair moves by it (world/base.py DriveBase, the workbench's plant) and the
prediction rolls by it, so that the two cannot differ. The chair turns about the middle of its driven axle and not about its outline's
centre; a command takes effect late; speed and turn rate change at a limit, so both run on after a stop. Over a step the speeds are the mean
of those before and after it. How hard the chair really brakes nobody has measured: `share` is the part of the stated braking it has."""
import math
from collections import namedtuple

WEAK = 0.5                             # of the braking stated, forward and turning, the chair may have
MOST = 60.0                            # s: no movement takes longer
BEHIND = 2.6                           # rad off its way: that far round both ways are as good
STOP = {"speed": 0.0, "path": None}

State = namedtuple("State", "x y turned v w")          # of the axle's middle; TURNED: its heading, not brought into ±π


def follow(path, v, back=False, rate=math.inf):
    """What a drive is told: along PATH [(x, y)] for the outline's centre at V m/s; BACK: in reverse; RATE: rad/s, no faster round."""
    return {"speed": v, "path": [tuple(p) for p in path], "back": back, "rate": rate} if v > 0.0 and len(path) > 1 else STOP


def turn(to, rate=math.inf):
    """… or on the spot until `turned` is TO; which says which way round."""
    return {"speed": 0.0, "path": None, "turn": to, "rate": rate}


class Way(list):
    """Poses [(x, y, heading)] of the outline's centre, the first the present one, and ENDS, by how many seconds from now it is past each."""

    def __init__(self, poses, ends):
        super().__init__(poses)
        self.ends = ends


class Drive:
    """What a base says of its chair. AXLE: metres its outline's centre is ahead of the axle; DELAY: s until a command takes effect; ACCEL,
    DECEL m/s²; RATE rad/s and TURN rad/s² of its turning; and how it follows a path: it steers at the point LOOK metres on, by GAIN per rad
    off, and turns on the spot while that is more than FIRST rad off. DT: s of a step."""

    def __init__(self, axle, delay, accel, decel, rate, turn, look, gain, first, dt=0.1):
        self.axle, self.delay, self.accel, self.decel, self.rate, self.turn = axle, delay, accel, decel, rate, turn
        self.look, self.gain, self.first, self.dt = look, gain, first, dt

    def state(self, x, y, heading, v=0.0, w=0.0):
        """With the outline's centre at (x, y)."""
        return State(x - self.axle * math.cos(heading), y - self.axle * math.sin(heading), heading, v, w)

    def centre(self, s):
        return s.x + self.axle * math.cos(s.turned), s.y + self.axle * math.sin(s.turned)

    def step(self, s, told, share=1.0):
        """One step under what it is TOLD."""
        rate = min(self.rate, told.get("rate", math.inf))
        decel, turned_by, w_goal, speed, back = self.decel * share, self.turn * share, 0.0, told["speed"], told.get("back", False)
        if told.get("turn") is not None:
            speed, off = 0.0, told["turn"] - s.turned
            w_goal = max(-rate, min(rate, self.gain * off)) if abs(off) > 0.01 else 0.0
        elif told["path"] and speed > 0.0:
            c = self.centre(s)
            at, left = ahead(told["path"], c[0], c[1], self.look)
            speed = min(speed, math.sqrt(2 * decel * left))
            if left > 1e-3:
                off = wrap(math.atan2(at[1] - c[1], at[0] - c[0]) + (math.pi if back else 0.0) - s.turned)
                if abs(off) > BEHIND and s.w * off < 0.0:              # its way lies behind it: round the way it turns already, or it never gets there
                    off += math.copysign(2 * math.pi, s.w)
                w_goal = max(-rate, min(rate, self.gain * off))
                if abs(off) > self.first:
                    speed = 0.0
        goal = -speed if back else speed
        v = s.v + _near(goal - s.v, (decel if abs(goal) < abs(s.v) or goal * s.v < 0 else self.accel) * self.dt)
        w = s.w + _near(w_goal - s.w, (turned_by if abs(w_goal) < abs(s.w) or w_goal * s.w < 0 else self.turn) * self.dt)
        mid, by = s.turned + (s.w + w) / 4 * self.dt, (s.v + v) / 2 * self.dt
        return State(s.x + by * math.cos(mid), s.y + by * math.sin(mid), s.turned + (s.w + w) / 2 * self.dt, v, w)

    def roll(self, s, before, told, lasts=None, share=1.0):
        """From S, under the command BEFORE until the delay is over, then as TOLD, and a stop after LASTS seconds (None: to its own end).
        → the poses of the outline's centre to the standstill."""
        out, late = [self.centre(s) + (s.turned,)], int(round(self.delay / self.dt))
        end = None if lasts is None else late + int(round(lasts / self.dt))
        for i in range(int(MOST / self.dt)):
            now = before if i < late else told if end is None or i < end else STOP
            s = self.step(s, now, share)
            out.append(self.centre(s) + (s.turned,))
            if i >= late and s.v == 0.0 and s.w == 0.0 and (end is None or i >= end or now is STOP):
                break
        return Way(out, [i * self.dt for i in range(len(out))])


def ahead(path, x, y, look):
    """(the point LOOK metres further on PATH than its place nearest (x, y), the metres left from there to its end)."""
    best, legs = None, [math.dist(a, b) for a, b in zip(path, path[1:])]
    for i, (a, b) in enumerate(zip(path, path[1:])):
        if legs[i] > 1e-9:
            s = max(0.0, min(1.0, ((x - a[0]) * (b[0] - a[0]) + (y - a[1]) * (b[1] - a[1])) / legs[i] ** 2))
            d = math.hypot(a[0] + (b[0] - a[0]) * s - x, a[1] + (b[1] - a[1]) * s - y)
            if best is None or d < best[0] - 1e-9:
                best = d, i, s * legs[i]
    if best is None:
        return path[-1], 0.0
    _, i, s = best
    left, s = sum(legs[i:]) - s, s + look
    while i < len(legs) and s > legs[i]:
        s -= legs[i]
        i += 1
    if i >= len(legs):
        return path[-1], left
    (ax, ay), (bx, by) = path[i], path[i + 1]
    return (ax + (bx - ax) * s / legs[i], ay + (by - ay) * s / legs[i]), left


def between(poses):
    """POSES of a chair that turns about its outline's centre, first turned and then moved; a turn in parts, none so large that the outline
    could pass by between them."""
    out = [poses[0]]
    for x1, y1, h1 in poses[1:]:
        x0, y0, h0 = out[-1]
        by = wrap(h1 - h0)
        n = math.ceil(abs(by) / 0.1)
        out += [(x0, y0, h0 + by * i / n) for i in range(1, n + 1)] + [(x1, y1, h0 + by)]
    return out


def ticks(poses, dt):
    """The Way through POSES, one a tick of DT, of a chair that moves as `between` has it."""
    out, ends = [poses[0]], [0.0]
    for i, p in enumerate(poses[1:], 1):
        out += between([out[-1], p])[1:]
        ends += [i * dt] * (len(out) - len(ends))
    return Way(out, ends)


def wrap(a):
    return (a + math.pi) % (2 * math.pi) - math.pi


def _near(d, most):
    return max(-most, min(most, d))
