"""local — the semantic local planner (wc-motion step 3; docs/MOTION.md §1, §2, §7): HOW over moving things, every tick.
Constraints, a line and the people's predicted occupancy in; a short path and a speed profile out. Plain python and a few
tuples: no ROS, no map, no semantic-world.

The search is path, then speed along it (a safe-interval search in spirit, softened, because the occupancy is a belief):
- PATHS: the line with lateral offsets OFFSETS, blended over BLEND metres, each cut where the footprint leaves the allowed cells.
- SPEEDS: dynamic programming over (tick, distance bin, speed) for HORIZON ticks, with the acceleration limit ACCEL. Deterministic,
  ties by offset then state, so a replay is byte-identical. A plan must be able to stop inside its allowed length.
- HARD, never growing with time: the allowed cells; the bodies disjoint from a standing person's disc over the horizon and from a
  moving person's for the first RHO ticks at constant velocity. The full reachable set stays out: it grows until nothing is free.
  RSS's own response is above this, the restrictor's hold on the fold's brake (world/motion.py).
- SOFT: the risk, each person's cell mass times a kernel on its distance to the chair, 1 at touching and 0 past the comfort margin;
  then the metres still to go at each tick (so sooner is better, and arriving ends it), the offset from the preferred one,
  acceleration and leaving the current lateral.

Every weight here is a placeholder until the cards of MOTION §5 have run on people who react."""
import math

from . import margin

HORIZON = 8                            # ticks of the plan: 4 s at the scenes' 0.5 s
RHO = 2                                # ticks a moving person's disc is hard (1 s)
LEVELS = 5                             # speeds above zero, up to the chair's: two of them a tick are 0.96 m/s², under what the chair can brake (host.BRAKE)
ACCEL = 0.5                            # of the chair's speed, a tick
OFFSETS = (-2.0, -1.5, -1.0, -0.75, -0.5, -0.25, 0.0, 0.25, 0.5, 0.75, 1.0, 1.5, 2.0)
BLEND = 1.5                            # m over which a path reaches its offset
HALF_WIDTH = 0.35                      # m: the footprint across the path …
FRONT = 0.45                           # … and ahead of its centre
RISK_STEP = 4                          # distance bins a risk is sampled at
W_RISK, W_TIME, W_ACCEL, W_OFFSET, W_SWITCH = 4.0, 0.15, 0.05, 0.3, 0.1
W_NEAR = 1.0                           # a metre of way at the price 1
PRICE = {"ok": 0.0, "close": 0.25, "too_close": 1.0, "critical": 1.0}          # what a metre of way costs by the word it would have (world/margin.py), in parts of the worst
FLOOR = {kind: bounds[2] + 0.002 for kind, bounds in margin.TABLE.items()}     # m no plan goes under, besides what the edge may be off: the last word before critical


class Person:
    """One track as the planner reads it. RADIUS: centres closer than this overlap (hard); COMFORT: metres past it the risk
    falls to zero; SOFT[k-1]: [(x, y, mass)] at tick k; SEEN: False for an unconfirmed birth, which is soft only."""

    def __init__(self, name, x, y, heading, speed, radius, comfort, soft, seen=True):
        self.name, self.x, self.y, self.heading, self.speed = name, x, y, heading, speed
        self.radius, self.comfort, self.soft, self.seen = radius, comfort, soft, seen

    def at(self, tau, dt):
        return self.x + math.cos(self.heading or 0.0) * self.speed * tau * dt, self.y + math.sin(self.heading or 0.0) * self.speed * tau * dt

    def standing(self):
        return self.speed < 0.1


class Plan:
    def __init__(self, path, speeds, distance, offset, cost, first):
        self.path, self.speeds, self.distance, self.offset, self.cost, self.first = path, speeds, distance, offset, cost, first

    def to_dict(self):
        return {"path": [[round(x, 3), round(y, 3)] for x, y in self.path], "speeds": [round(v, 4) for v in self.speeds],
                "distance": round(self.distance, 4), "offset": self.offset, "first": round(self.first, 4)}


