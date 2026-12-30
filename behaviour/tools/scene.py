"""scene — the wheelchair's scenes S1–S6 as data, rendered to a fixed input for the mixed adapter (wc-world
step 1). Pure python and PyYAML; no library code (semantic-world is not imported: the scenes are its INPUT).

A scene (scenes/<S>/<S>.yaml, the schema in scenes/README.md) names a net (scenes/nets/<net>.yaml), the chair's start,
the signals' phases, occluders, the actors with their intents by tick, the person's atoms by tick, and the expected
record. Rendering writes, per scene (per variant where a scene has `variants`):

  <S>.atoms          the flat atom form: the road world's atoms as the trace and the transport write them
                         scene <S> net=<net> dt=<s> ticks=<n> cell=<m> seg=<m> [param=value ...]
                         I <atom> 1            the static world (zones, cells, lanes, segments, links, ...)
                         T <k>                 tick k: what changed since tick k-1 (tick 0: from nothing)
                         + <atom> <n>          asserted
                         - <atom> <n>          retracted
                         .                     the tick's end
  <S>.states.jsonl   the same ticks as poses, for the RSS and the sensing that need metres: one header line
                     ({scene, dt, ticks, chair: x, y, length, width, speed}), then one line a tick ({tick, t, bodies: {id: {x, y, heading (rad),
                     length, width, v, vclass, lane?, s?}}, signals})
  picture.txt        the net at tick 0 in ASCII (one character a cell, north up), the legend and the timeline

The atoms (truth, for the adapter to read and to sense through; never a reading the rules see):
  static   zone_kind(Z,K)  cell_zone(C,Z)  width_cm(Z,W)  lane(L)  seg_lane(G,L)  seg_next(G,G2)  crosses(Z,G)
           curb(Z1,Z2) ramp(Z1,Z2) join(Z1,Z2) (both ways)  signalled(Z)  occluder(O)  covers(O,G|C)
           kind(A,K)  vclass(A,V)  group(G)  member(A,G)  chair_start(C) (where the chair is at tick 0: from
           there it moves by the domains' commands, step 2's adapter, so no chair atom is scripted)
  per tick actor_at(A,C)  actor_on(A,G)
           truth_intent(A,I)  signal(Z,S)  the person's atoms (goal_reach(X) holds until another is named; start and
           veto(K) for one tick)  person_drives  inject_command(CMD,ARG) (the harness's fault, one tick)
           inject_zone(AT,PRIO,WHO) (a zone ahead the harness states to the planner, in place of the host's none)

    python tools/scene.py check              every scene parses and is consistent
    python tools/scene.py render [S ...]     write the renders (all scenes without arguments)
    python tools/scene.py sizes              each render's lines, atoms and bytes
    python tools/scene.py picture S          print one picture
"""
import copy
import json
import math
import re
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
SCENES = ROOT / "scenes"
ATOM = re.compile(r"[A-Za-z_][A-Za-z0-9_]*(\([^()\s]*\))?")
KINDS = {"sidewalk", "crossing", "lane", "path", "plaza"}
LINKS = {"curb", "ramp", "join"}
ACTORS = {"walker", "cyclist", "car"}
VCLASS = {"pedestrian", "bicycle", "passenger", "truck"}
PERSON = re.compile(r"(goal_reach\([a-z0-9_-]+\)|start|veto\([a-z_]+\))")
CHAR = {"sidewalk": ".", "crossing": "=", "lane": "-", "path": ":", "plaza": ","}


class SceneError(ValueError):
    pass


# ── loading ──

def merge(base, over):
    out = copy.deepcopy(base)
    for k, v in over.items():
        out[k] = merge(out[k], v) if isinstance(v, dict) and isinstance(out.get(k), dict) and k != "expect" else v
    return out


def scenes():
    return sorted(p.parent.name for p in SCENES.glob("S*/S*.yaml"))


