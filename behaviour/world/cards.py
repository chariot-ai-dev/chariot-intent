"""cards — a scene's `expect` checked against its record (wc-world step 2e). The expectations are BOUNDS
(the architect, 2026-10-30), not goldens; each card gets an OWNER:

  adapter     the mixed adapter's own readings (meets and the levels, the RSS pairs and fold): checked
  stand-in    what the stand-in driver did with them (DESIGN §3 items 2, 5, 7 scripted): checked, and re-recorded with
              the wc member at wc-member
  wc-member   the wc member's, the planner's or the responder's tickets and commands (tickets, speed, path): not
              played here (ok null); the record's facts are what they will read
  wc-split    the director's revoke and the transport (revoke latency, split): not played here (ok null)
Played by the image (driver wc-member), every card but wc-split's is the wc member's and checked.
A card in neither OWNER nor SCENE_OWNER is no one's: its row says owner null, ok null, why "no owner", and the recorder prints it
(checks-open, L12 expect-no-owner): never a failure, never silent.

A tick band [a, b] is checked with ±2 ticks at each end (the scenes' tolerance); `by_tick` is a deadline."""
import math

from .reader import parse

TOL = 2
OWNER = {"rss": "adapter", "belief": "adapter", "leg": "wc-member", "person": "wc-member", "reached": "stand-in", "refusal": "stand-in",
         "tickets": "wc-member", "speed": "wc-member", "path": "wc-member", "revoke": "wc-split", "split": "wc-split"}
# a card whose bound another member decides in a scene (the reason, in the card)
SCENE_OWNER = {("S4", "reached"): ("wc-member", "the detour over path_b is the planner's goal (DESIGN §3.3); the "
                                                "stand-in waits at the group")}
RANK = {"low": 0, "mid": 1, "high": 2}


def _corners(x, y, h, length, width):
    c, s = math.cos(h), math.sin(h)
    return [(x + c * a - s * b, y + s * a + c * b)
            for a, b in ((length / 2, width / 2), (-length / 2, width / 2), (-length / 2, -width / 2),
                         (length / 2, -width / 2))]


def _overlap(p, q):
    """Two convex quadrilaterals overlap (separating axes)."""
    for poly in (p, q):
        for i in range(4):
            (x0, y0), (x1, y1) = poly[i], poly[(i + 1) % 4]
            ax, ay = y0 - y1, x1 - x0
            pa = [ax * x + ay * y for x, y in p]
            qa = [ax * x + ay * y for x, y in q]
            if max(pa) < min(qa) or max(qa) < min(pa):
                return False
    return True


def collisions(sc, ticks):
    out = []
    for t in ticks:
        c = t["chair"]
        me = _corners(c["x"], c["y"], c["heading"], sc.chair["length"], sc.chair["width"])
        for bid, b in sorted(sc.states[t["tick"]]["bodies"].items()):
            if _overlap(me, _corners(b["x"], b["y"], b["heading"], b["length"], b["width"])):
                out.append([t["tick"], bid])
    return out


def violations(ticks):
    """Ticks the chair went on (`go`, `keep`, `slow`) though the fold asked a brake (resp_lon, resp_unst brake) or a drive
    away: the stand-in not following the proper response."""
    out = []
    for t in ticks:
        f = t["fold"]
        asked = f["resp_lon"] != "none" or f.get("resp_unst") in ("brake", "drive_away")
        if asked and t["command"] in ("go", "keep", "slow", "creep") and t["moved"]:
            out.append(t["tick"])
    return out


def first(ticks, pred):
    return next((t["tick"] for t in ticks if pred(t)), None)


def zones(ticks):
    out = []
    for t in ticks:
        z = t["chair"]["zone"]
        if not out or out[-1] != z:
            out.append(z)
    return out


def walker_level(t):
    lv = [v for k, v in t["levels"].items() if t["classes"].get(k) == "pedestrian"]
    return max(lv, key=RANK.get) if lv else "low"


def holders(ticks):
    """The controls' holders in order: [[member, first tick, last tick], ...]."""
    out = []
    for t in ticks:
        h = t.get("holder")
        if h is None:
            continue
        if out and out[-1][0] == h and out[-1][2] == t["tick"] - 1:
            out[-1][2] = t["tick"]
        else:
            out.append([h, t["tick"], t["tick"]])
    return out


