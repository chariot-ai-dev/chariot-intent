"""Who drives (DESIGN §18): self-driving begins with a person's start and ends for good with a stop, a takeover or a hand-over. A new goal is a
wish, not a start. The property is held twice: by the rules, and by the motion side whatever it is told."""
import json
import os
import random
import sys
from pathlib import Path

import pytest

pytest.importorskip("yaml")
pytest.importorskip("semantic_world")
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
ROAD = Path(os.environ.get("WC_ROAD_DOMAINS") or ROOT / ".deps" / "metis-catalog" / "domains" / "road")
image = pytest.mark.skipif(not (ROAD / "responder_domain.llp").is_file(), reason="no road/domains (WC_ROAD_DOMAINS)")
os.environ.setdefault("WC_ROAD_DOMAINS", str(ROAD))

from test_road import made  # noqa: E402
from world import motion, reader  # noqa: E402

FAR, NEXT = "goal_reach(c75_1)", "goal_reach(c77_1)"


def played(tmp_path, person, drives=(), name="S3", ticks=16):
    from world import record

    def change(s):
        s.update(actors=[], ticks=ticks, person=[{"t": t, "atom": a} for t, a in person], drives=list(drives))
    tmp_path.mkdir(exist_ok=True)
    sc, _, rows, _ = record.play_image(name, made(tmp_path, name, change))
    return sc, rows


def moved(rows):
    return [t["tick"] for t in rows if t["moved"]]


def by_person(sc):
    return [k for k, atoms in enumerate(sc.ticks) if "person_drives" in atoms]


# ── the review's three ways to a movement nobody started ──
@image
def test_a_goal_named_while_a_person_drives_does_not_start_the_chair_when_the_person_lets_go(tmp_path):
    sc, rows = played(tmp_path, [(0, FAR), (4, NEXT)], [{"from": 4, "until": 6, "path": [[60, 1.5]], "v": 0.8}])
    assert max(moved(rows)) == 5 and [t["command"] for t in rows[6:]] == ["idle"] * 10
    assert not [w for t in rows for w in t["said"] if w[0] == "refuse_start"]        # a wish is noted, not refused


@image
def test_a_stop_and_a_start_in_the_same_tick_stop(tmp_path):
    sc, rows = played(tmp_path, [(0, FAR), (4, "veto(reach)"), (4, "start")])
    assert moved(rows) and max(moved(rows)) < 4
    assert rows[4]["said"] == [["refuse_start", "stop"]]


@image
def test_a_goal_named_as_the_leg_ends_does_not_start_the_next(tmp_path):
    """S1 with nobody about: the chair hands over at the kerb, at tick 7 or later; a goal named then, and at each tick around it, is only a wish."""
    end = next(t["tick"] for t in played(tmp_path / "a", [(0, "goal_reach(c61_11)")], name="S1")[1] for w in t["said"] if w[0] == "hand_over")
    for t in range(end, end + 3):
        sc, rows = played(tmp_path / str(t), [(0, "goal_reach(c61_11)"), (t, "goal_reach(c54_1)")], name="S1", ticks=end + 8)
        assert not [k for k in moved(rows) if k >= end], t


@image
def test_the_place_named_meanwhile_is_kept_for_the_next_start(tmp_path):
    sc, rows = played(tmp_path, [(0, FAR), (4, NEXT), (9, "start")], [{"from": 4, "until": 6, "path": [[60, 1.5]], "v": 0.8}])
    assert [k for k in moved(rows) if k > 5][0] in (9, 10) and rows[-1]["goal"] == "c77_1"


@image
def test_a_refused_start_is_gone(tmp_path):
    sc, rows = played(tmp_path, [(0, FAR), (5, "start")], [{"from": 4, "until": 7, "path": [[60, 1.5]], "v": 0.8}])
    assert rows[5]["said"] == [["refuse_start", "person"]] and max(moved(rows)) == 6


