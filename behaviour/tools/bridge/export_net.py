#!/usr/bin/env python3
"""export_net — a Nav2 map to the scene generator's net, in the map frame, and the semantic mask (docs/MOTION.md §4, §7.5: a 1 m cell).
A metric cell belongs to the semantic cell holding its centre. A semantic cell is drivable when every metric cell in it is free and it
connects to START. Zones are the largest rectangles of drivable cells. Free metric cells outside every zone get a keep-out in the mask.

    python tools/bridge/export_net.py <map.yaml> <name> <start x> <start y> <out dir>   writes sim_<name>.yaml and sim_<name>_mask.{pgm,yaml}
"""
import math
import pathlib
import sys

import yaml

CELL = 1.0
FREE_MIN = 254                         # a trinary map's free value


def load_map(path):
    """→ (grid of rows, north row last index first as in the file, resolution, origin x, origin y)."""
    path = pathlib.Path(path)
    meta = yaml.safe_load(path.read_text())
    magic, size, maxval, data = (path.parent / meta["image"]).read_bytes().split(b"\n", 3)
    assert magic == b"P5" and maxval == b"255", "a binary 8-bit PGM"
    w, h = map(int, size.split())
    rows = [data[r * w:(r + 1) * w] for r in range(h)]
    return rows, meta["resolution"], meta["origin"][0], meta["origin"][1]


def cell_of(c, r, h, res, ox, oy):
    """The semantic cell holding the centre of the metric cell at column c, file row r."""
    return math.floor((ox + (c + 0.5) * res) / CELL), math.floor((oy + (h - r - 0.5) * res) / CELL)


def drivable(rows, res, ox, oy, start):
    cells = {}
    h = len(rows)
    for r, row in enumerate(rows):
        for c, v in enumerate(row):
            k = cell_of(c, r, h, res, ox, oy)
            cells[k] = cells.get(k, True) and v >= FREE_MIN
    free = {k for k, ok in cells.items() if ok}
    first = (math.floor(start[0] / CELL), math.floor(start[1] / CELL))
    assert first in free, "the start's cell is not free"
    seen, todo = {first}, [first]
    while todo:
        x, y = todo.pop()
        for n in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
            if n in free and n not in seen:
                seen.add(n)
                todo.append(n)
    return seen


def largest_rect(cells):
    best = None
    for x0, y0 in sorted(cells):
        x1 = x0
        while (x1 + 1, y0) in cells:
            x1 += 1
        for x in range(x0, x1 + 1):
            y1 = y0
            while all((a, y1 + 1) in cells for a in range(x0, x + 1)):
                y1 += 1
            area = (x - x0 + 1) * (y1 - y0 + 1)
            if best is None or area > best[0]:
                best = (area, x0, y0, x + 1, y1 + 1)
    return best[1:]


def zones_of(cells):
    left, out = set(cells), []
    while left:
        x0, y0, x1, y1 = largest_rect(left)
        narrow = min(x1 - x0, y1 - y0) == 1
        z = {"id": "z%d" % len(out), "kind": "path" if narrow else "plaza", "highest_step": 0.0, "rect": [x0 * CELL, y0 * CELL, x1 * CELL, y1 * CELL]}
        if narrow:
            z["width"] = CELL
        out.append(z)
        left -= {(x, y) for x in range(x0, x1) for y in range(y0, y1)}
    return out


def touching(a, b):
    ax0, ay0, ax1, ay1 = a["rect"]
    bx0, by0, bx1, by1 = b["rect"]
    return (ax1 == bx0 or bx1 == ax0) and min(ay1, by1) > max(ay0, by0) or (ay1 == by0 or by1 == ay0) and min(ax1, bx1) > max(ax0, bx0)


def net_of(name, zones):
    links = [{"kind": "join", "a": a["id"], "b": b["id"]} for i, a in enumerate(zones) for b in zones[i + 1:] if touching(a, b)]
    return {"net": "sim_%s" % name, "cell": CELL, "seg": 5.0, "zones": zones, "lanes": [], "links": links}


def mask_rows(rows, res, ox, oy, covered):
    """Keep-out (0, black) on every metric cell outside the zones, free (254) inside."""
    h = len(rows)
    return [bytes(254 if cell_of(c, r, h, res, ox, oy) in covered else 0 for c in range(len(row))) for r, row in enumerate(rows)]


def main():
    map_yaml, name, sx, sy, out = sys.argv[1:6]
    out = pathlib.Path(out)
    rows, res, ox, oy = load_map(map_yaml)
    cells = drivable(rows, res, ox, oy, (float(sx), float(sy)))
    net = net_of(name, zones_of(cells))
    (out / ("sim_%s.yaml" % name)).write_text("# Exported by tools/bridge/export_net.py from %s, in Nav2's map frame.\n" % pathlib.Path(map_yaml).name
                                              + yaml.safe_dump(net, sort_keys=False, default_flow_style=None))
    mask = mask_rows(rows, res, ox, oy, cells)
    (out / ("sim_%s_mask.pgm" % name)).write_bytes(b"P5\n%d %d\n255\n" % (len(mask[0]), len(mask)) + b"".join(mask))
    (out / ("sim_%s_mask.yaml" % name)).write_text(yaml.safe_dump({
        "image": "sim_%s_mask.pgm" % name, "mode": "scale", "resolution": res, "origin": [ox, oy, 0.0],
        "negate": 0, "occupied_thresh": 0.65, "free_thresh": 0.25}, sort_keys=False))
    print("net sim_%s: %d cells, %d zones, %d links" % (name, len(cells), len(net["zones"]), len(net["links"])))


if __name__ == "__main__":
    main()
