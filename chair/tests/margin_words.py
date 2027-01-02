"""The words about room as world/margin.py says them for 600 ticks of distances drawn at random and close to the bounds: what facts.hh is compared with.
    python chair/tests/margin_words.py > chair/tests/margin_words.txt"""
import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "behaviour"))
from world.margin import BANDS, TABLE, Margins  # noqa: E402

KINDS = ("road", "object", "person")
rng, m = random.Random(7), Margins()
gap = {k: 0.5 for k in KINDS}
print("# way and stop (m) to a road, a thing, a person on the left; then the three words (0 ok to 3 critical)")
for _ in range(600):
    row, way, stop = [], {}, {}
    for k in KINDS:
        gap[k] = rng.choice(TABLE[k]) + rng.choice((-0.031, -0.03, -0.001, 0, 0.001, 0.029, 0.03, 0.031)) if rng.random() < 0.3 else max(0.0, gap[k] + rng.uniform(-0.06, 0.06))
        gap[k] = round(max(0.0, gap[k]), 4)
        way["left", k], stop["left", k] = gap[k], round(gap[k] + rng.choice((0, 0, 0.02, 0.2)), 4)
        row += [way["left", k], stop["left", k]]
    words = m.read(way, stop)
    print(*row, *(BANDS.index(words["left", k]) for k in KINDS))
