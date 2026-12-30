"""ground — where the chair may be while it drives itself (DESIGN §18): the whole outline on ground known to be for walking. Everything
else is a road to it: a crossing, a car lane, a driveway, a cycle way, and every place the map does not know.

A list of what is allowed, not of what is forbidden: a kind this file has never heard of is a stop, and so is a pavement of which the map does not say
`highest_step`, how high the highest step on it is, its joined borders included: it is unknown, like ground that nobody drew. The boundary is the map's own, in metres
(a zone's rectangle, a lane's strip, whichever way it runs), not its cells': a pavement that ends at 8.30 ends there. A map that draws something
in another form is refused when it is loaded: what the chair cannot read it must not drive by. Movements are judged in world/guard.py."""
import math

from . import margin
from .shapes import Shape, apart, body, box, holds, hull, strip

WALK = ("sidewalk", "path", "plaza")
WHY = {"crossing": "crossing", None: "unknown"}        # any other kind: road
KEEP = margin.TABLE["road"][0] + margin.UNSURE         # m the line it drives and the place it stops at keep from all other ground: the word there is ok
ZONE, LANE = {"id", "kind", "rect", "width", "lanes", "highest_step"}, {"id", "from", "to", "width", "speed"}           # all that a map may say of one
LINK = {"kind", "a", "b", "height"}
THIN = 1e-3                            # m to each side of a step's line
FAR = 1000.0                           # m of unknown ground around the map
EPS = 1e-6


class Ground:
    def __init__(self, h):
        self.h, self.cell = h, float(h.scene.header["cell"])
        self.length, self.width = float(h.scene.chair["length"]), float(h.scene.chair["width"])
        self.kinds, self.known, self.bad = {}, None, []        # BAD: [Shape], all ground that is not for walking, and the steps that are too high
        self.steps = {}                                        # {the two zones: the step's corners}
        readable(h.scene.net)

    def refresh(self):
        """Read the map again: it may have learned something."""
        d = self.h.m.load()
        known = {tuple(int(v) for v in c[1:].split("_")): z for c, (_, _, z) in d["cells"].items()}
        flat = {z["id"] for z in self.h.scene.net.get("zones") or () if not margin.too_high(z.get("highest_step"))}       # the map must say so: silence is unknown
        kinds, lanes = {z: self.h.m.zone_kind(z) for z in d["zones"]}, list(self.h.scene.net.get("lanes") or ())
        kinds = {z: kind if kind not in WALK or z in flat else None for z, kind in kinds.items()}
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
                part = max(x0, a0), max(y0, b0), min(x1, a1), min(y1, b1)
                if o == z:
                    part = self._widened(part, rects[z], d["zones"][z].get("width"))
                if part[2] - part[0] > EPS and part[3] - part[1] > EPS:
                    walk.add(part)
        roads = [r for z, r in rects.items() if self.why(kinds[z])]
        roads += [(i * c, j * c, (i + 1) * c, (j + 1) * c) for (i, j), z in known.items() if self.why(kinds.get(z)) and z not in rects]
        slanted = []
        for ln in lanes:
            a, b, w = tuple(map(float, ln["from"])), tuple(map(float, ln["to"])), float(ln["width"])
            if a[0] == b[0] or a[1] == b[1]:
                xs, ys = zip(*strip(a, b, w))
                roads.append((min(xs), min(ys), max(xs), max(ys)))
            else:
                slanted.append(strip(a, b, w))
        self.steps = _steps(self.h.scene.net, {z: r for z, r in rects.items() if not self.why(kinds[z])}, self._widened)
        self.bad = [Shape("road", p, margin.UNSURE, "map") for p in [box(*r) for r in _others(_runs(walk), roads)] + slanted] + \
            [Shape("road", p, margin.UNSURE, "step") for p in self.steps.values()]

    @staticmethod
    def _widened(part, rect, width):
        """BOX, a cell's part of RECT, out to the walk's stated WIDTH where it lies on RECT's long side: S4's path is 1.6 m and one cell wide."""
        (a0, b0, a1, b1), (x0, y0, x1, y1) = rect, part
        along = a1 - a0 >= b1 - b0
        more = ((width or 0.0) - (b1 - b0 if along else a1 - a0)) / 2
        if more <= 0.0:
            return part
        if along:
            return x0, y0 - more * (y0 <= b0 + EPS), x1, y1 + more * (y1 >= b1 - EPS)
        return x0 - more * (x0 <= a0 + EPS), y0, x1 + more * (x1 >= a1 - EPS), y1

    def stops(self, c):
        """What stops the chair at the cell named C, or None: it may go there."""
        return self.why(self.kinds.get(tuple(int(v) for v in c[1:].split("_"))))

    def stepped(self, a, b):
        """Between the cells A and B is a step that the chair does not take by itself."""
        return frozenset(self.known[0].get(tuple(int(v) for v in c[1:].split("_"))) for c in (a, b)) in self.steps

    def why(self, kind):
        """What stops the chair at a place of KIND, or None: it may go there."""
        return None if kind in WALK else WHY.get(kind, "road")

    def at(self, x, y):
        """What stops the chair at the point (x, y), or None."""
        if not any(s.box[0] < x < s.box[2] and s.box[1] < y < s.box[3] and holds(s.points, x, y, EPS) for s in self.bad):
            return None
        return self.why(self.kinds.get((math.floor(x / self.cell), math.floor(y / self.cell)))) or "road"

    def outline(self, x, y, heading):
        """Its corners."""
        return body(x, y, heading, self.length, self.width)

    def off(self, x, y, heading):
        """A part of the outline is not on ground for walking."""
        return self.room(x, y, heading, 0.0) < 0.0

    def room(self, x, y, heading, most=math.inf):
        """Metres from the outline, its edges included, to the nearest ground that is not for walking; -1.0 on it. MOST: enough is known."""
        return self._room(self.outline(x, y, heading), most)

    def _room(self, poly, most=math.inf):
        xs, ys = [p[0] for p in poly], [p[1] for p in poly]
        lo_x, hi_x, lo_y, hi_y, least = min(xs), max(xs), min(ys), max(ys), most
        for s in self.bad:
            r = s.box
            dx, dy = max(r[0] - hi_x, lo_x - r[2], 0.0), max(r[1] - hi_y, lo_y - r[3], 0.0)
            if (dx or dy) and dx * dx + dy * dy >= least * least:
                continue
            d = apart(poly, s.points)
            if d < 0.0:
                return d
            least = min(least, d)
        return least

    def straight(self, a, b):
        """Headed from A to B, the chair's centre may go there and keep its distance."""
        h = math.atan2(b[1] - a[1], b[0] - a[0])
        return self._room(hull(self.outline(*a, h) + self.outline(*b, h)), KEEP + 0.002) >= KEEP + 0.002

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
        y = self._between([c for s in self.bad if (c := s.cut(x, 0))], y, need)
        x = self._between([c for s in self.bad if (c := s.cut(y, 1))], x, need)
        best = None
        for _ in range(8):                     # … and off the corners beside it, which lie on neither line
            near = []
            for s in self.bad:
                r = s.box
                if max(r[0] - x, x - r[2], r[1] - y, y - r[3]) < need:
                    fx, fy = s.nearest(x, y)
                    near.append((math.hypot(x - fx, y - fy), x - fx, y - fy))
            near = [n for n in near if 1e-9 < n[0] < need - 1e-6]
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
        by = ((ij[0] - 1) * c, (ij[1] - 1) * c, (ij[0] + 2) * c, (ij[1] + 2) * c)
        own = next((r["rect"] for r in self.h.scene.net.get("zones") or () if r["id"] == z), None)
        near = (max(by[0], own[0]), max(by[1], own[1]), min(by[2], own[2]), min(by[3], own[3])) if own else None
        if not near or near[0] >= near[2] or near[1] >= near[3]:
            near = (ij[0] * c, ij[1] * c, (ij[0] + 1) * c, (ij[1] + 1) * c)
        return max(0.0, apart(self.outline(x, y, heading), box(*near)))


