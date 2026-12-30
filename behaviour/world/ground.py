"""ground — where the chair may be while it drives itself (DESIGN §18): the whole outline on ground known to be for walking. Everything
else is a road to it: a crossing, a car lane, a driveway, a cycle way, and every place the map does not know.

A list of what is allowed, not of what is forbidden: a kind this file has never heard of is a stop."""
import math

WALK = ("sidewalk", "path", "plaza")
WHY = {"crossing": "crossing", None: "unknown"}        # any other kind: road
FRONT, SIDE = 0.30, 0.10               # m kept between the outline and the road, before the chair and on the other sides. Placeholders: they
                                       # must cover the errors of the map, of the position and of the stop, which nobody has measured
REAR = 0.5                             # of SIDE that the half behind the centre keeps: it swings out when the chair steers away from the road.
                                       # With all of it kept, a chair beside the kerb could never leave it
MARGIN = 0.10                          # m from the road to the outline that every pose of a movement keeps, or as much as the chair has now …
FLOOR = 0.02                           # … and a chair closer than this moves only if it gets away from the road by it
SLIP = 0.01                            # m a predicted stop may be off: the prediction goes in steps of 0.05 s
STEP = 0.25                            # m between the outline's points tested, a quarter of the scenes' cell


class Ground:
    def __init__(self, h):
        self.h, self.cell = h, float(h.scene.header["cell"])
        self.length, self.width = float(h.scene.chair["length"]), float(h.scene.chair["width"])
        self.kinds, self.roads = {}, []

    def refresh(self):
        """Read the map again: it may have learned something."""
        d, self.open = self.h.m.load(), {}
        self.kinds = {tuple(int(v) for v in c[1:].split("_")): self.h.m.zone_kind(z) for c, (_, _, z) in d["cells"].items()}
        self.wide = []                         # the walks whose width the map states, as rectangles: wider than their 1 m cells (S4's path: 1.6 m)
        for z in d["zones"].values():
            if self.why(z["kind"]) is None and z.get("width") is not None and z.get("strip"):
                (x0, y0), (x1, y1) = z["strip"]["axis"]
                w = float(z["width"]) / 2
                self.wide.append((x0, y0 - w, x1, y0 + w) if y0 == y1 else (x0 - w, y0, x0 + w, y1))
        runs = {}                              # the known roads as few rectangles: a row's cells side by side, then equal rows on each other
        for i, j in sorted((c for c, k in self.kinds.items() if self.why(k)), key=lambda c: (c[1], c[0])):
            row = runs.setdefault(j, [])
            if row and row[-1][1] == i:
                row[-1][1] = i + 1
            else:
                row.append([i, i + 1])
        boxes = {}
        for j, row in sorted(runs.items()):
            for a, b in row:
                boxes[(a, b, j + 1)] = boxes.pop((a, b, j), j)
        self.roads = [tuple(v * self.cell for v in (a, y0, b, y1)) for (a, b, y1), y0 in boxes.items()]

    def _all_walk(self, x, y):
        """Every cell the outline could reach from here, whatever its heading, is for walking: most places, and quickly told."""
        r = math.hypot(self.length / 2 + FRONT, self.width / 2 + SIDE)
        at = tuple(math.floor(v / self.cell) for v in (x - r, y - r, x + r, y + r))
        if at not in self.open:
            self.open[at] = not any(self.why(self.kinds.get((i, j))) for i in range(at[0], at[2] + 1) for j in range(at[1], at[3] + 1))
        return self.open[at]

    def at(self, x, y):
        """What stops the chair at the point (x, y), or None. A place in no cell is unknown, unless a walk's stated width covers it."""
        bad = self.why(self.kinds.get((math.floor(x / self.cell), math.floor(y / self.cell))))
        return None if bad == "unknown" and any(x0 <= x <= x1 and y0 <= y <= y1 for x0, y0, x1, y1 in self.wide) else bad

    def why(self, kind):
        """What stops the chair at a place of KIND, or None: it may go there."""
        return None if kind in WALK else WHY.get(kind, "road")

    def outline(self, x, y, heading, front=0.0, side=0.0, back=None):
        """Points around the chair's body at (x, y, HEADING), with FRONT metres more before it and SIDE on its other sides. BACK: where the
        outline begins, from the centre; None: behind the body."""
        c, s = math.cos(heading), math.sin(heading)
        a0, a1, b = -self.length / 2 - side if back is None else back, self.length / 2 + front, self.width / 2 + side
        n, m = max(1, math.ceil((a1 - a0) / STEP)), max(1, math.ceil(2 * b / STEP))
        at = [(a0 + (a1 - a0) * i / n, q) for i in range(n + 1) for q in (-b, b)] + [(p, -b + 2 * b * i / m) for i in range(1, m) for p in (a0, a1)]
        return [(x + p * c - q * s, y + p * s + q * c) for p, q in at]

    def off(self, x, y, heading, share=0.0):
        """Why the chair may not be there: a point of its outline on a road or on ground the map does not know, or, with SHARE of the
        distances kept, on a known road. None: it may be there."""
        if self._all_walk(x, y):
            return None
        for front, side, back, body in ((0.0, 0.0, None, True), (share * FRONT, share * SIDE, 0.0, False), (share * FRONT, share * SIDE * REAR, None, False)):
            for px, py in self.outline(x, y, heading, front, side, back):
                px, py = px + (1e-6 if px < x else -1e-6), py + (1e-6 if py < y else -1e-6)          # on the line is not over it
                bad = self.at(px, py)
                if bad and (body or bad != "unknown"):
                    return bad
        return None

    def inside(self, x, y):
        """(x, y), a cell's centre, moved off the edge of the known ground so far that the chair can turn there: half its diagonal."""
        need = math.hypot(self.length, self.width) / 2 + 0.02
        by = max(0.0, need - self.cell / 2)
        for dx, dy in ((1, 0), (0, 1)):
            low, high = (self.at(x + s * dx * need, y + s * dy * need) == "unknown" for s in (-1, 1))
            if low != high:
                x, y = x + dx * by * (low - high), y + dy * by * (low - high)
        return x, y

    def share(self, x, y, heading):
        """How much of the distances it keeps where it is now: a chair already closer goes on only without coming closer."""
        return next((s for s in (1.0, 0.75, 0.5, 0.25, 0.0) if not self.off(x, y, heading, s)), 0.0)

    def room(self, x, y, heading, most=math.inf):
        """Metres from the outline to the nearest known road, 0.0 on it; only said to be over MOST when it is."""
        c, s, p, q = math.cos(heading), math.sin(heading), self.length / 2, self.width / 2
        me = [(x + a * c - b * s, y + a * s + b * c) for a, b in ((p, q), (p, -q), (-p, -q), (-p, q))]
        lo, hi = [min(v) for v in zip(*me)], [max(v) for v in zip(*me)]
        least = most
        for x0, y0, x1, y1 in self.roads:
            if x0 - hi[0] >= least or lo[0] - x1 >= least or y0 - hi[1] >= least or lo[1] - y1 >= least:
                continue
            box = [((bx - x) * c + (by - y) * s, -(bx - x) * s + (by - y) * c) for bx, by in ((x0, y0), (x1, y0), (x1, y1), (x0, y1))]
            apart = max(x0 - hi[0], lo[0] - x1, y0 - hi[1], lo[1] - y1, min(b[0] for b in box) - p, -p - max(b[0] for b in box),
                        min(b[1] for b in box) - q, -q - max(b[1] for b in box))
            if apart <= 0.0:
                return 0.0
            least = min([least] + [math.hypot(max(x0 - a, 0.0, a - x1), max(y0 - b, 0.0, b - y1)) for a, b in me] +
                        [math.hypot(max(abs(a) - p, 0.0), max(abs(b) - q, 0.0)) for a, b in box])
        return least

    def clear(self, poses, margin=MARGIN):
        """The chair may sweep POSES [(x, y, heading)], the first where it is now, the last where it stands again: nowhere closer to the road
        than MARGIN, or than it is now, and no part of it on ground the map does not know. MARGIN 0: no distance to the road, for the cell
        mover of the drawn scenes, which jumps from cell to cell."""
        now = self.room(*poses[0], most=margin or MARGIN)
        if any(self.off(*p) == "unknown" for p in poses[1:]):
            return False
        if not margin:
            return all(self.room(*p, most=MARGIN) > 0.0 for p in poses) or not now
        return all(self.room(*p, most=MARGIN) >= now - 1e-6 and not self.off(*p) for p in poses[1:]) and \
            (now >= FLOOR or self.room(*poses[-1], most=MARGIN) >= FLOOR)

    def front(self, poses):
        """All along POSES, the first where it is now, FRONT is kept before the chair; and SLIP more, unless it is closer now. A chair
        closer than FRONT, where a person put it or a turn on the spot, is not held by this: it could not turn away. `clear` holds it."""
        def kept(pose, m):
            return not any(self.at(px, py) not in (None, "unknown") for px, py in self.outline(*pose, m - 1e-6, -1e-6))
        if not kept(poses[0], FRONT):
            return True
        m = FRONT + (SLIP if kept(poses[0], FRONT + SLIP) else 0.0)
        return all(self._all_walk(x, y) or kept((x, y, h), m) for x, y, h in poses[1:])

    def gap(self, x, y, heading, ij):
        """Metres between the outline and the cell IJ."""
        x0, y0 = ij[0] * self.cell, ij[1] * self.cell
        return min(math.hypot(max(x0 - px, 0.0, px - x0 - self.cell), max(y0 - py, 0.0, py - y0 - self.cell)) for px, py in self.outline(x, y, heading))