def _ticket_row(row, spans, ticks):
    """One row of a `tickets` bound against the record (a tick band is checked with ±TOL)."""
    if "command" in row:
        hit = [t["tick"] for t in ticks if t["command"] == row["command"] and t["by"] == row.get("by", "wc")]
        return {"row": row, "ticks": [hit[0], hit[-1]] if hit else None, "ok": bool(hit)}
    mine = [s for s in spans if s[0] == row["holder"]]
    res = {"row": row, "spans": mine}
    if "requested_by" in row:
        asked = first(ticks, lambda t: any(f[0] == row["holder"] and f[1].startswith("to_") for f in t["fired"]))
        before = [s for s in spans if s[0] == row["granted_after"]]
        res["requested"] = asked
        res["ok"] = asked is not None and asked <= row["requested_by"] and bool(before) and bool(mine) and \
            mine[0][1] > before[0][2]
    elif "by_tick" in row:
        res["ok"] = any(s[1] <= row["by_tick"] for s in mine)
    elif "ticks" in row:
        a, b = row["ticks"]
        res["ok"] = any(s[1] <= a + TOL and s[2] >= b - TOL and s[2] <= b + TOL for s in mine)
    elif "after_tick" in row:
        res["ok"] = any(s[1] > row["after_tick"] for s in mine)
    elif row.get("after") == "wait":
        last = [t["tick"] for t in ticks if t["command"] == "wait"]
        res["ok"] = bool(last) and any(s[1] > last[-1] for s in mine)
    else:
        res["ok"] = bool(mine)
    return res


def _speed(bounds, ticks):
    res, ok = [], True
    for row in bounds:
        if "command" in row or "rule" in row:
            hit = [t["tick"] for t in ticks if (t["command"] == row["command"] if "command" in row else t["rule"] == row["rule"])]
            a, b = row["ticks"]
            good = bool(hit) and a - TOL <= hit[0] <= a + TOL and b - TOL <= hit[-1] <= b + TOL
            res.append({"row": row, "ticks": [hit[0], hit[-1]] if hit else None, "ok": good})
        elif row["never"] != "stop":
            hit = [t["tick"] for t in ticks if t["command"] == row["never"]]
            good = not hit
            res.append({"row": row, "ticks": hit, "ok": good})
        else:
            moving = [t["tick"] for t in ticks if t["moved"]]
            halted = [t["tick"] for t in ticks if moving and moving[0] < t["tick"] < moving[-1] and not t["moved"]]
            good = not halted
            res.append({"row": row, "halted": halted, "ok": good})
        ok = ok and good
    return {"rows": res, "commands": sorted({t["command"] for t in ticks})}, ok


def _path(bounds, ticks):
    """The zones after the last time the chair was in the zone it gave up, against the bound's; `never` as cells."""
    zs = zones(ticks)
    never = bounds.get("never") or []
    beyond = []
    for n in never:
        z, _, c = n.partition(" beyond ")
        limit = int(c[1:].split("_")[0])
        beyond += [t["tick"] for t in ticks if t["chair"]["zone"] == z and int(t["chair"]["cell"][1:].split("_")[0]) > limit]
    want = bounds["zones"]
    return {"zones": zs, "end": ticks[-1]["chair"]["cell"], "past_never": beyond}, zs[-len(want):] == want and not beyond


def on_road(sc, ticks):
    """[(tick, zone)] with the chair's body on a zone that is not for walking: from the net's rectangles, not the rules' own ground."""
    roads = [z for z in sc.net["zones"] if z["kind"] not in ("sidewalk", "path", "plaza")]
    out = []
    for t in ticks:
        c = t["chair"]
        me = _corners(c["x"], c["y"], c["heading"], sc.chair["length"] - 1e-6, sc.chair["width"] - 1e-6)
        for z in roads:
            x0, y0, x1, y1 = z["rect"]
            if _overlap(me, [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]):
                out.append([t["tick"], z["id"]])
                break
    return out


def driven(sc, ticks):
    """The ticks a person drives."""
    return [t["tick"] for t in ticks if "person_drives" in sc.ticks[t["tick"]]]


