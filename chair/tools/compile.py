"""compile — a linked image of rules (metisc build) as constant C++ tables for chair/engine.hh. Runs on the PC only.

    python compile.py IMAGE_DIR OUT.hh --name NAME [--mixed]

The rules are written lifted, as their source has them, so the tables stay small: a director of some thousand ground events is some
forty rules. That nothing is lost by it is checked here, each time: every rule is grounded again and must give exactly the events of
the compiler's ground program, in the same normative order, or nothing is written."""
import argparse
import hashlib
import json
import re
import sys
from pathlib import Path

PORTS = {"tick__want": "kWant", "tick__released": "kReleased", "tick__active": "kActive", "tick__done": "kDone", "tick__grant": "kGrant",
         "tick__revoke": "kRevoke", "tick__gen": "kGen", "tick__cancel": "kCancel"}
NOT_ROUTED = {"tick__stuck", "tick__committed", "tick__yield"}              # reports engine.hh does not carry: a member that says one is refused here
MOST = {"vars": 10, "args": 3, "members": 8, "atoms": 1024, "preds": 96, "facts": 1024, "lits": 16}


def text(s):
    return json.dumps(re.sub(r"\s+", " ", s).strip(), ensure_ascii=False)


class Member:
    def __init__(self, image, m, spent, beats_up):
        from metis.kernel import artifact
        from metis.kernel.refsample import canonical_events
        from metis.kernel.nets import program_key
        self.name, self.json = m["name"], m
        bundle = image / m["bundle"]
        src = Path(image, m["bundle"], m["program"]) if m.get("generated") else Path(
            json.loads((image / "image.lock").read_text())["members"][self.name]["dir"]["path"]) / m["program"]
        doc, case, _ = artifact.served_doc(src, (), bundle / "domain.yaml" if m.get("generated") else src.parent / "domain.yaml")
        self.cat, self.init = doc.catalog, dict(case["init"])
        from metis.lang import ast
        from metis.lang.compiler import resolve_includes
        from metis.lang.parser import parse
        self.declared = {d.name: list(d.args) for d in self._decls(resolve_includes(parse(src.read_text(), file=str(src)), src.parent).decls) if type(d) is ast.PredDecl}
        prog = self.cat.ground(dict(self.init))
        if program_key(prog) != m["wire_key"]:
            raise SystemExit("%s: the source here is not the program the image linked" % self.name)
        self.sidecar = json.loads((bundle / "sidecar.json").read_text())
        self.says = {e["rule"]: e["line"] for e in self.sidecar["events"]}
        self.types = {k: list(v) for k, v in self.cat.sig.types.items()}
        self.tnames = list(self.types)
        entries = self.cat.entries
        self.schemas = [e.payload for e in entries if e.kind == "schema"] + [e.payload for e in entries if e.kind == "link"]
        # in the order of the ground program: by stage, clauses first
        self.stages = list(self.cat.stages)
        self.schemas.sort(key=lambda s: (hasattr(s, "pre"), self.stages.index(getattr(s, "pre", None) or s.stage)))
        self.shared = {p: d for p, d in (m.get("shared") or {}).items()}
        self.world = {p for p, d in self.shared.items() if d == "world-private"}
        self._preds()
        self.spent, self.beats_up = spent, beats_up
        self._rules()
        self._prove(canonical_events(prog))

    def _preds(self):
        """Every predicate a rule names, its argument types read off the variables, and the fixed relations."""
        types, where = {}, {}
        for s in self.schemas:
            for kind in ("consume", "persist", "produce", "guards"):
                for p, xs in getattr(s, kind):
                    got = types.setdefault(p, [None] * len(xs))
                    where.setdefault(p, set()).add(kind)
                    for i, x in enumerate(xs):
                        t = s.vars.get(x)
                        if t is None:
                            continue
                        if got[i] not in (None, t):
                            raise SystemExit("%s: %s has two types at %d" % (self.name, p, i))
                        got[i] = t
        for p, ts in types.items():                     # a place where only constants stand
            for i, t in enumerate(ts):
                if t is None:
                    used = {xs[i] for s in self.schemas for k in ("consume", "persist", "produce", "guards") for q, xs in getattr(s, k) if q == p}
                    used |= {re.split(r"[(,)]", a)[1 + i] for a in self.init if a.split("(")[0] == p}
                    fit = [n for n, cs in self.types.items() if used <= set(cs)]
                    if not fit:
                        raise SystemExit("%s: no type holds %s at %s/%d" % (self.name, used, p, i))
                    declared = self.declared.get(p)
                    ts[i] = declared[i] if declared else min(fit, key=lambda n: len(self.types[n]))
        self.fixed = {p for p, w in where.items() if "guards" in w}
        if any(w & {"consume", "persist", "produce"} for p, w in where.items() if p in self.fixed):
            raise SystemExit("%s: a fixed relation is also a resource" % self.name)
        read = {p for p, w in where.items() if w & {"consume", "persist", "guards"}}
        self.preds, base = [], 0
        for p in sorted(types):
            cells = 1
            for t in types[p]:
                cells *= len(self.types[t])
            self.preds.append({"name": p, "types": types[p], "base": base, "cells": cells, "sink": p not in read})
            base += cells
        self.atoms, self.pred = base, {p["name"]: p for p in self.preds}
        self.index = {p["name"]: i for i, p in enumerate(self.preds)}
        names = {self.atom_name(a): a for a in range(self.atoms)}
        order = sorted((n + ":1 ").encode() for n in names)
        rank = {n: i + 1 for i, n in enumerate(order)}
        self.rank = [0] * self.atoms
        for n, a in names.items():
            self.rank[a] = rank[(n + ":1 ").encode()]
        self.names = names

    @staticmethod
    def _decls(decls):
        for d in decls:
            yield d
            yield from Member._decls(getattr(d, "decls", ()) or ())

    def atom_name(self, a):
        p = next(p for p in reversed(self.preds) if p["base"] <= a)
        a, xs = a - p["base"], []
        for t in reversed(p["types"]):
            a, i = divmod(a, len(self.types[t]))
            xs.insert(0, self.types[t][i])
        return "%s(%s)" % (p["name"], ",".join(xs)) if xs else p["name"]

    def _rules(self):
        horn = self.cat.horn_db()
        self.rules, fixed_atoms = [], set()
        import itertools
        for p in self.fixed:
            for xs in itertools.product(*(self.types[t] for t in self.pred[p]["types"])):
                if horn.derivable((p, xs)):
                    fixed_atoms.add("%s(%s)" % (p, ",".join(xs)) if xs else p)
        self.start = sorted((self.names[a], n) for a, n in list(self.init.items()) + [(a, 1) for a in fixed_atoms] if a in self.names and n > 0)
        for s in self.schemas:
            names = list(s.vars)

            def args(p, xs):
                out = []
                for i, x in enumerate(xs):
                    out.append(names.index(x) if x in s.vars else ~self.types[self.pred[p]["types"][i]].index(x))
                return out
            lits = [(k, p, args(p, xs)) for k, ps in (("kConsume", s.consume), ("kPersist", s.persist), ("kFixed", s.guards)) for p, xs in ps]
            bound, left, order = set(), list(lits), []
            while left:                               # next: what narrows most; a resource before a table
                def cost(l):
                    free = {a for a in l[2] if a >= 0} - bound
                    cells = 1
                    for i, a in enumerate(l[2]):
                        if a in free:
                            cells *= len(self.types[self.pred[l[1]]["types"][i]])
                    return (0 if not free else 1 if l[0] != "kFixed" else 2, cells)
                best = min(left, key=cost)
                left.remove(best)
                order.append(best)
                bound |= {a for a in best[2] if a >= 0}
            if bound != set(range(len(names))):
                raise SystemExit("%s: %s has a variable that nothing on its left binds" % (self.name, s.name))
            spends = [l[0] == "kConsume" and l[1] in self.world and self.spent(s.name, l[1]) for l in order]
            self.rules.append({"s": s, "name": s.name, "lits": order, "spends": spends, "outs": [(p, args(p, xs)) for p, xs in s.produce],
                               "apart": [(names.index(x), names.index(y)) for x, y in s.distinct], "vars": names, "types": [s.vars[v] for v in names],
                               "stage": self.stages.index(getattr(s, "pre", None) or s.stage), "post": self.stages.index(s.post) if hasattr(s, "post") else -1,
                               "weight": s.weight, "beat": self.beats_up(s.name) if not hasattr(s, "post") else False})
            for p, _ in s.produce:
                if p in NOT_ROUTED and not self.json.get("generated"):
                    raise SystemExit("%s: %s is a report the engine does not carry" % (self.name, p))

    def _prove(self, events):
        """Grounded again from the lifted tables: the same events, each alike, in the same order."""
        from metis.kernel.nets import _clause_line, _link_line
        mine = []
        for n, r in enumerate(self.rules):
            rows = [{}]
            for _, p, xs in [l for l in r["lits"] if l[0] == "kFixed"]:
                table = [self.args_of(a) for a, k in self.start if self.preds[self.pred_of(a)]["name"] == p]
                rows = [{**q, **new} for q in rows for t in table if (new := self._join(q, xs, t)) is not None]
            for v, t in enumerate(r["types"]):
                rows = [q if v in q else {**q, v: i} for q in rows for i in (range(1) if v in q else range(len(self.types[t])))]
            for q in rows:
                if any(q[a] == q[b] for a, b in r["apart"]):
                    continue
                name = "%s[%s]" % (r["name"], ",".join("%s=%s" % (v, self.types[t][q[i]]) for i, (v, t) in enumerate(zip(r["vars"], r["types"])))) if r["vars"] else r["name"]
                part = [sorted(self.rank[self.atom(p, xs, q)] for k, p, xs in r["lits"] if k == "kConsume"), sorted(self.rank[self.atom(p, xs, q)] for p, xs in r["outs"]),
                        sorted(self.rank[self.atom(p, xs, q)] for k, p, xs in r["lits"] if k == "kPersist")]
                line = tuple(part[0] + [0] + part[1] + [0] + part[2] + [0])
                where = (True, self.stages[r["stage"]], self.stages[r["post"]]) if r["post"] >= 0 else (False, r["stage"])      # links by the stages' names
                mine.append((where, line, r["weight"], n, name, part))
        mine.sort(key=lambda e: e[:3])
        rank = {r: self.atom_name(a) for a, r in enumerate(self.rank)}
        if len(mine) != len(events):
            raise SystemExit("%s: %d events, the compiler has %d" % (self.name, len(mine), len(events)))
        alike = lambda d: sorted(a for a, n in d.items() for _ in range(n))                     # noqa: E731
        key = lambda k, s, e: (_link_line if k == "link" else _clause_line)(e)                  # noqa: E731
        twins = {}
        for k, s, e in events:
            twins.setdefault((k, s, key(k, s, e)), set()).add(e.name)
        for m, (kind, stage, e) in zip(mine, events):
            same = [sorted(rank[i] for i in part) for part in m[5]] == [alike(e.consume), alike(e.produce), alike(e.persist)]
            if not same or m[4] not in twins[kind, stage, key(kind, stage, e)] or m[2] != e.weight or self.stages[self.rules[m[3]]["stage"]] != stage:
                raise SystemExit("%s: %s is not the compiler's %s" % (self.name, m[4], e.name))
        self.ground = len(events)

    def pred_of(self, a):
        return max(i for i, p in enumerate(self.preds) if p["base"] <= a)

    def args_of(self, a):
        p = self.preds[self.pred_of(a)]
        a, xs = a - p["base"], []
        for t in reversed(p["types"]):
            a, i = divmod(a, len(self.types[t]))
            xs.insert(0, i)
        return xs

    @staticmethod
    def _join(q, xs, row):
        new = {}
        for x, c in zip(xs, row):
            if x < 0:
                if ~x != c:
                    return None
            elif q.get(x, new.get(x, c)) != c:
                return None
            else:
                new[x] = c
        return new

    def atom(self, p, xs, q):
        i = 0
        for x, t in zip(xs, self.pred[p]["types"]):
            i = i * len(self.types[t]) + (q[x] if x >= 0 else ~x)
        return self.pred[p]["base"] + i


