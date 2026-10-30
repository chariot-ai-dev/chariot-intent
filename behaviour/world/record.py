"""record — S1–S6 played through the mixed adapter, the records written under scenes/<S>/golden (wc-world
step 2e; DESIGN v5 §6, amendment 1.1). wc-member step 2: WC_MEMBER's scenes are played by the IMAGE on py
Live, driver wc-member with the image's hash in the header (world/live.py, world/chair.py); the rest by the stand-in.

Per scene variant V (S1 … S5, S6a, S6b), scenes/<S>/golden/:
  <V>.record.jsonl   a header ({scene, driver: stand-in, adapter: the library's commit, the stand-in's parameters, the
                     zones' static readings}), then one line a tick: the chair's pose (before the tick's move), the
                     stand-in's command and the readings that decided it, the binding, meets and the levels, the RSS
                     pairs and fold, the mixed host's facts, refusals
  <V>.cards.json     each card of the scene's `expect`: its owner — `adapter` (the library's readings), `stand-in`
                     (the scripted driver's, re-recorded at wc-member), `wc-member` / `wc-split` (not played here) —
                     the bounds, what the record shows, and ok (null: not played)

    python -m world.record [V ...]      record (every scene without arguments)
    python -m world.record --check      record into a scratch directory and compare with the committed goldens"""
import json
import subprocess
import sys
import tempfile
from pathlib import Path

import yaml

from . import cards, host, standin
from .reader import read

ROOT = Path(__file__).resolve().parent.parent
SCENES = ROOT / "scenes"
VERSION = 1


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


def expect_of(scene_dir, v):
    s = yaml.safe_load((scene_dir / ("%s.yaml" % scene_dir.name)).read_text())
    exp = s.get("expect") or {}
    var = v[len(scene_dir.name):]
    if var:
        over = (s.get("variants") or {}).get(var) or {}
        exp = over.get("expect", exp)
    return exp


WC_MEMBER = ("S1", "S2", "S3", "S4", "S5", "S6a", "S6b")     # every scene; the stand-in stays for the library's own re-records


def play_image(v, atoms):
    """The scene played by the image on py Live (world/live.py): driver wc-member, the image's hash in the header."""
    from . import chair, live
    world, img, wall = live.play(atoms)
    head = {"scene": v, "driver": "wc-member", "image": img.hash, "adapter": adapter(), "recorder": VERSION,
            "header": world.scene.header, "mover": {"fake": "stand-in", "speed": world.m.speed, "slow": chair.SLOW},
            "chair": {"ahead": chair.AHEAD, "near_ahead": chair.NEAR_AHEAD, "near_beside": chair.NEAR_BESIDE,
                      "near_lateral": chair.NEAR_LATERAL, "dead_man": chair.DEAD_MAN,
                      "walker_close": chair.WALKER_CLOSE, "group_near": chair.GROUP_NEAR, "wait": chair.WAIT},
            "levels": list(world.h.levels), "narrow": world.h.narrow, "group_band": world.h.group_band,
            "zones": sorted(world.h.zone_facts), "birth_places": getattr(world.h, "birth_places", None)}
    return world.scene, head, world.rec, wall


def play(v, atoms):
    sc = read(atoms)
    with tempfile.TemporaryDirectory(prefix="wc-rec-") as wd:
        h = host.Host(sc, wd)
        d = standin.StandIn(h)
        ticks = [d.tick(k) for k in range(sc.header["ticks"])]
        birth = getattr(h, "birth_places", None)
    head = {"scene": v, "driver": "stand-in", "adapter": adapter(), "recorder": VERSION,
            "header": sc.header, "standin": {"speed": d.speed, "band_ahead": standin.BAND_AHEAD},
            "levels": list(h.levels), "narrow": h.narrow, "group_band": h.group_band,
            "lateral": {"limit": host.LAT_LIMIT, "comfort": host.LAT_COMFORT, "chair_mu": host.CHAIR_MU}, "zones": sorted(h.zone_facts), "birth_places": birth}
    return sc, head, ticks


def dumps(head, ticks):
    return "".join(json.dumps(x, sort_keys=True, separators=(",", ":")) + "\n" for x in [head] + ticks)


def record(names=None, out_root=None):
    res = {}
    for s, v, atoms in variants():
        if names and v not in names and s not in names:
            continue
        wall = None
        if v in WC_MEMBER:
            sc, head, ticks, wall = play_image(v, atoms)
        else:
            sc, head, ticks = play(v, atoms)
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
        print("%-4s %3d ticks %s %s" % (v, len(ticks), "%5.2f s" % wall if wall is not None else "   -   ", "  ".join("%s:%s" % (c["card"], {True: "ok", False: "FAIL",
                                                                                       None: c["owner"]}[c["ok"]])
                                                             for c in cs)) + ("   <- %s" % ", ".join(bad) if bad else ""))
    return res


def main(argv):
    if argv[:1] == ["--check"]:
        with tempfile.TemporaryDirectory() as t:
            record(argv[1:], t)
            diff = []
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
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
