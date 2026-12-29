"""motion — the MOTION side's world (wc-motion step 3; docs/MOTION.md §1, §2): one scene's semantic world, its route
and its mover, behind one function, `tick`, that the behaviour side reaches over the plan's ports and nothing else.

- The MOVER is the semantic local planner over a base (Planned, world/local.py, world/base.py), or the cell mover the S1-S6 goldens
  stay on (Mover, DESIGN §14.3: the stand-in's route and motion). Mover.interpret is the whole boundary for both: one function that
  takes the image's own commands (docs/MOTION.md §2) as constraints. The readings come back keyed by zone role, arrived(Z),
  blocked(Z), moving(Z), and under the planner by track role, gives_way(R), blocked_by(R).
- The RESTRICTOR (L4) is above that boundary. The fold's brake holds the chair from the tick it is asked, before the
  responder's grant (ρ = 2 ticks, 1 s here), and no command takes it onto a crossing it has not committed to (§13).
- The ROLES (the framework's rule 1; one image over both nets): `here` is the chair's zone, `ahead` the next other zone
  within AHEAD route cells. The members never see a zone's name or a cell.
- A NUMBER stays here: NEAR_AHEAD, NEAR_BEHIND, WALKER_CLOSE, GROUP_NEAR, WAIT and SLOW are this module's parameters, stated
  in the record's header. The levels' thresholds are the host's (world/host.py LEVELS).

One scene tick is one Live tick: the members read and command, then `tick` moves the chair by those commands and reads the next
tick. A tick's record is the pose and readings the members saw, and the commands they gave on them."""
import math

from . import host, local, standin

AHEAD = 3                              # route cells: how far off a next zone is `ahead` (more than ρ at the chair's pace)
NEAR_AHEAD = 15.0                      # m: a person at mid or high this far ahead is in the near band (§3.6)
NEAR_BESIDE = 8.0                      # m: … and any person this close along the way, ahead or behind, until it has gone by
NEAR_LATERAL = 3.0                     # m off the chair's line: farther than this is another path, not the near band
WALKER_CLOSE = 3.0                     # m ahead: a walker at high here is yielded to, off a crossing (§3.3)
WALKER_GONE = 5.0                      # m ahead: a walker close stays close this far, unless it is low or behind (it is held)
GROUP_NEAR = 4.0                       # m: the group's nearest member this close along the route: the wait (§14.1)
WAIT = 8                               # ticks: the bounded wait at a blocked lane, then `detour` (§14.3)
SLOW = 0.6                             # m/s: the `slow` command's pace, half the chair's (a placeholder)
DEAD_MAN = 2                           # ticks with no command the mover goes on through, then holds (budget + 1, MOTION §2)
OBJ_ROLES = ("lead", "follower", "leadleft", "followleft", "leadright", "followright", "a1", "a2", "a3", "vru1", "vru2",
             "vru3")
RANK = {"low": 0, "mid": 1, "high": 2}
GO = {"accel": "go", "keep_limit": "go", "keep_gap": "go", "keep_lead": "go", "keep_cross": "go", "go": "go", "slow": "slow"}
HOLD = {"brake_lon": "brake", "brake_follow": "hold", "brake_target": "hold", "yield_hidden": "hold", "inch_hidden": "hold", "brake_unseen": "hold", "brake_cross": "hold", "yield_zone": "hold", "yield_walker": "hold", "yield_merge": "hold",
        "wait": "wait", "stop_lat_left": "hold", "stop_lat_right": "hold"}
STILL = 2                              # ticks told to go and not moving: blocked(Z)


def dests(scene):
    """The destination slots: `d0`, `d1`, … over the places the scene's person asks for, in order. Both sides read them from the
    same file, as they bind the zone roles from the same route; the image never sees a net's name."""
    goals = []
    for atoms in scene.ticks:
        for a in atoms:
            if a.startswith("goal_reach("):
                c = a[len("goal_reach("):-1]
                if c not in goals:
                    goals.append(c)
    return {"d%d" % i: c for i, c in enumerate(goals)}


PERSON_COMFORT = 0.5                   # m past the bodies a walker's risk falls to zero (a placeholder)
BICYCLE_LIMIT = 0.5                    # m between the bodies, a cyclist's hard limit (the user's ruling, DESIGN amendment 4)
BICYCLE_COMFORT = 0.5                  # … and 1 m comfortable
STILL_M = 0.1                          # m a tick: under this the chair has not moved (a slow chair's: a tenth of its top speed's tick, if less)
LOST = 0.3                             # m of plan lost against the search with no one: the plan is doing something about someone
BLOCKED_BY = 3                         # ticks told to go, not moving, for one track
REPATH = 10                            # ticks between asking the base for a global path, as well as on a new goal or a detour
PATH_STEP = 0.25                       # m between a global path's points as the planner reads them (Nav2's come every 5 cm)
PATH_LEAST = 0.5                       # m of global path inside the allowed cells: less, and the semantic route's cells are the line


