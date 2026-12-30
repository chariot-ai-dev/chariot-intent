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
ROAD = Path(os.environ.get("WC_ROAD_DOMAINS") or ROOT / ".deps" / "metis-catalog" / "domains" / "road")
pytestmark = pytest.mark.skipif(not (ROAD / "responder_domain.llp").is_file(), reason="no road/domains (WC_ROAD_DOMAINS)")
os.environ.setdefault("WC_ROAD_DOMAINS", str(ROAD))

from world import live, motion, reader  # noqa: E402

ATOMS = ROOT / "scenes" / "S3" / "S3.atoms"
WALKER = {"walker_close", "slow_for(person)"}                # the near band's reading comes with it
QUIET = {"walker_gone", "resp_lon(none)"}
BRAKE = {"resp_lon(brake_min)"}


def quiet():
    """The readings of a free sidewalk: the motion side's own at the scene's first tick, with its cyclist's left out."""
    with tempfile.TemporaryDirectory(prefix="wc-tickets-") as wd:
        m = motion.Motion(reader.read(ATOMS), wd)
        m.read()
        return (set(m.facts) | QUIET) - WALKER - BRAKE


class Script:
    """The motion side's place in Chair, as world/endpoint.py Remote has it: the readings per tick, the commands kept."""

    def __init__(self, scene, ticks):
        self.scene, self.ticks = scene, ticks
        self.k = -1
        self.facts = {}
        self.h = self.m = None
        self.pose, self.route, self.r, self.zones, self.goal, self.detours = {}, [], {}, {}, None, []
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
        return {"command": None, "by": None, "rule": None, "moved": False}

    def refusal(self, d):
        return {"to": None, "zone": None, "reading": None}


def play(*spans, atoms=ATOMS):
    """SPANS: (ticks, readings added, readings dropped). → the record's ticks, a line each: (holder, [fired rules, member:rule])."""
    ticks = [(add, drop) for n, add, drop in spans for _ in range(n)]
    world, _, _ = live.play(atoms, remote=lambda sc: Script(sc, ticks))
    return [(t["holder"], ["%s:%s" % (f[0], f[1].split("[")[0]) for f in t["fired"] if not f[1].startswith(("decide", "back", "drop", "again"))])
            for t in world.rec]


def holders(rec):
    out = []
    for h, _ in rec:
        if h and (not out or out[-1] != h):
            out.append(h)
    return out


def fired(rec, rule):
    return [k for k, (_, f) in enumerate(rec) if rule in f]


HELD, FREE = {"way_held"}, {"way_free"}                      # exactly one of the two stands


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
    """The priority's closure: responder over nav over planner. A limit takes no ticket: only the yield does."""
    rec = play((6, {"slow_for(person)"}, set()),
               (6, WALKER, {"walker_gone"}),
               (8, WALKER | BRAKE, {"walker_gone", "resp_lon(none)"}),
               (8, WALKER, {"walker_gone"}),
               (6, set(), set()))
    assert holders(rec)[:3] == ["planner", "nav", "responder"]
    assert fired(rec, "nav:slow")[0] < fired(rec, "nav:to_yield")[0] == 6
    assert fired(rec, "nav:yield_walker")[0] == 6            # in the tick the walker comes close, not when the controls do
    braked = fired(rec, "responder:guard")[0]
    assert rec[braked + 1][0] == "responder"                # the tick after it asks: the ticket's own delay, no more
    assert fired(rec, "responder:brake_lon")


def test_the_responder_takes_the_controls_from_the_planner():
    """The road's own order: responder over planner."""
    rec = play((6, set(), set()), (8, BRAKE, {"resp_lon(none)"}), (6, set(), set()))
    assert holders(rec)[:2] == ["planner", "responder"]
    assert rec[fired(rec, "responder:guard")[0] + 1][0] == "responder"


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


def test_wc_never_holds_the_controls_and_its_hand_over_leaves_them_to_the_others():
    """The leg ends while nav yields and the responder brakes: wc says it once, needs no ticket for it, and the others go on as they were."""
    rec = play((6, set(), set()),
               (6, {"walker_close"}, {"walker_gone"}),
               (6, {"walker_close", "leg_end(crossing)"} | BRAKE, {"walker_gone", "resp_lon(none)"}),
               (6, {"leg_end(crossing)"}, set()))
    assert fired(rec, "wc:hand_over") == [12]
    assert holders(rec)[:3] == ["planner", "nav", "responder"] and "wc" not in holders(rec)


def test_a_person_driving_takes_everybody_off_the_controls():
    """The motion side's readings then name no one to respond to and give no beat: what holds gives back, and nothing is commanded."""
    out = {"person_drives", "no_start(person)"}
    beat = {"now", "below_target", "at_target", "above_target", "may_start"}
    rec = play((6, set(), set()), (6, {"walker_close"}, {"walker_gone"}), (10, out, beat))
    assert fired(rec, "wc:taken_over") == [12]
    assert not [f for _, f in rec[14:] if f]
