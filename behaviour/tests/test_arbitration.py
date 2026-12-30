"""The road's holds against every rule the chair adds (`check.sh align`): whatever nav and wc say, a chair the road's rules hold does not
move, and one they tell to keep its speed goes no faster and does not start. The image plays each pair on a script of readings, and what
it says goes to the real motion side. What a road rule may do to the speed is asked of the road's own restrict.wanted."""
import os
import re
import sys
from pathlib import Path

import pytest

pytest.importorskip("metis_agent")
semantic_world = pytest.importorskip("semantic_world")
ROOT = Path(__file__).resolve().parent.parent
FAMILY = Path(os.environ.get("WC_ROAD_DOMAINS") or ROOT / ".deps" / "metis-catalog" / "domains" / "road")
pytestmark = pytest.mark.skipif(not (FAMILY / "planner_domain.llp").is_file(), reason="no road family (WC_ROAD_DOMAINS)")
sys.path[:0] = [str(ROOT / "tests"), str(Path(semantic_world.__file__).resolve().parents[3] / "road" / "world")]

import restrict  # noqa: E402  the road's
from semantic_world.lane import dynamics_for  # noqa: E402
from test_tickets import Script  # noqa: E402
from world import live, motion, reader  # noqa: E402

ATOMS = ROOT / "scenes" / "S8" / "S8.atoms"                 # a sidewalk, played with nobody on it, from its far end and as long as the rows take
NONE = {"zone_at(nextzone,none)"}
SETTLED = NONE | {"cross_settled(nextzone)"}
TARGET = {"below_target", "at_target", "above_target"}
# a road rule → the readings that make it fire, and those that must go
ROAD = {
    "yield_zone": (set(motion.zone_ahead("near", "obj", "coming")), SETTLED),
    "yield_hidden": ({"zone_at(nextzone,at)", "zprio(nextzone,obj)", "by_rule(nextzone)", "conflict(nextzone)", "road_hidden(nextzone)", "inch_no(nextzone)", "zclear(nextzone)"}, NONE),
    "yield_walker": ({"zone_at(nextzone,near)", "crossing(vru1,near)"}, NONE),
    "yield_merge": ({"zone_at(nextzone,near)", "share(nextzone)", "wait_turn(nextzone)", "zbusy(nextzone)"}, NONE),
    "brake_cross": ({"zone_at(nextzone,near)", "by_rule(nextzone)", "cross_overlap(nextzone)"}, SETTLED),
    "brake_cross_late": ({"zone_at(nextzone,near)", "by_rule(nextzone)", "cross_unsettled(nextzone)", "late(nextzone)", "zprio(nextzone,ego)"}, SETTLED),
    "brake_unseen": ({"unseen_ahead"}, {"seen_ahead"}),
    "brake_target": ({"above_target"}, TARGET),
    "brake_follow": ({"keep_no", "accel_no"}, {"keep_ok", "accel_ok"}),
    "brake_lon": ({"resp_lon(brake_min)"}, {"resp_lon(none)"}),
    "keep_cross": (set(motion.zone_ahead("near", "ego", "coming")) | {"below_target"}, SETTLED | TARGET),
    "keep_gap": ({"accel_no", "below_target"}, {"accel_ok"} | TARGET),
    "keep_limit": ({"at_target"}, TARGET),
}
WALK, GROUP = {"walker_gone"}, {"path_open", "way_free"}
# what the chair adds → the readings that make its rule speak, in the order they are played
CHAIR = {
    "nothing": (set(), set()),
    "slow, a person": ({"slow_for(person)"}, set()),
    "slow, a narrow way": ({"slow_for(narrow)"}, set()),
    "slow_near": ({"margin(left,road,close)"}, {"margin(left,road,ok)"}),
    "creep": ({"margin(right,road,too_close)"}, {"margin(right,road,ok)"}),
    "wait_near": ({"margin(left,person,critical)"}, {"margin(left,person,ok)"}),
    "yield_walker": ({"walker_close", "slow_for(person)", "way_held"}, WALK | {"way_free"}),
    "wait_group": ({"group_ahead", "way_held"}, GROUP),
    "blocked_by": ({"blocked_by(vru1)", "way_held"}, {"way_free"}),
    "reach": ({"goal_reach(d0)"}, set()),
    "refuse_go": ({"asked_go(n)", "curb_dir(n)"}, {"open_dir(n)"}),
    "hand_over": ({"leg_end(crossing)", "no_start(crossing)"}, {"may_start"}),
    "start": ({"go_on", "place(d0)"}, set()),
    "hand_over_road": ({"stands", "margin(left,road,critical)", "no_start(near)"}, {"may_start", "margin(left,road,ok)"}),
    "start again": ({"go_on", "place(d0)"}, set()),
    "hand_over_object": ({"stands", "margin(right,object,critical)", "no_start(near)"}, {"may_start", "margin(right,object,ok)"}),
    "start once more": ({"go_on", "place(d0)"}, set()),
    "detour": ({"group_ahead", "way_held", "waited", "group_in(here)"}, GROUP),
}
# a road rule by which the chair moves → the same; drive_away's sector is the way it already goes
MOVES = {
    "accel": ({"below_target"}, TARGET),
    "keep_limit": ROAD["keep_limit"], "keep_gap": ROAD["keep_gap"], "keep_cross": ROAD["keep_cross"],
    "keep_lead": ({"lead_slow", "keep_ok"}, {"lead_ok"} | TARGET),
    "inch_hidden": ({"zone_at(nextzone,at)", "zprio(nextzone,obj)", "by_rule(nextzone)", "conflict(nextzone)", "road_hidden(nextzone)", "inch_room(nextzone)", "zclear(nextzone)"}, NONE),
    "drive_away": ({"resp_unst(drive_away)", "drive_away_sector(s0)"}, {"resp_unst(none)"}),
}
ON, BETWEEN = 3, 4                     # ticks a pair stands, and the free ticks before it in which the chair drives


