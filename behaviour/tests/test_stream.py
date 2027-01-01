"""Streams of people (domains/stream_domain.llp): every tick the host can make, from every state the chair can be in, in several orders of its rules. It is in
one state at a time, never in a stream that does not go our way, uses each gap once and changes only while it has one left; a person's word always ends it."""
import itertools
import os
import re
import subprocess
from concurrent.futures import ThreadPoolExecutor

from test_domains import DOMAINS, METISC, env, needs_metisc

TEXT = (DOMAINS / "stream_domain.llp").read_text()
OURS = ("good", "fair")
NOT_OURS = re.search(r"type how \{good fair ([^}]*)\}", TEXT).group(1).split()
SPARE = {"c0": 0, "c1": 1, "c2": 2}
START = ("alone", "c2")
ORDERS = 3                                                              # seeds: the order in which rules fire that could fire together


def ticks(state):
    """Every tick the host may make while the chair is in STATE, with two streams near; what is not our way takes its turn."""
    name, _, flow = state.rstrip(")").partition("(")
    turn = itertools.cycle(NOT_OURS)
    for hows in itertools.product(OURS + (None,), repeat=2):
        for gaps in itertools.product((0, 1), repeat=2):
            for now in ("on_way", "near_exit", "stop_now", "person_drives"):
                for event in {"alone": [None], "joins": [None, "inside(%s)" % flow, "closed(%s)" % flow], "follows": [None, "steady"]}[name]:
                    how = dict(zip("ab", (h or next(turn) for h in hows)))
                    yield how, {f for f, g in zip("ab", gaps) if g}, now, event


def play(job):
    """→ for each order: (the rules fired, the streams joined on the way, {atom: how many} at the end)"""
    path, (state, spare), (how, gaps, now, event) = job
    facts = [state, "left(%s)" % spare, now] + ["runs(%s,%s)" % r for r in how.items()] + ["gap(%s)" % g for g in gaps] + [event] * bool(event)
    path.write_text(TEXT + "".join("#init %s 1\n" % a for a in facts) + "#steps 12\n#seeds %d\n" % ORDERS)
    r = subprocess.run([str(METISC), "--run", str(path)], stdin=subprocess.DEVNULL, capture_output=True, text=True, env=env())
    assert r.returncode == 0, r.stdout + r.stderr
    lines = re.findall(r"^T \d+ (.*)$", r.stdout, re.M)
    fired = [re.findall(r"(\w+)(?:\[[^\]]*\])?(?:\s|$)", t) for t in lines]
    into = [[s or t for s, t in re.findall(r"\bjoin(?:_fair)?\[S=(\w)|\bchange\[[^\]]*\bT=(\w)", t)] for t in lines]
    ends = re.findall(r"^F \d+ (\S+) ?(.*)$", r.stdout, re.M)
    assert len(fired) == len(ends) == ORDERS and {e[0] for e in ends} == {"(done)"}, r.stdout    # it came to rest
    return [(f, i, {a: int(n) for a, n in re.findall(r"(\w+(?:\([^)]*\))?):(\d+)", e[1])}) for f, i, e in zip(fired, into, ends)]


def judge(before, tick, fired, into, end):
    """One tick, whatever came before it. → the state after it"""
    (state, spare), (how, gaps, now, event) = before, tick
    own = {a: n for a, n in end.items() if re.match(r"(alone|joins|follows)\b", a)}
    left = {a: n for a, n in end.items() if a.startswith("left(")}
    assert list(own.values()) == [1] and list(left.values()) == [1]     # one state, one budget
    after, spare_after = next(iter(own)), next(iter(left))[5:-1]
    joined = [f for f in fired if f in ("join", "join_fair", "change")]
    assert len(into) == len(joined) and all(f in gaps and how[f] in OURS for f in into)     # not for a moment either
    if any(how[f] == "fair" for f in into):
        assert not any(how[g] == "good" for g in gaps)                  # a fair one only when no good one can be joined
    flow = re.search(r"\((\w)\)", after)
    assert not flow or how[flow[1]] in OURS                             # with nobody who does not go our way
    assert len(gaps) - sum(n for a, n in end.items() if a.startswith("gap(")) == len(joined)     # each joining used up one gap
    assert SPARE[spare_after] == SPARE[spare] - fired.count("change") + fired.count("settle")
    assert fired.count("settle") <= (event == "steady") and fired.count("change") <= SPARE[spare] + fired.count("settle")
    if now != "on_way":
        assert after == "alone" and not joined                          # the person's word, or the exit
    if "change" in fired:
        assert how[re.search(r"\((\w)\)", state)[1]] == "fair" and how[flow[1]] == "good"     # only to a better one
    if after.startswith("follows") and after != state:
        assert event == "inside(%s)" % flow[1]                          # only who is in it follows it
    return after, spare_after


@needs_metisc
def test_every_order_of_events_from_every_state(tmp_path):
    seen, new, ways, played = {START}, [START], {}, 0
    with ThreadPoolExecutor(min(4, os.cpu_count())) as pool:
        while new:
            jobs = [(s, t) for s in new for t in ticks(s[0])]
            new = []
            for (s, t), runs in zip(jobs, pool.map(play, [(tmp_path / ("%d.llp" % i), s, t) for i, (s, t) in enumerate(jobs)])):
                afters = {judge(s, t, *r) for r in runs}
                # the order may only choose between two streams that are as good
                assert len({(re.sub(r"\(.*", "", a), left) for a, left in afters}) == 1, (s, t, runs)
                played += 1
                ways.setdefault(s, set()).update((a, t[2]) for a in afters)
                new += [a for a in sorted(afters) if a not in seen and not seen.add(a)]
    assert seen == set(itertools.product(["alone", "joins(a)", "joins(b)", "follows(a)", "follows(b)"], SPARE))     # it did get everywhere
    assert played == sum(len(list(ticks(s[0]))) for s in seen)
    # no dead end: back to alone from everywhere, also with nobody's word and the exit far; and back to both changes
    for goal in ({s for s in seen if s[0] == "alone"}, {START}):
        back = set(goal)
        while more := {s for s in seen - back if any(a in back for a, now in ways[s] if now == "on_way")}:
            back |= more
        assert back == seen


def test_the_host_can_read_it_and_say_every_rule():
    """The split and the spoken lines, as the cockpit's host reads them (chariot-workbench, cockpit/rules.py)."""
    world, own = TEXT.split("% the member's own", 1)
    assert set(re.findall(r"^pred (\w+)", own, re.M)) == {"alone", "joins", "follows", "left"}
    says = {name: said for said, name in re.findall(r"^  %% (.*)\n  (\w+) \[dyn\]", TEXT, re.M)}
    assert set(says) == set(re.findall(r"^  (\w+) \[dyn\]", TEXT, re.M)) and len(set(says.values())) == len(says)
    assert all(re.search(r"\b(I|We)\b", s) for s in says.values())
