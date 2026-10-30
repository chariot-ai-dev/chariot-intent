"""chair — the world the IMAGE drives (wc-member step 2; DESIGN §14): one scene, the mixed host's readings bound
to the members' roles each tick, and the faked mover under the members' commands.

- The MOVER is faked (§14.3): the stand-in's route and motion, below the behaviour layer and not a member. It stands for the
  simulator's Nav2 stack and nothing else, and Mover.interpret is the whole boundary: one function that takes the image's own
  commands (docs/MOTION.md §2) and reads them against the route. The mover's readings come back keyed by zone role:
  arrived(Z), blocked(Z), moving(Z).
- The RESTRICTOR (L4) is above that boundary. The fold's brake holds the chair from the tick it is asked, before the
  responder's grant (ρ = 2 ticks, 1 s here), and no command takes it onto a crossing it has not committed to (§13).
- The ROLES (the framework's rule 1; one image over both nets): `here` is the chair's zone, `ahead` the next other zone
  within AHEAD route cells. The members never see a zone's name or a cell.
- A NUMBER stays here: NEAR_AHEAD, NEAR_BEHIND, WALKER_CLOSE, GROUP_NEAR, WAIT and SLOW are this module's parameters, stated
  in the record's header. The levels' thresholds are the host's (world/host.py LEVELS).

One scene tick is one Live tick: the members read and command, then the runner steps this world. So a tick's record is the
pose and readings the members saw, and the commands they gave on them; the chair moves by them at the tick's end."""
import math

from . import host, standin
from .reader import parse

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
GO = {"accel": "go", "keep_limit": "go", "keep_gap": "go", "keep_lead": "go", "keep_cross": "go",
      "go_crossing": "go", "go_to_edge": "go", "go_on_crossing": "go", "slow": "slow", "slow_on_crossing": "slow", "go": "slow"}
HOLD = {"brake_lon": "brake", "brake_follow": "hold", "brake_cross": "hold", "yield_zone": "hold", "yield_walker": "hold", "yield_merge": "hold",
        "wait_crossing": "wait", "wait_group": "wait", "stop_lat_left": "hold", "stop_lat_right": "hold"}
COMMIT = ("commit_signalled", "commit_unsignalled")

RUNS = {}                              # the run's key → its Chair (every member's host of a run shares it)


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

    def advance(self, route, r):
        """One tick of the motion under the last command. → it moved."""
        if self.away is not None:
            sector, self.away = self.away, None
            return self.move("away", route, {"fold": {"drive_away_sector": sector}})
        if self.age > DEAD_MAN:
            self.mode = "hold"
        self.age += 1
        return self.move("stop" if self.mode == "hold" else "go", route, r, SLOW if self.mode == "slow" else None)


