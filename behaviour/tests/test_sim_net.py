"""The bijection between the sim net and the metric map (docs/MOTION.md §4), on scenes/nets/sim_cafe.yaml and its map and mask."""
import pathlib
import sys

import yaml

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools" / "bridge"))
from export_net import cell_of, load_map  # noqa: E402

NETS = ROOT / "scenes" / "nets"


def _cells(net):
    c, out = net["cell"], {}
    for z in net["zones"]:
        x0, y0, x1, y1 = z["rect"]
        for x in range(int(x0 // c), int(x1 // c)):
            for y in range(int(y0 // c), int(y1 // c)):
                assert (x, y) not in out, "zones overlap at %s" % ((x, y),)
                out[(x, y)] = z["id"]
    return out


def _load():
    net = yaml.safe_load((NETS / "sim_cafe.yaml").read_text())
    rows, res, ox, oy = load_map(NETS / "sim_cafe_map.yaml")
    mask, mres, mx, my = load_map(NETS / "sim_cafe_mask.yaml")
    assert (mres, mx, my) == (res, ox, oy) and len(mask) == len(rows)
    return net, _cells(net), rows, mask, res, ox, oy


def test_every_zone_cell_is_free_in_the_map():
    _, cells, rows, _, res, ox, oy = _load()
    for r, row in enumerate(rows):
        for c, v in enumerate(row):
            if cell_of(c, r, len(rows), res, ox, oy) in cells:
                assert v >= 254, "metric cell %d,%d in a zone is not free" % (c, r)


def test_the_mask_keeps_out_exactly_what_no_zone_holds():
    _, cells, rows, mask, res, ox, oy = _load()
    for r, row in enumerate(mask):
        for c, v in enumerate(row):
            assert (v >= 254) == (cell_of(c, r, len(rows), res, ox, oy) in cells), "mask disagrees at %d,%d" % (c, r)


def test_drivable_metric_space_is_the_zones():
    _, cells, rows, mask, res, ox, oy = _load()
    drivable = {cell_of(c, r, len(rows), res, ox, oy) for r, row in enumerate(rows) for c, v in enumerate(row) if v >= 254 and mask[r][c] >= 254}
    assert drivable == set(cells)


def test_zones_connect_and_hold_the_test_points():
    net, cells, *_ = _load()
    seen, todo = {net["zones"][0]["id"]}, [net["zones"][0]["id"]]
    while todo:
        z = todo.pop()
        for l in net["links"]:
            for a, b in ((l["a"], l["b"]), (l["b"], l["a"])):
                if a == z and b not in seen:
                    seen.add(b)
                    todo.append(b)
    assert seen == {z["id"] for z in net["zones"]}
    for point in ((0, 0), (-3, 0), (0, -3)):
        assert point in cells or (point[0] - 1, point[1]) in cells
