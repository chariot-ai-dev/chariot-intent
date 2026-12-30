"""chair — the BEHAVIOUR side's view of the world the IMAGE drives (wc-member step 2; wc-motion step 3; DESIGN
§14): the person's atoms, which stay with this process, the members' fired rules turned into the tick's commands, and the
record. Everything else is world/motion.py, reached through Motion.tick and its readings alone (docs/MOTION.md §2, §7).

One scene tick is one Live tick: the members read and command, then the runner steps this world. So a tick's record is the
pose and readings the members saw, and the commands they gave on them; the chair moves by them at the tick's end."""
from . import motion, standin
from .reader import parse

# The scene's words of the person → the ports they enter by: goal_reach(X) → goal_reach(D) and place(D); start → go_on; veto(K) → stop_now.
# go_on and stop_now are the names the road's page takes them by (metis-worlds road/domains/task).
PORTS = tuple(motion.GO) + tuple(motion.HOLD) + ("drive_away", "wait_near", "slow", "creep")


def port_of(rule):
    """The world.in port a fired rule's command crosses on: its name, or the `verb` of a `verb_...` (spec/17 §5.2), else None."""
    return next((p for p in sorted(PORTS, key=len, reverse=True) if rule == p or rule.startswith(p + "_")), None)


RUNS = {}                              # the run's key → its Chair (every member's host of a run shares it)


