"""Today's image in the C++ evaluator against the Python runtime, on the recorded scenes S1 to S10: the C++ decides in the closed loop (the
chair moves by what it says), and the records must be the committed ones, byte for byte. Besides, it runs beside the Python runtime and every
member's state (counts, stage, random number) and every fired rule are compared after every tick.

    PYTHONPATH=… python chair/tests/parity.py LIB.so [scene ...]"""
import ctypes
import json
import os
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2] / "behaviour"
sys.path.insert(0, str(ROOT))
from world import chair, live, record  # noqa: E402
from world.reader import read  # noqa: E402


class Engine:
    def __init__(self, path, facts=None):
        self.c = ctypes.CDLL(str(path))
        self.c.lib_new.restype = ctypes.c_void_p
        for f in ("lib_fact", "lib_tick"):
            getattr(self.c, f).restype = ctypes.c_char_p
        for f in ("lib_free", "lib_stop", "lib_holder", "lib_faults"):
            getattr(self.c, f).argtypes = [ctypes.c_void_p]
        self.c.lib_tick.argtypes = [ctypes.c_void_p, ctypes.c_char_p]
        self.c.lib_state.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_char_p, ctypes.c_int]
        self.p = self.c.lib_new()
        self.names = {self.c.lib_fact(i).decode(): i for i in range(self.c.lib_facts())}
        self.preds = {n.split("(")[0] for n in self.names}

    def tick(self, facts):
        b = bytearray(len(self.names))
        for a, n in facts.items():
            if a in self.names:
                b[self.names[a]] = n
            elif a.split("(")[0] in self.preds:
                raise KeyError("the image has no fact %s" % a)
        return [ln.split(" ", 1) for ln in self.c.lib_tick(self.p, bytes(b)).decode().splitlines()]

    def stop(self):
        self.c.lib_stop(self.p)

    def holder(self, members):
        h = self.c.lib_holder(self.p)
        return members[h] if h >= 0 else None

    def state(self, m):
        buf = ctypes.create_string_buffer(65536)
        self.c.lib_state(self.p, m, buf, 65536)
        return buf.value.decode()

    def faults(self):
        return self.c.lib_faults(self.p)


def alone(lib, atoms):
    """The scene with only the C++ deciding → its Chair."""
    sc, members = read(atoms), list(live.NAMES)
    with tempfile.TemporaryDirectory() as wd:
        world, e = chair.Chair(sc, wd), Engine(lib)
        world.holder_of = lambda: e.holder(members)
        t0 = time.perf_counter()
        while not world.closed:
            if world.stop_due:
                world.stop_due = False
                e.stop()
            for member, rule in e.tick(world.facts):
                if member != "chair_director":
                    world.command(member, rule)
            world.step()
        if e.faults():
            raise AssertionError("%d faults" % e.faults())
        return world, live.image(), time.perf_counter() - t0


def beside(lib, atoms):
    """Both on the same scene, the Python deciding: every tick's fired rules, every member's state. → (ticks, rules fired, what differs)."""
    from metis_agent import service as S
    img, sc, members = live.image(), read(atoms), list(live.NAMES)
    bad, ticks, fired = [], 0, 0
    with tempfile.TemporaryDirectory() as wd:
        world = chair.Chair(sc, wd)
        chair.RUNS["parity"] = world
        os.environ["WC_RUN"] = "parity"
        lv = S.Live(live.config(img, str(Path(wd) / "j.jsonl")), live.NoModel())
        for ag in lv.agents.agents.values():
            ag.watch.blind = True
        lv.handle_due = lambda beat, due: None
        e = Engine(lib)
        reads = {n: {a for _, _, ev in ag.repl.events_tbl for a in list(ev.consume) + list(ev.persist)} for n, ag in lv.agents.agents.items()}      # what no rule reads is not kept in C++
        while not world.closed:
            if world.stop_due:
                world.stop_due = False
                lv.stop_hierarchy()
                e.stop()
            at = {n: len(ag.repl.fired_rows) for n, ag in lv.agents.agents.items()}
            facts = dict(world.facts)
            lv.tick()
            mine = e.tick(facts)
            for m, (n, ag) in enumerate(lv.agents.agents.items()):
                his = [r[2].name for r in ag.repl.fired_rows[at[n]:] if r[0] != "exo"]
                ours = [r for who, r in mine if who == n]
                fired += len(his)
                if his != ours:
                    bad.append("tick %d %s: %s, in C++ %s" % (world.k, n, his, ours))
                stage, rng, *held = e.state(m).split(" ")
                if int(rng) != ag.repl.rng.state or ag.repl.stage != list(ag.repl.prog.stages)[int(stage)]:
                    bad.append("tick %d %s: another stage or random number" % (world.k, n))
                his = {a: n2 for a, n2 in ag.repl.counts.items() if n2 > 0}
                ours = dict(a.rsplit(":", 1) for a in held)
                used = reads[n]
                if {a: str(k) for a, k in his.items() if a in used} != {a: k for a, k in ours.items() if a in used}:
                    bad.append("tick %d %s: another state" % (world.k, n))
            ticks += 1
            world.step()
        chair.RUNS.pop("parity")
    return ticks, fired, bad


def main(lib, only):
    ok = True
    for s, v, atoms in record.variants():
        if only and v not in only:
            continue
        ticks, fired, bad = beside(lib, atoms)
        play, live.play = live.play, lambda a: alone(lib, a)
        try:
            _, head, rows, _ = record.play_image(v, atoms)
        finally:
            live.play = play
        same = record.dumps(head, rows) == (record.SCENES / s / "golden" / ("%s.record.jsonl" % v)).read_text()
        print("%-4s %3d ticks, %4d rules fired: beside the Python runtime %s; alone, its record is %s" % (
            v, ticks, fired, "the same" if not bad else "%d DIFFERENCES" % len(bad), "the committed one" if same else "ANOTHER ONE"), flush=True)
        for b in bad[:5]:
            print("     " + b)
        ok &= same and not bad
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1], sys.argv[2:]))