def readable(net):
    """Raises ValueError unless every zone and lane of NET is of a form this file reads whole: a zone a rectangle, a lane one straight strip."""
    def number(v, least=-math.inf):
        return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v) and v > least

    for o in net.get("links") or ():
        if set(o) - LINK or o.get("height") is not None and not number(o["height"]):
            raise ValueError("the map: link %s-%s has something nothing here reads: %s" % (o.get("a"), o.get("b"), o))
    for what, all_of_it, items in (("zone", ZONE, net.get("zones")), ("lane", LANE, net.get("lanes"))):
        for o in items or ():
            more = sorted(set(o) - all_of_it)
            if more:
                raise ValueError("the map: %s %s has %s, which nothing here reads" % (what, o.get("id"), ", ".join(more)))
            r = o.get("rect") if what == "zone" else list(o.get("from") or ()) + list(o.get("to") or ())
            if not r or len(r) != 4 or not all(map(number, r)) or (r[0] >= r[2] or r[1] >= r[3] if what == "zone" else r[:2] == r[2:]):
                raise ValueError("the map: %s %s is no %s: %s" % (what, o.get("id"), "rectangle" if what == "zone" else "straight way", r))
            if o.get("highest_step") is not None and not number(o["highest_step"], -EPS):
                raise ValueError("the map: %s %s has a highest step of %r" % (what, o.get("id"), o["highest_step"]))
            if what == "lane" and not number(o.get("width"), 0.0) or "width" in o and not number(o["width"], 0.0):
                raise ValueError("the map: %s %s has no width: %r" % (what, o.get("id"), o.get("width")))


def _steps(net, walk, widened):
    """{the two zones: corners}, a thin box along each border between two zones for walking {id: rect} that the chair may not cross by itself: a step
    higher than STEP_ALONE, up or down, or of a height nobody says. A link may say its `height` in metres; a join or a ramp that does not is level;
    a curb that does not, and a border with no link, is unknown."""
    links, width, out = {frozenset((k["a"], k["b"])): k for k in net.get("links") or ()}, {z["id"]: z.get("width") for z in net.get("zones") or ()}, {}
    for i, a in enumerate(sorted(walk)):
        for b in sorted(walk)[i + 1:]:
            r, s = walk[a], walk[b]
            across = [min(r[k + 2], s[k + 2]) - max(r[k], s[k]) for k in (0, 1)]
            if min(across) < -EPS or max(across) <= EPS or min(across) > EPS:      # apart, corner to corner, or one ground
                continue
            link = links.get(frozenset((a, b)), {"kind": "curb"})
            high = link.get("height", None if link["kind"] == "curb" else 0.0)
            if not margin.too_high(high):
                continue
            k = across.index(min(across))                                          # the line is x = at (0) or y = at (1)
            at, wide = max(r[k], s[k]), [widened(q, q, width[z]) for z, q in ((a, r), (b, s))]
            lo, hi = max(q[1 - k] for q in wide), min(q[3 - k] for q in wide)
            out[frozenset((a, b))] = box(at - THIN, lo, at + THIN, hi) if k == 0 else box(lo, at - THIN, hi, at + THIN)
    return out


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