def wanted(rule, v):
    """What the road does with RULE's command at V m/s, right at the line: more, less or as it is."""
    a = restrict.wanted(restrict.command(rule), dynamics_for("wheelchair", v=v, ego=True), v, yield_gap=0.0)
    return "more" if a > 0 else "less" if a < 0 else "same"


def played(tmp_path, road, driving):
    """→ {what the chair adds: [(the rules fired, the speed before the tick's move, the speed after it, the readings stood before)]}: the
    image's words on the real motion side. DRIVING: the road's hold comes and goes with each; else it stands all the time."""
    from test_road import made
    more, less = ROAD[road]
    spans = []
    for mine, (add, drop) in CHAIR.items():
        spans += [(None, set(), set())] * (BETWEEN if driving else 0) + [(mine, more | add, (less | drop) - more - add)] * ON
    atoms = made(tmp_path, ATOMS.parent.name, lambda s: s.update(ticks=len(spans) + 2, actors=[], groups=[], chair={**s["chair"], "at": [41.5, 1.5], "speed": 1.0}))
    world, _, _ = live.play(atoms, remote=lambda sc: Script(sc, [s[1:] for s in spans]))
    w, out = motion.Motion(reader.read(atoms), str(tmp_path)), {m: [] for m in [None, *CHAIR]}
    for t, sent, (mine, _, _) in zip(world.rec, world.world.sent, spans):
        w.read()
        w.r["fold"].update(resp_lon="none", resp_unst="none", stay=False)    # the restrictor says nothing here: the rules alone
        w.line = None                                                        # no line far ahead to go on to
        was = w.m.v
        w.tick(sent)
        out[mine].append(([f[1].split("[")[0] for f in t["fired"]], was, w.m.v if w.moved else 0.0))
    return out


def test_every_road_rule_that_does_not_speed_up_is_in_the_table():
    """Left out: keep_lead (lead_slow needs a lead 2 m/s slower than the chair's own pace of 1.2) and the lateral stops (the chair has no lane to stop in).
    Every one of the road's commands is in one table or the other."""
    from test_road_table import TAKEN, rules
    road = {r for u in TAKEN for r in rules(FAMILY / ("%s.llp" % u)) if restrict.command(r)}
    assert {r for r in road if restrict.command(r)[0] not in ("drive_away", "inch") and wanted(r, 1.0) != "more"} - {"keep_lead", "stop_lat_left", "stop_lat_right"} == set(ROAD)
    assert set(MOVES) | set(ROAD) | {"stop_lat_left", "stop_lat_right"} == road


