"""margin — how much room the chair has beside it, as words for the rules (DESIGN §18): margin(Side, Kind, Band), one for each side and kind of
neighbour, every tick. The rules decide what follows from a word; no number of this table is in a rule.

It reads the shapes around the chair (world/shapes.py), whoever found them; `from_terrain` makes them of what the semantic world's TerrainMemory
publishes. How far a shape's edge may be off is taken from the distance first, so an edge badly seen is a nearer one.

Measured is the whole outline over the way it is about to go: a narrow place counts before the chair is in it. `critical` is said of the stopping way
alone, what it can no longer avoid; a way that only leads there is too_close. The two sides are the two halves of the world along the chair's own
axis, so what stands across its front is on both. Ground the map does not know is road, and so are a kerb and a drop.

A word gets worse at once, and better only when there is HOLD more room than its bound: it does not flicker."""
import math

from .shapes import Shape, apart, box, side_of

SIDES = ("left", "right")
BANDS = ("ok", "close", "too_close", "critical")       # from good to bad
# metres from which on a word holds: ok, close, too_close; below the last, critical. PROPOSALS until the chair and its map are measured: steps of one
# cell of the grid, because less cannot be told. Nearer to people than 0.50, 0.40, 0.20 by the owner's word
# (2027-01-01): with those it stood still in every crowd. Only in simulation until the chair's braking is measured. An object is critical when the outline would touch it
TABLE = {"road": (0.30, 0.20, 0.10), "object": (0.20, 0.10, 1e-3), "person": (0.30, 0.20, 0.10)}
# m, up or down: the highest step the chair takes, the owner's numbers. A step of unknown height counts as too high. Above the second only by a ramp
STEP_ALONE = 0.020                     # when it drives itself: a higher one is an edge like the road's (world/ground.py)
STEP_RIDER = 0.040                     # with the rider in control, slowly and straight. Nothing reads it yet: a warning to the rider above it is for later
CELL = 0.10                            # m, the grid's
REACH = 4.0                            # m around the chair that the grid is read: more than it needs to stop
UNSURE = CELL / 2                      # m an edge may be off when nothing says how much
HEAD = 1.40                            # m above the ground: the seated person's head, a value of each rider's. The owner's, for an average adult; their table goes from 1.30 to 1.50
HEADROOM = 0.20                        # m over it: the tallest of that table and one step of 0.10 m of a height grid. The project's choice, not the owner's
                                       # What hangs lower than the two together, or at a height nobody knows, counts for the whole outline; for head and
                                       # shoulders alone the seat's place in the outline would have to be measured
EYE = 0.75                             # m: the lowest camera (terrain.Rig); sigma is of the height, and a camera that low sees it as SIGMA * range / EYE along the ground
STEP = 10                              # cm between two cells that make an edge: the lowest step the grid can tell, far above STEP_ALONE. What lies between only the drawn map can say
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


def too_high(height):
    """A step of HEIGHT m, up or down, is one the chair does not take by itself; None, a height nobody knows, is too."""
    return height is None or not abs(height) <= STEP_ALONE + EPS


def from_kerbs(kerbs):
    """[Shape] of the KERBS [((x, y), (x, y), height or None)] that something saw: those too high for the chair by itself, each an edge like the road's."""
    return [Shape("road", (a, b), UNSURE, "kerb") for a, b, height in kerbs if too_high(height)]


