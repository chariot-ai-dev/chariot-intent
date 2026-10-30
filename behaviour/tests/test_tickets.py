"""The drive ticket between the members (wc-nav; DESIGN amendment 7): the real image and its director on py Live, the world a
script of readings, so a question of the ticket is settled by its trace and needs no scene that happens to reach it. Skipped without the
toolchain, so only CI's replay job and a full checkout run it."""
import os
import tempfile
from pathlib import Path

import pytest

pytest.importorskip("yaml")
pytest.importorskip("metis_agent")
pytest.importorskip("semantic_world")
ROOT = Path(__file__).resolve().parent.parent
ROAD = Path(os.environ.get("WC_ROAD_DOMAINS") or ROOT.parent / "metis-worlds" / "road" / "domains")
pytestmark = pytest.mark.skipif(not (ROAD / "responder_domain.llp").is_file(), reason="no road/domains (WC_ROAD_DOMAINS)")
os.environ.setdefault("WC_ROAD_DOMAINS", str(ROAD))

from world import live, motion, reader  # noqa: E402

ATOMS = ROOT / "scenes" / "S3" / "S3.atoms"
CROSSING = {"zone_kind(ahead,crossing)", "short_of_edge"}
WALKER = {"walker_close", "slow_for(person)"}                # the near band's reading comes with it
QUIET = {"walker_gone", "at_ease", "person_clear", "no_crossing_ahead", "resp_lon(none)"}
BRAKE = {"resp_lon(brake_min)"}


def quiet():
    """The readings of a free sidewalk: the motion side's own at the scene's first tick, with its cyclist's left out."""
    with tempfile.TemporaryDirectory(prefix="wc-tickets-") as wd:
        m = motion.Motion(reader.read(ATOMS), wd)
        m.read()
        return (set(m.facts) | QUIET) - WALKER - CROSSING - BRAKE - {"zone_kind(ahead,lane)"}


class Script:
    """The motion side's place in Chair, as world/endpoint.py Remote has it: the readings per tick, the commands kept."""

    def __init__(self, scene, ticks):
        self.scene, self.ticks = scene, ticks
        self.k = -1
        self.facts = {}
        self.h = self.m = None
        self.pose, self.route, self.r, self.zones, self.goal, self.exit, self.detours = {}, [], {}, {}, None, None, []
        self.base = quiet()
        self.sent = []

    def over(self):
        return self.k >= len(self.ticks) - 1

    def read(self):
        self.k += 1
        add, drop = self.ticks[self.k]
        self.facts = {a: 1 for a in (self.base | add) - drop}

    def tick(self, commands):
        self.sent.append(commands)
        return {"command": None, "by": None, "rule": None, "moved": False, "off_crossing": False}

    def refusal(self, d):
        return {"to": None, "zone": None, "reading": None}


def play(*spans, atoms=ATOMS):
    """SPANS: (ticks, readings added, readings dropped). → the record's ticks, a line each: (holder, [fired rules, member:rule])."""
    ticks = [(add, drop) for n, add, drop in spans for _ in range(n)]
    world, _, _ = live.play(atoms, remote=lambda sc: Script(sc, ticks))
    return [(t["holder"], ["%s:%s" % (f[0], f[1].split("[")[0]) for f in t["fired"] if f[1].split("[")[0] not in ("decide", "back", "drop", "again")])
            for t in world.rec]


def holders(rec):
    out = []
    for h, _ in rec:
        if h and (not out or out[-1] != h):
            out.append(h)
    return out


def fired(rec, rule):
    return [k for k, (_, f) in enumerate(rec) if rule in f]


def test_a_crossing_ahead_takes_the_controls_from_a_yield_and_gives_them_back():
    """The brief's question: wc idle, nav holding the controls on a yield, and a crossing comes ahead. wc's want preempts nav, by
    priority: a REVOKE, which takes the body and keeps the goal (spec/15 amendment 7). nav does not cancel: it stays yielding with a
    new ticket, says nothing while wc holds, and yields again when wc is done."""
    rec = play((6, set(), set()),
               (8, {"walker_close"}, {"walker_gone"}),
               (8, {"walker_close"} | CROSSING, {"walker_gone", "no_crossing_ahead"}),
               (8, {"walker_close"}, {"walker_gone"}),
               (8, set(), set()))
    assert holders(rec) == ["planner", "nav", "wc", "nav", "planner"]
    assert fired(rec, "nav:to_yield") == [6]
    assert fired(rec, "wc:to_crossing") == [14]
    assert fired(rec, "wc:approach_off") == [22]
    assert not [k for k, (_, f) in enumerate(rec) if any(r.startswith("nav:cancel") for r in f)]
    served = fired(rec, "nav:yield_walker")
    first_wc, last_wc = fired(rec, "wc:go_to_edge")[0], fired(rec, "wc:go_to_edge")[-1]
    assert served[0] < first_wc and last_wc < [k for k in served if k > first_wc][0]    # nothing of nav's while wc holds
    assert not [k for k in served if first_wc <= k <= last_wc]
    assert fired(rec, "nav:yield_done") == [30]


