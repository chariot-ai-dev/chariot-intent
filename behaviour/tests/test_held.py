"""The motion side's held readings (wc-nav step 3): the way, the bounded wait and the detour it offers, over the real Motion with
a scene's own people and a stand-in for the rules above it. Skipped without the library."""
import tempfile
from pathlib import Path

import pytest

pytest.importorskip("yaml")
pytest.importorskip("semantic_world")
ROOT = Path(__file__).resolve().parent.parent

from world import base, motion, reader  # noqa: E402


def drive(name, a_base=None, commit=None):
    """Plays scene NAME under a stand-in for the rules: go while the way is free, wait while it is held, detour where one is offered;
    from tick COMMIT, over the crossing. → the facts of every tick, and the Motion."""
    sc = reader.read(ROOT / "scenes" / name / ("%s.atoms" % name))
    b = a_base(float(sc.chair["x"]), float(sc.chair["y"]), sc.dt) if a_base else None
    out = []
    with tempfile.TemporaryDirectory(prefix="wc-held-") as wd:
        m = motion.Motion(sc, wd, base=b)
        while not m.over():
            m.read()
            f = dict(m.facts)
            out.append(f)
            cmds = [("reach", "d0")] if len(out) == 1 else []
            offered = [z for z in ("here", "ahead") if "group_in(%s)" % z in f and "waited" in f]
            if commit is not None and len(out) - 1 == commit:
                cmds.append(("commit", "ahead"))
            going = commit is not None and len(out) - 1 >= commit
            cmds.append(("detour", offered[0]) if offered else ("go", None) if going or "way_held" not in f else ("wait", None))
            m.tick(cmds)
        return out, m


def span(facts, atom):
    at = [k for k, f in enumerate(facts) if atom in f]
    return (at[0], at[-1], len(at)) if at else None


@pytest.mark.parametrize("name", ["S7", "S8"])
def test_way_free_and_way_held_are_exact_complements(name):
    facts, _ = drive(name)
    assert all(("way_free" in f) != ("way_held" in f) for f in facts)


def test_a_walker_held_makes_a_blocker_by_role_after_the_bounded_wait_and_the_detour_goes_around_it():
    facts, m = drive("S7")
    first, last, n = span(facts, "walker_close")
    assert n == last - first + 1                              # no chatter
    done = span(facts, "waited")[0]
    assert done - first == motion.WAIT
    assert {"blocked_by(vru1)", "group_in(here)", "way_held"} <= set(facts[done])
    assert m.detours and m.detours[0]["tick"] == done and m.detours[0]["zone"] == "path_a"
    assert not [f for f in facts[done + 1:] if "walker_close" in f or "way_held" in f]    # it is not yielded to again
    assert m.m.cell() == m.goal


def test_no_detour_is_offered_where_it_leaves_no_way_and_the_chair_goes_on_when_the_person_goes():
    facts, m = drive("S8")
    done = span(facts, "waited")
    assert done, "the wait ran out"
    assert all("blocked_by(vru1)" in f and "way_held" in f and not any(a.startswith("group_in") for a in f)
               for f in facts if "waited" in f)
    assert not m.detours
    assert "way_free" in facts[-1] and m.m.cell() == m.goal


class Stuck(base.FakeBase):
    """A mover that will not move, and no track to blame: a mask, a floor stop, a Nav2 failure."""

    def follow(self, path, v, along):
        self.v = 0.0


def test_a_stuck_mover_has_no_way_free_beside_blocked_and_retries_after_a_held_tick():
    facts, _ = drive("S5", Stuck)
    blocked = [k for k, f in enumerate(facts) if "blocked(here)" in f]
    assert blocked
    assert all("way_held" in facts[k] and "way_free" not in facts[k] for k in blocked)
    assert all("way_free" in facts[k + 1] for k in blocked if k + 1 < len(facts))


def test_a_hold_does_not_clear_who_the_planner_gives_way_to():
    facts, _ = drive("S7", base.FakeBase)
    a, b, _ = span(facts, "gives_way(vru1)")
    assert b - a >= 5
    assert not [k for k in range(a, a + 5) if "way_free" in facts[k]]


def test_a_commit_can_clear_only_while_the_walk_outlasts_the_crossing():
    """S1: walk from tick 8, 11 s sure, 13.3 ticks' crossing from the edge: the chair is off it by tick 30 only if it commits by tick 16."""
    facts, _ = drive("S1")
    assert span(facts, "can_clear(ahead)") == (8, 16, 9)


def test_with_no_minimum_walk_only_a_walk_just_begun_can_clear():
    sc = reader.read(ROOT / "scenes" / "S1" / "S1.atoms")
    del sc.header["min_walk"]
    with tempfile.TemporaryDirectory(prefix="wc-held-") as wd:
        m = motion.Motion(sc, wd)
        seen = []
        while not m.over():
            m.read()
            seen += [m.k] if "can_clear(ahead)" in m.facts else []
            m.tick([("reach", "d0"), ("wait", None)])
    assert seen == [8]


def ramps(name, commit):
    facts, _ = drive(name, commit=commit)
    assert all(("on_ramp" in f) != ("off_ramp" in f) for f in facts)
    return [k for k, f in enumerate(facts) if "on_ramp" in f], [k for k, f in enumerate(facts) if "zone_kind(here,crossing)" in f]


def test_the_ramps_are_slow_with_time_to_spare_and_never_against_the_walk():
    assert ramps("S1", 15)[0] == []                           # 7 s of the walk left, 7.8 s to cross with slow ramps
    on, crossing = ramps("S5", 4)                             # no deadline
    assert on and crossing and on[0] == crossing[0] and on[-1] == crossing[-1] and len(on) < len(crossing)
