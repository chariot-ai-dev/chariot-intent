"""The chair's packages (wc-member step 2): road's rules by name with nothing copied, the manifests' shared lists
equal to road's at the pin, the cancels as their generator writes them, the members' cases through the interface stub, the
traces their goldens, the mover's one function. Needs metis (metispy), metisc and the road FAMILY, metis-catalog
domains/road at the pin (world/catalog.pin; WC_ROAD_DOMAINS): skipped without them, so only CI's replay job and a full
checkout run it. road-family: the family moved from metis-worlds road/domains to the catalog; the chair's
planner includes planner_domain.llp alone (no change.llp: the sidewalk has no lanes to change), DESIGN amendment 8."""
import os
import re
import subprocess
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parent.parent
DOMAINS = ROOT / "domains"
ROAD = Path(os.environ.get("WC_ROAD_DOMAINS") or ROOT / ".deps" / "metis-catalog" / "domains" / "road")
METISC = Path(os.environ.get("METISC") or ROOT / ".deps" / "metis-lang" / "src" / "metisc")
needs_road = pytest.mark.skipif(not (ROAD / "responder_domain.llp").is_file(), reason="no road family (WC_ROAD_DOMAINS = metis-catalog domains/road)")
needs_metisc = pytest.mark.skipif(not METISC.is_file() or not (ROAD / "responder_domain.llp").is_file(),
                                  reason="no metisc or no road/domains")


def env():
    return {**os.environ, "METIS_HOME": str(ROAD), "METIS_CATALOG": str(ROOT)}   # the root: the bases' place is the home


def manifest(p):
    return yaml.safe_load(Path(p).read_text())


@needs_road
@pytest.mark.parametrize("member", ["responder", "planner"])
def test_a_road_member_is_road_by_name_with_its_shared_list(member):
    mine, road = manifest(DOMAINS / member / "domain.yaml"), manifest(ROAD / member / "domain.yaml")
    assert mine["shared"] == road["shared"]
    assert mine["status"] == road["status"] and mine["gating"] == road["gating"]
    text = (DOMAINS / member / ("%s.llp" % member)).read_text()
    assert 'include "%s_domain.llp"' % member in text
    assert "stage " not in text and "[dyn]" not in text                # the rules are road's: none is copied here
    assert not (DOMAINS / ("%s_domain.llp" % member)).exists()


@pytest.mark.parametrize("member", ["nav", "wc"])
def test_the_members_cancels_are_as_their_generator_writes_them(member):
    protocol_stub = pytest.importorskip("metis.catalog.protocol_stub")
    text = (DOMAINS / ("%s_domain.llp" % member)).read_text()
    assert protocol_stub.BEGIN in text
    assert protocol_stub.refresh(text, member, world=protocol_stub.world_private(DOMAINS / member / "domain.yaml")) == text


@needs_road
@pytest.mark.parametrize("member", ["wc", "nav", "planner"])
def test_the_members_own_cases_pass_through_the_interface_stub(member, monkeypatch):
    stub = pytest.importorskip("metis.catalog.stub")
    manifests = pytest.importorskip("metis.catalog.manifests")
    for k, v in env().items():
        monkeypatch.setenv(k, v)
    d = next(d for d in manifests.domains(ROOT) if d.name == member)
    rs = stub.run_package(d)
    assert rs, "%s: cases/ holds no case" % member
    assert all(r.passed for r in rs), stub.render(rs)


@needs_metisc
@pytest.mark.parametrize("member", ["responder", "planner", "nav", "wc"])
def test_the_packages_trace_is_its_golden(member):
    r = subprocess.run([str(METISC), "--run", str(DOMAINS / member / ("%s.llp" % member))], stdin=subprocess.DEVNULL,
                       capture_output=True, text=True, env=env())
    assert r.returncode == 0, r.stderr
    assert r.stdout == (DOMAINS / "goldens" / "traces" / ("%s.txt" % member)).read_text()


@needs_metisc
def test_the_composition_links():
    r = subprocess.run([str(METISC), "--link", "composition.yaml", "--check"], cwd=DOMAINS, capture_output=True, text=True,
                       env=env())
    assert r.returncode == 0, r.stdout + r.stderr
    assert "image chair v-%s\n" % (DOMAINS / "image.golden").read_text().strip() in r.stdout