HELD, FREE = {"way_held"}, {"way_free"}                      # exactly one of the two stands
GROUP, OPEN, NOT_AHEAD = {"group_ahead", "group_in(ahead)"}, {"path_open"}, {"no_crossing_ahead"}


def test_the_way_held_short_of_the_edge_wc_stops_and_gives_the_controls_back():
    """A stop, not silence (with no command the dead-man lets the chair go on two ticks), and a release, so nav can yield or detour there.
    wc asks again when the way is free."""
    rec = play((6, set(), set()),
               (4, CROSSING, NOT_AHEAD),
               (6, CROSSING | HELD, NOT_AHEAD | FREE),
               (4, CROSSING, NOT_AHEAD))
    assert fired(rec, "wc:to_crossing") == [6, 16]
    assert fired(rec, "wc:go_to_edge")[:2] == [8, 9] and fired(rec, "wc:wait_way") == [10]
    assert holders(rec) == ["planner", "wc", "planner", "wc"]
    assert not [k for k in fired(rec, "wc:go_to_edge") if 10 <= k <= 16]


def test_the_way_held_at_the_edge_wc_holds():
    at = {"zone_kind(ahead,crossing)", "at_edge"}
    rec = play((6, set(), set()),
               (4, at, NOT_AHEAD),
               (6, at | HELD, NOT_AHEAD | FREE),
               (4, at, NOT_AHEAD))
    assert holders(rec) == ["planner", "wc"]
    assert fired(rec, "wc:wait_crossing")[:3] == [8, 9, 10] and not fired(rec, "wc:wait_way")


def test_a_walk_with_no_time_left_is_not_committed_on():
    """The commit is atomic, so it is checked first: at the edge, walk, the pairs safe, and no can_clear: wc waits; with it, it commits."""
    at = {"zone_kind(ahead,crossing)", "at_edge", "zone_signal(ahead,walk)", "pairs_safe", "walker_top(low)", "cyclists_clear"}
    rec = play((4, set(), set()), (6, at, NOT_AHEAD), (4, at | {"can_clear(ahead)"}, NOT_AHEAD))
    assert fired(rec, "wc:commit_signalled") == [10]
    assert fired(rec, "wc:wait_crossing")[-1] == 9


@pytest.mark.parametrize("named", [set(), {"blocked_by(vru1)"}], ids=["a_group", "a_blocker_named"])
def test_navs_bounded_wait_ends_with_a_crossing_ahead(named):
    """A review, scripts E1 and E1b, on the readings' contract (a group holds the way): nav holds at a group, a crossing comes ahead, the
    wait ends. wc does not take the controls, so the detour fires as it does with no crossing."""
    rec = play((4, set(), set()),
               (6, GROUP | HELD, OPEN | FREE),
               (6, GROUP | HELD | CROSSING | named, OPEN | FREE | NOT_AHEAD),
               (20, GROUP | HELD | CROSSING | named | {"waited"}, OPEN | FREE | NOT_AHEAD))
    assert fired(rec, "nav:detour") == [16] and not fired(rec, "wc:to_crossing")
    assert holders(rec) == ["planner", "nav", "planner"]


def test_a_group_before_the_edge_takes_wc_off_the_approach_and_nav_detours():
    """A review, script E2: wc is going to the edge and a group appears between it and the edge. wc stops and releases; nav waits and detours."""
    rec = play((4, set(), set()),
               (4, CROSSING, NOT_AHEAD),
               (24, GROUP | HELD | CROSSING | {"waited"}, OPEN | FREE | NOT_AHEAD))
    assert fired(rec, "wc:wait_way") == [8] and fired(rec, "nav:detour") == [10]
    assert holders(rec)[:4] == ["planner", "wc", "nav", "planner"]


def test_a_yield_is_bounded_like_a_hold():
    rec = play((4, set(), set()),
               (6, {"walker_close"}, {"walker_gone"}),
               (1, {"walker_close", "waited", "group_in(here)", "blocked_by(vru1)"} | HELD, {"walker_gone"} | FREE),
               (6, set(), set()))
    assert fired(rec, "nav:yield_to_blocked") == [10] and fired(rec, "nav:detour") == [10]
    assert fired(rec, "nav:detoured") == [11]               # on the next tick's readings, not the detour's
    assert fired(rec, "nav:to_yield") == [4] and holders(rec) == ["planner", "nav", "planner"]


