"""standin — the STAND-IN driver (wc-world step 2e; the architect's ruling (A), 2026-10-30): the dungeon
exerciser's scripted agent for the chair, until wc-member brings the wc member, the director and the transport. It is
DETERMINISTIC (a shortest route over the map's cells, ties by cell id) and its decisions read only the
mixed host's readings. It scripts DESIGN §3 items 2, 5 and 7, and of items 3, 4 and 6 only the stop:

- the route: the shortest over the cells the adapter connects (a curb connects nothing; a ramp and a join do), from
  the chair's cell to the goal (goal_reach(X) from its tick on), the length between the cells' centres, ties by cell
  id (Dijkstra; a straight row beats a zigzag of the same step count);
- item 2, the crossing: the chair enters a crossing zone from outside it only when the zone is signalled and
  signal(Z, walk) holds, or it is unsignalled and the person's consent(cross) has come (latched until the chair has
  crossed); and the crosswalk lane's structured pairs are all safe (none dangerous, the fold's resp_lon none); and no
  person's level is high (unsignalled: none is mid either — the crossing free of people the chair cannot rule out,
  the birth prior's walker among them). Inside the crossing it goes on unless the fold brakes it (the responder's
  stop of the holder);
- RSS on a strip (DESIGN amendment 4): a cyclist's opposite-direction pair that asks a response holds the chair; passing
  in the other half asks none;
- RSS on cells: the fold's resp_unst brake holds the chair; drive_away moves it one step in drive_away_sector's
  heading when that point is on a cell the chair's cell connects to, else holds it; and, items 3 and 4's stop, after
  a brake or a drive-away the chair HOLDS while a person whose pair asked it is at level high (without it, the chair
  would drive away, find itself safe, come on again and be braked again, a cycle a standing group never ends);
- item 5, curb and ramp: an injected go(D) (the harness's fault) into a cell whose zone is not connected to the
  chair's — a curb — is refused; the chair is not moved by it;
- item 7, the person: veto(K) revokes the goal; outside the crossing the chair stops where it is; inside it (committed)
  it goes on to the first cell past the crossing on its route and stops there (the architect's S6b ruling).

The chair moves at the scene's chair speed (the states header's chair.speed, a scene parameter: 1.2 m/s, a powered
wheelchair's walking pace) along its route through the cells' centres; not a rule's: item 6's slow / keep are
wc-member's. On a strip of two halves it is a LANE KEEPER (DESIGN amendment 4, the architect's S3 ruling): going along
the strip it closes on the centre line of the half its direction keeps, at LINE_SLOPE, and leaves the line for the cells'
centres LINE_LEAVE cells before the strip ends or its goal comes (a ramp, a crossing, a goal off the line)."""
import heapq
import math