class Chair:
    def __init__(self, scene, workdir=None, levels=motion.host.LEVELS, base=None, world=None):
        self.scene = scene
        self.world = world or motion.Motion(scene, workdir, levels=levels, base=base)
        self.slot = {c: d for d, c in motion.dests(scene).items()}
        self.asked = None                      # the place the person wants, as last named: a wish, not a start
        self.fresh = True                      # nothing has ended yet, and nobody has driven: the first place named starts the chair
        self.person = {}                       # this tick's atoms of the person's that are readings
        self.h, self.m = self.world.h, self.world.m
        self.closed = False
        self.vetoed, self.stop_due = None, False
        self.commands = {}                     # member → (rule, ticks it still lasts)
        self.sequence = []                     # the tick's commands that are not the holder's: the goal, the hand-over, a detour
        self.said = []                         # this tick's words to the person: [why, …] of a hand-over or a start refused
        self.fired = []
        self.refused = []
        self.rec = []
        self.facts = {}
        self.step()

    @property
    def k(self):
        return self.world.k

    # ── the world's clock ──
    def over(self):
        return self.world.over()

    def step(self):
        """Move by the last tick's commands, then read tick k + 1."""
        if self.closed:
            return False
        if self.k >= 0:
            self._close()
        if self.over():
            self.closed = True
            return False
        self._person(self.k + 1)
        self.world.read()
        self.facts = dict(self.world.facts)
        self._person_facts()
        self.fired, self.refused, self.said, self.capped, self.near = [], [], [], None, None
        return True

    def _person(self, k):
        """The person's words of tick K, each an event of this tick alone: the image takes it or refuses it, and it is gone. The place they
        want is kept apart (`asked`, the reading `place`): naming one does not start the chair, but for the first one, before anything has ended."""
        self.person = {}
        atoms = [parse(a) for a in self.scene.ticks[k]]
        named = next((args[0] for p, args in atoms if p == "goal_reach"), None)
        if named == self.asked:
            named = None                                   # said before: it stands in every later tick
        self.asked = named or self.asked
        stop = next((args[0] for p, args in atoms if p == "veto"), None)
        start = any(p == "start" for p, _ in atoms)
        if self.asked and (start or named and self.fresh):
            self.person["go_on"] = 1
            self.vetoed, self.fresh = None, False
        elif named:
            self.person["goal_reach(%s)" % self.slot[named]] = 1
        if stop:
            self.vetoed, self.stop_due = k, True
            self.person["stop_now"] = 1
        if stop or any(p == "person_drives" for p, _ in atoms):
            self.fresh = False

    def _person_facts(self):
        self.facts.update(self.person)
        if self.asked:
            self.facts["place(%s)" % self.slot[self.asked]] = 1
        if "stop_now" in self.person:                                    # the tick's one word on who drives: a stop wins over a start
            self.facts = {a: n for a, n in self.facts.items() if a != "may_start" and not a.startswith("no_start(")}
            self.facts["no_start(stop)"] = 1
        for a in self.scene.ticks[self.k]:
            p, args = parse(a)
            if p == "inject_command" and args[0] == "go":
                self.facts["asked_go(%s)" % args[1]] = 1

    # ── the commands ──
    def command(self, member, rule):
        name, _, rest = rule.partition("[")
        self.fired.append([member, rule])
        bound = dict(kv.split("=", 1) for kv in rest.rstrip("]").split(",") if "=" in kv)
        if name in ("start", "reach"):
            self.sequence.append((name, bound["D"].lower()))
            return
        if name == "reach_none":
            self.sequence.append(("reach", "none"))
            return
        if name in ("hand_over_road", "hand_over_object"):
            why = "near_%s_%s" % (name[len("hand_over_"):], bound["S"].lower())
            self.sequence.append(("hand_over", why))
            self.said.append(["hand_over", why])
            return
        if name == "hand_over":
            self.sequence.append(("hand_over", bound["C"].lower()))
        if name in ("hand_over", "refuse_start"):
            self.said.append([name, bound["C"].lower()])
            return
        if name == "detour":
            self.sequence.append(("detour", bound.get("Z", "here").lower()))
            return
        if name == "refuse_go":
            if any(r["tick"] == self.k for r in self.refused):
                return
            d = bound.get("D", "n").lower()
            met = self.world.refusal(d)
            self.refused.append({"tick": self.k, "command": "go(%s)" % d, "to": met["to"], "zone": met["zone"], "refused": True,
                                 "reading": met["reading"], "by": member})
            return
        if name == "wait_near":                             # nav's veto on whatever moves the chair, the responder's too
            self.sequence.append((name, None))
            self.near = (name, member)
            return
        if port_of(name) in ("slow", "creep"):              # nav's limits on what the controls' holder says: no command to move, and the lower one counts
            self.sequence.append((port_of(name), None))
            if self.capped is None or port_of(name) == "creep":
                self.capped = (name, member)
            return
        if port_of(name):
            self.commands[member] = (name, 1)

    def _holder_command(self):
        """The command that moves or holds the chair and who gave it, in the controls' order. nav's are all holds, so one given before the
        controls have come to it takes effect at once and can only take a move away."""
        live = {m: c for m, c in self.commands.items() if c[1] > 0}
        for member in ("responder", "nav", "planner"):
            if member in live:
                return live[member][0], member
        return None, None

    def _close(self):
        w = self.world
        rule, member = self._holder_command()
        pose, route, r, zones = w.pose, w.route, w.r, w.zones
        v = w.tick(self.sequence + ([(port_of(rule), None)] if rule else []))
        self.sequence = []
        if v["rule"] in ("slow", "creep") and self.capped:
            rule, member = self.capped
        if v["rule"] == "wait_near" and self.near:
            rule, member = self.near
        for m in list(self.commands):
            name, life = self.commands[m]
            if life <= 1:
                del self.commands[m]
            else:
                self.commands[m] = (name, life - 1)
        self.rec.append({"tick": self.k, "chair": pose, "command": v["command"] or ("go" if v["moved"] else "stop"),
                         "by": v["by"] or (member if v["rule"] else None), "rule": v["rule"] if v["by"] or not v["rule"] else rule,
                         "fired": self.fired, "route": route[:standin.BAND_AHEAD + 1], "goal": w.goal,
                         "vetoed": self.vetoed, "said": self.said, "refused": self.refused,
                         "detours": list(w.detours), "moved": v["moved"], "roles": zones, "holder": self.holder(),
                         "read": sorted(a for a in self.facts if not a.startswith(("type(", "safe_", "resp", "settled", "role_empty("))),
                         **r})

    def holder(self):
        """The controls' holder at the tick's end, as the director's session has it (set by the runner)."""
        f = getattr(self, "holder_of", None)
        return f() if f else None