class Mover(standin.StandIn):
    """The stand-in's route and motion, standing for Nav2 (docs/MOTION.md §2). `interpret` is the whole boundary: the image's
    own commands, read against the route; the bridge takes its place in wc-motion. `advance` is the motion running by itself
    between them, and it holds the DEAD-MAN: motion goes on only while a command is refreshed within DEAD_MAN ticks."""

    def __init__(self, h):
        super().__init__(h)
        self.avoid, self.detoured = set(), set()
        self.way = (1.0, 0.0)              # the unit vector along the route, as last read
        self.mode = "hold"                 # hold | go | slow
        self.away = None
        self.age = 0                       # ticks since the last command

    def neighbours(self, c):
        return [n for n in self.h.neighbours(c) if n not in self.avoid]

    def interpret(self, command, arg=None):
        """COMMAND, a fired rule's name (a world.in verb or its `verb_...`): go, accel and keep = on along the route; slow = on
        at the slow limit; wait, brake, stop_lat and yield = cancel and hold; detour(Z) = keep out of zone Z and replan;
        drive_away(S) = one short move into sector S, then hold."""
        verb = command.split("_")[0]
        self.age = 0
        if verb in ("go", "accel", "keep"):
            self.mode = "go"
        elif verb == "slow":
            self.mode = "slow"
        elif verb in ("wait", "brake", "stop", "yield"):
            self.mode = "hold"
        elif verb == "detour":
            self.detoured.add(arg)
            self.avoid |= self._closing(arg)
        elif verb == "drive":
            self.mode, self.away = "hold", arg
        else:
            raise ValueError("mover: no command %r" % (command,))

    def _closing(self, zone):
        """The cells a detour keeps out of: ZONE ahead along the route, whichever way the chair faces; the way it came leads out."""
        x, y = self.way
        return {n for n, (_, _, z) in self.h.m.load()["cells"].items() if z == zone and
                (self.h.xy(n)[0] - self.x) * x + (self.h.xy(n)[1] - self.y) * y > 0}

    def route(self, to, without=None):
        """The route to TO; WITHOUT: as a detour out of that zone would leave it."""
        avoid = self.avoid
        self.avoid = avoid | self._closing(without) if without else avoid
        out = super().route(to)
        self.avoid = avoid
        if not without and len(out) > 1:
            self.way = self._way_along(out)
        return out

    def _way_along(self, route):
        x, y = self.h.xy(route[min(AHEAD, len(route) - 1)])
        d = math.hypot(x - self.x, y - self.y) or 1.0
        return (x - self.x) / d, (y - self.y) / d

    def causes(self):
        """(the tracks the mover gives way to, the tracks it is blocked by): the cell mover knows of no one."""
        return [], []

    def advance(self, route, r, committed=False):
        """One tick of the motion under the last command. → it moved."""
        if self.away is not None:
            sector, self.away = self.away, None
            return self.move("away", route, {"fold": {"drive_away_sector": sector}})
        if self.age > DEAD_MAN:
            self.mode = "hold"
        self.age += 1
        return self.move("stop" if self.mode == "hold" else "go", route, r, SLOW if self.mode == "slow" else None)