@pytest.mark.parametrize("kind", ["road", "object", "person"])
@pytest.mark.parametrize("move", MOVES)
def test_critical_takes_every_move_away_whoever_makes_it(tmp_path, move, kind):
    """The responder's drive_away too, which has the controls before nav: who stands right before it is waited for, and it does not drive off."""
    from test_road import made
    add, drop = MOVES[move]
    word, drop = ({"margin(left,%s,critical)" % kind}, {"margin(left,%s,ok)" % kind}), drop | {"stands"}         # it drives: with `stands` it would hand over
    spans = [(add, drop - add)] * BETWEEN + [(add | word[0], (drop | word[1]) - add)] * (ON + 1) + [(add, drop - add)] * 2
    atoms = made(tmp_path, ATOMS.parent.name, lambda s: s.update(ticks=len(spans) + 2, actors=[], groups=[], chair={**s["chair"], "at": [41.5, 1.5], "speed": 1.0}))
    world, _, _ = live.play(atoms, remote=lambda sc: Script(sc, spans))
    w, rows = motion.Motion(reader.read(atoms), str(tmp_path)), []
    for k, (t, sent) in enumerate(zip(world.rec, world.world.sent)):
        w.read()
        w.r["fold"].update(resp_lon="none", resp_unst="drive_away" if move == "drive_away" else "none", drive_away_sector=0, stay=False)
        w.line = None
        was = w.m.x, w.m.y
        said = w.tick(sent)
        rows.append(({f[1].split("[")[0] for f in t["fired"]}, (w.m.x, w.m.y) != was, said["command"]))
    held = rows[BETWEEN:BETWEEN + ON + 1]
    assert any(move in f for f, _, _ in held) and all("wait_near" in f for f, _, _ in held)
    assert not any(went for _, went, _ in held) and {c for _, _, c in held} == {"wait"}
    if move in ("accel", "drive_away"):                                      # with the word gone it goes again: the word held it
        assert any(went for f, went, _ in rows[BETWEEN + ON + 1:] if move in f) and any(went for _, went, _ in rows[:BETWEEN])


@pytest.mark.parametrize("driving", [True, False], ids=["driving", "standing"])
@pytest.mark.parametrize("road", ROAD)
def test_no_rule_of_the_chairs_moves_a_chair_the_road_holds(tmp_path, road, driving):
    out = played(tmp_path, road, driving)
    assert any(road in f for f, _, _ in out["nothing"]), "the readings do not make the road's rule fire: the row shows nothing"
    free = out.pop(None)
    if driving:
        still = [m for i, m in enumerate(CHAIR) if free[BETWEEN * (i + 1) - 1][2] == 0.0]
        assert still == ["start", "start again", "start once more"], "it drives before each pair comes, but for the starts after a hand-over"
    ticket = 2 if road == "brake_lon" else 0                                 # the responder's; the restrictor has those two ticks (test_road_table.py)
    for mine, rows in out.items():
        for f, was, now in rows[ticket:]:
            if wanted(road, 1.0) == "less":
                assert now == 0.0, (road, mine, f)
            assert now <= was + 1e-9, (road, mine, f)                        # a keep too: never faster, never from a stand
    if driving and road == "keep_limit":                                     # every rule of the chair's that says something to the mover has spoken
        ports = {"slow", "creep", "yield", "wait", "detour", "start", "reach", "hand"}
        says = {r for u in ("nav", "wc") for r in re.findall(r"^  (\w+) \[dyn\]", (ROOT / "domains" / ("%s_domain.llp" % u)).read_text(), flags=re.M)
                if r.split("_")[0] in ports} - {"yield_to_blocked", "yield_done", "reach_none"}
        assert says and says <= {r for rows in out.values() for f, _, _ in rows for r in f}
