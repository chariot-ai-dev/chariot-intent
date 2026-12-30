"""ROAD.md is true: every rule, command, reading, word, type and RSS value of the chair and of the road has its line, and the line says what
the code does. No road rule is overridden. And the planner's zone is stated as the road's own host states it: with by_rule, without which the
chair would speed up where it must yield (S10)."""
import json
import os
import re
import sys
from pathlib import Path

import pytest
import yaml

pytest.importorskip("metis_agent")
semantic_world = pytest.importorskip("semantic_world")
ROOT = Path(__file__).resolve().parent.parent
MINE = ROOT / "domains"
FAMILY = Path(os.environ.get("WC_ROAD_DOMAINS") or ROOT / ".deps" / "metis-catalog" / "domains" / "road")
WORLD = Path(semantic_world.__file__).resolve().parents[3] / "road"
pytestmark = pytest.mark.skipif(not (FAMILY / "planner_domain.llp").is_file(), reason="no road family (WC_ROAD_DOMAINS)")
os.environ.setdefault("WC_ROAD_DOMAINS", str(FAMILY))

from world import chair, motion, record  # noqa: E402

TAKEN, LEFT, OWN = ("responder_domain", "planner_domain"), ("change", "levelk", "signals_domain"), ("nav", "wc")
HERE = {"same", "parameter", "deviates"}
KINDS = ("accel", "keep", "brake", "change", "yield", "stop", "inch")        # the road's commands (restrict.KINDS), and drive_away


def table(name):
    """A table of ROAD.md: [{column: cell}]."""
    text = (ROOT / "ROAD.md").read_text()
    lines = [ln for ln in text[text.index("<!-- table: %s -->" % name):].split("\n\n")[0].splitlines() if ln.startswith("|")]
    rows = [[c.strip().strip("`") for c in ln.strip("|").split("|")] for ln in lines]
    out = [dict(zip(rows[0], r)) for r in rows[2:]]
    assert all(set(r) == set(rows[0]) for r in out)
    return out


def column(name, key):
    out = {r[key]: r for r in table(name)}
    assert len(out) == len(table(name)), "%s: a line twice" % name
    return out


def rules(path):
    return re.findall(r"^\s*(?:qui )?(\w+) \[dyn\]", path.read_text(), flags=re.M)


def manifest(p):
    return yaml.safe_load(Path(p).read_text())


def read(domains, members):
    return {a for m in members for a, d in manifest(domains / m / "domain.yaml")["shared"].items() if d == "world-private"}


def types(*paths):
    return {n: v.split() for p in paths for n, v in re.findall(r"^type (\w+) \{([^}]*)\}", p.read_text(), flags=re.M)}


def test_every_unit_of_the_road_is_taken_or_left_out():
    assert {p.stem for p in FAMILY.glob("*.llp")} == {*TAKEN, *LEFT, "capacity", "tick_types"}, "a new unit of the road: decide, and put its rules in ROAD.md"


def test_every_rule_has_its_line():
    said = {(r["unit"], r["rule"]): r["chair"] for r in table("rules")}
    true = {**{(u, r): "same" for u in TAKEN for r in rules(FAMILY / ("%s.llp" % u))}, **{(u, r): "left out" for u in LEFT for r in rules(FAMILY / ("%s.llp" % u))},
            **{(u, r): "added" for u in OWN for r in rules(MINE / ("%s_domain.llp" % u))}}
    assert said == true and len(said) == len(table("rules"))


def test_no_road_rule_is_overridden():
    """The chair's folder holds no file that would be found in place of one of the road's, but its own types; its two road members bring no rule;
    and a rule of the chair's under a road rule's name says so in its line."""
    assert {p.name for p in MINE.rglob("*.llp") if "build" not in p.parts} & {p.name for p in FAMILY.glob("*.llp")} == {"capacity.llp", "tick_types.llp"}
    for m in ("responder", "planner"):
        assert re.findall(r'^include "([^"]+)"', (MINE / m / ("%s.llp" % m)).read_text(), flags=re.M) == ["%s_domain.llp" % m, "../capacity.llp", "../tick_types.llp"]
        assert not rules(MINE / m / ("%s.llp" % m))
    road = {r for u in TAKEN + LEFT for r in rules(FAMILY / ("%s.llp" % u))}
    assert [r["rule"] for r in table("rules") if r["unit"] in OWN and r["rule"] in road and "same name" not in r["why"]] == []


def test_every_command_has_its_line_and_the_mover_takes_it():
    said = {c: r["chair"] for c, r in column("commands", "command").items()}
    mine = set(manifest(MINE / "composition.yaml")["world"]["in"])
    road = {r for u in TAKEN for r in rules(FAMILY / ("%s.llp" % u)) if r.split("_")[0] in KINDS or r == "drive_away"}
    assert set(said) == mine and road <= mine
    assert {c for c, s in said.items() if s in HERE} == road and {s for c, s in said.items() if c not in road} == {"added"}
    assert all(chair.port_of(c) == c for c in road)
    for c in sorted(road - {"drive_away"}):
        m = motion.Mover.__new__(motion.Mover)
        m.v, m.w, m.mode, m.away = 0.0, 0.0, "go", None
        m.interpret(c)                                                  # raises for a command it does not know
        assert m.mode == {"hold": "hold", "brake": "hold", "keep": "hold", "go": "go", "slow": "slow"}[{**motion.GO, **motion.HOLD}[c]]