def rules(member):
    """A member's rules, {name: the atoms' names on both sides}, and the world readings it declares (the preds above its own)."""
    text = (DOMAINS / ("%s_domain.llp" % member)).read_text()
    found = {m[0]: set(re.findall(r"\$?(\w+)(?:\([^)]*\))?\s*(?:\*|-o|$)", "%s -o %s" % (m[1], m[2]))) - {"o"}
             for m in re.findall(r"^\s*(?:qui )?(\w+) \[dyn\] : (.*?) -o (.*?)\.(?:\s*%.*)?$", text, flags=re.M)}
    head = text[text.index("namespace"):text.index("% the member's own")]
    return found, set(re.findall(r"^pred (\w+)", head, flags=re.M))


@pytest.mark.parametrize("member", ["nav", "wc"])
def test_a_members_shared_list_is_what_its_rules_read_and_emit(member):
    found, declared = rules(member)
    atoms = set().union(*found.values())
    shared = manifest(DOMAINS / member / "domain.yaml")["shared"]
    assert {a for a, d in shared.items() if d == "world-private"} == declared == atoms & declared
    assert {a for a, d in shared.items() if d == "out"} == {a for a in atoms if a.startswith("tick__") and a not in ("tick__gen", "tick__release", "tick__grant", "tick__cancel")}


def test_people_are_navs_and_the_crossing_is_wcs():
    wc, nav = rules("wc")[0], rules("nav")[0]
    assert not set().union(*wc.values()) & {"group_ahead", "group_in", "blocked", "blocked_by", "walker_close", "walker_gone", "at_ease",
                                            "waited", "path_open", "slowing", "yielding", "holding", "detouring"}
    assert not set().union(*nav.values()) & {"zone_kind", "zone_signal", "unsignalled", "at_edge", "short_of_edge", "no_crossing_ahead",
                                             "consent", "pairs_safe", "walker_top", "cyclists_clear", "person_clear", "goal_reach", "veto",
                                             "asked_go", "approach", "commit", "on_crossing", "uncommitted"}
    assert {"to_slow", "to_yield", "to_blocked", "to_blocked_by", "to_blocked_still", "slow", "yield_walker", "wait_group", "detour"} <= set(nav)
    assert not set(wc) & set(nav) - {"decide", "back", "drop", "again", "cancel", "cancel_none", "released"}


def test_a_world_reading_no_member_reads_is_a_reading_for_the_cards():
    comp = manifest(DOMAINS / "composition.yaml")
    read = set().union(*({a for a, d in manifest(DOMAINS / m / "domain.yaml")["shared"].items() if d == "world-private"} for m in comp["specialists"]))
    # the mover's: no rule reads them, the record and step 4's cards do (the architect on wc-motion step 3); the stop is the director's
    assert set(comp["world"]["out"]) - read == {"arrived", "moving", "gives_way", "tick__stop"}


def test_the_chair_talks_to_the_mover_through_one_function():
    text = (ROOT / "world" / "motion.py").read_text()
    calls = set(re.findall(r"self\.m\.(\w+)\(", text))
    assert calls <= {"interpret", "advance", "causes", "route", "band", "pose", "cell", "_toward"}, calls   # MOTION §2


def test_the_behaviour_side_reaches_the_motion_side_through_its_one_way_in():
    text = (ROOT / "world" / "chair.py").read_text()
    calls = set(re.findall(r"self\.world\.(\w+)\(", text)) | set(re.findall(r"\bw\.(\w+)\(", text))
    assert calls <= {"tick", "read", "over", "refusal"}, calls
    assert not re.findall(r"self\.m\.\w+\(|self\.h\.\w+\(", text)


def test_the_plans_motion_list_is_the_worlds_ports_that_cross():
    comp = manifest(DOMAINS / "composition.yaml")
    plan = manifest(DOMAINS / "plans" / "chair.yaml")                    # a port left out never crosses, and no error says so
    hosted = {"consent", "asked_go", "goal_reach", "veto"}               # the person's: nothing of them crosses (MOTION §7.2)
    assert sorted(plan["processes"]["motion"]["world"]) == sorted(comp["world"]["in"] + [p for p in comp["world"]["out"] if p not in hosted])
