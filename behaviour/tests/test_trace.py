"""The chair's trace (metis.trace; trace-replay): every scene played by the image under the reader. The goldens stay
byte for byte, each member replays alone from what it applied, with no world, and the golden's `fired` column is the replay's,
tick by tick, member by member: the recorder is the oracle."""
import json
import os
import re
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
pytest.importorskip("metis.trace")
pytest.importorskip("metis_agent")
if not os.environ.get("WC_ROAD_DOMAINS"):
    pytest.skip("no WC_ROAD_DOMAINS", allow_module_level=True)
sys.path.insert(0, str(ROOT))

from metis import trace  # noqa: E402
from world import live, record  # noqa: E402

VARIANTS = sorted(v for _, v, _ in record.variants())


def golden(v):
    lines = (ROOT / "scenes" / v.rstrip("abc") / "golden" / ("%s.record.jsonl" % v)).read_text().splitlines()
    return [json.loads(x) for x in lines[1:]]


def program(img, m):
    """The member's source: its package, or the image's bundle for the generated director."""
    d = img.member_dir(m)
    f = d / ("%s.llp" % m) if d else None
    return f if f and f.is_file() else img.bundle(m) / ("%s.llp" % m)


@pytest.mark.parametrize("v", VARIANTS)
def test_the_trace_replays_to_the_goldens_fired_column(v, tmp_path):
    world, img, _ = live.play(ROOT / "scenes" / v.rstrip("abc") / ("%s.atoms" % v), trace=tmp_path / "t")
    rows = golden(v)
    assert world.rec == rows, "the reader moved the run"
    head = trace.read(tmp_path / "t")[0].header
    assert head["image"] == img.hash and head["composition"] == "chair"
    reps = {m: trace.replay(tmp_path / "t", m, program(img, m)) for m in head["members"]}
    for m, r in reps.items():
        assert r.ok, (v, m, r.divergence)
    specialists = [m for m in head["members"] if m != img.direct]
    for t in rows:
        for m in specialists:
            want = [rule for who, rule in t["fired"] if who == m]
            assert reps[m].fired.get(t["tick"], []) == want, (v, t["tick"], m)
    assert sum(len(t["fired"]) for t in rows) == sum(len(x) for m in specialists for x in reps[m].fired.values())
    assert reps[img.direct].rules


@pytest.mark.parametrize("v", VARIANTS)
def test_the_composition_replays_with_no_candidate_to_the_record(v, tmp_path):
    """The whole bundle on the real Live, the hosts feeding the record, the agent's own relays: every tick's fired rows, takes and commands."""
    from metis_agent.trace import replay_composition
    _, img, _ = live.play(ROOT / "scenes" / v.rstrip("abc") / ("%s.atoms" % v), trace=tmp_path / "t")
    r = replay_composition(tmp_path / "t", live.config(img))
    assert r.ok, (v, r.divergence)
    assert r.ticks == len(golden(v)) and r.checkpoints == len(trace.read(tmp_path / "t")) - 1


@pytest.mark.parametrize("v", ["S1", "S8"])
def test_a_window_of_the_trace_replays_from_its_checkpoint(v, tmp_path):
    from metis_agent.trace import replay_composition
    _, img, _ = live.play(ROOT / "scenes" / v.rstrip("abc") / ("%s.atoms" % v), trace=tmp_path / "t")
    (tmp_path / "t" / "seg-0.jsonl").unlink()         # as the ring drops it
    r = replay_composition(tmp_path / "t", live.config(img))
    assert r.ok, (v, r.divergence)
    assert r.ticks == len(golden(v)) - 20


def domains():
    from metis.catalog import manifests as mc
    return {d.name: d for d in mc.domains(ROOT)}


