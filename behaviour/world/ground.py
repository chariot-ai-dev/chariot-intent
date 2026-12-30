"""ground — where the chair may be while it drives itself (DESIGN §18): the whole outline on ground known to be for walking. Everything
else is a road to it: a crossing, a car lane, a driveway, a cycle way, and every place the map does not know.

A list of what is allowed, not of what is forbidden: a kind this file has never heard of is a stop. The boundary is the map's own, in metres
(a zone's rectangle, a lane's strip), not its cells': a pavement that ends at 8.30 ends there. `lets` is the one judgement of a movement: the
whole outline, edges included, over the whole way (`Mover.send` and `Planned.send` in world/motion.py ask it last, of every command)."""
import math

from . import margin

WALK = ("sidewalk", "path", "plaza")
WHY = {"crossing": "crossing", None: "unknown"}        # any other kind: road
KEEP = margin.TABLE["road"][0] + margin.UNSURE         # m the line it drives and the place it stops at keep from all other ground: the word there is ok
FLOOR = margin.TABLE["road"][2] + margin.UNSURE        # m no plan goes under: nearer the word is critical
TRACK = 0.05                           # m of FLOOR a plan may lose farther on, where it is planned again before the chair comes there
FAR = 1000.0                           # m of unknown ground around the map
EPS = 1e-6


