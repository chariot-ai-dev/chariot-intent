"""record — S1–S6 played by the IMAGE on py Live through the mixed adapter, the records written under scenes/<S>/golden
(wc-world step 2e; wc-member; DESIGN §6). Driver wc-member, the image's hash in the header
(world/live.py, world/chair.py).

Per scene variant V (S1 … S5, S6a, S6b), scenes/<S>/golden/:
  <V>.record.jsonl   a header ({scene, driver: wc-member, image, adapter: the library's commit, the chair's parameters, the
                     zones' static readings}), then one line a tick: the chair's pose (before the tick's move), the command
                     and who gave it, the rules fired, the holder, the zone roles' binding, meets and the levels, the RSS
                     pairs and fold, the mixed host's facts, refusals
  <V>.cards.json     each card of the scene's `expect`: its owner, the bounds, what the record shows, and ok (null: wc-split's)

Under the local planner on the fake base (wc-motion step 3; docs/MOTION.md §5), for PLANNED, scenes/<S>/golden/planned/:
  <V>.motion.jsonl   the motion side's log, a line a tick: pose, people, commands, facts, plan: what world/replay.py checks
  <V>.cards.json     MOTION §5's cards, and the scene's own cards as they fare (their time bounds are the cell mover's)

    python -m world.record [V ...]      record (every scene without arguments)
    python -m world.record --check      record into a scratch directory and compare with the committed goldens
    python -m world.record --trace DIR [V ...]  each scene's trace (metis.trace) under DIR/<V>, the whole run; no golden is written"""
import json
import subprocess
import sys
import tempfile
from pathlib import Path

import yaml

from . import cards

ROOT = Path(__file__).resolve().parent.parent
SCENES = ROOT / "scenes"
VERSION = 1
PLANNED = ("S2", "S4")


def variants():
    out = []
    for d in sorted(p for p in SCENES.iterdir() if p.is_dir() and p.name != "nets"):
        for a in sorted(d.glob("*.atoms")):
            out.append((d.name, a.name[:-len(".atoms")], a))
    return out


def adapter():
    """The semantic-world library the record is of: its git commit (the record's key for step 3's replay)."""
    import semantic_world
    src = Path(semantic_world.__file__).resolve().parent
    try:
        c = subprocess.run(["git", "-C", str(src), "rev-parse", "--short=12", "HEAD"], capture_output=True, text=True,
                           check=True).stdout.strip()
        dirty = subprocess.run(["git", "-C", str(src), "status", "--porcelain", "--", "."], capture_output=True,
                               text=True, check=True).stdout.strip()
        return "metis-worlds@%s%s" % (c, "+dirty" if dirty else "")
    except (OSError, subprocess.CalledProcessError):
        return "metis-worlds@unknown"


def doctor(scene_dir, v):
    """T9 run doctor (checks-open; Check the world first): the scene's bodies (its actors, and the occluders the renders
    pose) against its start: the first tick of `<V>.states.jsonl`, and the members its groups name. → the problems in words, [] when
    the world is the one meant. A void run is never read for behaviour."""
    s = yaml.safe_load((scene_dir / ("%s.yaml" % scene_dir.name)).read_text())
    var = v[len(scene_dir.name):]
    if var:
        s = {**s, **((s.get("variants") or {}).get(var) or {})}
    actors = [a["id"] for a in s.get("actors") or ()]
    named = actors + [o["id"] for o in s.get("occluders") or ()]
    out = ["group %s names %s, which the scene lacks" % (g["id"], m) for g in s.get("groups") or () for m in g.get("members") or ()
           if m not in actors]
    states = scene_dir / ("%s.states.jsonl" % v)
    if states.is_file():
        with states.open() as f:
            f.readline()                                   # the header: the chair, dt, ticks
            first = json.loads(f.readline() or "{}").get("bodies") or {}
        out += ["%s has no pose at the start" % a for a in actors if a not in first]
        out += ["the start poses %s, which the scene lacks" % b for b in sorted(first) if b not in named]
    return out


def expect_of(scene_dir, v, planned=False):
    """A scene's bounds; PLANNED: with those its `expect.planned` restates for the run under the local planner."""
    s = yaml.safe_load((scene_dir / ("%s.yaml" % scene_dir.name)).read_text())
    exp = s.get("expect") or {}
    var = v[len(scene_dir.name):]
    if var:
        over = (s.get("variants") or {}).get(var) or {}
        exp = over.get("expect", exp)
    restated = exp.get("planned") or {} if planned else {}
    return {k: restated.get(k, b) for k, b in exp.items() if k != "planned"}




def play_image(v, atoms):
    """The scene played by the image on py Live (world/live.py): driver wc-member, the image's hash in the header."""
    from . import ground, live, motion
    world, img, wall = live.play(atoms)
    head = {"scene": v, "driver": "wc-member", "image": img.hash, "adapter": adapter(), "recorder": VERSION,
            "header": world.scene.header, "ground": {"walk": list(ground.WALK), "front": ground.FRONT, "side": ground.SIDE, "rear": ground.REAR}, "mover": {"fake": "stand-in", "speed": world.m.speed, "slow": motion.SLOW},
            "chair": {"ahead": motion.AHEAD, "near_ahead": motion.NEAR_AHEAD, "near_beside": motion.NEAR_BESIDE,
                      "near_lateral": motion.NEAR_LATERAL, "dead_man": motion.DEAD_MAN,
                      "walker_close": motion.WALKER_CLOSE, "group_near": motion.GROUP_NEAR, "wait": motion.WAIT},
            "levels": list(world.h.levels), "narrow": world.h.narrow, "group_band": world.h.group_band,
            "zones": sorted(world.h.zone_facts), "birth_places": getattr(world.h, "birth_places", None)}
    return world.scene, head, world.rec, wall