def test_a_surprise_from_a_trace_fails_in_the_packages_harness_until_it_holds(tmp_path):
    """A case of the planner, written from the trace at a tick: the harness says the world's outcome is not the rules', and passes what the rules do."""
    from metis.catalog import stub
    live.play(ROOT / "scenes" / "S3" / "S3.atoms", trace=tmp_path / "t")
    d = domains()["planner"]
    k = 60
    f = tmp_path / "c.yaml"
    f.write_text(trace.case(tmp_path / "t", "planner", k, after=["tick__done(planner) 1"]))
    r = stub.run_case(d, f)
    assert not r.passed and any("after: tick__done(planner)" in x for b in r.boundaries for x in b.failures)
    f.write_text(trace.case(tmp_path / "t", "planner", k, after=["tick__done(planner) 0"]))
    assert stub.run_case(d, f).passed


def test_blame_finds_a_director_take_on_a_real_trace(tmp_path):
    """The planner lost the controls by a revoke the agent carried: whose it is, on the baseline, before any candidate."""
    _, img, _ = live.play(ROOT / "scenes" / "S3" / "S3.atoms", trace=tmp_path / "t")
    rows = [t for s in trace.read(tmp_path / "t") for t in s.ticks]
    k = next(t["k"] for t in rows for i in t["members"].get("planner", {}).get("seq", ()) if any(x.startswith("-tick__grant(planner") for x in i.get("take", ())))
    r = trace.blame(tmp_path / "t", "planner", k, ["tick__grant(planner,controls)"], program(img, "planner"))
    assert r["verdict"] == "not this package's" and r["atoms"][0]["last"]["by"] == "relay" and r["atoms"][0]["last"]["k"] == k


def test_a_candidate_on_the_chair_is_judged_on_a_copy_with_the_image_relinked(tmp_path):
    """One member's rule added: the image links again on the copy, its fired diff from the first tick it is enabled, the repo untouched."""
    from metis_agent.trace import fired_diff
    live.play(ROOT / "scenes" / "S1" / "S1.atoms", trace=tmp_path / "t")
    src = (ROOT / "domains" / "wc" / "wc.llp").read_text()
    cand = src + """
stage act {
  %% A second way to the crossing: the same reading, another rule.
  hand_over_too [dyn] : on * $leg_end(C) -o off.
}
"""

    def config(root):
        return live.config(live.built(Path(root) / "domains"))
    r = fired_diff(tmp_path / "t", "wc", cand, ROOT, config)
    assert r["baseline"] and r["rules"] == ["hand_over_too"] and r["receipt"]["moved"] == ["wc"]
    assert r["first_enabled"]["rule"] == "hand_over_too[C=crossing]" and r["first_fired_diff"]["member"] == "wc"
    assert r["first_fired_diff"]["k"] == r["first_enabled"]["k"]
    assert (ROOT / "domains" / "wc" / "wc.llp").read_text() == src


LATE = """
stage safety {
  %% The zone ahead is another's and comes too late to stop for: I ease off, {R}.
  brake_late [dyn] : $busy * $tick__grant(planner, controls) * $late(nextzone) * $zprio(nextzone, obj) * $soft(R) * now -o ().
}
"""
BESIDE = """
pred went_on : planner.
stage progress {
  %% I go on, by a rule beside the ones that say how.
  go_on [dyn] : go -o went_on.
}
"""


def family_judged(tmp_path, pack):
    """A pack on the road family's own unit, judged on the chair's trace, the road as the family's other consumer."""
    import semantic_world
    from metis_agent.trace import judge
    live.play(ROOT / "scenes" / "S3" / "S3.atoms", trace=tmp_path / "t")
    family = Path(os.environ["WC_ROAD_DOMAINS"])
    road = Path(semantic_world.__file__).resolve().parents[3] / "road"
    os.environ["METIS_HOME"] = str(family)
    before = (family / "planner_domain.llp").read_text()
    e = judge(tmp_path / "t", "planner", pack, ROOT, lambda root: live.config(live.built(Path(root) / "domains")), composition="domains",
              unit=family / "planner_domain.llp", consumers=[("road", road, "domains")])
    assert (family / "planner_domain.llp").read_text() == before, "the family itself is not touched"
    return e


