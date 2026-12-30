"""The predicted occupancy on the committed recordings (wc-motion step 2; docs/MOTION.md §6.2): the real Host over a
scene's truth, the chair where its golden has it, `semantic_world.occupancy.render` each tick. Skipped where the library is not
at the pin that has it (CI pins it)."""
import functools
import json
import math
import sys
from pathlib import Path

import pytest

occupancy = pytest.importorskip("semantic_world.occupancy")
pytest.importorskip("yaml")
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from semantic_world import mixed  # noqa: E402
from semantic_world.lane import dynamics_for  # noqa: E402

from world import host, reader, standin  # noqa: E402


@functools.lru_cache(maxsize=None)
def replay(v):
    """The scene V played on the Host with the chair where its golden has it. → (scene, host, [(the tick's record, the Host's
    readings, the occupancy, the map's poses)])."""
    sc = reader.read(ROOT / "scenes" / v.rstrip("abc") / ("%s.atoms" % v))
    rec = [json.loads(x) for x in (ROOT / "scenes" / v.rstrip("abc") / "golden" / ("%s.record.jsonl" % v)).read_text().splitlines()[1:]]
    h = host.Host(sc)
    band = standin.StandIn(h).band
    out = []
    for k, r in enumerate(rec):
        c = r["chair"]
        readings = h.step(k, {"x": c["x"], "y": c["y"], "heading": c["heading"], "v": c["v"]}, r["route"], band(r["route"]))
        out.append((r, readings, occupancy.render(h.m), json.loads(json.dumps(h.m.load().get("pos") or {}))))
    return sc, h, out


def mean(soft):
    z = sum(soft.values())
    return (sum((mixed.cell_ij(c)[0] + 0.5) * p for c, p in soft.items()) / z,
            sum((mixed.cell_ij(c)[1] + 0.5) * p for c, p in soft.items()) / z)


def cell_of(b):
    return mixed.cell_id(int(math.floor(b["x"])), int(math.floor(b["y"])))


def ego_at(v):
    e = dynamics_for(mixed.CHAIR, v=v, ego=True)
    e.mu = host.CHAIR_MU
    return e


FIRST_SEEN = 8                         # S2: the walker comes out from behind parked1 (its scene's card)


def test_s2_the_replay_is_the_record():
    _, h, ticks = replay("S2")
    # the record rounds a pose, so one a hair under a cell's edge replays in the next cell: those ticks say nothing here (the ramp's slow pace lands on one)
    same = [(r, readings) for r, readings, _, _ in ticks if h.cell_at(r["chair"]["x"], r["chair"]["y"]) == r["chair"]["cell"]]
    assert len(ticks) - len(same) <= 1
    assert all(r["pairs"] == readings["pairs"] and r["binding"] == readings["binding"] for r, readings in same)


def test_s2_unseen_the_walker_is_a_soft_birth_and_nothing_is_hard():
    _, _, ticks = replay("S2")
    for r, _, occ, _ in ticks[:FIRST_SEEN]:
        tr = occ.tracks["birth1"]
        assert tr.form == "birth" and not tr.seen
        for k in range(len(occ.times)):
            assert sum(tr.soft(k).values()) == pytest.approx(0.2) and occ.hard(k) == set()


def test_s2_once_seen_its_predicted_cells_are_ahead_of_its_pose_and_further_with_time():
    sc, _, ticks = replay("S2")
    for tick, (_, _, occ, pos) in enumerate(ticks[FIRST_SEEN:], FIRST_SEEN):
        tr = occ.tracks["birth1"]
        assert tr.seen and tr.form == "unstructured"
        h = sc.states[tick]["bodies"]["w1"]["heading"]
        ahead = []
        for k in (2, 4, 6):
            mx, my = mean(tr.soft(k))
            ahead.append((mx - pos["birth1"]["x"]) * math.cos(h) + (my - pos["birth1"]["y"]) * math.sin(h))
        assert 0 < ahead[0] < ahead[1] < ahead[2], (tick, ahead)
        assert ahead[2] <= 1.39 * 3.0 + 0.5                     # within the class's top speed for 3 s, and half a cell


def test_s2_the_truth_is_where_it_was_predicted():
    sc, _, ticks = replay("S2")
    hit = {k: [0, 0] for k in range(7)}
    for tick, (_, _, occ, _) in enumerate(ticks[FIRST_SEEN:], FIRST_SEEN):
        tr = occ.tracks["birth1"]
        for k in range(7):
            if tick + k >= len(sc.states):
                continue
            body = sc.states[tick + k]["bodies"]["w1"]
            hit[k][1] += 1
            hit[k][0] += tr.soft(k).get(cell_of(body), 0.0) >= 0.02
            assert tr._gap(k, body["x"], body["y"]) <= tr.radius(), (tick, k)    # inside the set, with no ego in it
    # a 3 s look, with a corner (the sidewalk into the crosswalk) and a turn west in it: the rates the render holds today. All ten misses are
    # looks from just before a corner to a place beyond it
    for k, least in enumerate((1.0, 1.0, 0.95, 0.95, 0.95, 0.9, 0.85)):
        assert hit[k][0] / hit[k][1] >= least, hit