def _along(line):
    s = [0.0]
    for a, b in zip(line, line[1:]):
        s.append(s[-1] + math.hypot(b[0] - a[0], b[1] - a[1]))
    return s


def project(line, x, y):
    """(s, lateral left of the line) of a point's nearest place on LINE."""
    ss, best = _along(line), None
    for i, (a, b) in enumerate(zip(line, line[1:])):
        dx, dy = b[0] - a[0], b[1] - a[1]
        n = dx * dx + dy * dy
        if n < 1e-12:
            continue
        t = max(0.0, min(1.0, ((x - a[0]) * dx + (y - a[1]) * dy) / n))
        px, py = a[0] + t * dx, a[1] + t * dy
        d = math.hypot(x - px, y - py)
        if best is None or d < best[0] - 1e-9:
            side = (dx * (y - a[1]) - dy * (x - a[0])) / math.sqrt(n)
            best = (d, ss[i] + t * math.sqrt(n), side)
    return (best[1], best[2]) if best else (0.0, 0.0)


def _point(line, ss, q):
    """(x, y, tangent x, tangent y) at distance Q along LINE."""
    for i in range(1, len(line)):
        if ss[i] >= q and ss[i] > ss[i - 1]:
            L = ss[i] - ss[i - 1]
            tx, ty = (line[i][0] - line[i - 1][0]) / L, (line[i][1] - line[i - 1][1]) / L
            return line[i - 1][0] + tx * (q - ss[i - 1]), line[i - 1][1] + ty * (q - ss[i - 1]), tx, ty
    a, b = line[-2], line[-1]
    L = max(1e-9, math.hypot(b[0] - a[0], b[1] - a[1]))
    return b[0], b[1], (b[0] - a[0]) / L, (b[1] - a[1]) / L


