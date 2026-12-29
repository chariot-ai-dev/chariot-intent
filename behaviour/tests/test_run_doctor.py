"""T9 run doctor (checks-open; Check the world first): a scene whose start names a body it lacks, or one of whose actors has
no pose at the start, is refused with the names before any card is read. Every committed scene passes."""
import shutil

import yaml

from world import record


def test_every_committed_scene_is_the_world_it_says():
    assert {v: record.doctor(record.SCENES / s, v) for s, v, _ in record.variants()} == {v: [] for _, v, _ in record.variants()}


def test_a_group_naming_a_body_the_scene_lacks_is_refused(tmp_path):
    d = tmp_path / "S4"
    shutil.copytree(record.SCENES / "S4", d)
    sc = yaml.safe_load((d / "S4.yaml").read_text())
    sc["groups"][0]["members"].append("w9")
    sc["actors"].append({"id": "late1", "kind": "walker", "vclass": "pedestrian", "path": [[1.0, 1.0]], "script": []})
    (d / "S4.yaml").write_text(yaml.safe_dump(sc))
    assert record.doctor(d, "S4") == ["group g1 names w9, which the scene lacks", "late1 has no pose at the start"]