# One name, two meanings in two members: nav's wait and parking's are two clocks; `stands` is a piece's end for park and a reading for wc. Each gets a fact of its own.
APART = ("waited", "stands")


def fact_name(m, p):
    return "%s_%s" % (m.name, p) if p in APART else p


def facts_of(members):
    """The world's words, one numbering for all members: (pred → first cell), [(name, types, consts)]."""
    out, base = {}, 0
    for m in members:
        for p in sorted(m.world):
            if p not in m.pred or p == "now":
                continue
            shape, q = [m.types[t] for t in m.pred[p]["types"]], fact_name(m, p)
            if q in out:
                if out[q][1] != shape:
                    raise SystemExit("%s: %s is not of the same types as in another member" % (m.name, p))
                continue
            out[q] = base, shape, [t for t in m.pred[p]["types"]]
            base += m.pred[p]["cells"]
    return out, base


def emit(image, members, name):
    facts, nfacts = facts_of(members)
    L = []
    w = L.append
    w("// WRITTEN by chair/tools/compile.py from the rules (image %s v-%s). Do not edit: change the rules and run chair/check.sh generate." % (image["name"], image["hash"]))
    w("#pragma once\n#include \"chair/engine.hh\"\n\nnamespace rules::%s {\n" % name)
    w("// the facts, by name: fact::name<args>; an argument is a number of its type")
    w("namespace fact {")
    types = {}
    for p, (base, shape, ts) in facts.items():
        for t, s in zip(ts, shape):
            if types.setdefault(t, s) != s:
                raise SystemExit("type %s differs between members" % t)
    for t, cs in sorted(types.items()):
        w("enum class %s : int { %s };" % (t.capitalize(), ", ".join(c + "_" for c in cs)))
    for p, (base, shape, ts) in facts.items():
        if not ts:
            w("constexpr int %s = %d;" % (p, base))
        else:
            e = "0"
            for i, s in enumerate(shape):
                e = "int(a%d)" % i if i == 0 else "(%s) * %d + int(a%d)" % (e, len(s), i)
            w("constexpr int %s(%s) { return %d + %s; }" % (p, ", ".join("%s a%d" % (t.capitalize(), i) for i, t in enumerate(ts)), base, e))
    w("constexpr int kCount = %d;" % nfacts)
    rows = []
    for p, (base, shape, ts) in facts.items():
        import itertools
        rows += ["%s(%s)" % (p, ",".join(xs)) if xs else p for xs in itertools.product(*shape)]
    w("constexpr const char* kName[kCount] = {%s};" % ", ".join('"%s"' % r for r in rows))
    w("}  // namespace fact\n")
    for i, m in enumerate(members):
        M = "m%d" % i
        w("// ---- %s: %d rules, %d ground events" % (m.name, len(m.rules), m.ground))
        for t in m.tnames:
            w("constexpr const char* %s_%s[] = {%s};" % (M, t, ", ".join('"%s"' % c for c in m.types[t])))
        w("constexpr Type %s_types[] = {%s};" % (M, ", ".join("{%s_%s, %d}" % (M, t, len(m.types[t])) for t in m.tnames)))
        rows = []
        for p in m.preds:
            ts = [m.tnames.index(t) for t in p["types"]] + [0] * (3 - len(p["types"]))
            f = facts[fact_name(m, p["name"])][0] if p["name"] in m.world and p["name"] != "now" else -1
            rows.append('{"%s", %d, %d, %d, {%s}, %d, %s}' % (p["name"], p["base"], p["cells"], len(p["types"]), ", ".join(map(str, ts)), f, str(p["sink"]).lower()))
        w("constexpr Pred %s_preds[] = {%s};" % (M, ", ".join(rows)))
        lits, outs, apart, rules = [], [], [], []
        for r in m.rules:
            l0, o0, a0 = len(lits), len(outs), len(apart)
            pad = lambda xs: ", ".join(map(str, list(xs) + [0] * (3 - len(xs))))                # noqa: E731
            lits += ["{%d, %s, {%s}, %s}" % (m.index[p], k, pad(xs), str(sp).lower()) for (k, p, xs), sp in zip(r["lits"], r["spends"])]
            outs += ["{%d, {%s}, %s}" % (m.index[p], pad(xs), PORTS.get(p, "kNoPort")) for p, xs in r["outs"]]
            apart += ["{%d, %d}" % q for q in r["apart"]]
            ts = [m.tnames.index(t) for t in r["types"]] + [0] * (10 - len(r["types"]))
            rules.append('{"%s", %s, "%s", %r, %d, %d, %d, %d, %d, %d, %d, %d, %d, %s, {%s}}' % (
                r["name"], text(m.says.get(r["name"], "")), ",".join(r["vars"]), r["weight"], l0, len(r["lits"]), o0, len(r["outs"]), a0, len(r["apart"]), r["stage"], len(r["vars"]), r["post"],
                str(r["beat"]).lower(), ", ".join(map(str, ts))))
            if len(r["vars"]) > MOST["vars"] or len(r["lits"]) > MOST["lits"]:
                raise SystemExit("%s: %s is too large for the engine" % (m.name, r["name"]))
        w("constexpr Lit %s_lits[] = {%s};" % (M, ", ".join(lits)))
        w("constexpr Out %s_outs[] = {%s};" % (M, ", ".join(outs) or "{0, {0, 0, 0}, kNoPort}"))
        w("constexpr Apart %s_apart[] = {%s};" % (M, ", ".join(apart) or "{0, 0}"))
        w("constexpr Rule %s_rules[] = {\n    %s};" % (M, ",\n    ".join(rules)))
        w("constexpr uint16_t %s_rank[] = {%s};" % (M, ", ".join(map(str, m.rank))))
        w("constexpr Start %s_starts[] = {%s};" % (M, ", ".join("{%d, %d}" % q for q in m.start)))
        if m.atoms > MOST["atoms"] or len(m.preds) > MOST["preds"] or nfacts > MOST["facts"] or len(members) > MOST["members"]:
            raise SystemExit("%s: too large for the engine" % m.name)
    rows = []
    for i, m in enumerate(members):
        M = "m%d" % i
        at = lambda p: m.index[p] if p in m.index and (p in m.shared or p == "now") else -1     # noqa: E731
        rows.append('{"%s", %s_types, %s_preds, %s_rules, %s_lits, %s_outs, %s_apart, %s_rank, %s_starts, %d, %d, %d, %d, %d, %d, %d, %d, %d, %d}' % (
            m.name, M, M, M, M, M, M, M, M, len(m.preds), len(m.rules), m.atoms, len(m.start), int(m.json["clock"]["beats"]), len(m.stages),
            at("now") if "now" in m.world else -1, at("tick__grant"), at("tick__gen"), at("tick__cancel")))
    w("constexpr Member kMembersOf[] = {\n    %s};" % ",\n    ".join(rows))
    d = members[-1]
    need = ["tick__stop", "tick", "tick_s", "changed", "tick__status", "age_of", "tick__want", "tick__released", "tick__active", "tick__done"]
    missing = [p for p in need if p not in d.index and p != "tick__status"]
    if missing:
        raise SystemExit("the director has no %s" % missing)
    w('constexpr Image kImage = {"%s", "%s", kMembersOf, %d, %d, %s};' % (image["name"], image["hash"], len(members), nfacts, ", ".join(str(d.index.get(p, -1)) for p in need)))
    w("\n}  // namespace rules::%s" % name)
    return "\n".join(L) + "\n"


