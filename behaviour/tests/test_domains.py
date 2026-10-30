"""The chair's packages (wc-member step 2): road's rules by name with nothing copied, the manifests' shared lists
equal to road's at the pin, the cancels as their generator writes them, the members' cases through the interface stub, the
traces their goldens, the mover's one function. Needs metis (metispy), metisc and metis-worlds road/domains at the pin
(WC_ROAD_DOMAINS): skipped without them, so only CI's replay job and a full checkout run it."""
import os
import re
import subprocess
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parent.parent
DOMAINS = ROOT / "domains"
ROAD = Path(os.environ.get("WC_ROAD_DOMAINS") or ROOT.parent / "metis-worlds" / "road" / "domains")
METISC = Path(os.environ.get("METISC") or ROOT.parent / "metis-lang" / "src" / "metisc")
needs_road = pytest.mark.skipif(not (ROAD / "responder_domain.llp").is_file(), reason="no road/domains (WC_ROAD_DOMAINS)")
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
@pytest.mark.parametrize("member", ["wc", "nav"])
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
