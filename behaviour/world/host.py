"""host — the mixed host over one scene (wc-world step 2e): the semantic-world MIXED adapter built from the
scene's renders, and each tick the scene's truth sensed through it, folded into the one map, and read out as the
mixed host's readings (DESIGN v5 §4, §10 rulings 2–4, §12). Everything here is the library's computation; the host
only builds the map, places the chair and projects it on the crosswalk.

- The map. The cells and their zones from cell_zone / zone_kind / width_cm; the links from curb / ramp / join (join
  is the adapter's `open`); the vehicle lanes (e_0, w_0) with the centre lines of scenes/nets/<net>.yaml; and for
  each crossing zone a CROSSWALK LANE `<zone>_walk` along the zone's long axis, its width the zone's short side, with
  one conflict zone per vehicle lane it crosses (junction: the crossing zone). A vehicle lane belongs to the zone of
  kind lane that lists it; the crosswalk lane to its crossing zone.
- The chair's lane projection (§10 ruling 4): while the chair is in a crossing zone, or its next route cell is, it is
  the ego of the crosswalk lane (its front's s along it, the route that lane); the conflict zones' priority is the
  crosswalk's under `signal(Z, walk)`, the vehicle lane's otherwise. Elsewhere the map has no lane ego.
- The truth: the states' bodies, each one's speed its displacement over the tick (the states' `v` is the scripted
  speed, which a path's end does not zero: S2's and S3's actors stand at their last waypoint with it).
- Sensing: semantic_world.sensing.Sensor (range 60 m, no miss) from the chair's body over every body of the states
  (a static body is `parked`: it blocks the sight and is never a detection).
- The birth prior (§10 ruling 2), where the scene states `birth_prior`: one track `birth1` at tick 0, uniform over the
  occlusion boundary — the people's cells (sidewalk, crossing, path, plaza) hidden from the chair that touch a seen
  one — its existence the scene's mass.
- The strips (DESIGN amendment 4): each sidewalk, path and bike zone is also lanes, `_strip_of`'s, so the chair and a
  cyclist on them are movers with the road's structured RSS; the chair's vClass is mixed.CHAIR, `wheelchair`.
- The readings a tick: the zones' (zone_kind, curb, ramp, path_width: static), signal(Z, S), the chair's and the
  cyclists' on a strip (chair_half, chair_dir, chair_lat, cyclist_half, cyclist_dir, cyclist_gap), the people's
  (walker_at, cyclist_at, group_at), meets for every track with a belief, and the levels walker_level(R, L) /
  cyclist_level(R, L) over the bound roles at LEVELS; RSS: the pairs (the people's unstructured, the crosswalk lane's
  structured), each pair's state and the fold (Situation, its memory kept across ticks), and its facts.

The host's parameters (the library has no default for them; a Host may be given others):
- LEVELS, the thresholds that quantise meets into low | mid | high, FITTED on the scenes (amendment 1.5): at wc-member
  they are the wc manifest's `at:` (the architect's condition (2): the library computes the belief only);
- the narrow-path threshold, the scene chair's width × 2 + NARROW_MARGIN (DESIGN §3.3; 1.9 m for the scenes);
- GROUP_BAND, how close the standing tracks of a group_at are (the front of a group is what sensing sees);
- LAT_LIMIT, LAT_COMFORT and CHAIR_MU, chair to bicycle (DESIGN amendment 4 item 1)."""
import math
import os
import tempfile
from dataclasses import replace

from semantic_world import lane, mixed, situation
from semantic_world.lane import Lane, LaneMap, Mover, Zone, dynamics_for, link_neighbours
from semantic_world.sensing import Body, Sensor

from . import assumed, roadview
from .reader import parse

BRAKE = assumed.BRAKE                  # m/s²: ASSUMED, not measured (world/assumed.py). The library's wheelchair may ask brake_max 2.0, which no chair here does,
                                       # so its class is replaced for every computation of this host (lane.VCLASS allows a host to)
