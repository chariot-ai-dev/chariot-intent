"""Parking and the spoken wishes: every example sentence of domains/task/intent.yaml is a word its rules take, the parking words are the same for a voice and
for the phone, and no order of events makes the chair begin without a yes, drive on after a stop, or correct more than three times."""
import os
import random
import re
import subprocess

import pytest
import yaml

from test_domains import DOMAINS, METISC, env, needs_metisc

SPEC = yaml.safe_load((DOMAINS / "task" / "intent.yaml").read_text())
SAYS_NOTHING = {"CHITCHAT", "UNKNOWN"}


def atom(said):
    """The word of one intent, as the host maps it: None for small talk."""
    row = next((m for m in SPEC["map"] if m["verb"] == said["intent"]), None)
    if row is None:
        return None
    return re.sub(r"\{(\w+):(\w+)\}", lambda m: SPEC["values"][m.group(2)][said[m.group(1)]], row["atom"]).replace(" ", "")


def run(text, path):
    path.write_text(text)
    r = subprocess.run([str(METISC), "--run", str(path)], stdin=subprocess.DEVNULL, capture_output=True, text=True, env=env())
    assert r.returncode == 0, r.stderr
    return r.stdout


def test_every_verb_has_its_word_and_every_slot_its_value():
    verbs = [v["verb"] for v in SPEC["verbs"]]
    assert all(isinstance(v, str) for v in verbs)                       # YES and NO unquoted are true and false in YAML
    assert {m["verb"] for m in SPEC["map"]} == set(verbs) - SAYS_NOTHING
    assert {e[1]["intent"] for e in SPEC["examples"]} == set(verbs)
    for slot, s in SPEC["slots"].items():
        assert set(SPEC["values"][slot]) == set(s["enum"])


def test_the_prompt_and_the_grammar_can_be_made():
    intents = pytest.importorskip("metis.intents")
    assert intents.grammar(SPEC) and intents.prompt(SPEC) and intents.spoken(SPEC)


@needs_metisc
def test_every_example_sentence_is_a_word_the_rules_take(tmp_path):
    text = (DOMAINS / "task" / "task.llp").read_text()
    words = {m["act"] for m in SPEC["map"]}
    for said in {atom(e[1]) for e in SPEC["examples"]} - {None}:
        out = run(text + "#init %s 1\n#steps 2\n#seeds 1\n" % said, tmp_path / "t.llp")
        assert re.search(r"^T 1 \w", out, re.M), (said, out)            # a rule took it
        words.discard(said.split("(")[0])
    assert not words


def test_the_voice_and_the_phone_name_the_same_places_and_ways_to_stand():
    task, park = ((DOMAINS / p).read_text() for p in ("task/task.llp", "park_domain.llp"))
    for t in ("spot", "stand"):
        a, b = (re.search(r"type %s \{([^}]*)\}" % t, s).group(1).split() for s in (task, park))
        assert a == b


def test_no_order_of_events_moves_it_unasked(monkeypatch, tmp_path):
    stub, manifests = pytest.importorskip("metis.catalog.stub"), pytest.importorskip("metis.catalog.manifests")
    for k, v in env().items():
        monkeypatch.setenv(k, v)
    if not METISC.is_file():
        pytest.skip("no metisc")
    import shutil
    shutil.copytree(DOMAINS, tmp_path / "domains")
    cases = tmp_path / "domains" / "park" / "cases"
    shutil.rmtree(cases)
    cases.mkdir()
    rng, plays = random.Random(1), {}
    once = ["park_at(touched,back)", "park_at(touched,any)", "agree", "agree", "never_mind", "stop_now", "STANDS", "STANDS", "STANDS"]
    for n in range(40):
        near, rows = "clear", [["park_at(touched,nose)", "clear", "seen(touched)", "fits(nose,roomy)", "fits(back,tight)", "fits(side,none)"]]
        for _ in range(25):
            e, row = rng.choice(once), []
            row += ["waited"] if near != "clear" and rng.random() < 0.3 else ["waited 0"]
            if rng.random() < 0.3:
                new = rng.choice(["clear", "unclear(person)", "unclear(unsure)"])
                row, near = (row + [near + " 0", new], new) if new != near else (row, near)
            row += ["stands", "rest(%s)" % rng.choice(["done", "aside", "askew", "along", "aside"])] if e == "STANDS" else [e]
            rows.append(row)
        plays["p%02d" % n] = rows
        (cases / ("p%02d.yaml" % n)).write_text(yaml.safe_dump({"case": "p%02d" % n, "boundaries": [{"world": r} for r in rows]}))
    d = next(d for d in manifests.domains(tmp_path) if d.name == "park")
    begun = corrected = 0
    for r in stub.run_package(d):
        asked = yes = drives = False
        tries = 0
        for fired in re.findall(r"fired \[([^\]]*)\]", stub.render([r])):
            for rule in re.findall(r"'(\w+)'", fired):
                if rule.startswith("offer"):
                    asked, yes = True, False
                elif rule == "hear_yes":
                    assert asked
                    asked, yes = False, True
                elif rule in ("park", "park_now"):
                    assert yes and not drives, rule
                    yes, drives, tries, begun = False, True, 0, begun + 1
                elif rule in ("shift", "straighten", "roll"):
                    tries, corrected = tries + 1, corrected + 1
                    assert drives and tries <= 3
                elif rule in ("parked", "enough", "stop_parking"):
                    assert drives
                    drives = False
                elif rule == "too_long":
                    asked, yes = True, False
                elif rule.startswith("stop") or rule == "leave_it":
                    asked = yes = False
    assert begun > 20 and corrected > 10                                # the plays did get there
