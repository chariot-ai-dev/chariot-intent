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


@pytest.mark.parametrize("member", ["nav"])                          # wc holds nothing a stop could take
def test_the_members_cancels_are_as_their_generator_writes_them(member):
    protocol_stub = pytest.importorskip("metis.catalog.protocol_stub")
    text = (DOMAINS / ("%s_domain.llp" % member)).read_text()
    assert protocol_stub.BEGIN in text
    assert protocol_stub.refresh(text, member, world=protocol_stub.world_private(DOMAINS / member / "domain.yaml")) == text


@needs_road
@pytest.mark.parametrize("member", ["wc", "nav", "planner", "park", "stream"])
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
@pytest.mark.parametrize("member", ["responder", "planner", "nav", "wc", "park", "stream"])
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


def test_people_are_navs_and_the_road_is_wcs():
    wc, nav = rules("wc")[0], rules("nav")[0]
    assert not set().union(*wc.values()) & {"group_ahead", "group_in", "blocked", "blocked_by", "walker_close", "walker_gone",
                                            "waited", "path_open", "yielding", "holding", "detouring"}
    assert not set().union(*nav.values()) & {"leg_end", "may_start", "no_start", "person_drives", "goal_reach", "place", "go_on", "stop_now", "asked_go", "on", "off"}
    assert {"to_yield", "to_blocked", "to_blocked_by", "to_blocked_still", "slow", "yield_walker", "wait_group", "detour"} <= set(nav)
    assert not set(wc) & set(nav)


def test_no_rule_of_the_chairs_takes_it_over_a_road():
    """wc takes no controls and commits to nothing; only a person's word turns the self-driving on; and no port of the mover opens a road."""
    wc = rules("wc")[0]
    text = (DOMAINS / "wc_domain.llp").read_text()
    assert not {a for atoms in wc.values() for a in atoms if a.startswith("tick__")}
    on = re.findall(r"^  (\w+) \[dyn\] : (.*?) -o on\.", text, flags=re.M)
    assert [n for n, _ in on] == ["start"] and "go_on" in on[0][1].split(" * ") and "$may_start" in on[0][1]
    comp = manifest(DOMAINS / "composition.yaml")
    assert not {"commit", "consent", "zone_signal", "zone_kind", "unsignalled"} & set(comp["world"]["in"] + comp["world"]["out"])


def test_a_world_reading_no_member_reads_is_a_reading_for_the_cards():
    comp = manifest(DOMAINS / "composition.yaml")
    read = set().union(*({a for a, d in manifest(DOMAINS / m / "domain.yaml")["shared"].items() if d == "world-private"} for m in comp["specialists"]))
    # the mover's: no rule reads them, the record and step 4's cards do (the architect on wc-motion step 3); the stop is the director's;
    # way_held is the other half of way_free, which nav reads
    assert set(comp["world"]["out"]) - read == {"arrived", "moving", "gives_way", "tick__stop", "way_held"}


def test_the_chair_talks_to_the_mover_through_one_function():
    text = (ROOT / "world" / "motion.py").read_text()
    calls = set(re.findall(r"self\.m\.(\w+)\(", text))
    assert calls <= {"interpret", "advance", "by_person", "room_away", "causes", "route", "band", "pose", "cell", "stands", "there", "look", "find", "points"}, calls   # MOTION §2


def test_the_behaviour_side_reaches_the_motion_side_through_its_one_way_in():
    text = (ROOT / "world" / "chair.py").read_text()
    calls = set(re.findall(r"self\.world\.(\w+)\(", text)) | set(re.findall(r"\bw\.(\w+)\(", text))
    assert calls <= {"tick", "read", "over", "refusal"}, calls
    assert not re.findall(r"self\.m\.\w+\(|self\.h\.\w+\(", text)


def test_the_plans_motion_list_is_the_worlds_ports_that_cross():
    comp = manifest(DOMAINS / "composition.yaml")
    plan = manifest(DOMAINS / "plans" / "chair.yaml")                    # a port left out never crosses, and no error says so
    hosted = {"asked_go", "goal_reach", "place", "go_on", "stop_now"}               # the person's: nothing of them crosses (MOTION §7.2)
    assert sorted(plan["processes"]["motion"]["world"]) == sorted(comp["world"]["in"] + [p for p in comp["world"]["out"] if p not in hosted])


BANDS = ("slow_near", "creep", "wait_near", "hand_over_road", "hand_over_object")


@needs_metisc
@pytest.mark.parametrize("name", BANDS)
def test_a_band_with_no_rule_is_found_by_the_cases(name, monkeypatch, tmp_path):
    """The mutation: the rule for one band is gone, and a case of the member's own must fail."""
    import shutil
    stub = pytest.importorskip("metis.catalog.stub")
    manifests = pytest.importorskip("metis.catalog.manifests")
    root = tmp_path / "behaviour"
    shutil.copytree(ROOT, root, ignore=shutil.ignore_patterns("scenes", "tests", "docs", ".deps", "__pycache__"))
    for k, v in env().items():
        monkeypatch.setenv(k, v.replace(str(ROOT), str(root)) if isinstance(v, str) else v)
    member = "wc" if name.startswith("hand") else "nav"
    f = root / "domains" / ("%s_domain.llp" % member)
    text, n = re.subn(r"^  %%%% .*\n  %s \[dyn\].*\n" % name, "", f.read_text(), flags=re.M)
    assert n == 1
    d = next(d for d in manifests.domains(root) if d.name == member)
    assert all(r.passed for r in stub.run_package(d))
    f.write_text(text)
    assert not all(r.passed for r in stub.run_package(d))