class Ground:
    def __init__(self, h):
        self.h, self.cell = h, float(h.scene.header["cell"])
        self.length, self.width = float(h.scene.chair["length"]), float(h.scene.chair["width"])
        self.kinds, self.known, self.bad, self.near = {}, None, [], []

    def refresh(self):
        """Read the map again: it may have learned something."""
        d = self.h.m.load()
        known = {tuple(int(v) for v in c[1:].split("_")): z for c, (_, _, z) in d["cells"].items()}
        kinds, lanes = {z: self.h.m.zone_kind(z) for z in d["zones"]}, list(self.h.scene.net.get("lanes") or ())
        if (known, kinds, lanes) == self.known:
            return
        self.known, self.kinds = (known, kinds, lanes), {ij: kinds.get(z) for ij, z in known.items()}
        c, rects = self.cell, {z["id"]: [float(v) for v in z["rect"]] for z in self.h.scene.net.get("zones") or () if z["id"] in kinds}
        walk = set()
        for (i, j), z in known.items():
            if self.why(kinds.get(z)):
                continue
            x0, y0, x1, y1 = i * c, j * c, (i + 1) * c, (j + 1) * c
            if z not in rects:
                walk.add((x0, y0, x1, y1))
                continue
            for o in [z] + [o for o in rects if o != z and not self.why(kinds[o])]:      # a cell holds one zone's name, and the edge may run through it
                a0, b0, a1, b1 = rects[o]
                box = max(x0, a0), max(y0, b0), min(x1, a1), min(y1, b1)
                if o == z:
                    box = self._widened(box, rects[z], d["zones"][z].get("width"))
                if box[2] - box[0] > EPS and box[3] - box[1] > EPS:
                    walk.add(box)
        roads = [r for z, r in rects.items() if self.why(kinds[z])]
        roads += [(i * c, j * c, (i + 1) * c, (j + 1) * c) for (i, j), z in known.items() if self.why(kinds.get(z)) and z not in rects]
        for ln in lanes:
            (x0, y0), (x1, y1), w = ln["from"], ln["to"], float(ln["width"]) / 2
            if y0 == y1 or x0 == x1:
                roads.append((min(x0, x1) - (w if x0 == x1 else 0), min(y0, y1) - (w if y0 == y1 else 0),
                              max(x0, x1) + (w if x0 == x1 else 0), max(y0, y1) + (w if y0 == y1 else 0)))
        self.bad = _others(_runs(walk), roads)
        self.near = margin.drawn(self.bad)

    @staticmethod
    def _widened(box, rect, width):
        """BOX, a cell's part of RECT, out to the walk's stated WIDTH where it lies on RECT's long side: S4's path is 1.6 m and one cell wide."""
        (a0, b0, a1, b1), (x0, y0, x1, y1) = rect, box
        along = a1 - a0 >= b1 - b0
        more = ((width or 0.0) - (b1 - b0 if along else a1 - a0)) / 2
        if more <= 0.0:
            return box
        if along:
            return x0, y0 - more * (y0 <= b0 + EPS), x1, y1 + more * (y1 >= b1 - EPS)
        return x0 - more * (x0 <= a0 + EPS), y0, x1 + more * (x1 >= a1 - EPS), y1

    def why(self, kind):
        """What stops the chair at a place of KIND, or None: it may go there."""
        return None if kind in WALK else WHY.get(kind, "road")

    def at(self, x, y):
        """What stops the chair at the point (x, y), or None."""
        if not any(x0 + EPS < x < x1 - EPS and y0 + EPS < y < y1 - EPS for x0, y0, x1, y1 in self.bad):
            return None
        return self.why(self.kinds.get((math.floor(x / self.cell), math.floor(y / self.cell)))) or "road"

    def outline(self, x, y, heading, front=0.0):
        """Its corners; FRONT: with so many metres more before it."""
        c, s, p, q = math.cos(heading), math.sin(heading), self.length / 2, self.width / 2
        return [(x + a * c - b * s, y + a * s + b * c) for a, b in ((p + front, q), (-p, q), (-p, -q), (p + front, -q))]

    def off(self, x, y, heading):
        """A part of the outline is not on ground for walking."""
        return self.room(x, y, heading, 0.0) < 0.0

    def room(self, x, y, heading, most=math.inf, front=0.0):
        """Metres from the outline, its edges included, to the nearest ground that is not for walking; -1.0 on it. MOST: enough is known."""
        return self._room(self.outline(x, y, heading, front), most)

    def _room(self, poly, most=math.inf):
        xs, ys = [p[0] for p in poly], [p[1] for p in poly]
        lo_x, hi_x, lo_y, hi_y, least = min(xs), max(xs), min(ys), max(ys), most
        for r in self.bad:
            dx, dy = max(r[0] - hi_x, lo_x - r[2], 0.0), max(r[1] - hi_y, lo_y - r[3], 0.0)
            if dx * dx + dy * dy >= least * least and (dx or dy or least > 0.0) and not (dx == dy == 0.0):
                continue
            d = _apart(poly, r)
            if d < 0.0:
                return d
            least = min(least, d)
        return least

    def lets(self, poses, keep=0.0):
        """The chair may sweep POSES [(x, y, heading)], the first where it is now: at no time comes any part of its outline nearer than KEEP
        to a road or to ground the map does not know, or, unless a plan asks for more, onto it. One that is nearer already may only move so that it never gets nearer again: not than
        it is, and not than it has got on the way.
        Between two poses the outline is within the hull of both, but for the bulge of the arc, which is taken off or, where every
        tenth of a millimetre counts, made small by more poses."""
        now = self.room(*poses[0], most=keep + 0.002)
        if now < 0.0:
            return False
        free = now >= keep + 0.001
        need = keep + 0.001 if free else min(now, keep) - EPS
        reach = math.hypot(self.length, self.width)                  # no point of the chair is farther from its axle
        for a, b in zip(poses, poses[1:]):
            by = abs(b[2] - a[2])
            way = math.dist(a[:2], b[:2])
            if way < 1e-9 and by < 1e-9:
                continue
            bulge = (way + reach * by) * by / 8
            n = 1 if free else max(1, math.ceil(math.sqrt(bulge / 1e-6)))
            at = [tuple(p + (q - p) * i / n for p, q in zip(a, b)) for i in range(n + 1)]
            for p, q in zip(at, at[1:]):
                want = need + (bulge if free else 0.0)
                if self._room(_hull(self.outline(*p) + self.outline(*q)), want + 0.001) < want - (0.0 if free else 2e-6):
                    return False
                if not free:
                    need = max(need, min(self.room(*q, most=keep + 0.002), keep) - EPS)
        return True

    def straight(self, a, b):
        """Headed from A to B, the chair's centre may go there and keep its distance."""
        h = math.atan2(b[1] - a[1], b[0] - a[0])
        return self._room(_hull(self.outline(*a, h) + self.outline(*b, h)), KEEP + 0.002) >= KEEP + 0.002

    def turns(self):
        """Metres from other ground at which the chair can turn about its outline's centre and keep its distance."""
        return math.hypot(self.length, self.width) / 2 + KEEP + 0.01

    def passes(self):
        """… and at which it drives along beside it, with a little for how well it holds a line."""
        return self.width / 2 + KEEP + 0.10

    def inside(self, x, y, need=None):
        """(x, y), a cell's centre, moved so far from all other ground that the chair can turn there and keep its distance, or NEED metres; to
        the middle where there is no such place."""
        need = need or self.turns()
        y = self._between([(r[1], r[3]) for r in self.bad if r[0] < x < r[2]], y, need)
        x = self._between([(r[0], r[2]) for r in self.bad if r[1] < y < r[3]], x, need)
        best = None
        for _ in range(8):                     # … and off the corners beside it, which lie on neither line
            near = [(x - max(r[0], min(r[2], x)), y - max(r[1], min(r[3], y))) for r in self.bad]
            near = [(math.hypot(dx, dy), dx, dy) for dx, dy in near if 1e-9 < math.hypot(dx, dy) < need - 1e-6]
            room = min(near, default=(need,))[0]
            if best is None or room > best[0] + 1e-9:
                best = room, x, y
            if not near:
                break
            d, dx, dy = min(near)
            x, y = x + dx / d * (need - d), y + dy / d * (need - d)
        return best[1:]

    @staticmethod
    def _between(walls, v, need):
        """V moved NEED from the WALLS [(from, to)] of the gap it is in, or of the nearest gap."""
        gaps, at = [], None
        for a, b in sorted(walls):
            if at is not None and a > at + EPS:
                gaps.append((at, a))
            at = b if at is None else max(at, b)
        if not gaps:
            return v
        a, b = min(gaps, key=lambda g: max(g[0] - v, v - g[1], 0.0))
        return (a + b) / 2 if b - a < 2 * need else max(a + need, min(b - need, v))

    def gap(self, x, y, heading, ij):
        """Metres between the outline and the zone of cell IJ, where it begins near that cell."""
        c, z = self.cell, self.known[0].get(ij)
        box = ((ij[0] - 1) * c, (ij[1] - 1) * c, (ij[0] + 2) * c, (ij[1] + 2) * c)
        own = next((r["rect"] for r in self.h.scene.net.get("zones") or () if r["id"] == z), None)
        near = (max(box[0], own[0]), max(box[1], own[1]), min(box[2], own[2]), min(box[3], own[3])) if own else None
        if not near or near[0] >= near[2] or near[1] >= near[3]:
            near = (ij[0] * c, ij[1] * c, (ij[0] + 1) * c, (ij[1] + 1) * c)
        return max(0.0, _apart(self.outline(x, y, heading), near))


