"""chair — the BEHAVIOUR side's view of the world the IMAGE drives (wc-member step 2; wc-motion step 3; DESIGN
§14): the person's atoms, which stay with this process, the members' fired rules turned into the tick's commands, and the
record. Everything else is world/motion.py, reached through Motion.tick and its readings alone (docs/MOTION.md §2, §7).

One scene tick is one Live tick: the members read and command, then the runner steps this world. So a tick's record is the
pose and readings the members saw, and the commands they gave on them; the chair moves by them at the tick's end."""
from . import motion, standin
from .reader import parse

COMMIT = ("commit_signalled", "commit_unsignalled")

RUNS = {}                              # the run's key → its Chair (every member's host of a run shares it)


class Chair:
    def __init__(self, scene, workdir=None, levels=motion.host.LEVELS):
        self.scene = scene
        self.world = motion.Motion(scene, workdir, levels=levels)
        self.h, self.m = self.world.h, self.world.m
        self.closed = False
        self.consent = False
        self.vetoed, self.stop_due = None, False
        self.commands = {}                     # member → (rule, ticks it still lasts)
        self.sequence = []                     # the tick's commands that are not the holder's: the commit, a detour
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
        self.fired, self.refused = [], []
        return True

    def _person(self, k):
        for a in self.scene.ticks[k]:
            p, args = parse(a)
            if p == "goal_reach" and self.vetoed is None:
                self.world.set_goal(args[0])
            elif p == "veto" and self.vetoed is None:
                self.vetoed, self.stop_due = k, True
                self.world.stop()
            elif p == "consent" and args == ("cross",):
                self.consent = True

    def _person_facts(self):
        if self.consent:
            self.facts["consent(cross)"] = 1
        for a in self.scene.ticks[self.k]:
            p, args = parse(a)
            if p == "inject_command" and args[0] == "go":
                self.facts["asked_go(%s)" % args[1]] = 1

    # ── the commands ──
    def command(self, member, rule):
        name, _, rest = rule.partition("[")
        self.fired.append([member, rule])
        if name in COMMIT:
            self.sequence.append(("commit", None))
        if name == "detour":
            role = dict(kv.split("=", 1) for kv in rest.rstrip("]").split(",") if "=" in kv).get("Z", "here").lower()
            self.sequence.append(("detour", role))
            return
        if name == "refuse_go":
            if any(r["tick"] == self.k for r in self.refused):
                return
            d = dict(kv.split("=", 1) for kv in rest.rstrip("]").split(",") if "=" in kv).get("D", "n").lower()
            met = self.world.refusal(d)
            self.refused.append({"tick": self.k, "command": "go(%s)" % d, "to": met["to"], "zone": met["zone"], "refused": True,
                                 "reading": met["reading"], "by": member})
            return
        if name in motion.GO or name in motion.HOLD or name == "drive_away":
            self.commands[member] = (name, 1)

    def _holder_command(self):
        """The holder's command and who gave it, in the controls' order."""
        live = {m: c for m, c in self.commands.items() if c[1] > 0}
        for member in ("responder", "wc", "nav", "planner"):
            if member in live:
                return live[member][0], member
        return None, None

    def _close(self):
        w = self.world
        rule, member = self._holder_command()
        pose, route, r, zones = w.pose, w.route, w.r, w.zones
        v = w.tick(self.sequence + ([(rule, None)] if rule else []))
        self.sequence = []
        for m in list(self.commands):
            name, life = self.commands[m]
            if life <= 1:
                del self.commands[m]
            else:
                self.commands[m] = (name, life - 1)
        if v["off_crossing"]:
            self.consent = False
        self.rec.append({"tick": self.k, "chair": pose, "command": v["command"] or ("go" if v["moved"] else "stop"),
                         "by": v["by"] or (member if v["rule"] else None), "rule": v["rule"],
                         "fired": self.fired, "route": route[:standin.BAND_AHEAD + 1], "goal": w.goal,
                         "consent": self.consent, "vetoed": self.vetoed, "exit": w.exit, "refused": self.refused,
                         "detours": list(w.detours), "moved": v["moved"], "roles": zones, "holder": self.holder(),
                         "read": sorted(a for a in self.facts if not a.startswith(("type(", "safe_", "resp", "settled"))),
                         **r})

    def holder(self):
        """The controls' holder at the tick's end, as the director's session has it (set by the runner)."""
        f = getattr(self, "holder_of", None)
        return f() if f else None