def test_every_reading_has_its_line():
    said = {a: r["chair"] for a, r in column("readings", "reading").items()}
    road = set(manifest(WORLD / "domains" / "composition.yaml")["world"]["out"]) | read(FAMILY, ("responder", "planner", "signals"))
    mine = set(manifest(MINE / "composition.yaml")["world"]["out"]) - set(column("words", "word"))
    assert set(said) == road | mine
    assert {a for a, s in said.items() if s == "added"} == mine - road
    assert {a for a in road - mine if said[a] != "left out"} == set()
    seen = {a.split("(")[0] for f in (ROOT / "scenes").glob("*/golden/*.record.jsonl") for ln in f.read_text().splitlines()[1:] for a in json.loads(ln)["read"]}
    assert not {a for a in seen if said.get(a) == "left out"} - {"signal"}, "a reading said to be left out is in the records"


def test_the_persons_words_are_the_roads():
    said = {w: r["chair"] for w, r in column("words", "word").items()}
    assert set(said) == set(manifest(WORLD / "domains" / "task" / "domain.yaml")["shared"])
    mine = set(manifest(MINE / "wc" / "domain.yaml")["shared"])
    assert {w for w, s in said.items() if s == "same"} == mine & set(said) == {"go_on", "stop_now"}


def test_every_type_has_its_line():
    said = {t: r["chair"] for t, r in column("types", "type").items()}
    road, mine = types(FAMILY / "tick_types.llp", FAMILY / "capacity.llp"), types(MINE / "tick_types.llp", MINE / "capacity.llp")
    assert set(said) == set(road) | set(mine)
    for t, s in said.items():
        assert s == ("added" if t not in road else "left out" if t not in mine else "same" if road[t] == mine[t] else "parameter"), t


def test_the_rss_values_are_the_librarys():
    from semantic_world.lane import VCLASS
    assert {k: (r["road"], r["chair"]) for k, r in column("dynamics", "RSS value").items()} == \
        {k: (str(VCLASS["passenger"][k]), str(VCLASS["wheelchair"][k])) for k in VCLASS["passenger"]}


def test_the_count_at_the_top_is_the_tables():
    n = [r["chair"] for t in ("rules", "commands", "readings", "words", "types") for r in table(t)] + \
        [re.search(r"\| (same|parameter|left out|added|deviates) \|", ln)[1] for t in ("dynamics", "numbers")
         for ln in (ROOT / "ROAD.md").read_text().split("<!-- table: %s -->" % t)[1].split("\n\n")[0].splitlines()[3:] if ln]
    assert ", ".join("%d %s" % (n.count(k), k) for k in ("same", "parameter", "added", "left out", "deviates")) + "." in (ROOT / "ROAD.md").read_text()


# ── the zone, as the road's host states it ──

def roads_zone(prio, who):
    """What the road's own host says of a zone 10 m ahead at 1 m/s: a chair's lane w and a crossing lane c."""
    sys.path.insert(0, str(WORLD / "world"))
    try:
        import road_facts
    finally:
        sys.path.pop(0)
    from semantic_world import lane, situation
    lm = lane.LaneMap([lane.Lane("w", 50.0), lane.Lane("c", 80.0)], [lane.Zone("z", {"w": (30.0, 34.0), "c": (40.0, 44.0)}, priority={"ego": "w", "obj": "c"}[prio])])
    ego = lane.Mover("ego", "w", 20.0, dyn=lane.dynamics_for("wheelchair", v=1.0, ego=True), route=["w"], length=1.1, vclass="wheelchair")
    cars = [lane.Mover("car", "c", 10.0, dyn=lane.dynamics_for("passenger", v=3.0), route=["c"])] if who == "coming" else []
    return set(road_facts.facts(lm, ego, 1.0, cars, situation.Situation())[0])


@pytest.mark.parametrize("prio", ["ego", "obj"])
@pytest.mark.parametrize("who", ["coming", "free"])
def test_a_zone_is_stated_as_the_roads_host_states_it(prio, who):
    names = {a.split("(")[0] for a in motion.zone_ahead("near", "obj", "coming")} | {"zfree", "zclear", "cross_settled", "by_game"}
    assert {a for a in roads_zone(prio, who) if a.split("(")[0] in names} == set(motion.zone_ahead("near", prio, who))


def test_without_by_rule_s10_fails(monkeypatch):
    """The trap of the newer rules: the host that forgets it gets no error, but a chair that speeds up where it must yield."""
    whole = motion.zone_ahead
    monkeypatch.setattr(motion, "zone_ahead", lambda *a: {k: n for k, n in whole(*a).items() if not k.startswith("by_rule")})
    sc, head, ticks, _ = record.play_image("S10", ROOT / "scenes" / "S10" / "S10.atoms")
    assert all(t["rule"] != "yield_zone" for t in ticks) and ticks[8]["rule"] in ("accel", "keep_limit") and ticks[8]["moved"]
    from world import cards
    assert not next(c for c in cards.evaluate(sc, record.expect_of(ROOT / "scenes" / "S10", "S10"), ticks, "wc-member") if c["card"] == "speed")["ok"]


@pytest.mark.parametrize("asked", ["brake_min_correct", "brake_min", "brake_max"])
def test_every_response_that_brakes_holds_the_chair_at_once(asked, tmp_path):
    """The bound is the road's (restrict.bound): brake_max, the hardest, was missed until 2026-12-30."""
    from world import reader
    w = motion.Motion(reader.read(ROOT / "scenes" / "S3" / "S3.atoms"), tmp_path)
    w.read()
    w.tick([("start", "d0"), ("accel", None)])
    w.read()
    w.r["fold"]["resp_lon"] = asked
    assert w.tick([("accel", None)])["by"] == "restrictor" and not w.moved