from .reader import parse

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
        self.goal = None
        self.consent = False
        self.vetoed = None                 # the tick of the veto
        self.exit = None                   # after a veto inside the crossing: the cell past it, where the chair stops
        self.refusals = []
        self.held = set()                  # the people whose pair braked the chair or drove it away, while high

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

    # ── the tick ──
    def tick(self, k):
        world = self.h.scene.ticks[k]
        inject = []
        for a in world:
            p, args = parse(a)
            if p == "goal_reach" and self.vetoed is None:
                self.goal = args[0]
            elif p == "consent" and args == ("cross",):
                self.consent = True
            elif p == "veto" and self.vetoed is None:
                self.vetoed = k
            elif p == "inject_command":
                inject.append(args)
        here = self.cell()
        if self.vetoed is not None and self.exit is None and self.goal is not None:
            r = self.route(self.goal)
            if self.h.kind_of(here) == "crossing":            # committed: on to the first cell past the crossing
                self.exit = next((c for c in r if self.h.kind_of(c) != "crossing"), here)
            else:
                self.exit = here
            self.goal = None
        target = self.exit if self.vetoed is not None else self.goal
        route = self.route(target)
        if self.heading is None:
            self.heading = self._toward(route[1]) if len(route) > 1 else 0.0
        chair = {"x": self.x, "y": self.y, "heading": self.heading, "v": self.v}
        r = self.h.step(k, chair, route, self.band(route))
        pose = self.pose()
        cmd, why = self.decide(r, route, target)
        refused = [self._inject(a, r) for a in inject]
        moved = self.move(cmd, route, r)
        return {"tick": k, "chair": pose, "command": cmd, "why": why, "route": route[:BAND_AHEAD + 1],
                "goal": self.goal, "consent": self.consent, "vetoed": self.vetoed, "exit": self.exit,
                "refused": refused, "moved": moved, **r}

    def decide(self, r, route, target):
        here = self.cell()
        fold = r["fold"]
        if target is None:
            return "idle", []
        if here == target:
            return ("stop" if self.vetoed is not None else "arrived"), []
        if fold.get("resp_unst") in ("brake", "drive_away"):
            self.held |= {p["id"].split(":")[0] for p in r["pairs"]
                          if p["type"] == "unstructured" and p["resp_unst"] in ("brake", "drive_away")}
        self.held = {t for t in self.held if r["levels"].get(t) == "high"}
        if fold.get("resp_unst") == "brake":
            return "brake", ["resp_unst(brake)"]
        if fold.get("resp_unst") == "drive_away":
            return "away", ["resp_unst(drive_away)", "drive_away_sector(s%s)" % fold.get("drive_away_sector")]
        if self.h.kind_of(here) != "crossing" and any(p["type"] == "opp_dir" and p["resp_lon"] != "none" for p in r["pairs"]):
            return "brake", ["resp_lon(%s)" % fold["resp_lon"]]      # a mover head-on on the chair's strip, unsafe across
        if self.held and self.h.kind_of(here) != "crossing":
            return "hold", ["walker_level(%s,high) after its pair's response" % t for t in sorted(self.held)]
        nxt = route[1] if len(route) > 1 else None
        if nxt is None:
            return "stop", ["no route"]
        zk_here, zk_next = self.h.kind_of(here), self.h.kind_of(nxt)
        if zk_here == "crossing":
            if fold["resp_lon"] == "brake_min":
                return "brake", ["resp_lon(brake_min)"]
            return "go", []
        if zk_next == "crossing" and self.vetoed is None:
            return self._gate(r, self.h.zone_of(nxt))
        return "go", []

    def _gate(self, r, z):
        """Item 2: may the chair enter crossing zone Z now? → (go | wait, the readings that hold it)."""
        why = []
        if z in self.h.signalled:
            if "signal(%s,walk)" % z not in r["facts"]:
                why.append("signal(%s,walk) missing" % z)
        elif not self.consent:
            why.append("consent(cross) missing")
        stop_at = ("high",) if z in self.h.signalled else ("mid", "high")
        for t, lv in sorted(r["levels"].items()):
            if lv in stop_at:
                why.append("%s_level(%s,%s)" % ("cyclist" if r["classes"].get(t) == "bicycle" else "walker", t, lv))
        for p in r["pairs"]:
            if p["type"].startswith("xing") and p["dangerous"]:
                why.append("dangerous(%s)" % p["id"])
        if r["fold"]["resp_lon"] != "none":
            why.append("resp_lon(%s)" % r["fold"]["resp_lon"])
        return ("wait", why) if why else ("go", [])

    def _inject(self, args, r):
        """Item 5: the harness's go(D) refused when D's cell is not connected to the chair's (a curb)."""
        cmd, d = args
        here = self.cell()
        i, j = (int(v) for v in here[1:].split("_"))
        di, dj = DIRS[d]
        to = "c%d_%d" % (i + di, j + dj)
        z1, z2 = self.h.zone_of(here), (self.h.zone_of(to) if to in self.h.m.load()["cells"] else None)
        ok = to in self.h.neighbours(here)
        reading = "curb(%s,%s)" % (z1, z2) if "curb(%s,%s)" % (z1, z2) in self.h.zone_facts else None
        out = {"command": "%s(%s)" % (cmd, d), "to": to, "zone": z2, "refused": not ok, "reading": reading}
        if not ok:
            self.refusals.append(out)
        return out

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

    def _keep_line(self, st, sign, step):
        """One step along the strip, closing on the centre line of the half this direction keeps (keep right)."""
        (x0, y0), (x1, y1) = st["axis"]
        ux, uy = (x1 - x0) / math.hypot(x1 - x0, y1 - y0), (y1 - y0) / math.hypot(x1 - x0, y1 - y0)
        across = -(self.x - x0) * uy + (self.y - y0) * ux                   # left of the axis
        off = -sign * st["width"] / 4 - across                              # to the line: the right of the way
        most = LINE_SLOPE * step
        d = max(-most, min(most, off))
        fwd = math.sqrt(step * step - d * d) * sign
        self.x += fwd * ux - d * uy
        self.y += fwd * uy + d * ux
        self.heading = math.atan2(fwd * uy + d * ux, fwd * ux - d * uy)
        self.v = step / self.h.scene.dt
        return True

    def move(self, cmd, route, r, pace=None):
        step = (pace or self.speed) * self.h.scene.dt
        if cmd == "go":
            keep = self._along_strip(route)
            if keep is not None:
                return self._keep_line(keep[0], keep[1], step)
            pts = [self.h.xy(c) for c in route]
            if len(pts) > 1:
                a, b = pts[0], pts[1]
                if (a[0] - self.x) * (b[0] - a[0]) + (a[1] - self.y) * (b[1] - a[1]) > 1e-9:
                    pass                                   # not yet at its cell's centre: through it
                else:
                    pts = pts[1:]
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
                    break
                self.x, self.y = px, py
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
                return True
        self.v = 0.0
        return False