def from_terrain(grid, pose=(0.0, 0.0, 0.0), walk=None, edges=True, res=CELL):
    """[Shape] in the map's metres, from what TerrainMemory.publish gives of the chair's surroundings at POSE: things, holes, steps, and ground that is
    not for walking. The grid says floor and never pavement: a road level with it looks the same. So WALK(x, y), the drawn map's word that a place is
    for walking, or the grid's own ground-use class once it has one, must say so; a place neither vouches for is unknown, and unknown is road. A place
    the grid has not seen is as the map says. EDGES: False leaves out what is road by the drawn map alone, for one who has the map's own edges."""
    import numpy as np
    n = len(grid["observed"])
    lo, hi = max(0, n // 2 - round(REACH / res)), min(n, n // 2 + round(REACH / res))
    seen, cls, bands, high, sigma = (np.asarray(grid[k])[lo:hi, lo:hi].astype(int) for k in ("observed", "class", "height_band", "elevation", "sigma"))
    seen, o = seen != UNKNOWN, (lo - 0.5 * n) * res
    at = o + (np.arange(hi - lo) + 0.5) * res
    far = np.hypot(at[None, :], at[:, None])
    off = np.where(sigma == 255, res / 2, np.maximum(res / 2, np.round(0.01 * sigma * np.maximum(1.0, far / EYE), 2)))
    walked = np.isin(np.asarray(grid["use"])[lo:hi, lo:hi], WALKED) if "use" in grid else np.zeros(seen.shape, bool)     # the slot for perception's ground-use class: nothing fills it yet
    road = seen & ((cls == DROP) | (("use" in grid) & ~walked))
    c, s = math.cos(pose[2]), math.sin(pose[2])

    def place(x, y):
        return pose[0] + x * c - y * s, pose[1] + x * s + y * c
    if edges:
        for iy, ix in np.argwhere(~road & ~(seen & walked)):
            road[iy, ix] = walk is None or not walk(*place(at[ix], at[iy]))
    over = bands & OVERHANG != 0
    if "clear" in grid:                                                                # the slot for how high it hangs, cm over the ground, the least it may be: nothing fills it yet
        clear = np.asarray(grid["clear"])[lo:hi, lo:hi].astype(int)
        over &= (clear == -32768) | (clear < round(100 * (HEAD + HEADROOM)))
    there = seen & ~road & ((bands & (LOW | BODY) != 0) | over)
    kinds = np.where(road, 1, np.where(there, np.where(cls == PERSON, 3, 2), 0))
    out = []
    for iy in np.flatnonzero(kinds.any(axis=1)):
        for k, unsure, a, b in _alike([(int(k), float(u)) if k else None for k, u in zip(kinds[iy], off[iy])]):
            y = o + iy * res
            out.append(Shape((None, "road", "object", "person")[k], [place(*p) for p in box(o + a * res, y, o + b * res, y + res)], unsure, "grid"))
    known = high != -32768
    for turned in (False, True):                                                   # a step: the line between its two cells; one that is spread over three: the middle one
        h, k, u = (v.T if turned else v for v in (high, known, off))
        for far in (1, 2):
            step = k[:, far:] & k[:, :-far] & (abs(h[:, far:] - h[:, :-far]) >= STEP)
            if far == 1:
                sharp = step
            else:
                step &= k[:, 1:-1] & ~sharp[:, 1:] & ~sharp[:, :-1]
            unsure = np.maximum(u[:, far:], u[:, :-far])
            for ix in np.flatnonzero(step.any(axis=0)):
                x0, x1 = o + (ix + 1) * res, o + (ix + far) * res
                for _, d, a, b in _alike([(1, float(d)) if on else None for on, d in zip(step[:, ix], unsure[:, ix])]):
                    ends = [(x0, o + a * res), (x0, o + b * res)] if far == 1 else box(x0, o + a * res, x1, o + b * res)
                    out.append(Shape("road", [place(*(p[::-1] if turned else p)) for p in ends], d, "grid"))
    return out


def _alike(row):
    """The runs of ROW's equal entries (what, metres off) that are not None: (what, metres off, from, to)."""
    out, start = [], 0
    for i in range(1, len(row) + 1):
        if i == len(row) or row[i] != row[start]:
            if row[start]:
                out.append(row[start] + (start, i))
            start = i
    return out


def gaps(poses, outline, around):
    """{(side, kind): metres} from the outline to the shapes AROUND, each nearer by what its edge may be off, over POSES [(x, y, heading)]; farther than
    FAR is left out. OUTLINE(x, y, heading): its corners."""
    out = {}
    near = [s for s in around if s.kind in TABLE]
    for x, y, h in poses:
        body = outline(x, y, h)
        lo_x, hi_x, lo_y, hi_y = min(p[0] for p in body), max(p[0] for p in body), min(p[1] for p in body), max(p[1] for p in body)
        for s in near:
            most = FAR + s.off
            if s.box[2] < lo_x - most or s.box[0] > hi_x + most or s.box[3] < lo_y - most or s.box[1] > hi_y + most:
                continue
            for side, sign in (("left", 1.0), ("right", -1.0)):
                part = side_of(s.points, x, y, -math.sin(h) * sign, math.cos(h) * sign)
                if part:
                    d = max(0.0, apart(body, part) - s.off)
                    if d < out.get((side, s.kind), FAR):
                        out[side, s.kind] = d
    return out