class Chair:
    def __init__(self, scene, workdir=None, levels=host.LEVELS):
        self.scene = scene
        self.h = host.Host(scene, workdir, levels=levels)
        self.m = Mover(self.h)
        self.k = -1
        self.closed = False
        self.goal = None
        self.consent = False
        self.committed = False
        self.waiting = None                    # the tick the wait at a group began
        self.vetoed, self.exit, self.stop_due = None, None, False
        self.commands = {}                     # member → (rule, ticks it still lasts)
        self.fired = []
        self.refused = []
        self.detours = []
        self.moved = False
        self.done = None                       # the mover's verdict on the tick just past
        self.rec = []
        self.facts = {}
        self.step()

    # ── the world's clock ──
    def over(self):
        return self.k >= self.scene.header["ticks"] - 1

    def step(self):
        """Move by the last tick's commands, then read tick k + 1."""
        if self.closed:
            return False
        if self.k >= 0:
            self._close()
        if self.over():
            self.closed = True
            return False
        self.k += 1
        self._person()
        route = self.m.route(self.goal)
        if self.m.heading is None:
            self.m.heading = self.m._toward(route[1]) if len(route) > 1 else 0.0
        chair = {"x": self.m.x, "y": self.m.y, "heading": self.m.heading, "v": self.m.v}
        self.r = self.h.step(self.k, chair, route, self.m.band(route))
        self.route, self.pose = route, self.m.pose()
        self.facts = self._bind(route)
        self.fired, self.refused = [], []
        return True

    def _person(self):
        for a in self.scene.ticks[self.k]:
            p, args = parse(a)
            if p == "goal_reach" and self.vetoed is None:
                self.goal = args[0]
            elif p == "veto" and self.vetoed is None:
                self._veto()
            elif p == "consent" and args == ("cross",):
                self.consent = True

    def _veto(self):
        """The person's stop (§14.4): the goal is cancelled at once. A committed crossing completes, to the first cell past
        it; otherwise the chair stops where it is. The director is told by the runner (stop_due)."""
        self.vetoed, self.stop_due = self.k, True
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
            c, s = math.cos(self.m.heading), math.sin(self.m.heading)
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
        if self.consent:
            out["consent(cross)"] = 1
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
        for a in self.scene.ticks[self.k]:
            p, args = parse(a)
            if p == "inject_command" and args[0] == "go":
                out["asked_go(%s)" % args[1]] = 1
        for d in standin.DIRS:
            out[("curb_dir(%s)" if self._curb(d) else "open_dir(%s)") % d] = 1
        if here:                                          # the mover's readings, keyed (MOTION §2)
            if self.goal is not None and self.m.cell() == self.goal:
                out["arrived(here)"] = 1
            elif self.moved:
                out["moving(here)"] = 1
            elif self.m.mode != "hold":
                out["blocked(here)"] = 1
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

    # ── the commands ──
    def command(self, member, rule):
        name, _, rest = rule.partition("[")
        self.fired.append([member, rule])
        if name in COMMIT:
            self.committed = True
        if name == "detour":
            role = dict(kv.split("=", 1) for kv in rest.rstrip("]").split(",") if "=" in kv).get("Z", "here").lower()
            z = self.zones.get(role)
            if z:
                self.m.interpret("detour", z)
                self.detours.append({"tick": self.k, "zone": z, "role": role})
            self.waiting = None
            return
        if name == "refuse_go":
            if any(r["tick"] == self.k for r in self.refused):
                return
            d = dict(kv.split("=", 1) for kv in rest.rstrip("]").split(",") if "=" in kv).get("D", "n").lower()
            to = self._step_to(d)
            z1, z2 = self.h.zone_of(self.m.cell()), (self.h.zone_of(to) if to in self.h.m.load()["cells"] else None)
            reading = "curb(%s,%s)" % (z1, z2) if "curb(%s,%s)" % (z1, z2) in self.h.zone_facts else None
            self.refused.append({"tick": self.k, "command": "go(%s)" % d, "to": to, "zone": z2, "refused": True, "reading": reading,
                                 "by": member})
            return
        if name in GO or name in HOLD or name == "drive_away":
            self.commands[member] = (name, 1)


    def _resolve(self):
        """What the mover is told on the tick's commands: (the command, the deciding member and rule)."""
        fold = self.r["fold"]
        live = {m: c for m, c in self.commands.items() if c[1] > 0}
        here, target = self.m.cell(), self.goal
        if target is None or here == target:
            return ("arrived" if target is not None else "idle"), None, None
        if fold["resp_lon"] == "brake_min" or fold.get("resp_unst") == "brake":
            return "brake", "restrictor", "resp_lon(%s)" % fold["resp_lon"]
        for member in ("responder", "wc", "nav", "planner"):         # the controls' order: the holder's is the one given
            if member in live:
                rule = live[member][0]
                if rule == "drive_away":
                    return "away", member, rule
                word = GO.get(rule)
                if word is None:
                    return HOLD[rule], member, rule
                nxt = self.route[1] if len(self.route) > 1 else None
                if nxt and self.h.kind_of(nxt) == "crossing" and self.h.kind_of(here) != "crossing" and not self.committed:
                    return "wait", "restrictor", "no commit before %s" % self.h.zone_of(nxt)
                return word, member, rule
        return None, None, None                                      # nobody told it anything new (a hand-over)

    def _close(self):
        word, member, rule = self._resolve()
        self.moved = self._drive(word, rule)
        for m in list(self.commands):
            name, life = self.commands[m]
            if life <= 1:
                del self.commands[m]
            else:
                self.commands[m] = (name, life - 1)
        if self.committed and self.h.kind_of(self.m.cell()) not in ("crossing",) and self.pose["zone"] and \
                self.h.m.zone_kind(self.pose["zone"]) == "crossing":
            self.committed, self.consent = False, False
        self.rec.append({"tick": self.k, "chair": self.pose, "command": word or ("go" if self.moved else "stop"), "by": member,
                         "rule": rule,
                         "fired": self.fired, "route": self.route[:standin.BAND_AHEAD + 1], "goal": self.goal,
                         "consent": self.consent, "vetoed": self.vetoed, "exit": self.exit, "refused": self.refused,
                         "detours": list(self.detours), "moved": bool(self.moved), "roles": self.zones, "holder": self.holder(),
                         "read": sorted(a for a in self.facts if not a.startswith(("type(", "safe_", "resp", "settled"))),
                         **self.r})

    def _drive(self, word, rule):
        """The tick's decision through the mover's one function. → it moved."""
        if word == "away":
            self.m.interpret("drive_away", self.r["fold"].get("drive_away_sector"))
        elif word in ("brake", "wait", "arrived", "idle"):
            self.m.interpret("brake_lon" if word != "wait" else "wait")
        elif word is not None:
            self.m.interpret(rule)
        return self.m.advance(self.route, self.r)

    def holder(self):
        """The controls' holder at the tick's end, as the director's session has it (set by the runner)."""
        f = getattr(self, "holder_of", None)
        return f() if f else None
