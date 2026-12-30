"""roadview — the planner's readings of the road ahead, stated as the road's own host states them (metis-worlds road/world/road_facts.py):
the next zone where the chair's way crosses a car lane, and the room behind a lead. Its functions stay in that host and not in the
library, so they are written here over the library's own lane map and distances; tests/test_road_facts.py plays both hosts on the same
situations and holds the two equal.

What differs is said, not hidden: from how far a zone's traffic keeps a STANDING chair from setting off is the vehicle's own (`reach`); the chair has no sight range here (road_in_view, seen_ahead), plays no game and shares no merge."""
from dataclasses import replace

from semantic_world.situation import safe_same_dir, stated, stop

NEAR_RANGE, AT_RANGE, APPROACH, NEAR_MARGIN = 30.0, 3.0, 40.0, 10.0        # road_facts': m; APPROACH: a CAR this close to the zone counts
SLOW_RANGE, SLOW_MARGIN, STILL = 60.0, 2.0, 0.1                            # road_facts': m, m/s, m/s
PLAN_T = 1.0                                                               # road_facts': s, one plan


def zone_none():
    return {"zone_at(nextzone,none)": 1, "cross_settled(nextzone)": 1}


def reach(pace, dyn, length):
    """Metres from the vehicle's front to a zone whose traffic keeps it from setting off: the way of one plan at its own PACE, its stopping way
    (delay and braking) and its own length. Starting from farther away, it has a whole plan to see the traffic and stand before the line.
    It decides that and nothing else: while the vehicle moves, a zone and its traffic count as on the road."""
    return pace * PLAN_T + stated(pace, 0.0, dyn.rho, dyn.brake_min) + length


def inside(z, m):
    return m.lane in z.lanes and m.s >= z.lanes[m.lane][0] and m.s - m.length <= z.lanes[m.lane][1]


def _together(z, m, front, d_out, v, margin):
    """Mover M and the chair, each at the speed it has, are at zone Z within MARGIN seconds of each other."""
    a, b = z.lanes[m.lane]
    mv = max(m.dyn.vmax or 0.0, 0.1)
    m_in, m_out = max(0.0, a - m.s) / mv, max(0.0, b + m.length - m.s) / mv
    e_in, e_out = max(0.0, front) / max(v, 0.1), max(0.0, d_out) / max(v, 0.1)
    return e_in - margin <= m_out and m_in - margin <= e_out


def zone(lm, ego, v, movers, pace):
    """(the readings of the zone nearest ahead of EGO on LM, metres from its front to that zone; None: there is none).
    PACE: the speed it drives at when nothing holds it. While it stands, a zone out of its reach is `far`, and the cars about it are not yet its concern."""
    near = lm.nearest_zone(ego.route, ego.s, length=ego.length)
    if near is None:
        return zone_none(), None
    z, own, front, d_out = near
    d = ego.dyn
    counts = front <= reach(pace, d, ego.length) if v <= STILL else True
    near = max(NEAR_RANGE, stated(v, 0.0, d.rho, d.brake_min) + NEAR_MARGIN)
    out = ["zone_at(nextzone,%s)" % ("in" if front <= 0 < d_out else "at" if front <= AT_RANGE else "near" if counts and front <= near else "far"),
           "by_rule(nextzone)", "conflict(nextzone)"]
    mine = lm.priority(z) == own
    out.append("zprio(nextzone,%s)" % ("ego" if mine else "obj"))
    out.append("can_stop(nextzone)" if stated(v, 0.0, d.rho, d.brake_min) <= max(0.0, front) else "late(nextzone)")
    others = [m for m in movers if m.lane in z.lanes and m.lane != own]
    free = not any(inside(z, m) for m in movers)
    if free:
        out.append("zfree(nextzone)")
    out.append("zclear(nextzone)" if free and not any(0 <= z.lanes[m.lane][0] - m.s <= APPROACH for m in others) else "zbusy(nextzone)")
    crossing = [m for m in others if counts and m.dyn.vmax > STILL and m.s - m.length <= z.lanes[m.lane][1] and z.lanes[m.lane][0] - m.s <= APPROACH]
    ease = stop(v, d.brake_min) + d.min_dist < front <= stop(v, d.brake_min_correct) + d.min_dist + v * PLAN_T
    if mine and ease and any(_together(z, m, front, d_out, v, d.rho) for m in crossing):
        out.append("cross_overlap(nextzone)")
    else:
        out.append("cross_unsettled(nextzone)" if crossing else "cross_settled(nextzone)")
    return {a: 1 for a in out}, front


def room(pairs, dyn, v, cap, accel):
    """The chair may hold ACCEL for two plans and still keep its safe distance behind its lead (RSS rule 1): to go on, the lead keeps its
    speed; to speed up, the lead may brake its hardest."""
    lead = next((p for p in pairs if p.role == "lead" and p.type == "same_dir" and p.lon == "in_front"), None)
    if lead is None:
        return True
    t, was = 2 * PLAN_T, lead.obj.vmin
    v1 = max(0.0, min(cap, v + accel * t))
    tc = min(t, abs((v1 - v) / accel)) if accel else t
    run = 0.5 * (v + v1) * tc + v1 * (t - tc)
    if accel <= 0 or not lead.obj.brake_max:
        then, ran = lead.obj, was * t
    else:
        lv = max(0.0, was - lead.obj.brake_max * t)
        then, ran = replace(lead.obj, vmin=lv, vmax=lv), (was * was - lv * lv) / (2.0 * lead.obj.brake_max)
    return lead.d_lon + ran - run > safe_same_dir(replace(dyn, vmin=v1, vmax=v1), then)


def gap(pairs, dyn, v, cap):
    """The readings of the lead: lead_slow or lead_ok, accel_ok or accel_no, keep_ok or keep_no. They are over the lane pairs, a lead's own
    lane distance; with no lead there is room."""
    lead = next((p for p in pairs if p.role == "lead" and p.type == "same_dir" and p.lon == "in_front"), None)
    slow = lead is not None and lead.d_lon <= SLOW_RANGE and lead.obj.vmax < cap - SLOW_MARGIN and v >= lead.obj.vmax - SLOW_MARGIN
    return {"lead_slow" if slow else "lead_ok": 1, "accel_ok" if room(pairs, dyn, v, cap, dyn.accel) else "accel_no": 1,
            "keep_ok" if room(pairs, dyn, v, cap, 0.0) else "keep_no": 1}
