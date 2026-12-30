"""motion — the MOTION side's world (wc-motion step 3; docs/MOTION.md §1, §2): one scene's semantic world, its route
and its mover, behind one function, `tick`, that the behaviour side reaches over the plan's ports and nothing else.

- The MOVER is the semantic local planner over a base (Planned, world/local.py, world/base.py), or the cell mover the S1-S6 goldens
  stay on (Mover, DESIGN §14.3: the stand-in's route and motion). Mover.interpret is the whole boundary for both: one function that
  takes the image's own commands (docs/MOTION.md §2) as constraints. The readings come back keyed by zone role, arrived(Z),
  blocked(Z), moving(Z), and under the planner by track role, gives_way(R), blocked_by(R).
- The RESTRICTOR (L4) is above that boundary. The fold's brake holds the chair from the tick it is asked, before the
  responder's grant (ρ = 2 ticks, 1 s here).
- The LEG (DESIGN §18): the route ends at the last place for walking, and so does the self-driving. The chair moves by itself only
  from a person's start to that place or to its goal, with its whole outline on ground for walking (world/ground.py), whatever the
  rules above say. While a person drives nothing here commands, brakes or evades.
- The ROLES (the framework's rule 1; one image over both nets): `here` is the chair's zone, `ahead` the next other zone
  within AHEAD route cells. The members never see a zone's name or a cell.
- A NUMBER stays here: NEAR_AHEAD, NEAR_BEHIND, WALKER_CLOSE, GROUP_NEAR, WAIT and SLOW are this module's parameters, stated
  in the record's header. The levels' thresholds are the host's (world/host.py LEVELS).

One scene tick is one Live tick: the members read and command, then `tick` moves the chair by those commands and reads the next
tick. A tick's record is the pose and readings the members saw, and the commands they gave on them."""
import math

from . import assumed, ground, guard, host, local, margin, passing, roadview, standin, swept
from .base import SURE
from .reader import parse
from .shapes import Shape, apart, body

AHEAD = 3                              # route cells: how far off a next zone is `ahead` (more than ρ at the chair's pace)
NEAR_AHEAD = 15.0                      # m: a person at mid or high this far ahead is in the near band (§3.6)
NEAR_BESIDE = 8.0                      # m: … and any person this close along the way, ahead or behind, until it has gone by
NEAR_LATERAL = 3.0                     # m off the chair's line: farther than this is another path, not the near band
WALKER_CLOSE = 3.0                     # m ahead: a walker at high here is yielded to (§3.3)
WALKER_GONE = 5.0                      # m ahead: a walker close stays close this far, unless it is low or behind (it is held)
GROUP_NEAR = 4.0                       # m: the group's nearest member this close along the route: the wait (§14.1)
WAIT = 8                               # ticks: the bounded wait at a blocked lane, then `detour` (§14.3)
SLOW = 0.5                             # m/s: the `slow` command's pace, whatever asks for it, or half the chair's if that is less (a placeholder)
CREEP = 0.2                            # m/s: the `creep` command's, or a sixth of the chair's (a placeholder)
DEAD_MAN = 2                           # ticks with no command the mover goes on through, then holds (budget + 1, MOTION §2)
OBJ_ROLES = ("lead", "follower", "leadleft", "followleft", "leadright", "followright", "a1", "a2", "a3", "vru1", "vru2",
             "vru3")
RANK = {"low": 0, "mid": 1, "high": 2}
GO = {"accel": "go", "keep_limit": "keep", "keep_gap": "keep", "keep_lead": "keep", "keep_cross": "keep", "inch_hidden": "slow",
      "go": "go"}                      # `go`: a stand-in for the rules says it (the tests, the sweeps); no rule does
HOLD = {"brake_lon": "brake", "brake_follow": "hold", "brake_target": "hold", "yield_hidden": "hold", "brake_unseen": "hold", "brake_cross": "hold", "brake_cross_late": "hold", "yield_zone": "hold", "yield_walker": "hold", "yield_merge": "hold",
        "wait": "wait", "stop_lat_left": "hold", "stop_lat_right": "hold"}
CROSS = {"yield_zone", "keep_cross", "yield_hidden", "brake_cross", "brake_cross_late", "brake_unseen"}        # the road's rules that hold for a crossing's traffic
STILL = 2                              # ticks told to go and not moving: blocked(Z)
STANDS = 0.01                          # m/s and rad/s: under this the chair stands: a chair that still turns does not
END_GAP = 0.10                         # m past the distance it aims at (Mover.aim): this close to the road the chair is at the leg's end
END_NEAR = 2.5                         # m: … or this close, when it can get no closer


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


def zone_ahead(at="none", prio=None, who=None):
    """The planner's readings of the next zone, as the road's host states them (metis-worlds road/world/road_facts.py; tests/test_road_table.py
    compares the two): AT none | far | near | at, PRIO ego | obj, WHO coming (someone comes to it) | free. `by_rule` stands wherever a zone
    does: without it yield_zone never fires, the planner speeds up instead, and nothing reports it. This is the zone a harness states (S10);
    a real approach's is host.next_zone."""
    if at == "none":
        return roadview.zone_none()
    out = ["zone_at(nextzone,%s)" % at, "by_rule(nextzone)", "zprio(nextzone,%s)" % prio, "conflict(nextzone)", "can_stop(nextzone)", "zfree(nextzone)"]
    out += ["zbusy(nextzone)", "cross_unsettled(nextzone)"] if who == "coming" else ["zclear(nextzone)", "cross_settled(nextzone)"]
    return {a: 1 for a in out}


