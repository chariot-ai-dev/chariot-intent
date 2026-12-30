"""standin — the route and the motion of wc-world's stand-in driver (step 2e), kept for the fake mover (world/chair.py
Mover, which stands for Nav2; DESIGN §14.3). The stand-in's decisions went with wc-member: the image decides now.

- the route: the shortest over the cells the adapter connects (a curb connects nothing; a ramp and a join do), from the chair's
  cell to the target, the length between the cells' centres, ties by cell id (Dijkstra; a straight row beats a zigzag of the
  same step count);
- the motion: at the scene's chair speed (the states header's chair.speed, 1.2 m/s, a powered wheelchair's walking pace) or a
  pace it is given, through the cells' centres, and on a strip along the centre line of the half its direction keeps."""
import heapq
import math

SECTORS = 8
BAND_AHEAD = 8                         # the route cells ahead that meets' target sweeps (with their neighbours)
LINE_SLOPE = 0.2                       # on a strip the chair closes on its half's centre line at most this m across per m
LINE_LEAVE = 3                         # … and leaves it this many route cells before the strip's end or its goal
DIRS = {"n": (0, 1), "s": (0, -1), "e": (1, 0), "w": (-1, 0)}


class StandIn:
    def __init__(self, host):
        self.h = host
        sc = host.scene
        self.x, self.y = float(sc.chair["x"]), float(sc.chair["y"])
        self.speed = float(sc.chair["speed"])          # m/s, the scene's
        self.heading, self.v = None, 0.0
        self.went = []                                 # [(x, y, heading)] of the last move, corner by corner
        self.goal = None

    def cell(self):
        return self.h.cell_at(self.x, self.y)

    def neighbours(self, c):
        return self.h.neighbours(c)

    def route(self, to):
        """The shortest cell route from the chair's cell to TO (the centres' distances), ties by cell id."""
        start = self.cell()
        if to is None or start is None:
            return [start] if start else []
        dist, prev, q = {start: 0.0}, {start: None}, [(0.0, start)]
        while q:
            dc, c = heapq.heappop(q)
            if c == to:
                break
            if dc > dist[c] + 1e-12:
                continue
            cx, cy = self.h.xy(c)
            for n in self.neighbours(c):
                nx, ny = self.h.xy(n)
                dn = round(dc + math.hypot(nx - cx, ny - cy), 9)
                if n not in dist or dn < dist[n] - 1e-12:
                    dist[n], prev[n] = dn, c
                    heapq.heappush(q, (dn, n))
        if to not in prev:
            return [start]
        out, c = [], to
        while c is not None:
            out.append(c)
            c = prev[c]
        return out[::-1]

    def band(self, route):
        out = set(route[:BAND_AHEAD + 1])
        for c in list(out):
            out.update(self.h.neighbours(c))
        return out

    def pose(self):
        c = self.cell()
        return {"x": round(self.x, 4), "y": round(self.y, 4), "heading": round(self.heading or 0.0, 4),
                "v": round(self.v, 4), "cell": c, "zone": self.h.zone_of(c) if c else None}

    # ── motion ──
    def _toward(self, c):
        x, y = self.h.xy(c)
        return math.atan2(y - self.y, x - self.x)

    def _along_strip(self, route):
        """(the strip, the sign of the way along its axis) while the chair keeps a line on ROUTE; else None."""
        st = self.h.strip_of(route[0])
        if not st or st["halves"] != 2 or len(route) < 2:
            return None
        z = self.h.zone_of(route[0])
        end = next((i - 1 for i, c in enumerate(route) if self.h.zone_of(c) != z), len(route) - 1)
        (x0, y0), (x1, y1) = st["axis"]
        ux, uy = (x1 - x0) / math.hypot(x1 - x0, y1 - y0), (y1 - y0) / math.hypot(x1 - x0, y1 - y0)
        (ax, ay), (bx, by) = self.h.xy(route[0]), self.h.xy(route[end])
        way = (bx - ax) * ux + (by - ay) * uy
        if end <= LINE_LEAVE or abs(way) <= LINE_LEAVE:
            return None
        return st, (1.0 if way > 0 else -1.0)

    def beside(self, st):
        """Metres from the strip's axis to the line kept: the middle of its half."""
        return st["width"] / 4

    def _keep_line(self, st, sign, step):
        """One step along the strip, closing on the centre line of the half this direction keeps (keep right)."""
        (x0, y0), (x1, y1) = st["axis"]
        ux, uy = (x1 - x0) / math.hypot(x1 - x0, y1 - y0), (y1 - y0) / math.hypot(x1 - x0, y1 - y0)
        across = -(self.x - x0) * uy + (self.y - y0) * ux                   # left of the axis
        off = -sign * self.beside(st) - across                              # to the line: the right of the way
        most = LINE_SLOPE * step
        d = max(-most, min(most, off))
        fwd = math.sqrt(step * step - d * d) * sign
        self.x += fwd * ux - d * uy
        self.y += fwd * uy + d * ux
        self.heading = math.atan2(fwd * uy + d * ux, fwd * ux - d * uy)
        self.v = step / self.h.scene.dt
        self.went.append((self.x, self.y, self.heading))
        return True

    def points(self, route):
        """The line through ROUTE's cells."""
        return [self.h.xy(c) for c in route]

    def onward(self, pts):
        """PTS, the places it goes through, less those it need not go to."""
        return pts

    def move(self, cmd, route, r, pace=None):
        step, self.went = (pace or self.speed) * self.h.scene.dt, []
        if cmd == "go":
            keep = self._along_strip(route)
            if keep is not None:
                return self._keep_line(keep[0], keep[1], step)
            pts = self.points(route)
            if len(pts) > 1:
                a, b = pts[0], pts[1]
                if (a[0] - self.x) * (b[0] - a[0]) + (a[1] - self.y) * (b[1] - a[1]) > 1e-9:
                    pass                                   # not yet at its cell's centre: through it
                else:
                    pts = pts[1:]
                pts = self.onward(pts)
            left, moved = step, 0.0
            for px, py in pts:
                dd = math.hypot(px - self.x, py - self.y)
                if dd < 1e-9:
                    continue
                self.heading = math.atan2(py - self.y, px - self.x)
                if dd >= left:
                    self.x += (px - self.x) * left / dd
                    self.y += (py - self.y) * left / dd
                    moved += left
                    left = 0.0
                    self.went.append((self.x, self.y, self.heading))
                    break
                self.x, self.y = px, py
                self.went.append((px, py, self.heading))
                moved += dd
                left -= dd
            self.v = moved / self.h.scene.dt
            return moved > 0
        if cmd == "away":
            sec = r["fold"].get("drive_away_sector")
            h = sec * 2 * math.pi / SECTORS
            nx, ny = self.x + step * math.cos(h), self.y + step * math.sin(h)
            here, to = self.cell(), self.h.cell_at(nx, ny)
            if to is not None and (to == here or to in self.h.neighbours(here)):
                self.x, self.y, self.heading, self.v = nx, ny, h, self.speed
                self.went.append((nx, ny, h))
                return True
        self.v = 0.0
        return False