def test_s2_in_the_crossing_the_prediction_keeps_the_walkers_pace():
    sc, _, ticks = replay("S2")
    for tick in range(14, 23):                                  # on the crosswalk, heading south, straight
        tr = ticks[tick][2].tracks["birth1"]
        got = mean(tr.soft(2))[1]
        truth = sc.states[tick + 2]["bodies"]["w1"]["y"]
        assert abs(got - truth) < 1.0, (tick, got, truth)       # the one graph's 5 m bins would be 1.5 m and more ahead


@pytest.mark.parametrize("v", ["S2", "S4"])
def test_the_set_at_now_is_the_recorded_pairs_safety(v):
    _, h, ticks = replay(v)
    said = {True: 0, False: 0}
    for r, _, occ, _ in ticks:
        for p in r["pairs"]:
            if p["type"] != "unstructured":
                continue
            t = p["id"].split(":")[0]
            x, y = h.m.xy(r["chair"]["cell"])                   # the pair's gap is from the chair's cell, as MixedMap.pairs
            assert occ.tracks[t].clear(0, x, y, ego_at(r["chair"]["v"])) == (not p["dangerous"]), (r["tick"], p)
            said[p["dangerous"]] += 1
    assert said[False]
    assert said[True] or v == "S4"                              # S4's chair stops short of the group's discs


def test_s4_the_group_stands():
    _, _, ticks = replay("S4")
    for r, _, occ, _ in ticks:
        assert occ.tracks
        for tr in occ.tracks.values():
            # as the chair goes by the members hide one another, up to some 20 ticks: such a one leaks about 1.5% a tick in the map's own
            # predict (its belief, not the render's), a quarter at most here, and over the horizon it does not move either
            assert tr.speed == 0.0 and max(tr.soft(0).values()) > (0.95 if tr.seen else 0.7) and (not tr.seen or len(tr.soft(0)) == 1)
            for k in range(7):
                assert tr.soft(k) == pytest.approx(tr.soft(0))
                assert tr.hard(k) >= tr.hard(0) and (k == 0 or tr.hard(k) == tr.hard(1))     # now its pose, then its cell


@pytest.mark.parametrize("v", [0.0, 1.2])
def test_s4_the_group_closes_path_a_and_leaves_path_b(v):
    _, h, ticks = replay("S4")
    path_a, path_b = set(h.m.cells_of("path_a")), set(h.m.cells_of("path_b"))
    for _, _, occ, _ in ticks:
        for k in (0, 3, 6):
            hard = occ.hard(k, ego_at(v))
            assert {"c13_0", "c14_0", "c15_0", "c16_0"} <= hard & path_a and not hard & path_b


def test_s3_the_pass_in_the_other_half_stays_clear_at_every_k():
    _, _, ticks = replay("S3")
    for r, _, occ, _ in ticks:
        for tr in occ.tracks.values():
            assert tr.form == "strip"
            for k in range(7):
                assert tr.clear(k, r["chair"]["x"], r["chair"]["y"], ego_at(r["chair"]["v"]))


def test_s1_the_car_is_predicted_into_the_crossing_and_the_sidewalk_stays_clear():
    sc, h, ticks = replay("S1")
    xw, sw = set(h.m.cells_of("xw")), h.m.cells_of("sw_s") + h.m.cells_of("sw_n")
    occ = ticks[8][2]
    tr = occ.tracks["passenger"]
    on_xw = [sum(p for c, p in tr.soft(k).items() if c in xw) for k in range(7)]
    assert tr.form == "vehicle" and on_xw[0] == 0.0 and max(tr.soft(4)[c] for c in xw if c in tr.soft(4)) > 0.5
    # the truth: the front at s 57 at tick 10 (x 57), and over the crosswalk at ticks 11 and 12
    assert sc.states[11]["bodies"]["car1"]["x"] == pytest.approx(62.5)
    for _, _, occ, _ in ticks:
        for tr in occ.tracks.values():
            for k in (0, 3, 6):
                assert all(tr.clear(k, *h.m.xy(c)) for c in sw), k


@pytest.mark.parametrize("v", ["S1", "S4"])
def test_the_scene_nets_raster_at_a_metric_grids_factor(v):
    _, h, _ = replay(v)
    d = h.m.load()
    r = occupancy.rasterise(h.m, 20)
    assert r.res == pytest.approx(0.05)
    assert r.origin == ((0.0, 0.0) if v == "S1" else (0.0, -1.0))        # S4's plaza was widened to the south, so that a chair can turn there
    for c, (x, y, z) in d["cells"].items():
        i, j = mixed.cell_ij(c)
        j -= int(r.origin[1])
        assert r.cell_at(i * 20, j * 20) == c and r.cell_at(i * 20 + 19, j * 20 + 19) == c
        assert r.zone_at(x, y) == z and r.zone_at(x - 0.49, y - 0.49) == z and r.zone_at(x + 0.49, y + 0.49) == z
    every = r.mask(set(d["zones"]))
    assert sum(map(sum, every)) >= len(d["cells"]) * 400


def test_a_lane_beyond_the_zones_is_rastered_as_its_zone():
    _, h, _ = replay("S1")
    r = occupancy.rasterise(h.m, 2)
    assert r.zone_at(100.0, 4.75) == "road" and r.kind_at(100.0, 4.75) == "lane"     # the lanes run x 0..120, the cells 40..84
    assert r.zone_at(100.0, 1.5) is None and r.zone_at(62.5, 5.0) == "xw"