def dumps(head, ticks):
    return "".join(json.dumps(x, sort_keys=True, separators=(",", ":")) + "\n" for x in [head] + ticks)


def record(names=None, out_root=None):
    res = {}
    for s, v, atoms in variants():
        if names and v not in names and s not in names:
            continue
        bad = doctor(SCENES / s, v)
        if bad:
            raise RuntimeError("run doctor, %s: %s" % (v, "; ".join(bad)))
        sc, head, ticks, wall = play_image(v, atoms)
        cs = cards.evaluate(sc, expect_of(SCENES / s, v), ticks, head["driver"])
        out = (Path(out_root) / s if out_root else SCENES / s / "golden")
        out.mkdir(parents=True, exist_ok=True)
        (out / ("%s.record.jsonl" % v)).write_text(dumps(head, ticks))
        (out / ("%s.cards.json" % v)).write_text(json.dumps({"scene": v, "driver": head["driver"],
                                                              **({"image": head["image"]} if "image" in head else {}),
                                                              "adapter": head["adapter"], "cards": cs},
                                                             indent=1, sort_keys=True) + "\n")
        res[v] = cs
        bad = [c["card"] for c in cs if c["ok"] is False]
        print("%-4s %3d ticks %s %s" % (v, len(ticks), "%5.2f s" % wall, "  ".join("%s:%s" % (c["card"], {True: "ok", False: "FAIL",
                                                                                       None: c["owner"]}[c["ok"]])
                                                             for c in cs)) + ("   <- %s" % ", ".join(bad) if bad else ""))
        for c in cards.unowned(cs):
            print("scene %s: card %s has no owner" % (v, c["card"]))
    return res


def record_planned(names=None, out_root=None):
    from . import live
    for s, v, atoms in variants():
        if v not in PLANNED or (names and v not in names and s not in names):
            continue
        bad = doctor(SCENES / s, v)
        if bad:
            raise RuntimeError("run doctor, %s: %s" % (v, "; ".join(bad)))
        world, img, wall = live.play(atoms, planned=True)
        out = (Path(out_root) / s if out_root else SCENES / s / "golden") / "planned"
        out.mkdir(parents=True, exist_ok=True)
        (out / ("%s.motion.jsonl" % v)).write_text("".join(json.dumps(x, sort_keys=True, separators=(",", ":")) + "\n" for x in world.world.log))
        scene = cards.evaluate(world.scene, expect_of(SCENES / s, v, planned=True), world.rec, "wc-member")
        mine = cards.motion_cards(world.world.log)
        (out / ("%s.cards.json" % v)).write_text(json.dumps({"scene": v, "image": img.hash, "motion": mine, "cards": scene}, indent=1, sort_keys=True) + "\n")
        print("%-4s planned %3d ticks %5.2f s %s" % (v, len(world.rec), wall, mine))
        for c in cards.unowned(scene):
            print("scene %s planned: card %s has no owner" % (v, c["card"]))


def trace(out_root, names=None):
    """Each scene's trace under OUT_ROOT/<V>: what `metis.trace` replays (tests/test_trace.py holds it to the goldens)."""
    from . import live
    for s, v, atoms in variants():
        if not names or v in names or s in names:
            world, img, wall = live.play(atoms, trace=Path(out_root) / v)
            print("%-4s %3d ticks %5.2f s, trace %s" % (v, len(world.rec), wall, Path(out_root) / v))


def main(argv):
    if argv[:1] == ["--trace"]:
        trace(argv[1], argv[2:])
        return 0
    if argv[:1] == ["--check"]:
        with tempfile.TemporaryDirectory() as t:
            record(argv[1:], t)
            record_planned(argv[1:], t)
            diff = []
            for s, v, _ in variants():
                if v in PLANNED and (not argv[1:] or v in argv[1:] or s in argv[1:]):
                    for f in ("%s.motion.jsonl" % v, "%s.cards.json" % v):
                        a, b = Path(t) / s / "planned" / f, SCENES / s / "golden" / "planned" / f
                        if not b.exists() or a.read_text() != b.read_text():
                            diff.append(str(b.relative_to(ROOT)))
            for s, v, _ in variants():
                if argv[1:] and v not in argv[1:] and s not in argv[1:]:
                    continue
                for f in ("%s.record.jsonl" % v, "%s.cards.json" % v):
                    a, b = Path(t) / s / f, SCENES / s / "golden" / f
                    if not b.exists() or a.read_text() != b.read_text():
                        diff.append(str(b.relative_to(ROOT)))
            print("goldens: %s" % ("identical" if not diff else "DIFFER: " + ", ".join(diff)))
            return 1 if diff else 0
    record(argv or None)
    record_planned(argv or None)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