class Planned(Mover):
    """The semantic local planner under the same one function (docs/MOTION.md §2): `interpret` is Mover's, and the commands are
    constraints on the search: the mode, the speed cap, the cells kept out of. `advance` plans each tick and hands the path to
    the BASE, and keeps what the plan says of the people: gives way to, blocked by."""

    def __init__(self, h, base, wall=False):
        super().__init__(h)
        self.base, self.wall = base, wall
        self.plan, self.free = None, None
        self.giving, self.blocking = [], []
        self.stopped_for = 0                   # ticks told to go and not moving, with a track to name
        self.floor = False
        self.asked, self.asked_at = None, None # the last global path asked for: (goal, cells kept out of), the tick
        self.gpath = None                      # the global path in force this tick (a replay's, from the log)
        self.ticks = 0
        self.still_m = min(STILL_M, self.speed * h.scene.dt / 10)
        self.accel = float(h.scene.header.get("accel", local.ACCEL))
        base.bind(h.truth)
        h.truth = base.people
        self._sync()

    def _sync(self):
        p = self.base.pose()
        self.x, self.y, self.heading, self.v = p["x"], p["y"], p["heading"], p["v"]

    def _allowed(self, route, committed):
        """The cells the plan may use, and the route cut at the next decision point: nothing past a crossing's edge but under
        its commit (§2's gate), no cell the detour keeps out of."""
        here = self.h.kind_of(route[0]) if route else None
        cut = route
        if not committed and here != "crossing":
            cut = route[:next((i for i, c in enumerate(route) if self.h.kind_of(c) == "crossing"), len(route))]
        zones = {self.h.zone_of(c) for c in cut}
        cells = {c for c, (_, _, z) in self.h.m.load()["cells"].items() if z in zones and c not in self.avoid}
        cell = self.h.scene.header["cell"]
        ij = {tuple(int(v) for v in c[1:].split("_")) for c in cells | set(cut)}   # the way out of a cell a detour closed
        return cut, (lambda x, y: (int(math.floor(x / cell)), int(math.floor(y / cell))) in ij)

    def _prefer(self, line):
        """The lateral that keeps the right half of a strip, off the line; 0 off a strip or near its end."""
        keep = self._along_strip(self.route_now)
        if keep is None:
            return 0.0
        st, sign = keep
        s, _ = local.project(line, self.x, self.y)
        px, py, _, _ = local._point(line, local._along(line), s)
        (x0, y0), (x1, y1) = st["axis"]
        L = math.hypot(x1 - x0, y1 - y0)
        across = (-(px - x0) * (y1 - y0) + (py - y0) * (x1 - x0)) / L
        return (-sign * st["width"] / 4 - across) * sign

    def _line(self, route, cut, allowed):
        """The line the plan prefers: Nav2's global path where it stays inside the allowed cells, cut where it leaves them (it knows
        the mask, not a crossing's gate or a detour); else the semantic route's cell centres. The path is asked for off the tick
        (a planner can take seconds, MOTION §7.6): the line is the last answer, and a tick never waits for one."""
        cells = [self.h.xy(c) for c in cut] if len(cut) > 1 else []
        self.gpath = None
        if len(route) < 2 or len(cells) < 2:
            return cells
        goal = self.h.xy(route[-1])
        key = (goal, len(self.avoid))
        if key != self.asked or self.ticks - self.asked_at >= REPATH:
            self.asked, self.asked_at = key, self.ticks
            self.base.ask_path(goal)
        path = self.base.path()
        if not path:
            return cells
        self.gpath = [list(p) for p in path]
        i = min(range(len(path)), key=lambda n: (path[n][0] - self.x) ** 2 + (path[n][1] - self.y) ** 2)
        line, at = [tuple(path[i])], path[i]
        for p in path[i + 1:]:
            if not allowed(p[0], p[1]):
                break
            if math.hypot(p[0] - at[0], p[1] - at[1]) >= PATH_STEP or p is path[-1]:
                line.append(tuple(p))
                at = p
        length = sum(math.hypot(b[0] - a[0], b[1] - a[1]) for a, b in zip(line, line[1:]))
        return line if length >= PATH_LEAST else cells

    def _round_corners(self, cut, allowed):
        """The route's cell centres, by a diagonal's open side where the other is closed: no body fits through a corner, and the search,
        which holds the footprint inside the allowed cells, would find no way on: a freeze with nobody to name. For when that happens
        (`advance`): elsewhere a diagonal is the shorter way past a corner the footprint clears."""
        line = [self.h.xy(cut[0])]
        for c in cut[1:]:
            (x0, y0), (x1, y1) = line[-1], self.h.xy(c)
            if abs(x1 - x0) > 1e-9 and abs(y1 - y0) > 1e-9:
                a, b = allowed(x1, y0), allowed(x0, y1)
                if a != b:
                    line.append((x1, y0) if a else (x0, y1))
            line.append((x1, y1))
        return line

    def _people(self):
        """The people's tracks of the occupancy as the planner reads them (vehicles are the fold's, MOTION §7)."""
        from semantic_world import mixed, occupancy
        dt = self.h.scene.dt
        occ = occupancy.render(self.h.m, horizon=local.HORIZON * dt)
        out = []
        for name, t in sorted(occ.tracks.items()):
            if t.form == "vehicle":
                continue
            ox, oy = 0.0, 0.0
            if t.pose:
                c0 = self.h.m.place_at(t.pose[0], t.pose[1])
                at = self.h.m.xy(c0) if c0 else None
                if at:
                    ox, oy = t.pose[0] - at[0], t.pose[1] - at[1]
            soft = []
            for k in range(1, local.HORIZON + 1):
                row = []
                for c, p in sorted(t.soft(k).items()):
                    xy = self.h.m.xy(c)
                    if p >= 0.01 and xy:
                        row.append((xy[0] + ox, xy[1] + oy, p))
                soft.append(row)
            x, y = t.pose if t.pose else (None, None)
            cyclist = t.cls == "bicycle"
            r = mixed.CHAIR_BODY[1] / 2 + mixed.BODY["bicycle"][1] / 2 + BICYCLE_LIMIT if cyclist else \
                mixed.MixedMap.RADIUS["chair"] + mixed.MixedMap.RADIUS["pedestrian"]
            out.append(local.Person(name, x if x is not None else 0.0, y if y is not None else 0.0, t.heading, t.speed or 0.0, r,
                                    BICYCLE_COMFORT if cyclist else PERSON_COMFORT, soft, seen=t.pose is not None and t.form != "birth"))
        return out, occ

    def _wall(self, occ):
        """The RSS set up to ρ as a wall (MOTION §7.5 read literally), kept to measure: on S2 it stops the chair 19 ticks more and
        is no safer than the fold's own response above the body's floor."""
        from semantic_world import mixed
        from semantic_world.lane import dynamics_for
        dyn = [dynamics_for(mixed.CHAIR, v=self.speed * i / local.LEVELS, ego=True) for i in range(local.LEVELS + 1)]
        tracks = [t for t in occ.tracks.values() if t.form != "vehicle" and t.form != "birth"]
        return lambda tau, x, y, vi: all(t.clear(tau, x, y, dyn[vi]) for t in tracks)

    def _search(self, line, allowed, cap, people, prefer, wall=None):
        return local.search(self.x, self.y, self.v, line, allowed, cap, self.speed, self.h.scene.dt, people, prefer, wall, self.accel)

    def _attribute(self, plan, free, line, allowed, cap, people, prefer):
        """The track whose removal alone gives back what the plan lost against the search with no one, or None."""
        lost = free.distance - (plan.distance if plan else 0.0)
        if lost < LOST and (plan is None or abs(plan.offset - free.offset) < 0.25):
            return None
        best, gain = None, 0.0
        for q in [p for p in people if p.seen or p.soft]:
            rest = [p for p in people if p is not q]
            alone = self._search(line, allowed, cap, rest, prefer)
            g = (alone.distance if alone else 0.0) - (plan.distance if plan else 0.0)
            if g > gain + 1e-9 or (plan is not None and alone is not None and best is None and abs(alone.offset - plan.offset) >= 0.25):
                best, gain = q.name, g
        if best is None:                                       # a group: no one of them alone gives it back; its nearest is named
            seen = [p for p in people if p.seen]
            best = min(seen, key=lambda p: (math.hypot(p.x - self.x, p.y - self.y), p.name)).name if seen else None
        return best

    def advance(self, route, r, committed=False):
        """One tick of the motion under the last command: the search, the base, the readings. → it moved."""
        self.route_now = route
        before = (self.x, self.y, self.heading)
        self.free = None
        self.giving, self.blocking = [], []
        self.plan = None
        if self.away is not None:
            sector, self.away = self.away, None
            self.base.away(sector, self.speed * self.h.scene.dt)
            return self._settled(before, False)
        if self.age > DEAD_MAN:
            self.mode = "hold"
        self.age += 1
        cut, allowed = self._allowed(route, committed)
        line = self._line(route, cut, allowed)
        self.ticks += 1
        people, occ = self._people()
        wall = self._wall(occ) if self.wall else None
        cap = min(SLOW, self.speed / 2) if self.mode == "slow" else self.speed
        prefer = self._prefer(line) if len(line) > 1 else 0.0
        if self.gpath is None and len(cut) > 1 and self.mode != "hold":
            empty = self._search(line, allowed, cap, [], prefer)
            if empty is None or empty.distance < self.still_m:
                line = self._round_corners(cut, allowed)
        if self.mode == "hold" or len(line) < 2:
            self.base.hold()
            if len(line) > 1:                                  # told to wait: what it would do if told to go
                what_if = self._search(line, allowed, cap, people, prefer)
                free = self._search(line, allowed, cap, [], prefer)
                who = self._attribute(what_if, free, line, allowed, cap, people, prefer) if free is not None else None
                if self.stopped_for and free is not None and (what_if is None or what_if.first < self.still_m) and free.first >= self.still_m:
                    self.blocking = [who] if who else []
                else:
                    self.stopped_for = 0
                    self.giving = [who] if who else []
            return self._settled(before, False)
        plan = self._search(line, allowed, cap, people, prefer, wall)
        free = self._search(line, allowed, cap, [], prefer)
        self.plan, self.free = plan, free
        who = self._attribute(plan, free, line, allowed, cap, people, prefer) if free is not None else None
        if plan is None:
            self.base.hold()
        else:
            self.base.follow(plan.path, plan.speeds[0], plan.first)
        return self._settled(before, True, who, free)

    def _settled(self, before, told, who=None, free=None):
        self.floor = self.base.floor_stopped()
        self.base.settle()
        self._sync()
        turned = before[2] is not None and self.heading is not None and abs(before[2] - self.heading) >= 0.05
        moved = math.hypot(self.x - before[0], self.y - before[1]) >= self.still_m or turned
        if told and who and not moved and free is not None and free.first >= self.still_m:
            self.stopped_for += 1
        elif told and moved:
            self.stopped_for = 0
        if self.stopped_for >= BLOCKED_BY:
            self.blocking = [who] if who else self.blocking
        elif told and who:
            self.giving = [who]
        return moved

    def causes(self):
        return self.giving, self.blocking