def test_a_pack_on_the_family_is_judged_on_a_copy_with_its_other_consumers_goldens(tmp_path):
    e = family_judged(tmp_path, LATE)
    assert e["unit"] == "METIS_HOME/planner_domain.llp" and e["rules"] == ["brake_late"], e.get("reasons")
    assert e["receipt"]["moved"] == ["planner"] and e["receipt"]["ei_holds"]
    assert e["goldens"]["ran"]["planner"] >= 5 and e["goldens"]["ran"]["road/planner"] >= 5
    assert e["verdict"] == "accepted", e["reasons"]
    # a family's case of the lane change, the car's unit: not this consumer's, by the rule it expects; listed, never counted
    assert any(x["file"] == "lead_lanes_free.yaml" and x["member"] == "planner" and "change" in x["why"] for x in e["goldens"]["skipped"]), e["goldens"]["skipped"]
    assert not any("lead_lanes_free" in x for x in e["goldens"]["already_failing"])
    own = len(list((ROOT / "domains" / "planner" / "cases").glob("*.yaml")))   # the chair's own cases, which the road does not run
    skipped = [x for x in e["goldens"]["skipped"] if x["member"] == "planner"]
    assert own and e["goldens"]["ran"]["planner"] == e["goldens"]["ran"]["road/planner"] - len(skipped) + own
    # every one skipped expects a rule of the car's own units, the lane change or the game at a zone, which the chair does not include
    cars = "".join((Path(os.environ["WC_ROAD_DOMAINS"]) / f).read_text() for f in ("change.llp", "levelk.llp"))
    rules = {x["why"].split("it expects ")[1].split(",")[0] for x in skipped}
    assert all(re.search(r"^\s+(qui )?%s \[" % r, cars, flags=re.M) for r in rules), rules


def test_a_pack_dropping_a_command_the_composition_declares_is_refused_by_the_link(tmp_path):
    e = family_judged(tmp_path, "drop accel\n")
    assert e["verdict"] == "refused" and "accel is produced by no member" in " ".join(e["reasons"]), e["reasons"]


def test_a_pack_on_the_family_a_consumers_golden_refuses_is_refused_naming_the_consumer(tmp_path):
    e = family_judged(tmp_path, BESIDE)
    assert e["verdict"] == "refused" and "the family's consumer road" in " ".join(e["reasons"]), e["reasons"]
    assert any(x.get("consumer") == "road" and x["file"] == "drive.yaml" for x in e["goldens"]["failed"])


def test_asking_a_trace_of_an_agent_without_the_reader_is_refused(tmp_path, monkeypatch):
    monkeypatch.setattr(live, "has_reader", lambda: False)
    with pytest.raises(SystemExit) as e:
        record.trace(tmp_path, ["S1"])
    assert "no trace would be written" in str(e.value) and "metis-agent " in str(e.value) and e.value.code
    assert not (tmp_path / "S1").exists()


def test_a_live_that_ignores_the_trace_key_is_refused(tmp_path, monkeypatch):
    from metis_agent import service as S
    init = S.Live.__init__

    def older(self, cfg, llm, emit=None):
        init(self, dict((k, v) for k, v in cfg.items() if k != "trace"), llm, emit)
        del self.tracer
    monkeypatch.setattr(S.Live, "__init__", older)
    with pytest.raises(SystemExit, match="this Live ignored the config's trace:"):
        record.trace(tmp_path, ["S1"])


def test_a_command_says_the_rule_and_its_bindings(tmp_path):
    live.play(ROOT / "scenes" / "S1" / "S1.atoms", trace=tmp_path / "t")
    cmds = [o for s in trace.read(tmp_path / "t") for t in s.ticks for o in t["members"].get("wc", {}).get("out", ()) if isinstance(o, dict)]
    assert {"rule": "start[D=d0]", "kind": "start", "args": ["d0"]} in cmds


def test_a_checkpoint_says_the_scene_and_its_tick(tmp_path):
    live.play(ROOT / "scenes" / "S1" / "S1.atoms", trace=tmp_path / "t")
    segs = trace.read(tmp_path / "t")
    assert [s.k0 for s in segs] == [0, 20]
    assert segs[1].checkpoint["world"] == {"scene": "S1", "tick": 20, "t": 10.0}