@image
def test_a_goal_while_it_drives_is_another_place_to_go(tmp_path):
    sc, rows = played(tmp_path, [(0, FAR), (4, "goal_reach(c50_1)")])
    assert rows[5]["goal"] == "c50_1" and moved(rows)[-1] > 10


# ── the property ──
def script(rng, ticks, goals):
    """Random goals, starts, stops and takeovers, thick enough to meet in one tick."""
    person = [(0, "goal_reach(%s)" % goals[0])] if rng.random() < 0.7 else []
    for t in range(ticks):
        for atom, p in (("goal_reach(%s)" % rng.choice(goals), 0.15), ("start", 0.12), ("veto(reach)", 0.08)):
            if rng.random() < p:
                person.append((t, atom))
    if not any(a.startswith("goal") for _, a in person):
        person.append((0, "goal_reach(%s)" % goals[0]))
    drives, t = [], rng.randrange(1, 8)
    while t < ticks - 3 and rng.random() < 0.7:
        n = rng.randrange(1, 4)
        drives.append({"from": t, "until": t + n, "path": [[rng.choice((50, 60)), 1.5]], "v": 0.8})
        t += n + rng.randrange(1, 10)
    return person, drives


def unasked(sc, rows, person):
    """The ticks the chair moves by itself without a person's start newer than the last end. The very first goal starts it, if nothing has ended yet."""
    starts = {t for t, a in person if a == "start"}
    goals = {t for t, a in person if a.startswith("goal")}
    stops, drives = {t for t, a in person if a.startswith("veto")}, set(by_person(sc))
    may, fresh, bad = False, True, []
    for t in rows:
        k = t["tick"]
        ends = k in stops or k in drives or any(w[0] == "hand_over" for w in t["said"])
        if k in starts and goals and min(goals) <= k or fresh and k in goals:
            may, fresh = not ends, False
        if ends or any(w[0] == "refuse_start" for w in t["said"]):
            may, fresh = False, False
        if t["moved"] and k not in drives and not may:
            bad.append(k)
    return bad


@image
@pytest.mark.parametrize("seed", range(16))
def test_it_never_moves_by_itself_without_a_start_after_the_last_end(tmp_path, seed):
    rng = random.Random(seed)
    person, drives = script(rng, 30, ["c75_1", "c50_1", "c77_1"])
    sc, rows = played(tmp_path, person, drives, ticks=30)
    assert unasked(sc, rows, person) == [], (person, drives)


def test_the_motion_side_holds_it_whatever_it_is_told(tmp_path):
    """Starts, places, stops, hand-overs and movements in any order within a tick, on every seed. No image."""
    def change(s):
        s.update(actors=[], ticks=40, person=[{"t": 0, "atom": FAR}, {"t": 1, "atom": "goal_reach(c50_1)"}])
    atoms = made(tmp_path, "S3", change)
    unasked, moves = [], 0
    for seed in range(60):
        rng = random.Random(seed)
        sc = reader.read(atoms)
        drives = {k for k in range(40) if rng.random() < 0.1}
        for k in drives:
            sc.ticks[k]["person_drives"] = 1
            sc.states[k]["driven"] = {"path": [[60, 1.5]], "v": 0.8}
        (tmp_path / str(seed)).mkdir()
        w, may = motion.Motion(sc, tmp_path / str(seed)), False
        w.read()
        for k in range(39):
            told = [c for c, p in ((("start", rng.choice(("d0", "d1"))), 0.15), (("reach", rng.choice(("d0", "d1"))), 0.3), (("reach", "none"), 0.08),
                                   (("hand_over", "crossing"), 0.08), (("go", None), 0.9)) if rng.random() < p]
            rng.shuffle(told)
            names = {c if c[0] == "reach" else c[0] for c in told}
            ends = k in drives or ("reach", "none") in names or "hand_over" in names
            may = not ends and (may or "start" in names)
            moved = w.tick(told)["moved"]
            moves += bool(moved and k not in drives)
            if moved and not may and k not in drives:
                unasked.append((seed, k, told))
            w.read()
    assert unasked == [] and moves > 100