lane.VCLASS[mixed.CHAIR] = {k: min(v, BRAKE) if k.startswith("brake_") else v for k, v in lane.VCLASS[mixed.CHAIR].items()}
LEVELS = (0.02, 0.5)                   # meets < 0.02 low, < 0.5 mid, else high (fitted on S1–S6; the wc manifest's at:)
NARROW_MARGIN = 0.5                    # path_width(Z, narrow) under the chair's width × 2 + this (m; §3.3)
GROUP_BAND = 2.0                       # group_at(Z): two tracks standing within this of each other (m), Z narrow
# chair to bicycle (the user, DESIGN amendment 4 item 1): the bodies' lateral gap, m. Under LAT_LIMIT dangerous, under
# LAT_COMFORT `slow`, over it nothing. CHAIR_MU sizes lemma 4's need to the limit (the chair's own lateral is neglected):
# the cyclist's lane-keeping 0.375 + (CHAIR_MU + its mu 0.2) / 2 = 0.5, which Host holds at build
LAT_LIMIT, LAT_COMFORT, CHAIR_MU = 0.5, 1.0, 0.05
PEOPLE_KINDS = ("sidewalk", "crossing", "path", "plaza")
STRIP_KINDS = ("sidewalk", "path", "bike")
LINK = {"curb": "curb", "ramp": "ramp", "join": "open"}
CLASS = {"pedestrian": "pedestrian", "bicycle": "bicycle"}


def level(p, at=LEVELS):
    return "low" if p < at[0] else "mid" if p < at[1] else "high"


def r4(x):
    return None if x is None else round(float(x), 4)


def _lanes(scene):
    """The vehicle lanes (their neighbours: the lane beside it at the half widths' sum, opposite when antiparallel)
    and, per crossing zone, its crosswalk lane and the conflict zones."""
    out = {}
    for ln in scene.net.get("lanes") or ():
        (x0, y0), (x1, y1) = ln["from"], ln["to"]
        out[ln["id"]] = Lane(ln["id"], math.hypot(x1 - x0, y1 - y0), width=float(ln["width"]), speed=float(ln["speed"]),
                             shape=[(float(x0), float(y0)), (float(x1), float(y1))])
    link_neighbours(list(out.values()))
    zones, walks = [], {}
    for z in scene.net.get("zones") or ():
        if z["kind"] != "crossing":
            continue
        x0, y0, x1, y1 = (float(v) for v in z["rect"])
        if y1 - y0 >= x1 - x0:
            shape, width = [((x0 + x1) / 2, y0), ((x0 + x1) / 2, y1)], x1 - x0
        else:
            shape, width = [(x0, (y0 + y1) / 2), (x1, (y0 + y1) / 2)], y1 - y0
        wid = "%s_walk" % z["id"]
        walk = Lane(wid, math.hypot(shape[1][0] - shape[0][0], shape[1][1] - shape[0][1]), width=width, speed=None,
                    shape=shape, function="crossing")
        walks[z["id"]] = wid
        out[wid] = walk
        for lid in z.get("lanes") or ():
            v = out[lid]
            # the crossing's extent on the vehicle lane (its rect projected on the centre line), and the vehicle lane's
            # strip on the crosswalk lane
            s_v = sorted(_s(v, px, py) for px in (x0, x1) for py in (y0, y1))
            s_w = sorted(_s(walk, *p) for p in _strip(v))
            zones.append(Zone("%s:%s" % (z["id"], lid), {lid: (s_v[0], s_v[-1]), wid: (max(0.0, s_w[0]),
                                                                                   min(walk.length, s_w[-1]))},
                              priority=lid, junction=z["id"]))
    return out, zones, walks


def _strip_of(z, narrow):
    """A sidewalk's, path's or bike lane's strip (DESIGN amendment 4): its long axis through the rect's middle, running
    east or north, its stated width or the rect's short side, two halves unless it is narrow."""
    x0, y0, x1, y1 = (float(v) for v in z["rect"])
    if x1 - x0 >= y1 - y0:
        axis, side = [[x0, (y0 + y1) / 2], [x1, (y0 + y1) / 2]], y1 - y0
    else:
        axis, side = [[(x0 + x1) / 2, y0], [(x0 + x1) / 2, y1]], x1 - x0
    width = float(z.get("width", side))
    return {"axis": axis, "width": width, "halves": 1 if width < narrow else 2}


def _s(ln, x, y):
    (x0, y0), (x1, y1) = ln.shape
    return ((x - x0) * (x1 - x0) + (y - y0) * (y1 - y0)) / ln.length


