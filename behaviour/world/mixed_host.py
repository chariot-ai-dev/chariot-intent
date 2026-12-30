"""mixed_host — a member's host over the chair's world (wc-member step 2), in road_host's shape: each member of
the image gets one (domains/<member>/chair_host.py, which names its package), and every host of a run shares one Chair
(world/chair.py RUNS, the run named by $WC_RUN).

    reading(counts)    the world's facts filtered to the member's world-private preds, latched at its clock's period
    tick(counts)       the sync (the runner, world/live.py, steps the world once a Live tick)
    on_event(rule)     a fired rule goes to the world; `now` is consumed by a command (one a period)"""
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from semantic_world.ports import sync_diff  # noqa: E402
from world import chair  # noqa: E402

COMMANDS = {"brake_lon", "brake_follow", "brake_target", "yield_hidden", "inch_hidden", "brake_unseen", "yield_zone", "yield_walker", "yield_merge", "change", "accel", "keep_limit",
            "keep_gap", "keep_lead", "keep_cross", "brake_cross", "brake_cross_late", "stop_lat_left", "stop_lat_right", "drive_away", "go", "slow", "detour",
            "wait_group"}
ONE_SHOT = {"refuse_go": "asked_go", "ignore_go": "asked_go", "start": "asked_start", "drives_already": "asked_start", "refuse_start": "asked_start",
            "reach": "goal_reach", "note_place": "goal_reach", "reach_none": "veto", "ignore_stop": "veto"}   # a world atom a rule consumed: the tick's later beats lack it


def manifest(package_dir):
    import yaml
    p = os.path.join(package_dir, "domain.yaml")
    return (yaml.safe_load(open(p)) or {}) if os.path.exists(p) else {}


class MixedHost:
    PAIRS = ()

    def __init__(self, package_dir, case=None):
        self.package_dir, self.case = package_dir, case
        self.spec = os.path.basename(os.path.normpath(package_dir))
        man = manifest(package_dir)
        self.observed = {p for p, d in (man.get("shared") or {}).items() if d == "world-private"}
        self.period = int(((man.get("clock") or {}).get("period")) or 1)
        self.world_ = chair.RUNS[os.environ["WC_RUN"]]
        self.beat, self.due, self.script = 0, (), {}
        self.spent, self.spent_at = set(), None
        self.latched, self.latched_at, self.now_due = None, None, True

    def trace_ref(self):
        """Where the world is at a trace's checkpoint (metis.trace): the scene and its tick."""
        w = self.world_
        return {"scene": w.scene.name, "tick": w.k, "t": round(w.k * w.scene.dt, 3)}

    def reading(self):
        t = self.world_.k
        if self.latched is None or self.latched_at < t - t % self.period:
            self.latched = {a: n for a, n in self.world_.facts.items() if a.split("(")[0] in self.observed}
            self.latched_at, self.now_due = t, True
        out = {a: n for a, n in self.latched.items() if a != "now"}
        if self.now_due and "now" in self.observed:
            out["now"] = 1
        return out

    def latch(self):
        pass

    def unlatch(self):
        pass

    def observe(self, counts):
        return self.reading()

    def tick(self, counts):
        self.beat += 1
        return self.sync(counts)

    def sync(self, counts):
        r = self.reading()                 # no argument: at a tick the Live has put its snapshot here (spec/17 am. 4)
        if not self.now_due:               # … and the snapshot still has the `now` this period's command consumed
            r.pop("now", None)
        if self.spent_at == self.world_.k:
            r = {a: n for a, n in r.items() if a.split("(")[0] not in self.spent}
        return sync_diff(r, counts, self.observed or {a.split("(")[0] for a in r})

    def on_event(self, name, args):
        self.world_.command(self.spec, self._named(name, args))
        base = name.split("[")[0]
        if base in ONE_SHOT:
            if self.spent_at != self.world_.k:
                self.spent, self.spent_at = set(), self.world_.k
            self.spent.add(ONE_SHOT[base])
        if name.split("[")[0] in COMMANDS:
            self.now_due = False

    @staticmethod
    def _named(name, args):
        if "[" in name or not args:
            return name
        return "%s[%s]" % (name, ",".join("%s=%s" % kv for kv in sorted(args.items()))) if isinstance(args, dict) else name

    def bind(self, reg):
        pass

    def world(self, lines):
        raise ValueError("world lines: the chair's world is the scene")

    def pending(self):
        return False

    def snapshot(self):
        return {"beat": self.beat}

    def restore(self, snap):
        self.beat = snap.get("beat", 0)
