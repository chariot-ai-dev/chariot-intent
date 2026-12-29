"""swept — where a chair with two driven wheels goes on a command, until it stands (DESIGN §18): the poses its outline sweeps.

One prediction for every movement: along a path, on the spot, one short move, and the stop after each. The chair turns about the middle
of its driven axle and not about its outline's centre; a command takes effect late; speed and turn rate change at a limit, so both run on
after a stop. How hard it really brakes nobody has measured, so each movement is rolled forward once with the braking stated and once with
WEAK of it. world/ground.py says whether the poses are clear of the road."""
import math

DT = 0.05                              # s between the poses
WEAK = 0.5                             # of the braking stated, forward and turning, the chair may have
MOST = 60.0                            # s: no movement takes longer


class Drive:
    """What a base says of its chair. AXLE: metres its outline's centre is ahead of the axle; DELAY: s until a command takes effect; ACCEL, DECEL m/s²; RATE rad/s
    and TURN rad/s² of its turning; and how it follows a path: it steers at the point LOOK metres on, by GAIN per rad off, and turns on
    the spot while that is more than FIRST rad off."""

    def __init__(self, axle, delay, accel, decel, rate, turn, look, gain, first):
        self.axle, self.delay, self.accel, self.decel, self.rate, self.turn = axle, delay, accel, decel, rate, turn
        self.look, self.gain, self.first = look, gain, first

    def roll(self, x, y, heading, v, w, before, command, lasts=None):
        """From the outline's centre at (x, y, HEADING), V m/s forward and W rad/s, under the command BEFORE until the delay is over, then
        COMMAND, and a stop after LASTS seconds (None: to its own end). → [the poses of the centre to the standstill] per braking."""
        return [self._roll(x, y, heading, v, w, before, command, lasts, share) for share in (1.0, WEAK)]

    def _roll(self, x, y, heading, v, w, before, command, lasts, share):
        x, y = x - self.axle * math.cos(heading), y - self.axle * math.sin(heading)
        out, t, end = [(x + self.axle * math.cos(heading), y + self.axle * math.sin(heading), heading)], 0.0, None
        turned = heading
        while t < MOST:
            now = before if t < self.delay - 1e-9 else command
            if lasts is not None and t >= self.delay + lasts - 1e-9:
                now = Stop(now)
            v_goal, w_goal = now.goals(self, *out[-1], turned, share)
            v += _near(v_goal - v, (self.decel * share if abs(v_goal) < abs(v) or v_goal * v < 0 else self.accel) * DT)
            w_was = w
            slower = abs(w_goal) < abs(w) or w_goal * w < 0
            w += _near(w_goal - w, self.turn * (share if slower else 1.0) * DT)
            turned += (w_was + w) / 2 * DT
            mid = turned - (w_was + w) / 4 * DT
            x, y, t = x + v * DT * math.cos(mid), y + v * DT * math.sin(mid), t + DT
            out.append((x + self.axle * math.cos(turned), y + self.axle * math.sin(turned), turned))
            if t > self.delay + DT / 2 and v == 0.0 and w == 0.0 and v_goal == 0.0 and w_goal == 0.0:
                break
        return out


class Follow:
    """Along PATH [(x, y)] for the outline's centre at V m/s; BACK: in reverse."""

    def __init__(self, path, v, back=False):
        self.path, self.v, self.back = [tuple(p) for p in path], v, back

    def goals(self, d, x, y, heading, turned, share):
        at, left = ahead(self.path, x, y, d.look)
        if left <= 1e-3:
            return 0.0, 0.0
        off = wrap(math.atan2(at[1] - y, at[0] - x) + (math.pi if self.back else 0.0) - heading)
        w = max(-d.rate, min(d.rate, d.gain * off))
        if abs(off) > d.first:
            return 0.0, w
        v = min(self.v, math.sqrt(2 * d.decel * share * left))
        return -v if self.back else v, w


class Turn:
    """On the spot until TO, rad; not brought into ±π, so that it says which way round."""

    def __init__(self, to):
        self.to = to

    def goals(self, d, x, y, heading, turned, share):
        off = self.to - turned
        return 0.0, max(-d.rate, min(d.rate, d.gain * off)) if abs(off) > 0.01 else 0.0


class Stop:
    """Stand still. AFTER: what it did before; a chair that slides on does not steer."""

    def __init__(self, after=None):
        pass

    def goals(self, d, x, y, heading, turned, share):
        return 0.0, 0.0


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


def between(poses, step=0.05, turn=0.05):
    """POSES of a chair that turns about its outline's centre, with poses filled in: turned first, then moved."""
    out = [poses[0]]
    for x1, y1, h1 in poses[1:]:
        x0, y0, h0 = out[-1]
        by, far = wrap(h1 - h0), math.hypot(x1 - x0, y1 - y0)
        n, m = math.ceil(abs(by) / turn), math.ceil(far / step)
        out += [(x0, y0, h0 + by * i / n) for i in range(1, n + 1)] + [(x0 + (x1 - x0) * i / m, y0 + (y1 - y0) * i / m, h0 + by) for i in range(1, m + 1)]
    return out


def wrap(a):
    return (a + math.pi) % (2 * math.pi) - math.pi


def _near(d, most):
    return max(-most, min(most, d))
