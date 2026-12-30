"""passing — someone comes along the chair's way, from ahead or from behind, or it catches up with them (DESIGN §18). Whatever line the chair drives and whatever the planner
finds cheaper: while they come, no part of its outline gets nearer to where they can pass. If that leaves them less than ROOM, the chair stops in
time, where it is, and stands until they are by. It does not make way sideways, and it does not back up: it cannot see behind itself. Who
stops in front of it is not by: it still stands, and if they stay it says who is in its way (the bounded wait). Beside anyone who stands it keeps
ROOM too: it makes no move that brings it nearer than that to their body.

Where they can pass is taken as the strip they ride or walk in now, straight on. That is a guess, and the only one that asks nothing of the belief."""
import math

from . import assumed

ROOM = 0.5                             # m between the bodies: the limit (the user's ruling, DESIGN amendment 4)
SOON = 4.0                             # s until they are level with the chair: they are coming. It stands after 2.3 s: a decision, the delay, 1.2 m/s at 1.0 m/s²,
                                       # and the decision before they were seen
WALKS = 0.3                            # m/s: slower, a person stands
STAYS = 3.0                            # m: one who came and stopped this near may go on any moment
ALONG = 0.7                            # cos of 45°: across the way they are a crossing walker, which nav's rules yield to
SLACK = 0.02                           # m the outline may waver on a straight line


class Passer:
    def __init__(self, name, x, y, heading, speed, half_width, half_length):
        self.name, self.x, self.y, self.speed, self.half, self.long = name, x, y, speed, half_width, half_length
        self.u = math.cos(heading), math.sin(heading)
        self.had = -math.inf                                      # the most it has left them since they come: SLACK is given once, not each tick

    def gap(self, outline):
        """Metres from OUTLINE to the strip they need; negative: so far into it."""
        side = [self.u[0] * (y - self.y) - self.u[1] * (x - self.x) for x, y in outline]
        lo, hi = min(side), max(side)
        return (lo if lo > 0.0 else -hi if hi < 0.0 else -min(hi, -lo)) - self.half

    def near(self, outline):
        """Metres from OUTLINE, a convex one in order, to their body; 0.0: they touch."""
        (ux, uy), a, b = self.u, self.long, self.half
        body = [(self.x + i * a * ux - j * b * uy, self.y + i * a * uy + j * b * ux) for i, j in ((1, 1), (-1, 1), (-1, -1), (1, -1))]
        apart, least = False, math.inf
        for one, other in ((outline, body), (body, outline)):
            for (x0, y0), (x1, y1) in zip(one, one[1:] + one[:1]):
                dx, dy = x1 - x0, y1 - y0
                n = dx * dx + dy * dy
                side = [dx * (y - y0) - dy * (x - x0) for x, y in one + other]
                mine, yours = side[:len(one)], side[len(one):]
                apart |= min(mine) > max(yours) or max(mine) < min(yours)
                for x, y in other:
                    t = min(1.0, max(0.0, ((x - x0) * dx + (y - y0) * dy) / n))
                    least = min(least, math.hypot(x - x0 - t * dx, y - y0 - t * dy))
        return least if apart else 0.0

    def comes(self, outline, v):
        """They are not yet by, and will be level with OUTLINE, which moves at V (vx, vy), within SOON; or it is as near behind them as it needs to
        stop, two decisions included, whatever they do."""
        ahead = [self.u[0] * (x - self.x) + self.u[1] * (y - self.y) for x, y in outline]
        left, along = min(ahead) - self.long, v[0] * self.u[0] + v[1] * self.u[1]
        if max(ahead) < -self.long:
            fast = max(along, 0.0)
            return -self.long - max(ahead) <= ROOM + fast * (1.0 + assumed.DELAY) + fast * fast / (2 * assumed.BRAKE)
        closing = self.speed - along
        return left <= 0.0 or closing > 0.0 and left / closing <= SOON


def coming(people, outline, v, ways, before=()):
    """The PEOPLE [Passer] who come along one of WAYS [unit vector]. BEFORE: who came a tick ago; one of them who stops near is not by."""
    was = {q.name: q for q in before}
    for p in people:
        if p.speed < WALKS and p.name in was:
            p.u = was[p.name].u                                   # the way they were going
    out = [p for p in people if p.speed >= WALKS and any(abs(p.u[0] * w[0] + p.u[1] * w[1]) >= ALONG for w in ways) and p.comes(outline, v)]
    for p in people:
        if p.speed < WALKS and p.name in was:
            ahead = [p.u[0] * (x - p.x) + p.u[1] * (y - p.y) for x, y in outline]
            if max(ahead) >= -p.long and min(ahead) - p.long <= STAYS:
                out.append(p)
    for p in out:
        p.had = max([p.gap(outline)] + [q.had for q in before if q.name == p.name and abs(p.u[0] * q.u[0] + p.u[1] * q.u[1]) > ALONG and
                                        abs(q.u[0] * (p.y - q.y) - q.u[1] * (p.x - q.x)) < 0.1])           # on the same strip as then
    return out


def waits(people, outline):
    """The first of PEOPLE, who are coming, for whom the chair has to stand: they have less than ROOM beside it."""
    return next((p for p in people if p.gap(outline) < ROOM), None)


def lets(people, standing, outlines):
    """The outline may go through OUTLINES, the first the one it has now: it gets no nearer to where any of PEOPLE, who are coming, can pass, and
    not within ROOM of the body of anyone STANDING; if it is, no nearer."""
    return all(p.gap(o) >= min(p.had - SLACK, p.gap(outlines[0])) for p in people for o in outlines[1:]) and \
        all(p.near(o) >= min(ROOM, p.near(outlines[0])) - 1e-3 for p in standing for o in outlines[1:])
