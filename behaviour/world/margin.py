"""margin — how much room the chair has beside it, as words for the rules (DESIGN §18): margin(Side, Kind, Band), one for each side and kind of
neighbour, every tick. The rules decide what follows from a word; no number of this table is in a rule.

It needs the semantic world's grid and this table, and nothing else of this repository: `from_terrain` reads what TerrainMemory publishes, `drawn` a
scene's map. A neighbour is a shape and how far its edge may be off; that is taken from the distance first, so an edge badly seen is a nearer one.

Measured is the whole outline over the way it is about to go: a narrow place counts before the chair is in it. `critical` is said of the stopping way
alone, what it can no longer avoid; a way that only leads there is too_close. The two sides are the two halves of the world along the chair's own
axis, so what stands across its front is on both. Ground the map does not know is road, and so are a kerb and a drop.

A word gets worse at once, and better only when there is HOLD more room than its bound: it does not flicker."""
import math

SIDES = ("left", "right")
BANDS = ("ok", "close", "too_close", "critical")       # from good to bad
# metres from which on a word holds: ok, close, too_close; below the last, critical. PROPOSALS until the chair and its map are measured: steps of one
# cell of the grid, because less cannot be told. An object is critical when the outline would touch it
TABLE = {"road": (0.30, 0.20, 0.10), "object": (0.20, 0.10, 1e-3), "person": (0.50, 0.40, 0.20)}
CELL = 0.10                            # m, the grid's
UNSURE = CELL / 2                      # m an edge may be off when nothing says how much
HEAD = None                            # m: how high the seated person's head is. Nobody has said yet: until then what hangs over the way (OVERHANG, from 1.20 m)
                                       # counts for the whole outline, whatever its height
EYE = 0.75                             # m: the lowest camera (terrain.Rig); sigma is of the height, and a camera that low sees it as SIGMA * range / EYE along the ground
STEP = 10                              # cm between two cells that make an edge, whether or not the map is sure enough to call it a kerb
HOLD = 0.03                            # m
FAR = 1.0                              # m: farther is ok for every kind, and not measured
EPS = 1e-6                             # m: exactly on a bound is the better word
UNKNOWN, KERB, DROP, PERSON = 255, 2, 3, 9             # semantic_world.terrain: `observed`, and the classes
LOW, BODY, OVERHANG = 2, 4, 8          # … and the height bands
WALKED = ("sidewalk",)                 # the ground-use classes that are for walking, by the names perception is to give: road, sidewalk, crossing, terrain


def band(kind, gap):
    return next((b for b, least in zip(BANDS, TABLE[kind]) if gap >= least - EPS), BANDS[-1])


class Margins:
    """The words of one chair, from tick to tick."""

    def __init__(self):
        self.words = {(s, k): None for s in SIDES for k in TABLE}

    def read(self, way, stop=None):
        """WAY, STOP {(side, kind): metres}: over the way it is about to go, and over the way it needs to stop; one that is missing is far. → the words."""
        for key, old in self.words.items():
            a, b = way.get(key, math.inf), (way if stop is None else stop).get(key, math.inf)
            now, sure = (self._word(key[1], a - h, b - h) for h in (0.0, HOLD))
            if old is not None and now < BANDS.index(old):
                now = min(sure, BANDS.index(old))              # better, but only as far as it is surely so
            self.words[key] = BANDS[now]
        return dict(self.words)

    @staticmethod
    def _word(kind, way, stop):
        there, here = (BANDS.index(band(kind, g)) for g in (way, stop))
        return here if here == 3 else max(here, min(there, 2))

    def facts(self):
        return {"margin(%s,%s,%s)" % (s, k, b): 1 for (s, k), b in self.words.items()}


def floor(kind):
    """Metres no plan goes under: the last word before critical, on an edge drawn or seen as well as can be."""
    return TABLE[kind][2] + UNSURE + 0.002


def price(kind, gap):
    """What a metre of way costs with GAP metres to KIND, in parts of the worst: nothing while the word is ok."""
    return (0.0, 0.25, 1.0, 1.0)[BANDS.index(band(kind, gap - UNSURE))]


def drawn(boxes, unsure=UNSURE):
    """Rectangles (x0, y0, x1, y1) of a drawn map as neighbours."""
    return [(box(*b), unsure) for b in boxes]