class Motion:
    """The scene's world on the motion side. `tick(commands)` is the one way in; `facts` and `r` are what it publishes."""

    def __init__(self, scene, workdir=None, levels=host.LEVELS, base=None, wall=False):
        self.scene = scene
        self.h = host.Host(scene, workdir, levels=levels)
        self.m = Planned(self.h, base, wall) if base else Mover(self.h)
        self.log = []                          # the run's log under a base: what a replay checks
        self.dests = dests(scene)
        self.k = -1
        self.goal = None
        self.committed = False
        self.waiting = None                    # the tick the bounded wait began (a group, a blocker, a walker held)
        self.held = set()                      # the walkers close, held until they have gone (way_held)
        self.passed = set()                    # … and those a detour went around, until they have gone
        self.walk = {}                         # signalled zone → the tick its walk began
        self.ramps = None                      # on a crossing: (the cell entered by, the ramps are slow)
        self.exit = None
        self.detours = []
        self.moved = False
        self.still = 0                         # ticks told to go and not moving
        self.facts = {}

    # ── the world's clock ──
    def over(self):
        return self.k >= self.scene.header["ticks"] - 1

    def read(self):
        """Read tick k + 1 under the last move."""
        self.k += 1
        route = self.m.route(self.goal)
        if self.m.heading is None and len(route) > 1:
            self.m.heading = self.m._toward(route[1])
        chair = {"x": self.m.x, "y": self.m.y, "heading": self.m.heading or 0.0, "v": self.m.v}
        self.r = self.h.step(self.k, chair, route, self.m.band(route))
        self.route, self.pose = route, self.m.pose()
        self.facts = self._bind(route)

    def _stop(self):
        """`reach(none)`, the person's stop (§14.4): the goal is cancelled at once. A committed crossing completes, to the first
        cell past it; otherwise the chair stops where it is."""
        route = self.m.route(self.goal)
        if self.committed:
            on = [i for i, c in enumerate(route) if self.h.kind_of(c) == "crossing"]
            self.exit = next((c for c in route[(on[0] if on else 0):] if self.h.kind_of(c) != "crossing"), route[-1])
        self.goal = self.exit

    # ── the readings, over the roles ──
    def _ahead(self, route):
        here = self.h.zone_of(route[0]) if route else None
        for c in route[1:AHEAD + 1]:
            if self.h.zone_of(c) != here:
                return self.h.zone_of(c)
        return None

    def _people(self):
        """Every person the map has placed: (track, level, class, metres ahead along the heading, metres off)."""
        d = self.h.m.load()
        out = []
        for t, lv in self.r["levels"].items():
            p = (d.get("pos") or {}).get(t)
            if p is None:
                continue
            dx, dy = p["x"] - self.m.x, p["y"] - self.m.y
            c, s = math.cos(self.m.heading or 0.0), math.sin(self.m.heading or 0.0)
            out.append((t, lv, self.r["classes"].get(t), dx * c + dy * s, abs(-dx * s + dy * c)))
        return out

    def _time_left(self, zone, route):
        """Seconds of ZONE's walk still sure: the signal's minimum walk (the scene's `min_walk`; with none, the crossing's time at the
        cap, so only a walk just begun) less its age. A real signal may have no countdown: nothing here reads the phase's end."""
        if zone not in self.walk:
            return None
        least = self.scene.header.get("min_walk")
        least = float(least) if least is not None else self._cross_m(zone, route) / self.m.speed
        return least - (self.k - self.walk[zone]) * self.scene.dt

    def _cross_m(self, zone, route):
        """Metres along ROUTE from the chair to the first cell past ZONE."""
        at, total, seen = (self.m.x, self.m.y), 0.0, False
        for c in route[1:]:
            xy = self.h.xy(c)
            total += math.hypot(xy[0] - at[0], xy[1] - at[1])
            at = xy
            seen = seen or self.h.zone_of(c) == zone
            if seen and self.h.zone_of(c) != zone:
                break
        return total

    def _on_ramp(self, here, route, crossing):
        """The crossing's first and last route cells, slow only with time to spare: no deadline, or the walk outlasts the slow pace
        over them. Decided on entering, so a crossing has one answer."""
        if not crossing or not route:
            self.ramps = None
            return False
        if self.ramps is None:
            left = self._time_left(here, route)
            ramp = 2 * float(self.scene.header["cell"])
            need = max(0.0, self._cross_m(here, route) - ramp) / self.m.speed + ramp / SLOW
            self.ramps = (route[0], here not in self.h.signalled or (left is not None and left >= need))
        last = len(route) > 1 and self.h.zone_of(route[1]) != here
        return self.ramps[1] and (route[0] == self.ramps[0] or last)

    def _along(self, route, person):
        """Metres PERSON is ahead along the ROUTE: a chair backing away still has the walker it backs from in front of it."""
        if len(route) < 2:
            return person[3]
        at = self.h.m.load()["pos"][person[0]]
        return (at["x"] - self.m.x) * self.m.way[0] + (at["y"] - self.m.y) * self.m.way[1]

    def _bind(self, route):
        here = self.pose["zone"]
        ahead = self._ahead(route)
        src = set(self.r["facts"])
        out = {}
        for a in src:                                     # the situation layer's, the fold's and the strips', as they are
            if a.startswith("resp_lat(") and a.count(",") == 2:
                a = "resp_side(" + a[len("resp_lat("):]
            out[a] = 1
        if not any(a.startswith("resp_unst(") for a in out):       # no unstructured pair: the fold asks nothing
            out["resp_unst(none)"] = 1
        bound = {r for r in self.r["binding"]}
        for r in OBJ_ROLES:
            if r not in bound:
                out.update({"type(%s,not_relevant)" % r: 1, "safe_long(%s)" % r: 1, "safe_lat(%s)" % r: 1,
                            "safe_lat_left(%s)" % r: 1, "safe_lat_right(%s)" % r: 1})
        # the planner's: a chair at its pace with nothing to follow; the crossing is wc's, so no zone comes to it
        out["below_target" if self.m.v < self.m.speed - 0.1 else "above_target" if self.m.v > self.m.speed + 0.5 else "at_target"] = 1
        # … cross_settled because no zone is ahead of the planner: exactly one of the three readings, or `accel` never fires
        out.update({"lead_ok": 1, "accel_ok": 1, "keep_ok": 1, "settled(left)": 1, "settled(right)": 1,
                    "zone_at(nextzone,none)": 1, "cross_settled(nextzone)": 1})
        if self.goal is not None and self.m.cell() == self.goal:
            out["at_dest"] = 1
        # wc's
        kind = self.h.m.zone_kind
        if here:
            out["zone_kind(here,%s)" % kind(here)] = 1
        if ahead:
            out["zone_kind(ahead,%s)" % kind(ahead)] = 1
            if kind(ahead) == "crossing":
                out["at_edge" if self.h.zone_of(route[1]) == ahead else "short_of_edge"] = 1
            if ahead in self.h.signalled:
                phase = next((a[len("signal(%s," % ahead):-1] for a in src if a.startswith("signal(%s," % ahead)), None)
                if phase:
                    out["zone_signal(ahead,%s)" % phase] = 1
            elif kind(ahead) == "crossing":
                out["unsignalled(ahead)"] = 1
        if not ahead or kind(ahead) != "crossing":
            out["no_crossing_ahead"] = 1
        for z in self.h.signalled:
            if "signal(%s,walk)" % z in src:
                self.walk.setdefault(z, self.k)
            else:
                self.walk.pop(z, None)
        left = self._time_left(ahead, route) if ahead else None
        if left is not None and left >= self._cross_m(ahead, route) / self.m.speed:
            out["can_clear(ahead)"] = 1
        fold = self.r["fold"]
        if fold["resp_lon"] == "none" and not any(p["type"].startswith("xing") and p["dangerous"] for p in self.r["pairs"]):
            out["pairs_safe"] = 1
        people = self._people()
        walkers = [p for p in self.r["levels"].items() if self.r["classes"].get(p[0]) != "bicycle"]
        cyclists = [p for p in self.r["levels"].items() if self.r["classes"].get(p[0]) == "bicycle"]
        out["walker_top(%s)" % max((lv for _, lv in walkers), key=RANK.get, default="low")] = 1
        if all(lv == "low" for _, lv in cyclists):
            out["cyclists_clear"] = 1
        roles = {t: r for r, t in self.r["binding"].items()}
        clear = {t for t, r in roles.items() if "cyclist_gap(%s,clear)" % r in src}      # over 1 m off: nothing (§14.1)
        near = [p for p in people if p[0] not in clear and p[4] <= NEAR_LATERAL and
                ((0 <= p[3] <= NEAR_AHEAD and p[1] != "low") or abs(p[3]) <= NEAR_BESIDE)]
        narrow = "path_width(%s,narrow)" % here in self.h.zone_facts
        crossing = here is not None and kind(here) == "crossing"
        out["on_ramp" if self._on_ramp(here, route, crossing) else "off_ramp"] = 1
        if near:
            out["slow_for(person)"] = 1
        else:
            out["person_clear"] = 1
        if narrow:
            out["slow_for(narrow)"] = 1
        if not near and not narrow:
            out["at_ease"] = 1
        close = [p for p in people if p[2] != "bicycle" and p[1] == "high" and 0 <= p[3] <= WALKER_CLOSE]
        stays = {p[0] for p in people if p[1] != "low" and 0 <= self._along(route, p) <= WALKER_GONE}
        self.passed &= stays
        self.held = set() if crossing else {p[0] for p in close if p[0] not in self.passed} | (self.held & stays)
        out["walker_close" if self.held else "walker_gone"] = 1
        group = self._group(route, src)
        self.zones = {"here": here, "ahead": ahead}
        if group:
            out["group_ahead"] = 1
            out["group_in(%s)" % ("here" if group == here else "ahead")] = 1
        else:
            out["path_open"] = 1
        for d in standin.DIRS:
            out[("curb_dir(%s)" if self._curb(d) else "open_dir(%s)") % d] = 1
        if here:                                          # the mover's readings, keyed (MOTION §2)
            if self.goal is not None and self.m.cell() == self.goal:
                out["arrived(here)"] = 1
            elif self.moved:
                out["moving(here)"] = 1
            elif self.still >= STILL:
                out["blocked(here)"] = 1
        giving, blocking = self.m.causes()                # the local planner's, by the tracks' roles (MOTION §2)
        for t in giving:
            if t in roles:
                out["gives_way(%s)" % roles[t]] = 1
        for t in blocking:
            if t in roles:
                out["blocked_by(%s)" % roles[t]] = 1
        if blocking:
            out.pop("blocked(here)", None)
            out["group_in(here)"] = 1
        out["way_held" if giving or blocking or self.held or group or "blocked(here)" in out else "way_free"] = 1
        self._wait(out, bool(self.held or group or blocking), {t: r for t, r in roles.items() if t in self.held})
        out["now"] = 1
        return out

    def _wait(self, out, waiting, held):
        """The bounded wait's clock, which stops when the cause goes. Once it is over a walker held is a blocker by its role, and a
        detour is offered only where it leaves a way to the goal: elsewhere the chair stays held, the cause named."""
        if not waiting:
            self.waiting = None
            return
        if self.waiting is None:
            self.waiting = self.k
        if self.k - self.waiting < WAIT:
            return
        out["waited"] = 1
        pos = self.h.m.load().get("pos") or {}
        for t, r in held.items():
            out["blocked_by(%s)" % r] = 1
            c = self.h.cell_at(pos[t]["x"], pos[t]["y"]) if t in pos else None
            z = self.h.zone_of(c) if c else None
            role = next((k for k, v in self.zones.items() if v == z), None)
            if role:
                out["group_in(%s)" % role] = 1
        for role, z in self.zones.items():
            if "group_in(%s)" % role in out and self.m.route(self.goal, without=z)[-1:] != [self.goal]:
                del out["group_in(%s)" % role]

    def _group(self, route, src):
        """The zone of a group on the route ahead, its nearest member within GROUP_NEAR of the chair, else None."""
        zones = {self.h.zone_of(c) for c in route}
        for a in src:
            if a.startswith("group_at("):
                z = a[len("group_at("):-1]
                if z in zones and z not in self.m.detoured:
                    near = [p for p in self._people() if 0 <= p[3] <= GROUP_NEAR]
                    if near:
                        return z
        return None

    def _step_to(self, d):
        i, j = (int(v) for v in self.m.cell()[1:].split("_"))
        di, dj = standin.DIRS[d]
        return "c%d_%d" % (i + di, j + dj)

    def _curb(self, d):
        to = self._step_to(d)
        return to not in self.h.neighbours(self.m.cell())

    def refusal(self, d):
        """What a `go` asked in direction D would have met: for the record, never a command."""
        to = self._step_to(d)
        z1, z2 = self.h.zone_of(self.m.cell()), (self.h.zone_of(to) if to in self.h.m.load()["cells"] else None)
        reading = "curb(%s,%s)" % (z1, z2) if "curb(%s,%s)" % (z1, z2) in self.h.zone_facts else None
        return {"to": to, "zone": z2, "reading": reading}

    def halt(self):
        """The behaviour side has gone quiet: cancel and hold until it is back (the dead-man, MOTION §2)."""
        self.m.interpret("wait")
        if isinstance(self.m, Planned):
            self.m.base.hold()

    # ── the one way in ──
    def tick(self, commands):
        """The tick's COMMANDS in sequence, (port, arg): `reach(dest)`, `commit(role)`, `detour(role)` and at most one that moves the chair. Moves
        by them and leaves the tick's verdict: → {command, by, rule, moved, off_crossing}; `by` is "restrictor" when it
        overruled, else None; `rule` is None when the mover was told nothing. Call `read` for the next tick."""
        rule = None
        for name, arg in commands:
            if name == "reach":
                if arg == "none":
                    self._stop()
                else:
                    self.goal = self.dests[arg]
            elif name == "commit":
                self.committed = True
            elif name == "detour":
                z = self.zones.get(arg)
                if z:
                    self.m.interpret("detour", z)
                    self.detours.append({"tick": self.k, "zone": z, "role": arg})
                self.waiting = None
                self.passed |= self.held
                self.held = set()
            else:
                rule = name
        word, by, why = self._restrict(rule)
        pose = {"x": self.m.x, "y": self.m.y, "heading": self.m.heading, "v": self.m.v}
        self.moved = self._drive(word, rule)
        if isinstance(self.m, Planned):
            plan = self.m.plan.to_dict() if self.m.plan else None
            giving, blocking = self.m.causes()
            self.log.append({"tick": self.k, "pose": pose, "people": self.h.truth(self.k), "commands": [list(c) for c in commands],
                             "facts": sorted(self.facts), "word": word, "told": self.m.mode != "hold", "plan": plan,
                             "free": round(self.m.free.first, 4) if self.m.free else None, "named": sorted(giving + blocking),
                             "floor": self.m.floor, "moved": bool(self.moved)})
            if self.m.gpath:
                self.log[-1]["gpath"] = self.m.gpath
        self.still = self.still + 1 if self.m.mode != "hold" and not self.moved else 0
        off = self.committed and self.h.kind_of(self.m.cell()) not in ("crossing",) and self.pose["zone"] and \
            self.h.m.zone_kind(self.pose["zone"]) == "crossing"
        if off:
            self.committed = False
        told = word is not None and word not in ("arrived", "idle")
        return {"command": word, "by": by, "rule": why if by else (rule if told else None), "moved": bool(self.moved),
                "off_crossing": bool(off)}

    def _restrict(self, rule):
        """What the mover is told on RULE, the holder's command: (the word, "restrictor" or None, its reason)."""
        fold = self.r["fold"]
        here, target = self.m.cell(), self.goal
        if target is None or here == target:
            return ("arrived" if target is not None else "idle"), None, None
        if fold["resp_lon"] == "brake_min" or fold.get("resp_unst") == "brake":
            return "brake", "restrictor", "resp_lon(%s)" % fold["resp_lon"]
        if fold.get("stay"):
            return "wait", "restrictor", "stay"                       # both standing, the other has the way: no start (host.fold_row)
        if rule is None:
            return None, None, None                                  # nobody told it anything new (a hand-over)
        if rule == "drive_away":
            return "away", None, None
        word = GO.get(rule)
        if word is None:
            return HOLD[rule], None, None
        nxt = self.route[1] if len(self.route) > 1 else None
        if nxt and self.h.kind_of(nxt) == "crossing" and self.h.kind_of(here) != "crossing" and not self.committed:
            return "wait", "restrictor", "no commit before %s" % self.h.zone_of(nxt)
        return word, None, None

    def _drive(self, word, rule):
        """The tick's decision through the mover's one function. → it moved."""
        if word == "away":
            self.m.interpret("drive_away", self.r["fold"].get("drive_away_sector"))
        elif word in ("brake", "wait", "arrived", "idle"):
            self.m.interpret("brake_lon" if word != "wait" else "wait")
        elif word is not None:
            self.m.interpret(rule)
        return self.m.advance(self.route, self.r, self.committed)