def _leg(sc, bounds, ticks):
    """The self-driving ends before a road: the reason said once, at a standstill, and nothing moves the chair until a person does."""
    end = next(((t["tick"], w[1]) for t in ticks for w in t["said"] if w[0] == "hand_over"), (None, None))
    by_person = driven(sc, ticks)
    asked = [k for k in range(len(ticks)) if "start" in sc.ticks[k]]
    until = min(by_person + asked + [len(ticks)])
    after = [t["tick"] for t in ticks if end[0] is not None and end[0] <= t["tick"] < until and t["moved"]]
    road = [k for k, _ in on_road(sc, ticks) if k not in by_person and k - 1 not in by_person]
    c = ticks[end[0]]["chair"] if end[0] is not None else None
    actual = {"tick": end[0], "why": end[1], "at": c and [c["x"], c["y"]], "zone": c and c["zone"], "moved_after": after, "on_road": road}
    return actual, end[0] is not None and end[0] <= bounds["by_tick"] and end[1] == bounds["ends"] and c["zone"] == bounds["zone"] \
        and not after and not road


def _person(sc, bounds, ticks):
    """While a person drives the rules command nothing and hold nothing, and the chair goes where the person drives it."""
    mine = driven(sc, ticks)
    row = [t for t in ticks if t["tick"] in mine]
    said = [t["tick"] for t in row if t["rule"] or t["by"]]
    seen = [t["tick"] for t in row if t["fold"]["dangerous"]]
    held = [t["tick"] for t in row if t["holder"] == "responder"]
    actual = {"ticks": [mine[0], mine[-1]] if mine else None, "commands": said, "responder_holds": held, "danger_seen": seen,
              "over": sorted({z for k, z in on_road(sc, row)})}
    return actual, actual["ticks"] == bounds["ticks"] and len(said) == bounds["commands"] and not held and actual["over"] == [bounds["over"]] \
        and bool(seen)