def _runs(boxes):
    """BOXES side by side in a row as one: fewer edges."""
    rows, out = {}, []
    for x0, y0, x1, y1 in boxes:
        rows.setdefault((y0, y1), []).append((x0, x1))
    for (y0, y1), row in rows.items():
        at = None
        for a, b in sorted(row):
            if at and a <= at[1] + EPS:
                at[1] = max(at[1], b)
            else:
                at = [a, b]
                out.append((at, y0, y1))
    return [(at[0], y0, at[1], y1) for at, y0, y1 in out]


def _others(walk, roads):
    """All ground but WALK, and ROADS wherever they lie, as rectangles; around the map it goes on for FAR."""
    xs = sorted({v for r in walk + roads for v in (r[0], r[2])})
    ys = sorted({v for r in walk + roads for v in (r[1], r[3])})
    if not walk:
        return [(-FAR, -FAR, FAR, FAR)]
    out = [(xs[0] - FAR, ys[0] - FAR, xs[-1] + FAR, ys[0]), (xs[0] - FAR, ys[-1], xs[-1] + FAR, ys[-1] + FAR),
           (xs[0] - FAR, ys[0], xs[0], ys[-1]), (xs[-1], ys[0], xs[-1] + FAR, ys[-1])]
    rows = []
    for y0, y1 in zip(ys, ys[1:]):
        if y1 - y0 < EPS:
            continue
        my, row = (y0 + y1) / 2, []
        for x0, x1 in zip(xs, xs[1:]):
            mx = (x0 + x1) / 2
            ok = x1 - x0 < EPS or any(r[0] < mx < r[2] and r[1] < my < r[3] for r in walk) and not any(r[0] < mx < r[2] and r[1] < my < r[3] for r in roads)
            if ok:
                continue
            if row and row[-1][1] == x0:
                row[-1][1] = x1
            else:
                row.append([x0, x1])
        for a, b in row:
            same = next((r for r in rows if r[0] == a and r[2] == b and r[3] == y0), None)
            if same:
                same[3] = y1
            else:
                rows.append([a, y0, b, y1])
    return out + [tuple(r) for r in rows]


def _hull(points):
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


def _apart(poly, r):
    """Metres between a convex polygon and the rectangle R; -1.0 when they overlap (touching is 0.0)."""
    box = ((r[0], r[1]), (r[2], r[1]), (r[2], r[3]), (r[0], r[3]))
    xs, ys = [p[0] for p in poly], [p[1] for p in poly]
    over = max(r[0] - max(xs), min(xs) - r[2], r[1] - max(ys), min(ys) - r[3])
    edges = list(zip(poly, poly[1:] + poly[:1]))
    for (ax, ay), (bx, by) in edges:
        n = math.hypot(bx - ax, by - ay)
        if n > 1e-12:
            side = [((bx - ax) * (y - ay) - (by - ay) * (x - ax)) / n for x, y in box]
            own = [((bx - ax) * (y - ay) - (by - ay) * (x - ax)) / n for x, y in poly]
            over = max(over, min(side) - max(own), min(own) - max(side))
    if over < -EPS:
        return -1.0
    least = min(math.hypot(max(r[0] - x, 0.0, x - r[2]), max(r[1] - y, 0.0, y - r[3])) for x, y in poly)
    for x, y in box:
        for (ax, ay), (bx, by) in edges:
            dx, dy = bx - ax, by - ay
            n = dx * dx + dy * dy
            t = max(0.0, min(1.0, ((x - ax) * dx + (y - ay) * dy) / n)) if n > 1e-12 else 0.0
            least = min(least, math.hypot(ax + t * dx - x, ay + t * dy - y))
    return least