def from_terrain(grid, res=CELL, walk=None):
    """{kind: [(shape, metres its edge may be off)]} from what TerrainMemory.publish gives, in base_link: the chair at (0, 0), facing +x.
    The grid says floor and never pavement: a road level with it looks the same. So WALK(x, y), the drawn map's word that a place is for walking,
    or the grid's own ground-use class once it has one, must say so; a place neither vouches for is unknown, and unknown is road."""
    use = grid.get("use")
    seen, cls, bands, high, sigma = (grid[k] for k in ("observed", "class", "height_band", "elevation", "sigma"))
    n = len(seen)
    o = -0.5 * n * res

    def off(ix, iy):
        s = int(sigma[iy][ix])
        far = math.hypot(o + (ix + 0.5) * res, o + (iy + 0.5) * res)
        return res / 2 if s == 255 else max(res / 2, round(0.01 * s * max(1.0, far / EYE), 2))

    def kind(ix, iy):
        if seen[iy][ix] == UNKNOWN or cls[iy][ix] == DROP:
            return "road"
        if use is None and (walk is None or not walk(o + (ix + 0.5) * res, o + (iy + 0.5) * res)):
            return "road"
        if use is not None and use[iy][ix] not in WALKED:      # the slot for perception's ground-use class: nothing fills it yet
            return "road"
        if bands[iy][ix] & (LOW | BODY | OVERHANG):            # the overhang too: HEAD
            return "person" if cls[iy][ix] == PERSON else "object"
        return None
    out = {k: [] for k in TABLE}
    for iy in range(n):
        run = None
        for ix in range(n + 1):
            k = kind(ix, iy) if ix < n else None
            new = (k, off(ix, iy)) if k else None
            if run and (new != run[0]):
                out[run[0][0]].append((box(o + run[1] * res, o + iy * res, o + ix * res, o + (iy + 1) * res), run[0][1]))
                run = None
            if new and not run:
                run = (new, ix)
    for iy in range(n):                                        # a step: the line between its two cells
        for ix in range(n):
            for jx, jy in ((ix + 1, iy), (ix, iy + 1)):
                if jx < n and jy < n and int(high[iy][ix]) != -32768 != int(high[jy][jx]) and abs(int(high[iy][ix]) - int(high[jy][jx])) >= STEP:
                    x1, y1 = o + jx * res, o + jy * res
                    line = [(x1, y1), (x1, y1 + res)] if jx > ix else [(x1, y1), (x1 + res, y1)]
                    out["road"].append((line, max(off(ix, iy), off(jx, jy))))
    return out


def gaps(poses, outline, near):
    """{(side, kind): metres} from the outline to the neighbours NEAR {kind: [(shape, metres it may be off)]}, over POSES [(x, y, heading)].
    OUTLINE(x, y, heading): its corners."""
    out = {}
    for x, y, h in poses:
        body = outline(x, y, h)
        lo_x, hi_x = min(p[0] for p in body) - FAR, max(p[0] for p in body) + FAR
        lo_y, hi_y = min(p[1] for p in body) - FAR, max(p[1] for p in body) + FAR
        for kind, shapes in near.items():
            for shape, unsure in shapes:
                if max(p[0] for p in shape) < lo_x or min(p[0] for p in shape) > hi_x or max(p[1] for p in shape) < lo_y or min(p[1] for p in shape) > hi_y:
                    continue
                for side, sign in (("left", 1.0), ("right", -1.0)):
                    part = _half(shape, x, y, -math.sin(h) * sign, math.cos(h) * sign)
                    if part:
                        d = max(0.0, apart(body, part) - unsure)
                        if d < out.get((side, kind), FAR):
                            out[side, kind] = d
    return out


def box(x0, y0, x1, y1):
    return [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]


def _half(shape, x, y, nx, ny):
    """The part of the convex SHAPE on N's side of the line through (x, y), or None where it has no extent there."""
    side = [(px - x) * nx + (py - y) * ny for px, py in shape]
    if max(side) <= EPS:
        return None
    out = []
    for (p, a), (q, b) in zip(zip(shape, side), list(zip(shape, side))[1:] + [(shape[0], side[0])]):
        if a >= 0.0:
            out.append(p)
        if (a > 0.0 > b) or (a < 0.0 < b):
            t = a / (a - b)
            out.append((p[0] + t * (q[0] - p[0]), p[1] + t * (q[1] - p[1])))
    return out


def apart(one, other):
    """Metres between two convex polygons, their corners in order; 0.0: they touch or overlap."""
    free, least = False, math.inf
    for p, q in ((one, other), (other, one)):
        for (x0, y0), (x1, y1) in zip(p, p[1:] + p[:1]):
            dx, dy = x1 - x0, y1 - y0
            n = dx * dx + dy * dy
            if n < 1e-18:
                continue
            mine = [dx * (y - y0) - dy * (x - x0) for x, y in p]
            yours = [dx * (y - y0) - dy * (x - x0) for x, y in q]
            free |= min(mine) > max(yours) or max(mine) < min(yours)
            for x, y in q:
                t = min(1.0, max(0.0, ((x - x0) * dx + (y - y0) * dy) / n))
                least = min(least, math.hypot(x - x0 - t * dx, y - y0 - t * dy))
    return least if free else 0.0
