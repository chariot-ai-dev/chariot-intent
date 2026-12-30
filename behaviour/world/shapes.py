"""shapes — what is around the chair, as convex polygons in the map's metres: the one kind of thing that the words (world/margin.py), the planner's
room (world/motion.py) and the last check (world/guard.py) read. A road's edge may run in any direction, a wall may be of any length."""
import math

EPS = 1e-9


class Shape:
    """KIND: road, object, person or vehicle. POINTS: the corners in order, or the two ends of an edge. OFF: metres its edge may be off. V: m/s it
    moves, straight on; NAME: whose it is."""
    __slots__ = ("kind", "points", "off", "name", "v", "box")

    def __init__(self, kind, points, off=0.0, name=None, v=(0.0, 0.0)):
        self.kind, self.points, self.off, self.name, self.v = kind, [tuple(p) for p in points], off, name, v
        xs, ys = [p[0] for p in self.points], [p[1] for p in self.points]
        self.box = min(xs), min(ys), max(xs), max(ys)

    def until(self, t):
        """All places it may be at within T seconds: it goes straight on, or stops anywhere on that way."""
        if t <= 0.0 or self.v == (0.0, 0.0):
            return self
        return Shape(self.kind, hull(self.points + [(x + self.v[0] * t, y + self.v[1] * t) for x, y in self.points]), self.off, self.name)

    def cut(self, at, axis):
        """(from, to) where the line x = AT (AXIS 0) or y = AT (1) runs through its inside, or None."""
        if not self.box[axis] < at < self.box[axis + 2]:
            return None
        on = []
        for p, q in edges(self.points):
            if (p[axis] - at) * (q[axis] - at) <= 0.0 and p[axis] != q[axis]:
                on.append(p[1 - axis] + (q[1 - axis] - p[1 - axis]) * (at - p[axis]) / (q[axis] - p[axis]))
        return min(on), max(on)

    def nearest(self, x, y):
        """The point of it nearest to (x, y): that itself, inside."""
        if holds(self.points, x, y):
            return x, y
        return min((_foot(x, y, p, q) for p, q in edges(self.points)), key=lambda f: math.hypot(f[0] - x, f[1] - y))


def box(x0, y0, x1, y1):
    return [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]


def strip(a, b, width):
    """A straight lane from A to B."""
    n = math.dist(a, b)
    nx, ny = -(b[1] - a[1]) / n * width / 2, (b[0] - a[0]) / n * width / 2
    return [(a[0] - nx, a[1] - ny), (b[0] - nx, b[1] - ny), (b[0] + nx, b[1] + ny), (a[0] + nx, a[1] + ny)]


def body(x, y, heading, length, width):
    c, s, p, q = math.cos(heading), math.sin(heading), length / 2, width / 2
    return [(x + a * c - b * s, y + a * s + b * c) for a, b in ((p, q), (-p, q), (-p, -q), (p, -q))]


def edges(points):
    return zip(points, points[1:] + points[:1])


def holds(points, x, y, by=0.0):
    """(x, y) lies in the convex polygon POINTS, more than BY metres from its edge."""
    side = [((q[0] - p[0]) * (y - p[1]) - (q[1] - p[1]) * (x - p[0])) / n for p, q in edges(points) if (n := math.dist(p, q)) > EPS]
    return len(points) > 2 and (min(side) > by or max(side) < -by)


def hull(points):
    """The convex hull, counterclockwise."""
    pts = sorted(set(points))
    if len(pts) < 3:
        return pts
    out = []
    for run in (pts, pts[::-1]):
        part = []
        for p in run:
            while len(part) > 1 and (part[-1][0] - part[-2][0]) * (p[1] - part[-2][1]) - (part[-1][1] - part[-2][1]) * (p[0] - part[-2][0]) <= 0.0:
                part.pop()
            part.append(p)
        out += part[:-1]
    return out


def apart(one, other, over=1e-6):
    """Metres between two convex polygons, or an edge and one; 0.0: they touch; -1.0: they overlap by more than OVER."""
    free, squares = -math.inf, []
    for p, q in ((one, other), (other, one)):
        for (x0, y0), (x1, y1) in edges(p):
            dx, dy = x1 - x0, y1 - y0
            n = dx * dx + dy * dy
            if n < 1e-18:
                continue
            yours = [dx * (y - y0) - dy * (x - x0) for x, y in q]
            mine = [dx * (y - y0) - dy * (x - x0) for x, y in p] if len(p) > 2 else (0.0,)
            free = max(free, max(min(yours) - max(mine), min(mine) - max(yours)) / math.sqrt(n))
            for (x, y), s in zip(q, yours):
                t = ((x - x0) * dx + (y - y0) * dy) / n
                squares.append(s * s / n if 0.0 <= t <= 1.0 else (x - x0) ** 2 + (y - y0) ** 2 if t < 0.0 else (x - x1) ** 2 + (y - y1) ** 2)
    if free < -over:
        return -1.0
    return math.sqrt(min(squares)) if free > 0.0 else 0.0


def side_of(points, x, y, nx, ny):
    """The part of the convex POINTS on N's side of the line through (x, y), or None where it has no extent there."""
    side = [(px - x) * nx + (py - y) * ny for px, py in points]
    if max(side) <= 1e-6:
        return None
    if min(side) >= 0.0:
        return points
    out = []
    for (p, a), (q, b) in edges(list(zip(points, side))):
        if a >= 0.0:
            out.append(p)
        if (a > 0.0 > b) or (a < 0.0 < b):
            t = a / (a - b)
            out.append((p[0] + t * (q[0] - p[0]), p[1] + t * (q[1] - p[1])))
    return out


def _foot(x, y, p, q):
    dx, dy = q[0] - p[0], q[1] - p[1]
    n = dx * dx + dy * dy
    t = min(1.0, max(0.0, ((x - p[0]) * dx + (y - p[1]) * dy) / n)) if n > 1e-18 else 0.0
    return p[0] + t * dx, p[1] + t * dy