def load(name):
    """→ [(run name, scene dict with its net merged in)]: one run, or one per variant."""
    raw = yaml.safe_load((SCENES / name / ("%s.yaml" % name)).read_text())
    net = yaml.safe_load((SCENES / "nets" / ("%s.yaml" % raw["net"])).read_text())
    variants = raw.pop("variants", None)
    runs = [(name + k, merge(raw, v)) for k, v in sorted(variants.items())] if variants else [(name, raw)]
    for _, s in runs:
        s["net_data"] = net
    return runs


# ── geometry ──

def cname(x, y):
    return "c%d_%d" % (x, y)


def cells(net):
    """{(x, y): zone id} over every zone's rect, the first zone listed winning."""
    c = net["cell"]
    out = {}
    for z in net["zones"]:
        x0, y0, x1, y1 = z["rect"]
        for x in range(int(math.floor(x0 / c)), int(math.ceil(x1 / c))):
            for y in range(int(math.floor(y0 / c)), int(math.ceil(y1 / c))):
                out.setdefault((x, y), z["id"])
    return out


def lane_len(ln):
    (x0, y0), (x1, y1) = ln["from"], ln["to"]
    return math.hypot(x1 - x0, y1 - y0)


def lane_point(ln, s):
    (x0, y0), (x1, y1) = ln["from"], ln["to"]
    L = lane_len(ln)
    return x0 + (x1 - x0) * s / L, y0 + (y1 - y0) * s / L, math.atan2(y1 - y0, x1 - x0)


def lane_s(ln, x, y):
    (x0, y0), (x1, y1) = ln["from"], ln["to"]
    L = lane_len(ln)
    return ((x - x0) * (x1 - x0) + (y - y0) * (y1 - y0)) / L


def lane_off(ln, x, y):
    """The lateral distance of (x, y) from the lane's centre line."""
    (x0, y0), (x1, y1) = ln["from"], ln["to"]
    return abs((x1 - x0) * (y0 - y) - (x0 - x) * (y1 - y0)) / lane_len(ln)


def seg(ln, k):
    return "%s_%d" % (ln["id"], k)


def nsegs(net, ln):
    return int(math.ceil(lane_len(ln) / net["seg"]))