def load(image_dir, mixed):
    image_dir = Path(image_dir)
    image = json.loads((image_dir / "image.json").read_text())
    image["hash"] = image_dir.name.rpartition(".v-")[2]
    if mixed:                                          # as world/mixed_host.py plays today's image
        sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "behaviour"))
        from world import chair, mixed_host
        spent = lambda rule, pred: mixed_host.ONE_SHOT.get(rule) == pred                        # noqa: E731
        beats_up = lambda rule: bool(chair.port_of(rule) or rule == "detour")                   # noqa: E731
    else:
        spent, beats_up = (lambda rule, pred: True), (lambda rule: False)
    direct = [m for m in image["members"] if m["role"] == "direct"]
    order = [m for m in image["members"] if m["role"] != "direct"] + direct
    members = [Member(image_dir, m, spent, beats_up) for m in order]
    if mixed:
        global APART
        APART = ()
    d = members[-1]
    if d.types["domain"] != [m.name for m in members[:-1]] or len(d.types["resource"]) != 1 or d.types["tick__status"] != ["running", "success", "failure", "idle"]:
        raise SystemExit("the director's members are not the image's, in its order, with one resource")
    return image, members


def main():
    a = argparse.ArgumentParser()
    a.add_argument("image")
    a.add_argument("out")
    a.add_argument("--name", required=True)
    a.add_argument("--mixed", action="store_true")
    a = a.parse_args()
    image, members = load(a.image, a.mixed)
    out = emit(image, members, a.name)
    Path(a.out).write_text(out)
    print("compile: %s v-%s: %s; sha256 %s" % (image["name"], image["hash"], ", ".join("%s %d rules = %d events" % (m.name, len(m.rules), m.ground) for m in members),
                                               hashlib.sha256(out.encode()).hexdigest()[:12]))


if __name__ == "__main__":
    main()