PERSON_COMFORT = 0.5                   # m past the bodies a walker's risk falls to zero (a placeholder)
BICYCLE_LIMIT = 0.5                    # m between the bodies, a cyclist's hard limit (the user's ruling, DESIGN amendment 4)
BICYCLE_COMFORT = 0.5                  # … and 1 m comfortable
STILL_M = 0.1                          # m a tick: under this the chair has not moved (a slow chair's: a tenth of its top speed's tick, if less)
LOST = 0.3                             # m of plan lost against the search with no one: the plan is doing something about someone
BLOCKED_BY = 3                         # ticks told to go, not moving, for one track
EDGE = margin.TABLE["road"][2]         # m no plan goes under to a road, besides what its edge may be off: nearer the word is critical
TRACK = 0.05                           # m of that a plan may lose farther on, where it is planned again before the chair comes there
WIDE = 2.0                             # m: a vehicle's width, which the map does not say
MOVE_IN = 0.07                         # m sideways a metre, from the line along an edge to the room to turn
TURNS = 3                              # turns back, on the spot and with no way driven between them, before it says that it has no room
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
        self.mode = "hold"                 # hold | go | keep | slow
        self.pace = 0.0                    # m/s: the speed a `keep` found
        self.slowed = False                # `slow` stands this tick: a limit on the move that is allowed, never a move
        self.creeping = False              # … and `creep`, a lower one, which takes no way that comes nearer than it must
        self.k, self.around, self.sees = 0, [], []        # the tick; what is around the chair, the one list of it: [Shape]; what the sensors have of the ground, their part of it
        self.fix, self.lost = SURE, False  # how well it knows its place; it did not at some time since the driving began: it stands, and a person takes over
        self.refused = None                # what the last check had against this tick's command (guard.Refusal)
        self.margins, self.folk = margin.Margins(), None     # the room beside it as words, the people as read this tick
        self.due, self.near_me = set(), {}  # the (side, kind) of a road or thing that was critical, until the chair has stood and the driving ended; {who was: sides}, until they have gone
        self.away = None
        self.age = 0                       # ticks since the last command
        self.ground = ground.Ground(h)
        self.aim = self._aim(0.0)
        self.w = 0.0                       # rad/s, as the base says
        self.turned = 0
        self.tight = False                 # told to go, it finds no movement clear of the road, people or no people
        self.stick = None                  # a person's way: [(x, y)], from where they took the chair

    def _aim(self, axle):
        """Metres before other ground the chair aims to stand: what it keeps, and what a corner swings out by when it turns away on the spot."""
        front, side = self.ground.length / 2 + axle, self.ground.width / 2
        return ground.KEEP + math.hypot(front, side) - front + 0.01

    def neighbours(self, c):
        return [n for n in self.h.neighbours(c) if n not in self.avoid]

    def beside(self, st):
        """… or nearer to the axis, where the half is too narrow to turn in."""
        return min(super().beside(st), max(0.0, st["width"] / 2 - self.ground.passes()))

    def there(self, goal):
        """It is in GOAL's cell, or within half a cell of where it can stand for it: with its room to other ground, that place may lie at the cell's border. A goal on
        ground it may not enter is reached only in its cell, by a person."""
        return self.cell() == goal or goal in self.h.m.load()["cells"] and not self.ground.stops(goal) and \
            math.dist((self.x, self.y), self.ground.inside(*self.h.xy(goal))) <= self.ground.cell / 2

    def places(self, route):
        """The centres of ROUTE's cells, moved off all other ground: where the way goes straight on, as far as the chair needs to drive by; where
        it turns or ends, as far as it needs to turn on the spot."""
        at, need = [self.h.xy(c) for c in route], [self.ground.turns()] * len(route)
        for i in range(len(at) - 1):
            a, b, c = at[max(0, i - 1)], at[i], at[i + 1]
            if i == 0 or abs((b[0] - a[0]) * (c[1] - b[1]) - (b[1] - a[1]) * (c[0] - b[0])) < 1e-9:
                need[i] = self.ground.passes()
        for i in range(len(at) - 2, -1, -1):                   # to its end it moves in over some metres: turned in sharply its rear swings out
            if need[i] == self.ground.turns():
                break
            need[i] = max(need[i], need[i + 1] - MOVE_IN * math.dist(at[i], at[i + 1]))
        return [self.ground.inside(*p, n) for p, n in zip(at, need)]

    def _bent(self, out):
        """The line through OUT, by a corner's outer side where straight on would cut it."""
        way = out[:1]
        for a, b in zip(out, out[1:]):
            if min(abs(b[0] - a[0]), abs(b[1] - a[1])) > 0.01 and not self.ground.straight(a, b):
                way += [p for p in ((a[0], b[1]), (b[0], a[1])) if self.ground.straight(a, p) and self.ground.straight(p, b)][:1]
            way.append(b)
        return way

    def points(self, route):
        """The route's cell centres, moved where the chair needs it to turn with its whole outline on known ground: off the edge of what the
        map knows, and around a corner whose inside is no ground for walking rather than across it."""
        way = self._bent(self.places(route[:2 + AHEAD])[:1 + AHEAD])
        if len(way) > 1:                                       # from where it is on that line: a place moved out of its cell is passed before its cell is reached
            s, _ = local.project(way, self.x, self.y)
            ss = local._along(way)
            if s > 1e-6:
                way = [local._point(way, ss, s)[:2]] + [p for p, at in zip(way, ss) if at > s + 1e-6]
        return way

    def onward(self, pts):
        """… it is as good as at the first of them, and the way straight to the next is free: to a place 2 mm beside it, it would turn across."""
        return pts[1:] if len(pts) > 1 and math.dist(pts[0], (self.x, self.y)) < self.ground.length / 2 and self.ground.straight((self.x, self.y), pts[1]) else pts

    def interpret(self, command, arg=None, to_line=False):
        """COMMAND, a fired rule's name (a world.in verb or its `verb_...`): go and accel = on along the route; keep = on, no faster than
        now, so a chair that stands stays, as on the road (restrict.wanted: 0); yield with TO_LINE = the same, for the route ends before the line;
        inch = on at the slow limit; slow = that limit on whatever else is told, and no word to go, and creep the lower one; wait, brake, stop_lat and yield = cancel and hold; detour(Z) = keep out of zone Z and replan;
        drive_away(S) = one short move into sector S, then hold."""
        verb = command.split("_")[0]
        if verb in ("slow", "creep"):
            self.slowed, self.creeping = True, self.creeping or verb == "creep"
            return
        self.age = 0
        if verb in ("go", "accel"):
            self.mode = "go"
        elif verb == "keep" or verb == "yield" and to_line:
            self.mode, self.pace = "hold" if self.stands() else "keep", self.v
        elif verb == "inch":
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

    def _cap(self, slow):
        cap = {"slow": slow, "keep": min(self.pace, self.speed)}.get(self.mode, self.speed)
        return min(cap, CREEP, self.speed / 6) if self.creeping else min(cap, slow) if self.slowed else cap

    # ── the room beside it ──
    def look(self, route, goal, k):
        """The words of tick K of how much room there is (world/margin.py), {atom: 1}: over the way it needs to stop, and, on its way to GOAL, over
        the way it is about to go, as far as it goes before a slower pace would take hold."""
        self.k, self.folk, grid = k, self._people(), self.terrain(k)
        known = grid is not None and grid.get("epoch", self.fix.epoch) == self.fix.epoch        # gathered around another place than the one it has now: nothing
        self.sees = margin.from_terrain(grid, (self.x, self.y, self.heading or 0.0), edges=False) if known else []
        self.sees += margin.from_kerbs(self.kerbs(k))
        self._meet(self.folk)
        dt = self.h.scene.dt
        near = [s.until(dt) for s in self.around]
        stop, top = self._stop_way(), min(self.speed, self.v + assumed.BRAKE * dt)
        way = self._first(self._way(route), top * (2 * dt + assumed.DELAY) + top * top / (2 * assumed.BRAKE)) if goal is not None and not self.there(goal) else []
        here = margin.gaps(stop, self.ground.outline, near)
        self.margins.read(margin.gaps(list(stop) + way, self.ground.outline, near), here)
        self._remember(near, stop, goal is not None)
        return self.margins.facts()

    def _remember(self, near, stop, on):
        """The word critical once said is said on, for as long as the chair drives itself: braking makes its way shorter, and the reason would be gone
        before it stands and says it. Somebody has gone when they are as far off as ok."""
        words = self.margins.words
        if not on:
            self.due, self.near_me = set(), {}
            return
        self.due |= {key for key, word in words.items() if word == "critical" and key[1] != "person"}
        folk = {}
        for s in near:
            if s.kind == "person":
                folk[s.name] = min([folk.get(s.name, math.inf)] + [apart(self.ground.outline(*p), s.points) - s.off for p in stop])
        ok, bad = margin.TABLE["person"][0] + margin.HOLD, margin.TABLE["person"][2] + margin.HOLD
        self.near_me = {n: sides for n, sides in self.near_me.items() if folk.get(n, math.inf) < ok}
        now = {side for side in margin.SIDES if words[side, "person"] == "critical"}
        for n, d in folk.items():
            if now and d < bad:
                self.near_me[n] = self.near_me.get(n, set()) | now
        for key in self.due | {(side, "person") for sides in self.near_me.values() for side in sides}:
            words[key] = "critical"

    def find(self, k, on):
        """How well it knows its place at tick K. ON: it drives itself, and a place once lost stays lost to the end of that. A state nobody knows is lost."""
        self.fix = self.place_known(k)
        if self.fix.state not in ("good", "weak") or not 0.0 <= self.fix.bound < math.inf:
            self.fix = self.fix._replace(state="lost", bound=0.0)
        self.lost = self.fix.state == "lost" or on and self.lost

    def place_known(self, k):
        """The cell mover knows it (world/base.py `fix`)."""
        return SURE

    def terrain(self, k):
        """What the height grid has of the ground around the chair: the cell mover has no sensor."""
        return None

    def kerbs(self, k):
        """The kerbs that something sees, with a height or without (world/base.py): the cell mover has no sensor."""
        return []

    def things(self):
        """The bodies that stand there now and are nobody: [corners]."""
        return [body(b["x"], b["y"], b["heading"], b["length"], b["width"]) for b in self.h.scene.states[self.k]["bodies"].values() if b.get("static")]

    def _meet(self, people):
        """What is around the chair now: the roads of the map, things, what the height grid sees, PEOPLE and vehicles, these with the way they go. Each may
        be nearer by what its own edge may be off and by what the chair's own place may be."""
        self.some = [passing.Passer(q.name, q.x, q.y, q.heading or 0.0, q.speed, *q.half) for q in people if q.seen]
        self.around = self.ground.bad + [Shape("object", s, margin.UNSURE, "thing") for s in self.things()] + self.sees + \
            [Shape("person", p.body(), margin.UNSURE, p.name, (p.speed * p.u[0], p.speed * p.u[1])) for p in self.some] + \
            [Shape("vehicle", body(x, y, h, long, WIDE), margin.UNSURE, n, (v * math.cos(h), v * math.sin(h))) for n, x, y, h, v, long in self.h.vehicles()]
        if self.fix.bound:
            self.around = [Shape(s.kind, s.points, s.off + self.fix.bound, s.name, s.v) for s in self.around]
            for p in self.some:
                p.half += self.fix.bound
    def _against(self, way, kinds=None, names=None, more=None):
        """What the last check has against this WAY. KINDS, NAMES: only these kinds, only these people, for the search with some of them away; as a command
        it is asked with none of the two. MORE: metres to a road that a plan keeps besides what the edge may be off; under 0: less."""
        if self.lost:
            return guard.Refusal("pose", "lost", 0.0)
        around = [s for s in self.around if (kinds is None or s.kind in kinds) and (names is None or s.kind != "person" or s.name in names or s.name == "grid")]
        coming = [p for p in self._comers() if names is None or p.name in names] if kinds is None else []
        return guard.refuses(way, self.ground.outline, around, coming, more)

    def _comers(self):
        return []

    @staticmethod
    def _first(poses, metres):
        out = poses[:1]
        for p, q in zip(poses, poses[1:]):
            metres -= math.dist(p[:2], q[:2])
            if metres < 0.0:
                break
            out.append(q)
        return out

    def _stop_way(self):
        return [(self.x, self.y, self.heading or 0.0)]

    def _way(self, route):
        """The poses of its next steps, were it told to go: it takes them, and goes back."""
        was, out = (self.x, self.y, self.heading, self.v), [(self.x, self.y, self.heading or 0.0)]
        for _ in range(4):
            if not self.move("go", route, None, self.speed):
                break
            x, y, h = out[-1]
            n = max(1, math.ceil(math.dist((x, y), (self.x, self.y)) / 0.1))
            out += [(x + (self.x - x) * i / n, y + (self.y - y) * i / n, self.heading) for i in range(n + 1)]
        self.x, self.y, self.heading, self.v = was
        return swept.between(out)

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

    def by_person(self, path, v):
        """One tick of a person driving along PATH at V: no plan, no rule, no gate. → it moved."""
        at = (self.x, self.y)
        if self.stick is None or self.stick[1:] != path:
            self.stick = [at] + path
        ss = local._along(self.stick)
        s, _ = local.project(self.stick, *at)
        self.mode, self.age, self.away = "hold", 0, None
        return self._stick([at] + [p for p, q in zip(self.stick, ss) if q > s + 1e-6], v)

    def _stick(self, path, v):
        left = v * self.h.scene.dt
        for px, py in path[1:]:
            d = math.hypot(px - self.x, py - self.y)
            u = min(d, left)
            if u > 1e-9:
                self.heading = math.atan2(py - self.y, px - self.x)
                self.x, self.y, left = self.x + (px - self.x) * u / d, self.y + (py - self.y) * u / d, left - u
        self.v = v - left / self.h.scene.dt
        return self.v > 0.0

    def stands(self):
        return self.v <= STANDS and abs(self.w) <= STANDS

    def room_away(self, sector):
        """The one short move into SECTOR may be made, the turn to it included."""
        h, step = sector * 2 * math.pi / standin.SECTORS, self.speed * self.h.scene.dt
        return self._goes([(self.x, self.y, self.heading or 0.0), (self.x + step * math.cos(h), self.y + step * math.sin(h), h)]) is None

    def _goes(self, poses):
        """What the last check has against going through POSES in this tick. This mover takes no time to stop, so it keeps what a plan keeps."""
        way = swept.between(poses)
        return self._against(swept.Way(way, [0.0] + [self.h.scene.dt] * (len(way) - 1)), more=EDGE)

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
            out[-1].half = (mixed.BODY["bicycle"][1] / 2, mixed.BODY["bicycle"][0] / 2) if cyclist else (mixed.MixedMap.RADIUS["pedestrian"],) * 2
        return out

    def send(self, cmd, route, r, pace=None):
        """The last word on every move, whatever rule, line or keep asked for it (world/guard.py): it is made, or the chair stands."""
        was = self.x, self.y, self.heading
        moved = self.move(cmd, route, r, pace)
        self.refused = self._goes([(was[0], was[1], was[2] or 0.0)] + self.went) if moved else None
        if self.refused:
            (self.x, self.y, self.heading), self.v = was, 0.0
        return moved and not self.refused

    def advance(self, route, r):
        """One tick of the motion under the last command, as far as `send` lets it. → it moved."""
        if self.folk is None:
            self._meet(self._people())
        self.folk = None
        if self.away is not None:
            sector, self.away = self.away, None
            return self.send("away", route, {"fold": {"drive_away_sector": sector}}, self._cap(SLOW))
        if self.age > DEAD_MAN:
            self.mode = "hold"
        self.age += 1
        if self.mode == "hold":
            return self.send("stop", route, r)
        self.tight = not any(self.send("go", route, r, self._cap(SLOW) * part / 8) for part in range(8, 0, -1))
        return not self.tight