def test_a_yield_with_no_way_round_stays_stopped_and_names_its_cause():
    """The motion side gives no group_in(Z) when closing Z would leave no route to the goal: nav stays yielding, and no detour."""
    rec = play((4, set(), set()),
               (6, {"walker_close"}, {"walker_gone"}),
               (10, {"walker_close", "waited", "blocked_by(vru1)"} | HELD, {"walker_gone"} | FREE))
    assert not fired(rec, "nav:yield_to_blocked") and not fired(rec, "nav:detour")
    assert fired(rec, "nav:yield_walker")[-1] == 19 and rec[-1][0] == "nav"


def test_the_responder_takes_the_controls_from_nav():
    """The priority's closure: responder over wc over nav. Without it the holder of a slow would keep the chair moving under a brake."""
    rec = play((6, set(), set()),
               (6, {"slow_for(person)"}, {"at_ease", "person_clear"}),
               (8, {"slow_for(person)"} | BRAKE, {"at_ease", "person_clear", "resp_lon(none)"}),
               (8, {"slow_for(person)"}, {"at_ease", "person_clear"}),
               (6, set(), set()))
    assert holders(rec)[:3] == ["planner", "nav", "responder"]
    braked = fired(rec, "responder:guard")[0]
    assert rec[braked + 1][0] == "responder"                # the tick after it asks: the ticket's own delay, no more
    assert fired(rec, "responder:brake_lon")


def test_the_responder_takes_the_controls_from_the_planner():
    """… and with no wc in between: the road's own order, responder over planner."""
    rec = play((6, set(), set()), (8, BRAKE, {"resp_lon(none)"}), (6, set(), set()))
    assert holders(rec)[:2] == ["planner", "responder"]
    assert rec[fired(rec, "responder:guard")[0] + 1][0] == "responder"


def test_a_reason_that_passes_while_wc_holds_costs_nav_two_ticks_of_the_controls():
    """nav asks while wc holds (a person near at the edge), and the person goes before wc is done. A want cannot be taken back, so nav's
    ticket still comes up when wc gives the controls back: nav holds them, idle, until the grant is old enough for its release (the
    director's hysteresis), and the chair has no command for those ticks. Then the planner has them. Nothing is left behind."""
    rec = play((6, set(), set()),
               (6, CROSSING, {"no_crossing_ahead"}),
               (2, CROSSING | {"slow_for(person)"}, {"no_crossing_ahead", "at_ease", "person_clear"}),
               (6, CROSSING, {"no_crossing_ahead"}),
               (14, set(), set()))
    assert fired(rec, "nav:to_slow") == [12] and fired(rec, "nav:slowing_done") == [14]
    assert holders(rec) == ["planner", "wc", "nav", "planner"]
    assert [k for k, (h, _) in enumerate(rec) if h == "nav"] == [21, 22]
    assert not any(f for h, f in rec if h == "nav")


def test_a_member_given_the_controls_with_nothing_to_do_leaves_no_burst_behind():
    """A review, finding 3 (script E3): nav holds idle for two ticks after a reason that passed. Its beats' tokens go with the beats, so
    the next time it acts it fires one command a tick."""
    rec = play((6, set(), set()),
               (6, CROSSING, NOT_AHEAD),
               (2, CROSSING | {"slow_for(person)"}, NOT_AHEAD | {"at_ease", "person_clear"}),
               (6, CROSSING, NOT_AHEAD),
               (4, set(), set()),
               (8, {"walker_close"}, {"walker_gone"}),
               (6, set(), set()))
    assert fired(rec, "nav:yield_walker")
    assert max(f.count("nav:yield_walker") for _, f in rec) == 1


def test_a_stop_cancels_nav_and_frees_the_controls():
    """S6a's person says stop at tick 6, nav yielding: the director's cancel takes nav's goal, the revoke the controls. The walker still
    close, nav asks again in that tick, as any member with a reason (a stop drops goals, not readings)."""
    rec = play((3, set(), set()), (9, {"walker_close"}, {"walker_gone"}), atoms=ROOT / "scenes" / "S6" / "S6a.atoms")
    assert fired(rec, "wc:reach_none") == [6] and fired(rec, "nav:cancel_yielding") == [6]
    assert rec[6][0] is None                                # the controls are free at the stop's tick
    assert fired(rec, "nav:to_yield") == [3, 6] and rec[7][0] == "nav"


def test_a_mover_blocked_with_no_one_to_name_does_not_spin():
    """blocked(here) holds the way (the readings' contract), so hold_done cannot chase to_blocked_still."""
    rec = play((6, set(), set()), (4, {"blocked(here)"} | HELD, FREE), (2, set(), set()))
    assert max(len(f) for _, f in rec) < 10
    assert fired(rec, "nav:to_blocked_still") == [6]
