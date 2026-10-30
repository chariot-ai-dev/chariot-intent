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
GROUP_NEAR = 4.0                       # m: the group's nearest member this close along the route: the wait (§14.1)
WAIT = 8                               # ticks: the bounded wait at a blocked lane, then `detour` (§14.3)
SLOW = 0.6                             # m/s: the `slow` command's pace, half the chair's (a placeholder)
DEAD_MAN = 2                           # ticks with no command the mover goes on through, then holds (budget + 1, MOTION §2)
OBJ_ROLES = ("lead", "follower", "leadleft", "followleft", "leadright", "followright", "a1", "a2", "a3", "vru1", "vru2",
             "vru3")
RANK = {"low": 0, "mid": 1, "high": 2}
GO = {"accel": "go", "keep_limit": "go", "keep_gap": "go", "keep_lead": "go", "keep_cross": "go", "go": "go", "slow": "slow"}
HOLD = {"brake_lon": "brake", "brake_follow": "hold", "brake_cross": "hold", "yield_zone": "hold", "yield_walker": "hold", "yield_merge": "hold",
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
STILL_M = 0.1                          # m a tick: under this the chair has not moved
LOST = 0.3                             # m of plan lost against the search with no one: the plan is doing something about someone
BLOCKED_BY = 3                         # ticks told to go, not moving, for one track


class Mover(standin.StandIn):
    """The stand-in's route and motion, standing for Nav2 (docs/MOTION.md §2). `interpret` is the whole boundary: the image's
    own commands, read against the route; the bridge takes its place in wc-motion. `advance` is the motion running by itself
    between them, and it holds the DEAD-MAN: motion goes on only while a command is refreshed within DEAD_MAN ticks."""

    def __init__(self, h):
        super().__init__(h)
        self.avoid, self.detoured = set(), set()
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
            c, s = math.cos(self.heading), math.sin(self.heading)    # keep out of Z ahead; the way it came leads out
            self.avoid |= {n for n, (_, _, z) in self.h.m.load()["cells"].items() if z == arg and
                           (self.h.xy(n)[0] - self.x) * c + (self.h.xy(n)[1] - self.y) * s > 0}
        elif verb == "drive":
            self.mode, self.away = "hold", arg
        else:
            raise ValueError("mover: no command %r" % (command,))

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
        return local.search(self.x, self.y, self.v, line, allowed, cap, self.speed, self.h.scene.dt, people, prefer, wall)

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
        line = [self.h.xy(c) for c in cut] if len(cut) > 1 else []
        people, occ = self._people()
        wall = self._wall(occ) if self.wall else None
        cap = SLOW if self.mode == "slow" else self.speed
        prefer = self._prefer(line) if len(line) > 1 else 0.0
        if self.mode == "hold" or len(line) < 2:
            self.base.hold()
            if self.stopped_for and len(line) > 1:             # told to wait: the way is still blocked if it would not go
                what_if = self._search(line, allowed, cap, people, prefer)
                free = self._search(line, allowed, cap, [], prefer)
                if free is not None and (what_if is None or what_if.first < STILL_M) and free.first >= STILL_M:
                    who = self._attribute(what_if, free, line, allowed, cap, people, prefer)
                    self.blocking = [who] if who else []
                else:
                    self.stopped_for = 0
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
        moved = math.hypot(self.x - before[0], self.y - before[1]) >= STILL_M or turned
        if told and who and not moved and free is not None and free.first >= STILL_M:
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
        self.waiting = None                    # the tick the wait at a group began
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
        out["below_limit" if self.m.v < self.m.speed - 0.1 else "at_limit"] = 1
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
        if near:
            out["slow_for(person)"] = 1
        else:
            out["person_clear"] = 1
        if narrow:
            out["slow_for(narrow)"] = 1
        if not near and not narrow:
            out["at_ease"] = 1
        close = [p for p in people if p[2] != "bicycle" and p[1] == "high" and 0 <= p[3] <= WALKER_CLOSE]
        out["walker_close" if close and not crossing else "walker_gone"] = 1
        group = self._group(route, src)
        self.zones = {"here": here, "ahead": ahead}
        if group:
            out["group_ahead"] = 1
            out["group_in(%s)" % ("here" if group == here else "ahead")] = 1
            if self.waiting is None:
                self.waiting = self.k
            if self.k - self.waiting >= WAIT:
                out["waited"] = 1
        else:
            out["path_open"] = 1
        on_plaza = [p[1] for p in people if p[3] <= NEAR_AHEAD and here and kind(here) == "plaza" and p[4] <= WALKER_CLOSE
                    and 0 <= p[3] <= WALKER_CLOSE]
        if on_plaza:
            out["person_on_plaza(%s)" % max(on_plaza, key=RANK.get)] = 1
        else:
            out["plaza_clear"] = 1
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
        if not giving and not blocking:
            out["way_free"] = 1
        if blocking:
            out.pop("blocked(here)", None)
            out["group_in(here)"] = 1
            if self.waiting is None:
                self.waiting = self.k
            if self.k - self.waiting >= WAIT:
                out["waited"] = 1
        out["now"] = 1
        return out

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
