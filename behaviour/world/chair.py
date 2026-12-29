"""chair — the BEHAVIOUR side's view of the world the IMAGE drives (wc-member step 2; wc-motion step 3; DESIGN
§14): the person's atoms, which stay with this process, the members' fired rules turned into the tick's commands, and the
record. Everything else is world/motion.py, reached through Motion.tick and its readings alone (docs/MOTION.md §2, §7).

One scene tick is one Live tick: the members read and command, then the runner steps this world. So a tick's record is the
pose and readings the members saw, and the commands they gave on them; the chair moves by them at the tick's end."""
from . import motion, standin
from .reader import parse

PORTS = tuple(motion.GO) + tuple(motion.HOLD) + ("drive_away",)


def port_of(rule):
    """The world.in port a fired rule's command crosses on: its name, or the `verb` of a `verb_...` (spec/17 §5.2), else None."""
    return next((p for p in sorted(PORTS, key=len, reverse=True) if rule == p or rule.startswith(p + "_")), None)


RUNS = {}                              # the run's key → its Chair (every member's host of a run shares it)


class Chair:
    def __init__(self, scene, workdir=None, levels=motion.host.LEVELS, base=None, world=None):
        self.scene = scene
        self.world = world or motion.Motion(scene, workdir, levels=levels, base=base)
        self.slot = {c: d for d, c in motion.dests(scene).items()}
        self.asked = None                      # the person's goal, as last asked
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
        self.fired, self.refused, self.said = [], [], []
        return True

    def _person(self, k):
        self.person = {}
        for a in self.scene.ticks[k]:
            p, args = parse(a)
            if p == "goal_reach" and self.vetoed is None and args[0] != self.asked:     # asked once: it stands in every later tick
                self.asked = args[0]
                self.person["goal_reach(%s)" % self.slot[args[0]]] = 1
            elif p == "start" and self.asked:              # … and asked again, after a hand-over or a stop
                self.vetoed = None
                self.person["goal_reach(%s)" % self.slot[self.asked]] = 1
            elif p == "veto" and self.vetoed is None:
                self.vetoed, self.stop_due = k, True
                self.person["veto(%s)" % args[0]] = 1

    def _person_facts(self):
        self.facts.update(self.person)
        for a in self.scene.ticks[self.k]:
            p, args = parse(a)
            if p == "inject_command" and args[0] == "go":
                self.facts["asked_go(%s)" % args[1]] = 1

    # ── the commands ──
    def command(self, member, rule):
        name, _, rest = rule.partition("[")
        self.fired.append([member, rule])
        bound = dict(kv.split("=", 1) for kv in rest.rstrip("]").split(",") if "=" in kv)
        if name in ("reach", "reach_other"):
            self.sequence.append(("reach", bound["D"].lower()))
            return
        if name == "reach_none":
            self.sequence.append(("reach", "none"))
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
        if port_of(name):
            self.commands[member] = (name, 1)

    def _holder_command(self):
        """The holder's command and who gave it, in the controls' order."""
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
                         "read": sorted(a for a in self.facts if not a.startswith(("type(", "safe_", "resp", "settled"))),
                         **r})

    def holder(self):
        """The controls' holder at the tick's end, as the director's session has it (set by the runner)."""
        f = getattr(self, "holder_of", None)
        return f() if f else None
