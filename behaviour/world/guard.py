"""guard — the last check: one function, `refuses`, that every command by which the chair moves itself passes, whichever mover it has and whoever
asks for it (DESIGN §18; ROAD.md lists the callers). It asks one thing only: under this command, and a stop after it, with the braking and the
delay assumed, does any part of the outline come on a road or on ground nobody knows, or touch anything? It knows no rule, no word and no plan.

What is around is one list of shapes (world/shapes.py), the same that the words and the planner read: the drawn map's roads, in any direction; what
stands there, its whole length; what the height grid sees; people, cyclists and vehicles, and where they can be by then if they go straight on or stop.
How far an edge may be off is taken from the distance. Who comes along the way has more (world/passing.py). If it refuses, it says what."""
import math
from collections import namedtuple

from . import passing, shapes

FINE = 1e-6                            # m that the bulge of an arc may hide where a chair near an edge may come no nearer
SPARE = 1e-3                           # m more than it needs: enough to be measured roughly

Refusal = namedtuple("Refusal", "kind name along")     # what is in the way, whose it is, and after how many metres of the way


def refuses(way, outline, around, coming=(), more=None):
    """None: the chair may go this WAY [(x, y, heading)], the first where it is now, to where it stands again (swept.Way: with the seconds at each).
    Else what is against it. OUTLINE(x, y, heading): its corners. AROUND [Shape]. COMING [Passer]: who comes along. MORE: metres to a road that a
    plan keeps besides what the edge may be off; under 0: less. No command is asked with less.

    One that is nearer to something already may move only so that it never gets nearer again: not than it is, and not than it has got on the way.
    One that touches something, or stands on a road, does not move by itself. Between two poses the outline is within the hull of both, but for the
    bulge of the arc, which is taken off or, where it counts, made small by more poses."""
    steps = [(a, b, i + 1) for i, (a, b) in enumerate(zip(way, way[1:])) if math.dist(a[:2], b[:2]) > 1e-9 or abs(b[2] - a[2]) > 1e-9]
    if not steps:
        return None
    bodies = [outline(*p) for p in way]
    if coming:
        who = passing.waits(coming, bodies[0]) or passing.against(coming, bodies)
        if who:
            return Refusal("person", who.name, 0.0)
    ends, most = getattr(way, "ends", None), max([s.off for s in around], default=0.0) + max(more or 0.0, 0.0) + SPARE
    xs, ys = [x for b in bodies for x, _ in b], [y for b in bodies for _, y in b]
    lo_x, lo_y, hi_x, hi_y = min(xs) - most, min(ys) - most, max(xs) + most, max(ys) + most
    size = max(math.dist(p, way[0][:2]) for p in bodies[0]) * 2              # no point of the chair is farther from what it turns about
    first = None
    for s in around:
        last = s.until(ends[-1]) if ends else s
        if last.box[0] > hi_x or last.box[2] < lo_x or last.box[1] > hi_y or last.box[3] < lo_y:
            continue
        need = max(0.0, s.off + (more or 0.0) * (s.kind == "road"))
        at = _against(steps, bodies, outline, s, ends, need, size)
        if at is not None and (first is None or at < first[1]):
            first = s, at
    return Refusal(first[0].kind, first[0].name, round(sum(math.dist(a[:2], b[:2]) for a, b, i in steps if i < first[1]), 3)) if first else None


def _against(steps, bodies, outline, s, ends, need, size):
    """The first of STEPS that comes nearer to S than it may, or None."""
    now = shapes.apart(bodies[0], s.points)
    if now < 0.0 or now == 0.0 and need > 0.0:
        return 0
    free = now >= need + SPARE
    least = need if free else min(now, need) - 1e-9
    box = s.until(ends[-1]).box if ends else s.box
    for a, b, i in steps:
        there = s.until(ends[i]) if ends else s
        by = abs(b[2] - a[2])
        bulge = (math.dist(a[:2], b[:2]) + size * by) * by / 8
        if free:
            want = need + bulge
            both = bodies[i - 1] + bodies[i]
            if max(box[0] - max(p[0] for p in both), min(p[0] for p in both) - box[2], box[1] - max(p[1] for p in both), min(p[1] for p in both) - box[3]) > want:
                continue
            if shapes.apart(shapes.hull(both), there.points) < want:
                return i
            continue
        n = max(1, math.ceil(math.sqrt(bulge / FINE)))
        at = [tuple(p + (q - p) * k / n for p, q in zip(a, b)) for k in range(n + 1)]
        for p, q in zip(at, at[1:]):
            q = outline(*q)
            if shapes.apart(shapes.hull(outline(*p) + q), there.points) < least - 2 * FINE:
                return i
            least = max(least, min(shapes.apart(q, there.points), need) - 1e-9)
    return None