def search(x, y, v, line, allowed, cap, speed, dt, people=(), prefer=0.0, accel=ACCEL, room=None, snug=None, offsets=OFFSETS):
    """The best plan from (x, y) at V along LINE, or None when no plan is feasible. ALLOWED(x, y): the cell there may be used; CAP,
    SPEED: m/s, the command's cap and the chair's; PEOPLE: [Person]; PREFER: the preferred lateral. ACCEL: of
    the chair's speed, a tick; a base's braking is the plant's (MOTION §7.6). ROOM(x, y, heading): None, the whole outline cannot be there, or
    (metres it has over the least it may have, what a metre of way costs there); where it has less, it moves off. SNUG: metres of
    that it has had; it takes no way that leaves less, and less than another as long. OFFSETS: the laterals tried."""
    if len(line) < 2:
        return None
    top = min(cap, speed)
    n = math.ceil(top * LEVELS / speed - 1e-9)                             # the cap is a level of its own, and no step is larger than the free chair's
    levels = [top * i / n for i in range(n + 1)] if n > 0 else [0.0]
    ds = levels[1] * dt / 2 if len(levels) > 1 else 0.0
    if not ds:
        return None
    step_v = max(1, int(accel * speed / levels[1] + 1e-9))                            # speed levels a tick
    ss = _along(line)
    s0, d0 = project(line, x, y)
    stop_bins = [_stop_bins(i, step_v) for i in range(len(levels))]
    nb = int((ss[-1] - s0) / ds + 1e-9) + 1
    nb = min(nb, 2 * HORIZON * (len(levels) - 1) + stop_bins[-1] + 1)      # the horizon's reach and a stop past it: no plan is cut by this
    base = [_point(line, ss, s0 + b * ds) for b in range(nb)]
    first_v = min(range(len(levels)), key=lambda i: abs(levels[i] - v))
    best, ways = None, []
    for off in offsets:
        rows, limit, last, least, paid = [], nb - 1, None, math.inf, [0.0]
        for b, (bx, by, tx, ty) in enumerate(base):
            done = b * ds >= BLEND
            lat = off if done else d0 + (off - d0) * (b * ds / BLEND)
            px, py = bx - ty * lat, by + tx * lat
            rows.append((px, py))
            if b and limit == nb - 1:
                fit = allowed(px, py) and (not done or (allowed(px - ty * HALF_WIDTH, py + tx * HALF_WIDTH) and
                                                        allowed(px + ty * HALF_WIDTH, py - tx * HALF_WIDTH)))
                fit = fit and allowed(px + tx * FRONT, py + ty * FRONT)
                if fit and room:                                       # the first place is after a turn to the path: whether it can turn, the base's own prediction says
                    r = room(px, py, math.atan2(py - rows[b - 1][1], px - rows[b - 1][0]))
                    fit = r is not None and (r[0] >= 0.0 or last is None or r[0] >= last - 1e-6)
                    if fit:
                        last, least = r[0], min(least, r[0])
                        paid.append(paid[-1] + W_NEAR * r[1] * ds)
                if not fit or any(q.seen and q.standing() and math.hypot(q.x - px, q.y - py) < q.radius for q in people):
                    limit = b - 1
        ways.append((off, rows, limit, least, paid))
    for off, rows, limit, least, paid in ways:
        if snug is not None and any(o[2] >= limit and least < min(o[3], snug) - 0.01 for o in ways):
            continue
        risk = _risk(rows, people, limit)
        moving = [(tau, q.at(tau, dt), q.radius) for q in people if q.seen and not q.standing() for tau in range(1, RHO + 1)]
        cur = {(0, first_v): (0.0, None)}
        layers = []
        for tau in range(1, HORIZON + 1):
            nxt = {}
            for (b, vi), (cost, _) in sorted(cur.items()):
                for vj in range(max(0, vi - step_v), min(len(levels), vi + step_v + 1)):
                    b2 = b + vi + vj                                       # a tick's move in bins: (v + v') dt / 2 / ds
                    if b2 > limit:
                        continue
                    px, py = rows[b2]
                    if any(t == tau and math.hypot(c[0] - px, c[1] - py) < r for t, c, r in moving):
                        continue
                    c = cost + W_RISK * risk[tau][b2 // RISK_STEP] + W_TIME * (nb - 1 - b2) * ds + \
                        W_ACCEL * (levels[vj] - levels[vi]) ** 2
                    if (b2, vj) not in nxt or c < nxt[(b2, vj)][0] - 1e-12:
                        nxt[(b2, vj)] = (c, (b, vi))
            layers.append(nxt)
            cur = nxt
            if not cur:
                break
        for (b, vi), (cost, _) in sorted(cur.items()):
            if b + stop_bins[vi] > limit:
                continue
            tot = cost + W_OFFSET * (off - prefer) ** 2 + W_SWITCH * abs(off - d0) + (paid[b] if room else 0.0)
            if best is None or tot < best[0] - 1e-9:
                seq, k = [], (b, vi)
                for lay in reversed(layers):
                    seq.append(k)
                    k = lay[k][1]
                seq.reverse()
                best = (tot, off, seq, rows)
    if best is None:
        return None
    tot, off, seq, rows = best
    end = seq[-1][0]
    path = [(x, y)] + [rows[b] for b in range(RISK_STEP, end, RISK_STEP)] + ([rows[end]] if end else [])
    speeds = [levels[s[1]] for s in seq]
    return Plan(path, speeds, end * ds, off, tot, seq[0][0] * ds)


def _stop_bins(vi, step_v):
    """Distance bins to stop from speed level VI at the acceleration limit."""
    b = 0
    while vi > 0:
        vj = max(0, vi - step_v)
        b += vi + vj
        vi = vj
    return b


def _risk(rows, people, limit):
    """{tau: [risk at every RISK_STEP-th bin]}: each person's mass under the kernel, summed."""
    out = {}
    if not people:
        z = [0.0] * (limit // RISK_STEP + 2)
        return {tau: z for tau in range(1, HORIZON + 1)}
    for tau in range(1, HORIZON + 1):
        row = []
        for i in range(0, limit + RISK_STEP + 1, RISK_STEP):
            px, py = rows[min(i, limit)]
            t = 0.0
            for q in people:
                reach = q.radius + q.comfort
                for x, y, m in q.soft[tau - 1]:
                    d = math.hypot(x - px, y - py)
                    if d < reach:
                        t += m * (1.0 if d < q.radius else (reach - d) / q.comfort)
            row.append(t)
        out[tau] = row
    return out