def _strip(ln):
    """The two edge points of a lane's strip at its start (for the s range it covers on a crossing lane)."""
    (x0, y0), (x1, y1) = ln.shape
    nx, ny = -(y1 - y0) / ln.length, (x1 - x0) / ln.length
    h = ln.width / 2
    return [(x0 + nx * h, y0 + ny * h), (x0 - nx * h, y0 - ny * h)]



def fold_row(fold):
    """The fold as the record carries it. `stay` (only when true): a dangerous crossing with both standing where the other has the
    way holds the chair's acceleration at 0 through the fold's lon_range (semantic_world.situation.respond_standing); the
    restrictor reads it, since no brake response says it (a standing chair must not start)."""
    row = {"resp_lon": fold["resp_lon"], "resp_unst": fold.get("resp_unst"),
           "drive_away_sector": fold.get("drive_away_sector"), "dangerous": fold["dangerous"]}
    rng = fold.get("lon_range")
    if rng is not None and rng[1] == 0.0:
        row["stay"] = True
    return row

class Host:
    def __init__(self, scene, workdir=None, levels=LEVELS, narrow_margin=NARROW_MARGIN, group_band=GROUP_BAND):
        self.scene = scene
        self.levels = tuple(levels)
        self.speed = float(scene.chair["speed"])
        self.narrow = round(float(scene.chair["width"]) * 2 + narrow_margin, 6)
        self.group_band = group_band
        chair, cyclist = dynamics_for(mixed.CHAIR, ego=True), dynamics_for("bicycle")
        chair.mu = CHAIR_MU
        if abs(situation.safe_lat_dist(chair, cyclist) - LAT_LIMIT) > 1e-9:
            raise ValueError("lemma 4's need %.3f m is not the limit %.3f m" % (situation.safe_lat_dist(chair, cyclist),
                                                                                LAT_LIMIT))
        self.dir = workdir or tempfile.mkdtemp(prefix="wc-host-")
        cell = scene.header["cell"]
        cells = {}
        for c, z in scene.of("cell_zone"):
            i, j = mixed.cell_ij(c)
            cells[c] = ((i + 0.5) * cell, (j + 0.5) * cell, z)
        lanes, czones, self.walks = _lanes(scene)
        net_zone = {z["id"]: z for z in scene.net.get("zones") or ()}
        zones = {}
        for z, k in scene.of("zone_kind"):
            zones[z] = {"kind": k}
            if k in STRIP_KINDS and z in net_zone:
                zones[z]["strip"] = _strip_of(net_zone[z], self.narrow)
            if k == "lane":
                zones[z]["lanes"] = list(net_zone.get(z, {}).get("lanes") or ())
            if k == "crossing":
                zones[z]["lanes"] = [self.walks[z]]
        for z, w in scene.of("width_cm"):
            zones[z]["width"] = int(w) / 100.0
        links = sorted({tuple(sorted((a, b))) + (LINK[p],) for p in LINK for a, b in scene.of(p)})
        self.lanemap = LaneMap(list(lanes.values()), czones)
        self.back = self._backwards(lanes, czones)
        self.m = mixed.MixedMap.build(os.path.join(self.dir, "%s.map.json" % scene.name), self.lanemap, cells, zones,
                                      links, dt=scene.dt, cell=cell, journal="")
        self.signalled = {z for (z,) in scene.of("signalled")}
        self.sensor = Sensor(range=60.0)
        self.sit = situation.Situation()
        self.zone_facts = self.m.zone_facts(self.narrow)
        self.born = False

    def _backwards(self, lanes, zones):
        """The lane map for a chair that comes to a crossing from the far end of its crosswalk lane: those lanes run the other way."""
        walks = set(self.walks.values())
        turn = {k: replace(v, shape=v.shape[::-1]) if k in walks else v for k, v in lanes.items()}
        return LaneMap(list(turn.values()), [Zone(z.id, {k: (lanes[k].length - b, lanes[k].length - a) if k in walks else (a, b) for k, (a, b) in z.lanes.items()},
                                                  priority=z.priority, junction=z.junction) for z in zones])

    def next_zone(self, chair, route):
        """The planner's readings of the car lane that ROUTE, the whole way to the goal, crosses next (world/roadview.py), and the metres to
        it. The chair is a mover on the crosswalk's lane, before its start by the way that is left."""
        n = next((i for i, c in enumerate(route) if self.kind_of(c) == "crossing" and self.zone_of(c) in self.walks), None)
        if not n:
            return roadview.zone_none(), None
        walk = self.walks[self.zone_of(route[n])]
        at = self.xy(route[n - 1])
        lm = self.lanemap if _s(self.lanemap.lanes[walk], *at) < self.lanemap.lanes[walk].length / 2 else self.back
        for z, own in zip(self.back.zones, self.lanemap.zones):
            z.priority = own.priority
        way = [(chair["x"], chair["y"])] + [self.xy(c) for c in route[1:n]]
        s = _s(lm.lanes[walk], *way[-1]) - sum(math.dist(a, b) for a, b in zip(way, way[1:])) + self.scene.chair["length"] / 2
        me = Mover("ego", walk, s, dynamics_for(mixed.CHAIR, v=chair["v"], ego=True), route=[walk], length=self.scene.chair["length"],
                   width=self.scene.chair["width"], vclass=mixed.CHAIR)
        return roadview.zone(lm, me, chair["v"], self.cars(), self.scene.chair["speed"])

    def cars(self):
        """The vehicles the map has on a lane, as movers."""
        d, out = self.m.load(), []
        for t, p in sorted((d.get("pos") or {}).items()):
            th = d["things"].get(t) or {}
            if th.get("layer") != "people" and "lane" in p and d["belief"].get(t):
                cls = th.get("class", "passenger")
                out.append(Mover(t, p["lane"], p["s"], dynamics_for(cls, v=d["speed"].get(t, 0.0)), length=th.get("length", 4.5), vclass=cls))
        return out

    def vehicles(self):
        """… and where they are: [(name, x, y of the middle, heading, m/s, length)]."""
        out, speed = [], self.m.load()["speed"]
        for c in self.cars():
            (x0, y0), (x1, y1) = self.lanemap.lanes[c.lane].shape
            h, s = math.atan2(y1 - y0, x1 - x0), c.s - c.length / 2
            out.append((c.id, x0 + s * math.cos(h), y0 + s * math.sin(h), h, speed.get(c.id, 0.0), c.length))
        return out

    # ── geometry the stand-in reads ──
    def zone_of(self, c):
        return self.m.zone_of(c)

    def kind_of(self, c):
        return self.m.zone_kind(self.m.zone_of(c))

    def cell_at(self, x, y):
        cell = self.scene.header["cell"]
        c = mixed.cell_id(int(math.floor(x / cell)), int(math.floor(y / cell)))
        return c if c in self.m.load()["cells"] else None

    def neighbours(self, c):
        return sorted(n for n in self.m.neighbours(c) if mixed.is_cell(n))

    def xy(self, c):
        return self.m.xy(c)

    def strip_of(self, c):
        return (self.m.load()["zones"].get(self.m.zone_of(c)) or {}).get("strip")

    # ── one tick ──
    def truth(self, k):
        """The bodies at tick K; a body's speed is its displacement since tick K-1 over dt (the states' `v` is the
        scripted speed, kept after a path's end where the body no longer moves; tick 0: `v`)."""
        out = []
        before = self.scene.states[k - 1]["bodies"] if k > 0 else {}
        for bid, b in sorted(self.scene.states[k]["bodies"].items()):
            p = before.get(bid)
            v = b["v"] if p is None else math.hypot(b["x"] - p["x"], b["y"] - p["y"]) / self.scene.dt
            t = {"id": bid, "class": CLASS.get(b["vclass"], b["vclass"]), "x": b["x"], "y": b["y"],
                 "heading": b["heading"], "speed": round(v, 4), "length": b["length"], "width": b["width"]}
            if "lane" in b:
                t.update(lane=b["lane"], s=b["s"])
            if b.get("static"):
                t["parked"] = True
            out.append(t)
        return out

    def step(self, k, chair, route, band):
        """Tick K with the chair at CHAIR {x, y, heading, v} and its ROUTE [cells ahead, from its own] and BAND (the
        cells its path sweeps: meets' target). → the tick's readings."""
        world = self.scene.ticks[k]
        lights = {}
        for a in world:
            p, args = parse(a)
            if p == "signal":
                lights[args[0]] = args[1]
        for z in self.lanemap.zones:                   # the crossings' priority under their signals
            lid = [l for l in z.lanes if not l.endswith("_walk")][0]
            walk = [l for l in z.lanes if l.endswith("_walk")][0]
            z.priority = walk if lights.get(z.junction) == "walk" else lid
        body = Body(chair["x"], chair["y"], chair["heading"], self.scene.chair["length"], self.scene.chair["width"])
        dets, visible = mixed.perceive(self.m, self.sensor, body, self.truth(k))
        if not self.born and self.scene.header.get("birth_prior"):
            self._birth(visible, float(self.scene.header["birth_prior"]))
        ego = {"x": chair["x"], "y": chair["y"], "heading": chair["heading"], "speed": chair["v"], "path": sorted(band)}
        proj = self._projection(chair, route)
        if proj is not None:
            ego.update(proj)
        self.m.cycle(dets, visible, ego)
        if proj is None:
            d = self.m.load()
            if d.get("ego") is not None:
                d["ego"] = None
                self.m.save()
        binding = self.m.project(k=3, j=3)
        d = self.m.load()
        tracks = sorted(t for t in d["belief"] if d["belief"].get(t))
        meets = {t: r4(self.m.meets(t, d=d)) for t in tracks}
        facts = dict(self.m.people_facts(self.narrow, self.group_band))
        facts.update(self.m.lane_facts(LAT_LIMIT, LAT_COMFORT))
        for r, t in sorted(binding.items()):
            th = d["things"].get(t) or {}
            if th.get("layer") == "people" and t in meets:
                facts["%s_level(%s,%s)" % ("cyclist" if th["class"] == "bicycle" else "walker", r,
                                           level(meets[t], self.levels))] = 1
        for z, s in sorted(lights.items()):
            facts["signal(%s,%s)" % (z, s)] = 1
        pairs = self.m.pairs(chair_mu=CHAIR_MU)
        states = self.sit.check(pairs)
        ego_dyn = dynamics_for(mixed.CHAIR, v=chair["v"], ego=True)
        fold = situation.Situation.fold(states, ego_dyn)
        facts.update(situation.Situation.facts(states, fold, detail=True))
        return {
            "binding": dict(sorted(binding.items())),
            "meets": meets,
            "levels": {t: level(p, self.levels) for t, p in meets.items() if (d["things"].get(t) or {}).get("layer") == "people"},
            "classes": {t: d["things"][t].get("class") for t in tracks},
            "seen": sorted(d.get("_people_seen") or ()),
            "facts": sorted(facts),
            "projected": proj,
            "gap": roadview.gap(pairs, ego_dyn, chair["v"], self.speed),
            "pairs": [{"id": s.id, "type": s.type, "role": s.role, "dangerous": s.dangerous,
                       "resp_lon": s.resp_lon, "resp_unst": s.resp_unst, "d_lon": r4(s.d_lon), "d_safe": r4(s.d_safe),
                       "xing": s.xing} for s in states],
            "fold": fold_row(fold),
        }

    def _projection(self, chair, route):
        """The chair as the crosswalk lane's ego (its front's s, the lane its route), when it is in a crossing zone or
        its next route cell is; else None."""
        here = self.cell_at(chair["x"], chair["y"])
        for c in ([here] if here else []) + list(route[1:2]):
            z = self.m.zone_of(c)
            if self.m.zone_kind(z) == "crossing" and z in self.walks:
                ln = self.lanemap.lanes[self.walks[z]]
                s = _s(ln, chair["x"], chair["y"]) + self.scene.chair["length"] / 2
                return {"lane": ln.id, "s": r4(s), "route": [ln.id]}
        return None

    def _birth(self, visible, mass):
        d = self.m.load()
        vis = set(visible)
        people = {c for c, (_, _, z) in d["cells"].items() if d["zones"][z]["kind"] in PEOPLE_KINDS}
        hidden = people - vis
        edge = sorted(c for c in hidden if any(n in vis and n in people for n in self.neighbours(c)))
        if edge:
            self.m.birth("birth1", edge, "pedestrian", mass)
        self.born = True
        self.birth_places = edge
