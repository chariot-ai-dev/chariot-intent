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
DRAWN = 0.30                           # m the body may hang over the edge of what the map knows. The maps are drawn in 1 m cells: S4's path is 1.6 m
                                       # wide and one cell across, and no chair could turn on it. The way itself never leads there
STEP = 0.25                            # m between the outline's points tested, a quarter of the scenes' cell


class Ground:
    def __init__(self, h):
        self.h, self.cell = h, float(h.scene.header["cell"])
        self.length, self.width = float(h.scene.chair["length"]), float(h.scene.chair["width"])
        self.kinds = {}

    def refresh(self):
        """Read the map again: it may have learned something."""
        d = self.h.m.load()
        self.kinds = {tuple(int(v) for v in c[1:].split("_")): self.h.m.zone_kind(z) for c, (_, _, z) in d["cells"].items()}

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
        """Why the chair may not be there: a point of its outline, with SHARE of the distances kept, on a known road, or of its body more
        than DRAWN past the edge of what the map knows. None: it may be there."""
        for front, side, back, road in ((0.0, 0.0, None, True), (share * FRONT, share * SIDE, 0.0, True),
                                        (share * FRONT, share * SIDE * REAR, None, True), (-DRAWN, -DRAWN, None, False)):
            for px, py in self.outline(x, y, heading, front, side, back):
                px, py = px + (1e-6 if px < x else -1e-6), py + (1e-6 if py < y else -1e-6)          # on the line is not over it
                bad = self.why(self.kinds.get((math.floor(px / self.cell), math.floor(py / self.cell))))
                if bad and (bad != "unknown") == road:
                    return bad
        return None

    def share(self, x, y, heading):
        """How much of the distances it keeps where it is now: a chair already closer goes on only without coming closer."""
        return next((s for s in (1.0, 0.75, 0.5, 0.25, 0.0) if not self.off(x, y, heading, s)), 0.0)

    def turns(self, x, y, h0, h1):
        """It can turn on the spot from H0 to H1 with its corners on the walking ground."""
        d = (h1 - h0 + math.pi) % (2 * math.pi) - math.pi
        n = max(1, math.ceil(abs(d) / 0.15))
        return not any(self.off(x, y, h0 + d * i / n) for i in range(1, n + 1))

    def gap(self, x, y, heading, ij):
        """Metres between the outline and the cell IJ."""
        x0, y0 = ij[0] * self.cell, ij[1] * self.cell
        return min(math.hypot(max(x0 - px, 0.0, px - x0 - self.cell), max(y0 - py, 0.0, py - y0 - self.cell)) for px, py in self.outline(x, y, heading))
