"""passing — someone comes along the chair's way, from ahead or from behind, or it catches up with them (DESIGN §18). Whatever line the chair drives and whatever the planner
finds cheaper: while they come, no part of its outline gets nearer to where they can pass. If that leaves them less than ROOM, the chair stops in
time, where it is, and stands until they are by. It does not make way sideways, and it does not back up: it cannot see behind itself. Who
stops in front of it is not by: it still stands, and if they stay it says who is in its way (the bounded wait). How near it may go to people who
stand is a word for the rules (world/margin.py).

Where they can pass is taken as the strip they ride or walk in now, straight on. That is a guess, and the only one that asks nothing of the belief."""
import math

from . import assumed, margin

ROOM = 0.5                             # m between the bodies: the limit (the user's ruling, DESIGN amendment 4)
SOON = 4.0                             # s until they are level with the chair: they are coming. It stands after 2.3 s: a decision, the delay, 1.2 m/s at 1.0 m/s²,
                                       # and the decision before they were seen
WALKS = 0.3                            # m/s: slower, a person stands
STAYS = 3.0                            # m: one who came and stopped this near may go on any moment
ALONG = 0.7                            # cos of 45°: across the way they are a crossing walker, which nav's rules yield to
TOUCH = 0.02                           # m: as good as contact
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

    def body(self, on=0.0):
        """Its corners; ON: with so many metres more before it, where they will be."""
        (ux, uy), a, b = self.u, self.long, self.half
        return [(self.x + (i * a + on * (i > 0)) * ux - j * b * uy, self.y + (i * a + on * (i > 0)) * uy + j * b * ux) for i, j in ((1, 1), (-1, 1), (-1, -1), (1, -1))]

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


def lets(people, outlines):
    """The outline may go through OUTLINES, the first the one it has now: it gets no nearer to where any of PEOPLE, who are coming, can pass."""
    return all(p.gap(o) >= min(p.had - SLACK, p.gap(outlines[0])) for p in people for o in outlines[1:])


def touches(shapes, outlines):
    """Somewhere on OUTLINES, the first the one it has now, the chair comes to touch one of SHAPES, or nearer to one it touches already."""
    return any(margin.apart(o, s) < min(TOUCH, margin.apart(outlines[0], s)) - 1e-6 for s in shapes for o in outlines[1:])
