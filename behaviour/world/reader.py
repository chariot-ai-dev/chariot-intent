"""reader — a scene's committed renders read as they are (wc-world step 2e): the flat atom form
(<S>.atoms), the poses (<S>.states.jsonl) and the net's lane centre lines (scenes/nets/<net>.yaml, the committed
input: the atoms name the segments but not the lines they lie on). No format of step 1 is changed.

    read(path_to_atoms) -> Scene     the header, the static atoms, the world per tick (cumulative), the poses per tick"""
import json
import re
from dataclasses import dataclass, field
from pathlib import Path

import yaml

ATOM = re.compile(r"^([a-z_][a-z0-9_]*)(?:\((.*)\))?$")


def parse(atom):
    """'curb(sw_s,road)' -> ('curb', ('sw_s', 'road')); 'x' -> ('x', ())."""
    m = ATOM.match(atom)
    if not m:
        raise ValueError("not an atom: %r" % atom)
    return m.group(1), tuple(a for a in (m.group(2) or "").split(",") if a)


@dataclass
class Scene:
    name: str
    header: dict                          # scene, net, dt, ticks, cell, seg and the scene's params
    static: list                          # the I atoms, in file order
    ticks: list                           # [{atom: n}] the world at tick k (cumulative over the T blocks)
    states: list                          # [{tick, t, bodies, signals}] the poses at tick k
    chair: dict                           # the states header's chair: x, y, width, length, speed
    net: dict                             # scenes/nets/<net>.yaml as committed
    root: Path = field(default=None)

    @property
    def dt(self):
        return float(self.header["dt"])

    def of(self, pred):
        """The static atoms of PRED as argument tuples, in file order."""
        return [a for p, a in (parse(x) for x in self.static) if p == pred]


def read_atoms(path):
    head, static, ticks, cur = None, [], [], None
    for n, line in enumerate(Path(path).read_text().splitlines(), 1):
        if not line.strip():
            continue
        if line.startswith("scene "):
            parts = line.split()
            head = {"scene": parts[1]}
            for kv in parts[2:]:
                k, v = kv.split("=", 1)
                head[k] = v
            continue
        tag, _, rest = line.partition(" ")
        if tag == "I":
            a, cnt = rest.rsplit(" ", 1)
            static.append(a)
        elif tag == "T":
            k = int(rest)
            if k != len(ticks):
                raise ValueError("%s:%d: tick %d out of order" % (path, n, k))
            cur = dict(ticks[-1]) if ticks else {}
        elif tag in "+-" and tag:
            a, cnt = rest.rsplit(" ", 1)
            if tag == "+":
                cur[a] = cur.get(a, 0) + int(cnt)
            else:
                cur[a] = cur.get(a, 0) - int(cnt)
                if cur[a] <= 0:
                    cur.pop(a)
        elif tag == ".":
            ticks.append(cur)
        else:
            raise ValueError("%s:%d: %r" % (path, n, line))
    for k in ("dt", "cell", "seg"):
        head[k] = float(head[k])
    head["ticks"] = int(head["ticks"])
    return head, static, ticks


def read_states(path):
    lines = [json.loads(x) for x in Path(path).read_text().splitlines() if x.strip()]
    return lines[0], lines[1:]


def read(atoms_path):
    """The scene whose renders are ATOMS_PATH (scenes/<S>/<V>.atoms) and its .states.jsonl beside it."""
    p = Path(atoms_path)
    head, static, ticks = read_atoms(p)
    shead, states = read_states(p.with_name(p.name[:-len(".atoms")] + ".states.jsonl"))
    if len(ticks) != head["ticks"] or len(states) != head["ticks"]:
        raise ValueError("%s: %d ticks of atoms, %d of states, the header says %d"
                         % (p, len(ticks), len(states), head["ticks"]))
    scenes = p.parent.parent
    net = yaml.safe_load((scenes / "nets" / ("%s.yaml" % head["net"])).read_text())
    return Scene(head["scene"], head, static, ticks, states, shead["chair"], net, scenes)