class Planned(Mover):
    """The semantic local planner under the same one function (docs/MOTION.md §2): `interpret` is Mover's, and the commands are
    constraints on the search: the mode, the speed cap, the cells kept out of. `advance` plans each tick and hands the path to
    the BASE, and keeps what the plan says of the people: gives way to, blocked by."""

    def __init__(self, h, base):
        super().__init__(h)
        self.base = base
        self.plan, self.free = None, None
        self.giving, self.blocking = [], []
        self.coming = []                       # who comes along its way this tick (world/passing.py)
        self.snug = None                       # m: the most room over the least there may be that it has had since it creeps
        self.round, self.turned = 0.0, 0       # the last turn on the spot, rad, and how often one went back on the one before it, since it last drove on
        self.stayed = 0                        # ticks it has stood for one who came and stopped
        self.stopped_for = 0                   # ticks told to go and not moving, with a track to name
        self.floor = False
        self.asked, self.asked_at = None, None # the last global path asked for: (goal, cells kept out of), the tick
        self.gpath = None                      # the global path in force this tick (a replay's, from the log)
        self.ticks = 0
        self.still_m = min(STILL_M, self.speed * h.scene.dt / 10)
        self.accel = min(float(h.scene.header.get("accel", local.ACCEL)), host.BRAKE * h.scene.dt / self.speed)     # no plan brakes harder than the chair
        self.aim = self._aim(base.axle)
        self.swing = math.hypot(self.ground.length / 2 + base.axle, self.ground.width / 2)       # m from what it turns about to its farthest corner
        base.bind(h.truth)
        h.truth = base.people
        self._sync()

    def _sync(self):
        p = self.base.pose()
        self.x, self.y, self.heading, self.v = p["x"], p["y"], p["heading"], p["v"]
        self.w = p.get("w", 0.0)

    def _allowed(self, route):
        """The cells the plan may use: the leg's zones, no cell the detour keeps out of."""
        zones = {self.h.zone_of(c) for c in route}
        cells = {c for c, (_, _, z) in self.h.m.load()["cells"].items() if z in zones and c not in self.avoid}
        cell = self.h.scene.header["cell"]
        ij = {tuple(int(v) for v in c[1:].split("_")) for c in cells | set(route)}   # the way out of a cell a detour closed
        return (lambda x, y: (int(math.floor(x / cell)), int(math.floor(y / cell))) in ij)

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
        return (-sign * self.beside(st) - across) * sign

    def _line(self, route, cut, allowed):
        """The line the plan prefers: Nav2's global path where it stays inside the allowed cells, cut where it leaves them (it knows
        the mask, not where the leg ends or a detour); else the semantic route's cell centres. The path is asked for off the tick
        (a planner can take seconds, MOTION §7.6): the line is the last answer, and a tick never waits for one."""
        cells = self._bent(self.places(cut)) if len(cut) > 1 else []
        if cells:                                              # a cell back: a chair short of its cell's centre is not yet there
            (x0, y0), (x1, y1) = cells[:2]
            cells.insert(0, (2 * x0 - x1, 2 * y0 - y1))
            (x0, y0), (x1, y1), way = cells[-2], cells[-1], math.dist(*cells[-2:])
            more = self.ground.turns() - self.ground.length / 2 - self.aim          # it turns about its axle, and needs less before it than about its middle
            if way > 1e-9 and more > 1e-9 and math.dist(cells[-1], self.h.xy(cut[-1])) > 1e-9:
                cells[-1] = x1 + (x1 - x0) / way * more, y1 + (y1 - y0) / way * more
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
        line = [self.ground.inside(*self.h.xy(cut[0]))]
        for c in cut[1:]:
            (x0, y0), (x1, y1) = line[-1], self.ground.inside(*self.h.xy(c))
            if abs(x1 - x0) > 1e-9 and abs(y1 - y0) > 1e-9:
                a, b = allowed(x1, y0), allowed(x0, y1)
                if a != b:
                    line.append((x1, y0) if a else (x0, y1))
            line.append((x1, y1))
        return line

    def _stop_way(self):
        return self.base.foresee("hold")[0][0]

    def _way(self, route):
        """As the base foresees it, along the plan it would choose at its own speed, or turning to it; none: it stands for who comes, or cannot go."""
        self._meet(self.folk)
        here = self.x, self.y, self.heading or 0.0
        if len(route) < 2 or passing.waits(self.coming, self.ground.outline(*here)):
            return []
        self.base.limit(None)
        self.snug = self.snug if "too_close" in self.margins.words.values() else None
        cut, allowed = route, self._allowed(route)
        line = self._line(route, cut, allowed)
        if len(line) < 2:
            return []
        prefer = self._prefer(line)
        plan = self._sure(line, allowed, self.speed, self.folk, prefer)
        if plan is not None:
            return self.base.foresee("follow", plan.path, max(plan.speeds), plan.first)[0][1]
        best = self._search(line, allowed, self.speed, [], prefer)
        turn = self._round(best) if best else None
        return self.base.foresee("turn", turn)[0][1] if turn is not None else []

    def terrain(self, k):
        return self.base.terrain(k)

    def place_known(self, k):
        return self.base.fix(k)

    def kerbs(self, k):
        return self.base.kerbs(k)

    def room_away(self, sector):
        return self._clear("away", sector, self.speed * self.h.scene.dt)

    def _refusal(self, what, *args, names=None, more=None):
        """What the last check has against telling the base this now: under it for a tick, with the command before it until the delay is over, and a stop after."""
        return self._against(self.base.foresee(what, *args)[0][0], names=names, more=more)

    def _comers(self):
        return self.coming

    def _meet(self, people):
        """… and those of them who come along the chair's way or along the way it faces."""
        super()._meet(people)
        h = self.heading or 0.0
        face = math.cos(h), math.sin(h)
        self.coming = passing.coming(self.some, self.ground.outline(self.x, self.y, h), (self.v * face[0], self.v * face[1]), (self.way, face), self.coming)

    def _clear(self, what, *args):
        """It is worth beginning: it stays where the word is not critical, to its own end; and should the chair brake with half of what is stated, it
        stays off the road all the same."""
        stated, weak = self.base.foresee(what, *args)
        return not any(self._against(p, ("road",), more=EDGE if i == 0 or what == "turn" else EDGE - TRACK) for i, p in enumerate(stated)) \
            and not any(self._against(p, ("road",), more=-margin.UNSURE) for p in weak)

    def _way_clear(self, plan, names=None):
        return not self._refusal("follow", plan.path, plan.speeds[0], plan.first, names=names, more=EDGE) and self._clear("follow", plan.path, max(plan.speeds), plan.first)

    def send(self, what, *args):
        """The last word on every command, whatever rule, plan or keep it comes from: the base is told it, or to hold."""
        self.refused = self._refusal(what, *args) if what != "hold" else None
        if self.refused:
            what, args = "hold", ()
        getattr(self.base, what)(*args)

    def _sure(self, line, allowed, cap, people, prefer):
        """The best plan whose whole movement is clear of the road, or None."""
        left = list(local.OFFSETS)
        while left:
            plan = self._search(line, allowed, cap, people, prefer, left)
            if plan is None or self._way_clear(plan, {q.name for q in people}):
                return plan
            left.remove(plan.offset)
        return None

    def _round(self, plan):
        """Rad to turn on the spot to PLAN's direction, the way round that is clear of the road, the shorter first; None: neither is."""
        to = next((p for p in plan.path[1:] if math.hypot(p[0] - self.x, p[1] - self.y) > 0.05), None)
        if to is None or self.heading is None or not self.stands():
            return None
        by = swept.wrap(math.atan2(to[1] - self.y, to[0] - self.x) - self.heading)
        return next((b for b in (by, by - math.copysign(2 * math.pi, by)) if abs(by) > 0.05 and self._clear("turn", b) and self._keeps(b)), None)

    def _keeps(self, by):
        """Creeping, it takes no turn that comes nearer to the road: by a swing of its corner of a few centimetres at the most."""
        return self.snug is None or not self._against(self.base.foresee("turn", by)[0][1], ("road",), more=local.FLOOR["road"] + self.snug - TRACK)

    def _search(self, line, allowed, cap, people, prefer, offsets=local.OFFSETS):
        """The search begins where the chair is, and as fast as it is, when the command takes effect."""
        (x, y, v), names = self.base.coming(), {q.name for q in people}
        come = [p for p in self.coming if p.name in names]
        near, now = self._still(names), self.ground.outline(self.x, self.y, self.heading or 0.0)
        return local.search(x, y, v, line, allowed, cap, self.speed, self.h.scene.dt, people, prefer, self.accel,
                            lambda x, y, h: self._room_beside(x, y, h, come, near, now), self.snug, offsets)

    def _still(self, names):
        """What stands around it and is not on the map: things, the grid's, and those of NAMES who stand. Who walks, the search has in its own way."""
        going = {p.name for p in self.some if p.speed >= passing.WALKS} | {p.name for p in self.coming}
        return [s for s in self.around if s.name != "map" and s.kind in margin.TABLE and (s.kind != "person" or s.name == "grid" or s.name in names and s.name not in going)]

    def _room_beside(self, x, y, h, come, near, now):
        """(metres over the least it may have, the price of a metre of way) at a place of a plan; None where it cannot be."""
        off = margin.UNSURE + self.fix.bound
        r = self.ground.room(x, y, h, most=1.0 + self.fix.bound) - off
        if r < -off:
            return None
        spare, price = r - local.FLOOR["road"], local.PRICE[margin.band("road", r)]
        if come or near:
            at = self.ground.outline(x, y, h)
            if come and passing.against(come, [now, at]):
                return None
            lo_x, lo_y, hi_x, hi_y = min(p[0] for p in at) - 1.0, min(p[1] for p in at) - 1.0, max(p[0] for p in at) + 1.0, max(p[1] for p in at) + 1.0
            for s in near:
                if s.box[0] - s.off > hi_x or s.box[2] + s.off < lo_x or s.box[1] - s.off > hi_y or s.box[3] + s.off < lo_y:
                    continue
                d = apart(at, s.points)
                if d <= 0.0:
                    return None
                spare, price = min(spare, d - s.off - local.FLOOR[s.kind]), max(price, local.PRICE[margin.band(s.kind, d - s.off)])
        return spare, price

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

    def _stick(self, path, v):
        before = self.x, self.y, self.heading
        self.plan = self.free = None
        self.giving, self.blocking, self.stopped_for = [], [], 0
        if len(path) > 1:
            self.base.follow(path, v, v * self.h.scene.dt)
        else:
            self.base.hold()
        return self._settled(before, False)

    def advance(self, route, r):
        """One tick of the motion under the last command: the search, the base, the readings. → it moved."""
        self.route_now = route
        before = (self.x, self.y, self.heading)
        self.free = None
        self.giving, self.blocking = [], []
        self.plan = None
        people, self.folk, self.refused = self.folk if self.folk is not None else self._people(), None, None
        self._meet(people)
        spare = self._room_beside(self.x, self.y, self.heading or 0.0, [], self._still({q.name for q in people}), None) if self.creeping else None
        self.snug = max(spare[0], self.snug if self.snug is not None else spare[0]) if spare else None
        self.base.limit(self._cap(min(SLOW, self.speed / 2)) / self.swing if self.slowed else None)
        if self.away is not None:
            sector, self.away = self.away, None
            self.send("away", sector, self._cap(min(SLOW, self.speed / 2)) * self.h.scene.dt)
            return self._settled(before, False)
        if self.age > DEAD_MAN:
            self.mode = "hold"
        self.age += 1
        cut, allowed = route, self._allowed(route)
        line = self._line(route, cut, allowed)
        self.ticks += 1
        wait = passing.waits(self.coming, self.ground.outline(self.x, self.y, self.heading or 0.0))
        if wait:                                               # they have no room beside it: it stands until they are by
            self.send("hold")
            self.giving, self.stopped_for = [wait.name], 0
            self.stayed = self.stayed + 1 if wait.speed < passing.WALKS else 0
            if self.stayed >= BLOCKED_BY:
                self.blocking = [wait.name]
            return self._settled(before, False)
        self.stayed = 0
        cap = self._cap(min(SLOW, self.speed / 2))
        prefer = self._prefer(line) if len(line) > 1 else 0.0
        if self.gpath is None and len(cut) > 1 and self.mode != "hold":
            empty = self._search(line, allowed, cap, [], prefer)
            if empty is None or empty.distance < self.still_m:
                line = self._round_corners(cut, allowed)
        if self.mode == "hold" or len(line) < 2:
            self.send("hold")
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
        plan = self._sure(line, allowed, cap, people, prefer)
        free = self._sure(line, allowed, cap, [], prefer) if plan is None or people else plan
        turn = None
        if free is None:                                       # no way on is clear: perhaps after a turn
            best = self._search(line, allowed, cap, [], prefer)
            turn = self._round(best) if best else None
            if turn is not None:
                self.turned += self.round * turn < 0.0
                self.round = turn
                turn = turn if self.turned < TURNS else None       # to and fro, and no way on: there is no room, and it says so
        elif plan is not None and plan.first >= self.still_m:
            self.round, self.turned = 0.0, 0
        self.plan, self.free = plan, free
        self.tight = turn is None and (free is None or free.distance < self.still_m)
        who = self._attribute(plan, free, line, allowed, cap, people, prefer) if free is not None else None
        if plan is None and free is not None and who is None:  # the search finds a way past them, and the last check does not
            why = self._refusal("follow", free.path, free.speeds[0], free.first)
            who = why.name if why and why.kind == "person" and why.name != "grid" else None
        if turn is not None:
            self.send("turn", turn)
        elif plan is None:
            self.send("hold")
        else:
            self.send("follow", plan.path, plan.speeds[0], plan.first)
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

    def __init__(self, scene, workdir=None, levels=host.LEVELS, base=None):
        ground.readable(scene.net)             # before anything is made of it
        self.scene = scene
        self.h = host.Host(scene, workdir, levels=levels)
        self.m = Planned(self.h, base) if base else Mover(self.h)
        self.log = []                          # the run's log under a base: what a replay checks
        self.dests = dests(scene)
        self.k = -1
        self.goal = None
        self.begun, self.ended = -1, -1        # the ticks of the last start taken and of the last end: it drives itself only after a newer start
        self.ground = self.m.ground
        self.full = []                         # the whole route; `route` is the leg: as far as the chair drives itself
        self.waiting = None                    # the tick the bounded wait began (a group, a blocker, a walker held)
        self.held = set()                      # the walkers close, held until they have gone (way_held)
        self.passed = set()                    # … and those a detour went around, until they have gone
        self.detours = []
        self.moved = False
        self.still = 0                         # ticks told to go and not moving
        self.crossed = -1                      # the last tick a crossing's traffic held it
        self.facts = {}
        self.line = None                       # metres to the next car lane on the way, None: none

    # ── the world's clock ──
    def over(self):
        return self.k >= self.scene.header["ticks"] - 1

    def read(self):
        """Read tick k + 1 under the last move."""
        self.k += 1
        self.ground.refresh()
        self.person = "person_drives" in self.scene.ticks[self.k]
        if self.person:
            self._end()                                    # a person has the chair: the leg is over
        else:
            self.m.stick = None
        self.m.find(self.k, self.goal is not None)
        self.full = self.m.route(self.goal)
        route = self._leg(self.full)
        if self.m.heading is None and len(route) > 1:
            x, y = self.m.points(route)[-1] if len(route) == 2 else self.m.points(route)[1]
            self.m.heading = math.atan2(y - self.m.y, x - self.m.x)
        chair = {"x": self.m.x, "y": self.m.y, "heading": self.m.heading or 0.0, "v": self.m.v}
        self.r = self.h.step(self.k, chair, route, self.m.band(route))
        self.route, self.pose = route, self.m.pose()
        self.words = {} if self.person else self.m.look(route, self.goal, self.k)
        self.facts = self._bind(route)

    def _end(self):
        """The self-driving is over, for good: only a start of a later tick begins it again."""
        self.goal, self.ended = None, self.k

    def _leg(self, route):
        """ROUTE as far as it is ground for walking and no step is too high: what the chair drives by itself. The rest is a person's."""
        n = next((i for i, c in enumerate(route) if self.ground.stops(c) or i and self.ground.stepped(route[i - 1], c)), len(route))
        return route[:max(1, n)]

    def _over(self):
        """The outline itself is on a road now."""
        return self.ground.off(self.m.x, self.m.y, self.m.heading or 0.0)

    def _leg_end(self):
        """Why the self-driving ends here, or None. Said only of a chair that stands: one that finds the road late brakes first."""
        if self.goal is None or not self.m.stands() or self.m.there(self.goal):
            return None
        if self.m.lost:
            return "lost"
        if self._over():
            return "over_edge"
        if self.full[-1:] != [self.goal]:
            return "unknown"                               # no way there over known ground
        tight = self.m.tight and self.still >= STILL
        if len(self.full) == len(self.route):
            return "no_room" if tight else None
        nxt = self.full[len(self.route)]
        ij = tuple(int(v) for v in nxt[1:].split("_"))
        if self.crossed == self.k - 1 and self.ground.stops(nxt) == "crossing":
            return "crossing"                              # it stands for the traffic there: it says so, and a person decides; that the cars go starts nothing
        gap = self.ground.gap(self.m.x, self.m.y, self.m.heading or 0.0, ij)
        stuck = self.still >= STILL and not any(self.m.causes())
        if gap <= self.m.aim + END_GAP or stuck and gap <= END_NEAR:
            return self.ground.stops(nxt) or "road"          # a step, an edge like the road's
        return "no_room" if tight else None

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

    def _along(self, route, person):
        """Metres PERSON is ahead along the ROUTE: a chair backing away still has the walker it backs from in front of it."""
        if len(route) < 2:
            return person[3]
        at = self.h.m.load()["pos"][person[0]]
        return (at["x"] - self.m.x) * self.m.way[0] + (at["y"] - self.m.y) * self.m.way[1]

    def _start(self, end=None):
        """Whether a person's start would be taken here, and why not. END: why the self-driving ends in this very tick."""
        why = "person" if self.person else "lost" if self.m.lost else "over_edge" if self._over() else "near" if self._too_near() else end
        return "no_start(%s)" % why if why else "may_start"

    def _too_near(self):
        """To a road or a thing: the driving ends, and no start is taken. Someone that near is waited for."""
        return any("margin(%s,%s,critical)" % (s, k) in self.words for s in margin.SIDES for k in ("road", "object"))

    def _none_about(self, roles):
        """A role nobody fills says so and nothing else, as on the road (road_facts): no class and no safety fact of nobody."""
        return {"role_empty(%s)" % r: 1 for r in roles}

    def _zone(self):
        """The planner's zone: the car lane the way to the goal crosses next, though the chair will not enter it, or the one a scene's harness
        states in this tick (S10). `line`: metres to it, None for the harness's."""
        said = next((args for p, args in map(parse, self.scene.ticks[self.k]) if p == "inject_zone"), None)
        out, self.line = (zone_ahead(*said), None) if said else self.h.next_zone({"x": self.m.x, "y": self.m.y, "v": self.m.v}, self.full)
        return out

    def _out_of_it(self):
        """The readings while a person drives: nothing to respond to and no beat to command on, so every member gives the controls
        back and says nothing. What the world model sees is still in the record (`r`)."""
        self.held, self.passed, self.waiting, self.still = set(), set(), None, 0
        self.zones = {"here": self.pose["zone"], "ahead": None}
        return {**self._none_about(OBJ_ROLES), **{a: 1 for a in (
            "person_drives", self._start(), "resp_lon(none)", "resp_unst(none)", "walker_gone", "path_open", "way_free")}}

    def _bind(self, route):
        if self.person:
            return self._out_of_it()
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
        out.update(self._none_about([r for r in OBJ_ROLES if r not in bound]))
        # the planner's, as the road's host states them; the band under the target is the chair's, and at no speed does a standing chair have it
        out["below_target" if self.m.v < self.m.speed - min(0.1, self.m.speed / 10) else "above_target" if self.m.v > self.m.speed + 0.5 else "at_target"] = 1
        out.update({"settled(left)": 1, "settled(right)": 1, **self.r["gap"], **self._zone()})
        if self.goal is not None and self.m.there(self.goal):
            out["at_dest"] = 1
        people = self._people()
        roles = {t: r for r, t in self.r["binding"].items()}
        clear = {t for t, r in roles.items() if "cyclist_gap(%s,clear)" % r in src}      # over 1 m off: nothing (§14.1)
        near = [p for p in people if p[0] not in clear and p[4] <= NEAR_LATERAL and
                ((0 <= p[3] <= NEAR_AHEAD and p[1] != "low") or abs(p[3]) <= NEAR_BESIDE)]
        narrow = "path_width(%s,narrow)" % here in self.h.zone_facts
        if near:
            out["slow_for(person)"] = 1
        if narrow:
            out["slow_for(narrow)"] = 1
        close = [p for p in people if p[2] != "bicycle" and p[1] == "high" and 0 <= p[3] <= WALKER_CLOSE]
        stays = {p[0] for p in people if p[1] != "low" and 0 <= self._along(route, p) <= WALKER_GONE}
        self.passed &= stays
        self.held = {p[0] for p in close if p[0] not in self.passed} | (self.held & stays)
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
        end = None if self._too_near() else self._leg_end()     # one reason a tick
        out[self._start(end)] = 1
        out.update(self.words)
        if self.m.stands():
            out["stands"] = 1
        if end:
            out["leg_end(%s)" % end] = 1
        if here:                                          # the mover's readings, keyed (MOTION §2)
            if self.goal is not None and self.m.there(self.goal):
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
        beside = set(self.m.near_me)
        out["way_held" if giving or blocking or self.held or beside or group or "blocked(here)" in out else "way_free"] = 1
        self._wait(out, bool(self.held or beside or group or blocking), {t: r for t, r in roles.items() if t in self.held | beside})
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
            if role is None and self.zones["ahead"] is None and z == next((self.h.zone_of(c) for c in self.route if self.h.zone_of(c) != self.zones["here"]), None):
                role, self.zones["ahead"] = "ahead", z           # farther on than `_ahead` looks: it waits for one WALKER_GONE ahead
            if role:
                out["group_in(%s)" % role] = 1
        for role, z in self.zones.items():
            if "group_in(%s)" % role in out and not self._way_round(z):
                del out["group_in(%s)" % role]

    def _way_round(self, zone):
        """Without ZONE there is still a way to the goal, and it does not lead over a road where the present one does not."""
        way = self.m.route(self.goal, without=zone)
        return way[-1:] == [self.goal] and (len(self._leg(way)) == len(way) or len(self.route) < len(self.full))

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
        return to not in self.h.neighbours(self.m.cell()) or self.ground.stops(to) is not None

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
        """The tick's COMMANDS in sequence, (port, arg): `start(dest)`, `reach(dest)`: another place, and `none` for the person's stop,
        `hand_over(why)`, `detour(role)`, `wait_near` and at most one that moves the chair, which `wait_near` takes away whoever gave it. Who drives is settled first and once: an end wins over
        a start wherever it stands in the sequence, and a place never starts the chair. Moves by them and leaves the tick's verdict: → {command, by, rule, moved}; `by` is "restrictor" when it
        overruled, else None; `rule` is None when the mover was told nothing. Call `read` for the next tick."""
        rule, near, self.m.slowed, self.m.creeping = None, False, False, False
        if any(c in (("reach", "none"), ("hand_over", c[1])) for c in commands):
            self._end()
        for name, arg in commands:
            if name == "start":
                if self.ended < self.k and (self.goal is not None or self._start() == "may_start"):
                    self.goal, self.begun = self.dests[arg], self.k
                    self.m.turned = 0
            elif name == "reach":
                if arg != "none" and self.goal is not None:
                    self.goal = self.dests[arg]
            elif name == "hand_over":
                pass
            elif name in ("slow", "creep"):
                self.m.interpret(name)
            elif name == "wait_near":
                near = True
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
        if near and by is None and word not in ("idle", "arrived", "person"):
            word, rule = "wait", "wait_near"
        if self.m.lost and word not in ("idle", "arrived", "person"):
            word, by, why, rule = "hold", "last check", "pose lost", None
        pose = {"x": self.m.x, "y": self.m.y, "heading": self.m.heading, "v": self.m.v, **({"w": self.m.w} if self.m.w else {})}
        self.moved = self._drive(word, rule)
        if isinstance(self.m, Planned):
            plan = self.m.plan.to_dict() if self.m.plan else None
            giving, blocking = self.m.causes()
            self.log.append({"tick": self.k, "pose": pose, "people": self.h.truth(self.k), "commands": [list(c) for c in commands],
                             "facts": sorted(self.facts), "word": word, "told": self.m.mode != "hold", "plan": plan,
                             "free": round(self.m.free.first, 4) if self.m.free else None, "named": sorted(giving + blocking),
                             "floor": self.m.floor, "moved": bool(self.moved)})
            if self.m.refused:
                self.log[-1]["refused"] = list(self.m.refused)
            if self.m.gpath:
                self.log[-1]["gpath"] = self.m.gpath
        if rule in CROSS and by is None and not self.moved:
            self.crossed = self.k
        self.still = self.still + 1 if self.m.mode != "hold" and not self.moved else 0
        told = word is not None and word not in ("arrived", "idle", "person")
        if self.m.refused and by is None:
            word, by, why = "hold", "last check", " ".join(str(v) for v in self.m.refused[:2] if v)
            return {"command": word, "by": by, "rule": why, "moved": bool(self.moved)}
        if self.m.slowed and by is None and (word == "go" or word is None and self.moved):
            word = rule = "creep" if self.m.creeping else "slow"
            told = True
        return {"command": word, "by": by, "rule": why if by else (rule if told else None), "moved": bool(self.moved)}

    def _restrict(self, rule):
        """What the mover is told on RULE, the holder's command: (the word, "restrictor" or None, its reason)."""
        if self.person:
            return "person", None, None
        fold = self.r["fold"]
        if self.begun <= self.ended:
            return "idle", None, None                                 # nobody has started it since it last ended
        target = self.goal
        if target is None or self.m.there(target):
            return ("arrived" if target is not None else "idle"), None, None
        if fold["resp_lon"] != "none" or fold.get("resp_unst") == "brake":       # every response that brakes, as the road's (restrict.bound)
            return "brake", "restrictor", "resp_lon(%s)" % fold["resp_lon"]
        if fold.get("stay"):
            return "wait", "restrictor", "stay"                       # both standing, the other has the way: no start (host.fold_row)
        if self._over():
            return "brake", "restrictor", "over the edge"             # it found the road late: it stands, and does not back up blind
        if rule is None:
            return None, None, None                                  # nobody told it anything new (a hand-over)
        if rule == "drive_away":
            if not self.m.room_away(fold.get("drive_away_sector") or 0):
                return "wait", "restrictor", "no room to drive away"
            return "away", None, None
        word = "keep" if self._to_line(rule) else GO.get(rule)
        if word is None:
            return HOLD[rule], None, None
        return word, None, None

    def _to_line(self, rule):
        """The road's yield is on to the line at no more than this speed (restrict.wanted with its yield_gap). The leg ends before that line."""
        return rule == "yield_zone" and self.line is not None

    def _drive(self, word, rule):
        """The tick's decision through the mover's one function. → it moved."""
        if word == "person":
            drive = self.scene.states[self.k]["driven"]
            return self.m.by_person([tuple(p) for p in drive["path"]], drive["v"])
        if word == "away":
            self.m.interpret("drive_away", self.r["fold"].get("drive_away_sector"))
        elif word in ("brake", "wait", "arrived", "idle") or self.m.lost:
            self.m.interpret("brake_lon" if word != "wait" else "wait")
        elif word is not None:
            self.m.interpret(rule, to_line=self._to_line(rule))
        return self.m.advance(self.route, self.r)