def rect_segs(net, ln, rect):
    """The lane's segments whose s-range meets the projection of RECT on it (a zone over the lane, a body)."""
    x0, y0, x1, y1 = rect
    ss = [lane_s(ln, x, y) for x in (x0, x1) for y in (y0, y1)]
    lo, hi = max(0.0, min(ss)), min(lane_len(ln), max(ss))
    if hi <= lo:
        return []
    return [seg(ln, k) for k in range(int(lo // net["seg"]), int(math.ceil(hi / net["seg"])))]


def body_corners(b):
    c, s = math.cos(b["heading"]), math.sin(b["heading"])
    hl, hw = b["length"] / 2, b["width"] / 2
    return [(b["x"] + dx * c - dy * s, b["y"] + dx * s + dy * c) for dx, dy in ((hl, hw), (hl, -hw), (-hl, -hw), (-hl, hw))]


def inside(poly, p):
    """P in the convex polygon POLY (corners in order)."""
    sign = 0
    for (ax, ay), (bx, by) in zip(poly, poly[1:] + poly[:1]):
        cr = (bx - ax) * (p[1] - ay) - (by - ay) * (p[0] - ax)
        if cr:
            if sign and (cr > 0) != (sign > 0):
                return False
            sign = cr
    return True


def blocked(poly, a, b, step=0.05):
    """The straight line A→B passes through POLY (sampled: the picture's line-of-sight note, not the sensing model)."""
    n = max(1, int(math.hypot(b[0] - a[0], b[1] - a[1]) / step))
    return any(inside(poly, (a[0] + (b[0] - a[0]) * i / n, a[1] + (b[1] - a[1]) * i / n)) for i in range(1, n))


def bbox(b):
    xs, ys = zip(*body_corners(b))
    return min(xs), min(ys), max(xs), max(ys)


# ── the run ──

class Actor:
    def __init__(self, a, lanes, dt):
        self.a, self.id, self.dt = a, a["id"], dt
        self.lane = lanes.get(a.get("lane")) if a.get("lane") else None
        self.s = float(a.get("s", 0.0))
        self.path = [tuple(p) for p in a.get("path") or ()]
        self.cum = [0.0]
        for p, q in zip(self.path, self.path[1:]):
            self.cum.append(self.cum[-1] + math.hypot(q[0] - p[0], q[1] - p[1]))
        self.d, self.v, self.intent, self.brake, self.vt = 0.0, 0.0, None, None, None
        self.script = sorted(a.get("script") or (), key=lambda e: (e.get("t", -1), e.get("at", -1)))
        self.heading = 0.0
        self.gone = False

    def due(self, k):
        for e in list(self.script):
            if ("t" in e and e["t"] <= k) or ("at" in e and self.d >= self.cum[e["at"]] - 1e-9):
                self.script.remove(e)
                if "v" in e:
                    self.v, self.brake = float(e["v"]), None
                if "brake" in e:
                    self.brake, self.vt = float(e["brake"]), float(e.get("to", 0.0))
                if "intent" in e:
                    self.intent = e["intent"]

    def pose(self):
        if self.lane is not None:
            x, y, h = lane_point(self.lane, self.s)
            return x, y, h
        if len(self.path) == 1:
            return self.path[0][0], self.path[0][1], self.heading
        i = max(j for j in range(len(self.cum)) if self.cum[j] <= self.d + 1e-9)
        if i >= len(self.path) - 1:
            (px, py), (qx, qy) = self.path[-2], self.path[-1]
            return qx, qy, math.atan2(qy - py, qx - px)
        (px, py), (qx, qy) = self.path[i], self.path[i + 1]
        f = (self.d - self.cum[i]) / (self.cum[i + 1] - self.cum[i])
        return px + (qx - px) * f, py + (qy - py) * f, math.atan2(qy - py, qx - px)

    def ended(self):
        """A path walked to its end (a one-point path stands where it is: its v is the script's, 0)."""
        return self.lane is None and len(self.path) > 1 and self.d >= self.cum[-1] - 1e-9

    def advance(self):
        if self.brake is not None:
            self.v = max(self.vt, self.v - self.brake * self.dt)
        if self.lane is not None:
            self.s += self.v * self.dt
            self.gone = self.s - self.a.get("length", 4.5) > lane_len(self.lane)
        else:
            self.d = min(self.d + self.v * self.dt, self.cum[-1])


SIZE = {"car": (4.5, 1.8), "cyclist": (1.8, 0.6), "walker": (0.5, 0.5)}


def run(name, s):
    """The scene's ticks: (static atoms, [tick atom sets], [tick states], header)."""
    net = s["net_data"]
    cz = cells(net)
    lanes = {ln["id"]: ln for ln in net.get("lanes") or ()}
    st = set()
    for z in net["zones"]:
        st.add("zone_kind(%s,%s)" % (z["id"], z["kind"]))
        if "width" in z:
            st.add("width_cm(%s,%d)" % (z["id"], round(z["width"] * 100)))
        for ln in z.get("lanes") or ():
            if z["kind"] == "crossing":
                for g in rect_segs(net, lanes[ln], z["rect"]):
                    st.add("crosses(%s,%s)" % (z["id"], g))
    for (x, y), z in cz.items():
        st.add("cell_zone(%s,%s)" % (cname(x, y), z))
    for ln in lanes.values():
        st.add("lane(%s)" % ln["id"])
        n = nsegs(net, ln)
        for k in range(n):
            st.add("seg_lane(%s,%s)" % (seg(ln, k), ln["id"]))
            if k + 1 < n:
                st.add("seg_next(%s,%s)" % (seg(ln, k), seg(ln, k + 1)))
    for lk in net.get("links") or ():
        st.add("%s(%s,%s)" % (lk["kind"], lk["a"], lk["b"]))
        st.add("%s(%s,%s)" % (lk["kind"], lk["b"], lk["a"]))
    signals = s.get("signals") or {}
    for z in signals:
        st.add("signalled(%s)" % z)
    occ = {}
    for o in s.get("occluders") or ():
        b = {"x": o["x"], "y": o["y"], "heading": math.radians(o.get("heading", 0)), "length": o["length"],
             "width": o["width"], "v": 0.0, "vclass": o.get("vclass", "passenger"), "static": True}
        occ[o["id"]] = b
        st.add("occluder(%s)" % o["id"])
        bb = bbox(b)
        for ln in lanes.values():
            for g in rect_segs(net, ln, bb):
                if lane_off(ln, b["x"], b["y"]) < (ln["width"] + b["width"]) / 2:
                    st.add("covers(%s,%s)" % (o["id"], g))
    actors = [Actor(a, lanes, s["dt"]) for a in s.get("actors") or ()]
    for a in s.get("actors") or ():
        st.add("kind(%s,%s)" % (a["id"], a["kind"]))
        st.add("vclass(%s,%s)" % (a["id"], a["vclass"]))
    for g in s.get("groups") or ():
        st.add("group(%s)" % g["id"])
        for m in g["members"]:
            st.add("member(%s,%s)" % (m, g["id"]))
    c = net["cell"]
    chair = s["chair"]
    st.add("chair_start(%s)" % cname(int(chair["at"][0] // c), int(chair["at"][1] // c)))
    ticks, states = [], []
    for k in range(s["ticks"]):
        now = set()
        bodies = {}
        for a in actors:
            a.due(k)
            if a.gone:
                continue
            x, y, h = a.pose()
            a.heading = h
            ln, w = SIZE[a.a["kind"]]
            v = 0.0 if a.ended() else a.v              # a body at its path's end stands: v is its motion, not its script's
            b = {"x": round(x, 3), "y": round(y, 3), "heading": round(h, 4), "length": a.a.get("length", ln),
                 "width": a.a.get("width", w), "v": round(v, 3), "vclass": a.a["vclass"]}
            if a.lane is not None:
                b.update(lane=a.lane["id"], s=round(a.s, 3))
                gk = int(max(0.0, a.s) // net["seg"])
                if a.s >= 0 and gk < nsegs(net, a.lane):
                    now.add("actor_on(%s,%s)" % (a.id, seg(a.lane, gk)))
            else:
                cell = (int(x // c), int(y // c))
                if cell in cz:
                    now.add("actor_at(%s,%s)" % (a.id, cname(*cell)))
                else:
                    for ln in lanes.values():
                        if lane_off(ln, x, y) <= ln["width"] / 2 and 0 <= lane_s(ln, x, y) <= lane_len(ln):
                            now.add("actor_on(%s,%s)" % (a.id, seg(ln, int(lane_s(ln, x, y) // net["seg"]))))
                            break
            if a.intent:
                now.add("truth_intent(%s,%s)" % (a.id, a.intent))
            bodies[a.id] = b
        bodies.update(occ)
        sig = {}
        for z, phases in signals.items():
            cur = [p for t, p in phases if t <= k]
            if cur:
                sig[z] = cur[-1]
                now.add("signal(%s,%s)" % (z, cur[-1]))
        goal = [e for e in s.get("person") or () if e["atom"].startswith("goal_reach(") and e["t"] <= k]
        now |= {e["atom"] for e in s.get("person") or () if e["t"] == k and not e["atom"].startswith("goal_reach(")}
        if goal:                                               # one place at a time: the last one named
            now.add(sorted(goal, key=lambda e: e["t"])[-1]["atom"])
        for e in s.get("inject") or ():
            if "zone" in e:
                if e["t"] <= k < e["until"]:
                    now.add("inject_zone(%s,%s,%s)" % tuple(e["zone"][x] for x in ("at", "prio", "who")))
            elif e["t"] == k:
                cmd, _, arg = e["command"].partition("(")
                now.add("inject_command(%s,%s)" % (cmd, arg.rstrip(")")))
        states.append({"tick": k, "t": round(k * s["dt"], 3), "bodies": bodies, "signals": sig})
        for e in s.get("drives") or ():
            if e["from"] <= k < e["until"]:                # a person has the chair, on this way
                now.add("person_drives")
                states[-1]["driven"] = {"path": e["path"], "v": e["v"]}
        ticks.append(now)
        for a in actors:
            a.advance()
    head = {"scene": name, "net": net["net"], "dt": s["dt"], "ticks": s["ticks"], "cell": c, "seg": net["seg"]}
    head.update(s.get("params") or {})
    return st, ticks, states, head


# ── writing ──

def atoms_text(st, ticks, head):
    lines = ["scene " + " ".join([head["scene"]] + ["%s=%s" % (k, v) for k, v in head.items() if k != "scene"])]
    lines += ["I %s 1" % a for a in sorted(st)]
    was = set()
    for k, now in enumerate(ticks):
        lines.append("T %d" % k)
        lines += ["+ %s 1" % a for a in sorted(now - was)]
        lines += ["- %s 1" % a for a in sorted(was - now)]
        lines.append(".")
        was = now
    return "\n".join(lines) + "\n"


def states_text(name, s, states):
    head = {"scene": name, "dt": s["dt"], "ticks": s["ticks"],
            "chair": {"x": s["chair"]["at"][0], "y": s["chair"]["at"][1], "length": s["chair"]["length"],
                      "width": s["chair"]["width"], "speed": s["chair"]["speed"]}}
    return "\n".join(json.dumps(x, sort_keys=True) for x in [head] + states) + "\n"


def parse_atoms(text):
    """The atoms file back: (header {k: v}, static set, [tick sets]); SceneError on any malformed line."""
    lines = text.splitlines()
    if not lines or not lines[0].startswith("scene "):
        raise SceneError("no scene header")
    head = dict(kv.split("=", 1) for kv in lines[0].split()[2:])
    st, ticks, cur, k = set(), [], None, -1
    for i, ln in enumerate(lines[1:], 2):
        parts = ln.split()
        if parts[0] == "I" and cur is None and not ticks and len(parts) == 3:
            st.add(atom(parts[1], i))
        elif parts[0] == "T" and cur is None:
            if int(parts[1]) != k + 1:
                raise SceneError("line %d: tick %s after %d" % (i, parts[1], k))
            k, cur = k + 1, set(ticks[-1]) if ticks else set()
        elif parts[0] in "+-" and cur is not None and len(parts) == 3 and parts[2] == "1":
            a = atom(parts[1], i)
            if parts[0] == "+":
                if a in cur:
                    raise SceneError("line %d: %s asserted twice" % (i, a))
                cur.add(a)
            else:
                if a not in cur:
                    raise SceneError("line %d: %s retracted, never asserted" % (i, a))
                cur.discard(a)
        elif parts == ["."] and cur is not None:
            ticks.append(cur)
            cur = None
        else:
            raise SceneError("line %d: %r" % (i, ln))
    if cur is not None:
        raise SceneError("the last tick has no end")
    return head, st, ticks


def atom(a, i):
    if not ATOM.fullmatch(a):
        raise SceneError("line %d: not a wire atom: %r" % (i, a))
    return a


# ── the picture ──

def picture(name, s, st, ticks, states):
    net, c = s["net_data"], s["net_data"]["cell"]
    cz = cells(net)
    zk = {z["id"]: z["kind"] for z in net["zones"]}
    xs, ys = [x for x, _ in cz], [y for _, y in cz]
    x0, x1, y0, y1 = min(xs), max(xs), min(ys), max(ys)
    grid = {(x, y): CHAR[zk[z]] for (x, y), z in cz.items()}
    ramps = [(lk["a"], lk["b"]) for lk in net.get("links") or () if lk["kind"] == "ramp"]
    for a, b in ramps:
        for (x, y), z in cz.items():
            if z == a and any(cz.get((x + dx, y + dy)) == b for dx, dy in ((0, 1), (0, -1), (1, 0), (-1, 0))):
                grid[(x, y)] = "/"
    first = states[0]["bodies"]
    for o, b in first.items():
        if b.get("static"):
            bx0, by0, bx1, by1 = bbox(b)
            for x in range(int(bx0 // c), int(math.ceil(bx1 / c))):
                for y in range(int(by0 // c), int(math.ceil(by1 / c))):
                    if (x, y) in grid:
                        grid[(x, y)] = "P"
    marks = {}
    letters = {}
    for a in s.get("actors") or ():
        grouped = any(a["id"] in g["members"] for g in s.get("groups") or ())
        letters[a["id"]] = "g" if grouped else {"walker": "w", "cyclist": "b", "car": "c"}[a["kind"]]
        trail = [(round(t["bodies"][a["id"]]["x"], 3), round(t["bodies"][a["id"]]["y"], 3))
                 for t in states if a["id"] in t["bodies"]]
        for x, y in trail[1:]:
            marks.setdefault((int(x // c), int(y // c)), "*")
        if trail:
            marks[(int(trail[0][0] // c), int(trail[0][1] // c))] = letters[a["id"]]
    cx, cy = int(s["chair"]["at"][0] // c), int(s["chair"]["at"][1] // c)
    goal = next((e["atom"] for e in s.get("person") or () if e["atom"].startswith("goal_reach(")), None)
    gm = re.match(r"goal_reach\(c(-?\d+)_(-?\d+)\)", goal or "")
    out = ["%s — %s" % (name, s["title"]), ""]
    out.append("      " + "".join(str((x // 10) % 10) if x % 10 == 0 else " " for x in range(x0, x1 + 1)))
    for y in range(y1, y0 - 1, -1):
        row = []
        for x in range(x0, x1 + 1):
            ch = grid.get((x, y), " ")
            if (x, y) in marks and ch not in "P":
                ch = marks[(x, y)]
            if gm and (x, y) == (int(gm.group(1)), int(gm.group(2))):
                ch = "G"
            if (x, y) == (cx, cy):
                ch = "H"
            row.append(ch)
        out.append("y %3d %s" % (y, "".join(row)))
    out.append("      " + "".join(str(x % 10) for x in range(x0, x1 + 1)))
    out += ["", "legend: . sidewalk  = crossing  - lane zone (curb on both sides)  / ramp cell  : path  , plaza",
            "        H the chair's start  G the goal  P occluder  w walker  g a group's walker  b cyclist  c car (start)  * a later position"]
    lanes = net.get("lanes") or []
    if lanes:
        out.append("lanes:  " + "; ".join("%s %s→%s, %.0f m, %.1f m/s" % (ln["id"], ln["from"], ln["to"], lane_len(ln),
                                                                       ln["speed"]) for ln in lanes))
    out += ["", "timeline:"]
    events = []
    for z, ph in (s.get("signals") or {}).items():
        for t, p in ph:
            events.append((t, "signal(%s,%s)" % (z, p)))
    for e in s.get("person") or ():
        events.append((e["t"], "the person: %s" % e["atom"]))
    for e in s.get("inject") or ():
        events.append((e["t"], "injected: %s" % (e["command"] if "command" in e else "a zone until %d: %s" % (e["until"], ", ".join(
            "%s %s" % kv for kv in e["zone"].items())))))
    for a in s.get("actors") or ():
        for e in a.get("script") or ():
            what = ", ".join("%s %s" % (k, v) for k, v in e.items() if k not in ("t", "at"))
            if "t" in e:
                events.append((e["t"], "%s: %s" % (a["id"], what)))
            else:
                hit = next((t["tick"] for t in states if _intent(t, ticks, a["id"], e.get("intent"))), None)
                events.append((hit if hit is not None else 10 ** 6, "%s: %s (waypoint %d)" % (a["id"], what, e["at"])))
    occl = [b for b in first.values() if b.get("static")]
    if occl:
        eye = (s["chair"]["at"][0], s["chair"]["at"][1])
        for a in s.get("actors") or ():
            seen = next((t["tick"] for t in states if a["id"] in t["bodies"] and not any(
                blocked(body_corners(o), eye, (t["bodies"][a["id"]]["x"], t["bodies"][a["id"]]["y"])) for o in occl)), None)
            events.append((seen if seen is not None else 10 ** 6,
                           "%s first in line of sight of the chair's start (the occluder's shadow until then)" % a["id"]))
    for a in s.get("actors") or ():
        if a.get("lane"):
            for z in net["zones"]:
                if z["kind"] == "crossing" and a["lane"] in (z.get("lanes") or ()):
                    ln = next(x for x in lanes if x["id"] == a["lane"])
                    lo = min(lane_s(ln, z["rect"][0], 0), lane_s(ln, z["rect"][2], 0))
                    hi = max(lane_s(ln, z["rect"][0], 0), lane_s(ln, z["rect"][2], 0))
                    inn = [t["tick"] for t in states if a["id"] in t["bodies"]
                           and t["bodies"][a["id"]]["s"] >= lo and t["bodies"][a["id"]]["s"] - 4.5 <= hi]
                    if inn:
                        events.append((inn[0], "%s's footprint enters %s (until tick %d)" % (a["id"], z["id"], inn[-1])))
    for t, e in sorted(events, key=lambda x: (x[0], x[1])):
        out.append("  tick %s  %s" % ("%3d" % t if t < 10 ** 6 else "  -", e))
    return "\n".join(out) + "\n"


def _intent(t, ticks, aid, intent):
    return intent is not None and "truth_intent(%s,%s)" % (aid, intent) in ticks[t["tick"]]


# ── checks ──

def check(name, s):
    """The scene's consistency: kinds, names, the person's atoms, the chair and the goal on cells, actors' paths."""
    net = s["net_data"]
    cz = cells(net)
    zones = {z["id"] for z in net["zones"]}
    for z in net["zones"]:
        if z["kind"] not in KINDS:
            raise SceneError("%s: zone %s kind %r" % (name, z["id"], z["kind"]))
    for lk in net.get("links") or ():
        if lk["kind"] not in LINKS or lk["a"] not in zones or lk["b"] not in zones:
            raise SceneError("%s: link %r" % (name, lk))
    c = net["cell"]
    at = (int(s["chair"]["at"][0] // c), int(s["chair"]["at"][1] // c))
    if not 0 < float(s["chair"].get("speed", 0)) <= 2.0:
        raise SceneError("%s: the chair's speed (m/s, 0 < speed <= 2) is a scene parameter" % name)
    if at not in cz or cz[at] in ("road",) or dict((z["id"], z["kind"]) for z in net["zones"])[cz[at]] == "lane":
        raise SceneError("%s: the chair starts off the walkable cells at %s" % (name, cname(*at)))
    for e in s.get("person") or ():
        if not PERSON.fullmatch(e["atom"]):
            raise SceneError("%s: the person's atom %r (goal_reach(X), start, veto(K))" % (name, e["atom"]))
        m = re.match(r"goal_reach\((.*)\)", e["atom"])
        if m and m.group(1) not in zones and m.group(1) not in {cname(*k) for k in cz}:
            raise SceneError("%s: goal %s is no zone or cell" % (name, m.group(1)))
        if not 0 <= e["t"] < s["ticks"]:
            raise SceneError("%s: person at tick %d outside 0..%d" % (name, e["t"], s["ticks"] - 1))
    for e in s.get("inject") or ():
        if "zone" in e and not (0 <= e["t"] < e["until"] <= s["ticks"] and e["zone"]["at"] in ("far", "near", "at") and
                                e["zone"]["prio"] in ("ego", "obj") and e["zone"]["who"] in ("coming", "free")):
            raise SceneError("%s: a zone the harness states has t < until, at, prio and who: %r" % (name, e))
    for e in s.get("drives") or ():
        if not 0 <= e["from"] < e["until"] <= s["ticks"] or not e["path"] or not 0 < e["v"] <= 2.0:
            raise SceneError("%s: a person drives from a tick until a later one, on a path, at 0 < v <= 2 m/s: %r" % (name, e))
    ids = set()
    for a in s.get("actors") or ():
        if a["id"] in ids:
            raise SceneError("%s: actor %s twice" % (name, a["id"]))
        ids.add(a["id"])
        if a["kind"] not in ACTORS or a["vclass"] not in VCLASS:
            raise SceneError("%s: actor %s kind/vclass" % (name, a["id"]))
        if bool(a.get("lane")) == bool(a.get("path")):
            raise SceneError("%s: actor %s needs a lane or a path, not both" % (name, a["id"]))
        if not any("t" in e and e["t"] == 0 for e in a.get("script") or ()):
            raise SceneError("%s: actor %s has no tick-0 script entry (its speed and intent)" % (name, a["id"]))
    for g in s.get("groups") or ():
        for m in g["members"]:
            if m not in ids:
                raise SceneError("%s: group %s member %s is no actor" % (name, g["id"], m))
    for z in s.get("signals") or {}:
        if z not in zones:
            raise SceneError("%s: signal on %s, no zone" % (name, z))
    if not (s.get("expect") or {}).get("cards"):
        raise SceneError("%s: no expected cards" % name)


def render(names=None, write=True):
    out = {}
    for n in names or scenes():
        for rn, s in load(n):
            check(rn, s)
            st, ticks, states, head = run(rn, s)
            text = atoms_text(st, ticks, head)
            h2, st2, ticks2 = parse_atoms(text)
            if st2 != st or ticks2 != ticks:
                raise SceneError("%s: the atoms file does not read back" % rn)
            files = {"%s.atoms" % rn: text, "%s.states.jsonl" % rn: states_text(rn, s, states),
                     ("picture.txt" if rn == n else "picture-%s.txt" % rn[len(n):]): picture(rn, s, st, ticks, states)}
            out[rn] = (n, files, st, ticks)
            if write:
                for f, t in files.items():
                    (SCENES / n / f).write_text(t)
    return out


def main(argv):
    cmd = argv[0] if argv else "check"
    if cmd == "check":
        r = render(write=False)
        print("ok: %d runs from %d scenes" % (len(r), len(scenes())))
    elif cmd == "render":
        r = render(argv[1:] or None)
        print("rendered: %s" % " ".join(sorted(r)))
    elif cmd == "sizes":
        for rn, (n, files, st, ticks) in sorted(render(write=False).items()):
            text = files["%s.atoms" % rn]
            dyn = sum(1 for ln in text.splitlines() if ln[:2] in ("+ ", "- "))
            print("%-4s %4d ticks  %5d static atoms  %5d tick lines (+/-)  %7d B atoms  %7d B states" % (
                rn, len(ticks), len(st), dyn, len(text.encode()), len(files["%s.states.jsonl" % rn].encode())))
    elif cmd == "picture":
        for rn, (n, files, _, _) in sorted(render([argv[1].rstrip("abc")], write=False).items()):
            if rn.startswith(argv[1]):
                sys.stdout.write(next(t for f, t in files.items() if f.startswith("picture")))
    else:
        raise SystemExit(__doc__)


if __name__ == "__main__":
    main(sys.argv[1:])
