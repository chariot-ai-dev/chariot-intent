"""live — a scene played by the IMAGE on py Live (wc-member step 2; DESIGN §5, one process, plan `runtime` only;
the agent process is wc-split): road_tree's runner, with no model and no person's turn. The person's atoms enter from the
scene file as the agent side's world.out (world/chair.py). Needs metis_agent and metis importable, and METIS_HOME at the road family's (metis-catalog domains/road)
domains for the build ($WC_ROAD_DOMAINS, the worlds checkout at the pin)."""
import importlib.util
import json
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from . import base, chair
from .reader import read

ROOT = Path(__file__).resolve().parent.parent
DOMAINS = ROOT / "domains"
NAMES = ("responder", "planner", "nav", "wc")


class NoModel:
    BOOK = ("begin_dialog", "inject")

    def sibling(self, n):
        return self

    def __getattr__(self, name):
        if name in self.BOOK:
            return lambda *a, **k: 0
        raise RuntimeError("the model is not loaded (%s)" % name)


def environ():
    road = os.environ.get("WC_ROAD_DOMAINS") or os.environ.get("METIS_HOME")
    if not road:
        raise SystemExit("live: set WC_ROAD_DOMAINS to the road family, metis-catalog domains/road at world/catalog.pin")
    os.environ["METIS_HOME"] = str(road)
    os.environ["METIS_CATALOG"] = str(ROOT)


_built = None                          # this process's image
_folders = []                          # … and the folders of all it has built: they go with the process


def built(domains):
    """The image of DOMAINS, built into a folder of its own: `metisc build` rewrites its output in place, so processes that share
    domains/build read each other's half-written files (seen: End_of_file, in 1 of 160 builds, four side by side)."""
    from metis.catalog import image as I
    _folders.append(tempfile.TemporaryDirectory(prefix="wc-image-"))
    return I.Image(I.build(domains, _folders[-1].name))


def image():
    """The image of domains/, built once a process."""
    global _built
    if _built is None:
        environ()
        _built = built(DOMAINS)
    return _built


def has_reader():
    return importlib.util.find_spec("metis_agent.trace") is not None


def agent_commit():
    """The metis-agent this runs on: its commit and where, for a refusal's words."""
    import metis_agent
    where = Path(metis_agent.__file__).resolve().parent
    r = subprocess.run(["git", "-C", str(where), "rev-parse", "--short", "HEAD"], capture_output=True, text=True)
    return "%s at %s" % (r.stdout.strip() or "no git commit", where)


def no_reader(why):
    """A trace was asked and none would be written: never a silent run. The reader came in metis-agent 2f823c0."""
    return SystemExit("%s: a trace was asked, and %s: no trace would be written. metis-agent %s (the reader came in 2f823c0)." % (Path(sys.argv[0]).name, why, agent_commit()))


def config(img, journal=None, seed=1):
    """The Live's config for the image, no model: the run's and its replay's."""
    from metis_agent import service as S
    agent = Path(S.__file__).resolve().parents[1]
    cfg = S.load_config(agent / "config.live.yaml")
    cfg["intent"] = {"grammar": str(agent.parent / "go" / "grammar" / "e11-next.gbnf")}
    cfg["v3"].update(journal=journal, catalog=[], loaded=[img.direct] + list(NAMES), image=str(img.dir))
    cfg["domains"].update(narrate=None, consult=False, records=None, quiet=[img.direct] + list(NAMES), pairs=[], seed=seed, tick=True)
    for k in ("names", "clocks"):
        cfg["domains"].pop(k, None)
    return cfg


def play(atoms, seed=1, planned=False, remote=None, trace=None, plant=False):
    """Plays one scene → (the Chair with its records, the image, the wall time in seconds). PLANNED: under the local planner on the
    fake base, not the cell mover (docs/MOTION.md §6.3); PLANT: on the measured plant's (§7.6). REMOTE(scene): the motion side in another process (world/endpoint.py).
    TRACE: a directory for the run's trace, all of it (metis.trace; python -m world.record --trace DIR)."""
    if trace and not has_reader():
        raise no_reader("this metis-agent has no metis_agent.trace")
    from metis_agent import service as S
    img = image()
    sc = read(atoms)
    with tempfile.TemporaryDirectory(prefix="wc-live-") as wd:
        key = "%s-%f" % (sc.name, time.time())
        world = chair.Chair(sc, wd, base=(base.PlantBase if plant else base.FakeBase)(float(sc.chair["x"]), float(sc.chair["y"]), sc.dt) if planned else None,
                            world=remote(sc) if remote else None)
        chair.RUNS[key] = world
        os.environ["WC_RUN"] = key
        cfg = config(img, str(Path(wd) / "journal.jsonl"), seed)
        if trace:
            cfg["trace"] = {"dir": str(trace), "every": 20, "ring": 0}
        lv = S.Live(cfg, NoModel())
        if trace and getattr(lv, "tracer", None) is None:
            chair.RUNS.pop(key, None)
            raise no_reader("this Live ignored the config's trace:")
        for ag in lv.agents.agents.values():
            ag.watch.blind = True                  # a world that moves by itself: no surprise from its motion
        lv.handle_due = lambda beat, due: None     # no person's turn in this process: the agent's side is wc-split
        director = lv.agents.agents[img.direct]

        def holder():
            return next((a[len("holder("):].split(",")[0] for a, n in director.repl.counts.items()
                         if n > 0 and a.startswith("holder(")), None)
        world.holder_of = holder
        t0 = time.perf_counter()
        while not world.closed:
            if world.stop_due:                     # the veto is the person's stop, the director's to act on (§14.4)
                world.stop_due = False
                lv.stop_hierarchy()
            lv.tick()                              # the members read tick k and command
            world.step()                           # the chair moves by them; tick k + 1 is read
        wall = time.perf_counter() - t0
        if getattr(lv, "tracer", None) is not None:
            lv.tracer.close()
        chair.RUNS.pop(key, None)
    return world, img, wall


if __name__ == "__main__":
    w, img, wall = play(ROOT / "scenes" / sys.argv[1].rstrip("abc") / ("%s.atoms" % sys.argv[1]))
    print("image", img.name, img.hash, "wall %.2f s" % wall, "ticks", len(w.rec))
    for t in w.rec:
        print(json.dumps([t["tick"], t["chair"]["cell"], t["command"], t["by"], t["rule"], t["holder"], t["moved"],
                          [f[1] for f in t["fired"]]]))