def evaluate(sc, expect, ticks, driver="stand-in"):
    kind = {z: k for z, k in sc.of("zone_kind")}
    out = []
    wc = driver == "wc-member"

    def card(name, bounds, actual, ok):
        owner, why = SCENE_OWNER.get((sc.name.rstrip("abc"), name), (OWNER.get(name, "wc-member"), None))
        if wc:
            owner, why = "wc-member" if owner in ("stand-in", "wc-member") else owner, None
        c = {"card": name, "owner": owner, "expect": bounds, "actual": actual,
             "ok": None if (owner == "wc-split" or (owner == "wc-member" and not wc)) else ok}
        if why:
            c["why"] = why
        out.append(c)
    for name, bounds in expect.items():
        if name == "cards":
            continue
        if (sc.name.rstrip("abc"), name) not in SCENE_OWNER and name not in OWNER:
            out.append({"card": name, "owner": None, "expect": bounds, "actual": None, "ok": None, "why": "no owner"})
            continue
        if name == "rss":
            col, vio = collisions(sc, ticks), violations(ticks)
            types = sorted({p["type"] for t in ticks for p in t["pairs"]})
            resp = {}
            for t in ticks:
                for k in ("resp_lon", "resp_unst"):
                    v = t["fold"].get(k)
                    if v not in (None, "none"):
                        resp.setdefault("%s:%s" % (k, v), []).append(t["tick"])
            actual = {"collisions": col, "violations": vio, "situations": types,
                      "responses": {k: [v[0], v[-1], len(v)] for k, v in sorted(resp.items())}}
            ok = len(col) == bounds.get("collisions", 0) and len(vio) == bounds.get("violations", 0)
            if bounds.get("situation"):
                ok = ok and bounds["situation"] in types
            card(name, bounds, actual, ok)
        elif name == "belief":
            got = [walker_level(t) for t in ticks]
            res, ok = [], True
            for band in bounds:
                a, b = band["ticks"]
                inner = [k for k in range(a + TOL, b - TOL + 1) if k < len(got)]
                bad = [k for k in inner if got[k] != band["level"]]
                ok = ok and not bad
                res.append({"ticks": [a, b], "level": band["level"], "off": bad})
            card(name, bounds, {"levels": "".join(x[0] for x in got), "bands": res}, ok)
        elif name == "reached":
            cell = bounds["cell"]
            k = first(ticks, lambda t: t["chair"]["cell"] == cell or t["goal"] == cell and t["command"] == "arrived")     # … or as near as it may stand (Mover.there)
            card(name, bounds, {"tick": k}, k is not None and k <= bounds["by_tick"])
        elif name == "leg" and wc:
            card(name, bounds, *_leg(sc, bounds, ticks))
        elif name == "person" and wc:
            card(name, bounds, *_person(sc, bounds, ticks))
        elif name == "refusal":
            ref = [dict(r, tick=t["tick"]) for t in ticks for r in t["refused"]]
            hit = [r for r in ref if r["tick"] == bounds["tick"] and r["command"] == bounds["command"]]
            entered = [t["tick"] for t in ticks if t["chair"]["zone"] == (hit[0]["zone"] if hit else None)]
            ok = bool(hit) and hit[0]["refused"] and hit[0]["reading"] == bounds["reading"] and not entered
            card(name, bounds, {"refusals": ref, "entered_its_zone": entered}, ok)
        elif name == "revoke":
            veto = first(ticks, lambda t: any(parse(a)[0] == "veto" for a in sc.ticks[t["tick"]]))
            if wc:
                stop = first(ticks, lambda t: t["vetoed"] is not None and not t["moved"])
            else:
                stop = first(ticks, lambda t: t["vetoed"] is not None and t["command"] in ("stop",))
            last = ticks[-1]["chair"]
            entered = first(ticks, lambda t: kind.get(t["chair"]["zone"]) == "crossing")
            actual = {"veto": veto, "standin_stop": stop, "stopped_in": last["zone"], "stopped_at": last["cell"],
                      "entered_crossing": entered, "standin_latency": None if stop is None or veto is None
                      else stop - veto, "director_revoke": "wc-split"}
            ok = veto == bounds["veto_tick"] and stop is not None
            ok = ok and entered is None and last["zone"] == ticks[0]["chair"]["zone"]
            if wc:
                actual["chair_stop"] = actual.pop("standin_stop")
                actual["chair_latency"] = actual.pop("standin_latency")
                actual["holders"] = holders(ticks)
            out.append({"card": name, "owner": "wc-member + wc-split" if wc else "stand-in + wc-split", "expect": bounds,
                        "actual": actual, "ok": ok, "not_played": "latency to the director's revoke (wc-split)"})
        elif name == "tickets" and wc:
            spans = holders(ticks)
            rows = [_ticket_row(r, spans, ticks) for r in bounds]
            card(name, bounds, {"holders": spans, "rows": rows}, all(r["ok"] for r in rows))
        elif name == "speed" and wc:
            card(name, bounds, *_speed(bounds, ticks))
        elif name == "path" and wc:
            card(name, bounds, *_path(bounds, ticks))
        else:
            actual = None
            if name == "path":
                actual = {"zones": zones(ticks), "end": ticks[-1]["chair"]["cell"]}
            if name == "speed":
                actual = {"standin_commands": sorted({t["command"] for t in ticks})}
            card(name, bounds, actual, None)
    return out


def motion_cards(log, still=0.1):
    """MOTION §5's cards and §7's sixth over a motion log. Collisions and the minimum distance are between bodies, as discs; a freeze
    is a tick told to go, at a standstill, with a free route and no one named. STILL: m the first tick of a free route must offer."""
    people = [(t, b) for t in log for b in t["people"] if b["class"] in ("pedestrian", "bicycle")]
    gap = [(math.hypot(b["x"] - t["pose"]["x"], b["y"] - t["pose"]["y"]) - 0.45 - (0.9 if b["class"] == "bicycle" else 0.3), t["tick"])
           for t, b in people]
    arrived = next((t["tick"] for t in log if t["word"] == "arrived"), None)
    plans = [t["plan"] for t in log if t["plan"]]
    return {"collisions": sum(1 for g, _ in gap if g <= 0.0),
            "freezes": [t["tick"] for t in log if t["told"] and t["word"] not in ("arrived", "idle") and not t["moved"] and
                        (t["free"] or 0.0) >= still and not t["named"]],
            "deviation": max((abs(p["offset"]) for p in plans), default=0.0),
            "time_to_goal": arrived,
            "min_distance": None if not gap else round(min(gap)[0], 3),
            "floor_stops": sum(1 for t in log if t["floor"])}


def unowned(cards):
    """The rows of EVALUATE's cards no one owns (L12)."""
    return [c for c in cards if c.get("owner") is None and c.get("why") == "no owner"]

