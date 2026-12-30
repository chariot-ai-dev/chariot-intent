"""L12 expect-no-owner (checks-open): a card neither OWNER nor SCENE_OWNER names is no one's. Its row says so and the
recorder prints it: never a failure, never silent. Before, a card with no branch in `evaluate` gave no row at all."""
from world import cards


class Scene:
    name = "S1"

    def of(self, pred):
        return []


def test_a_card_no_one_owns_has_its_row():
    rows = cards.evaluate(Scene(), {"queue": {"max": 3}}, [], "stand-in")
    assert rows == [{"card": "queue", "owner": None, "expect": {"max": 3}, "actual": None, "ok": None, "why": "no owner"}]
    assert cards.unowned(rows) == rows


def test_every_card_of_the_committed_scenes_has_an_owner():
    import yaml
    from pathlib import Path
    from world.record import expect_of
    scenes = Path(__file__).resolve().parents[1] / "scenes"
    for f in sorted(scenes.glob("S*/S*.yaml")):
        sc = yaml.safe_load(f.read_text())
        for v in [sc["scene"]] + [sc["scene"] + k for k in (sc.get("variants") or {})]:
            names = [n for n in expect_of(f.parent, v) if n != "cards"]
            assert not [n for n in names if (v.rstrip("abc"), n) not in cards.SCENE_OWNER and n not in cards.OWNER], v
