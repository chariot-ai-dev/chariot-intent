"""replay — a recorded run of the motion side, checked offline (wc-motion step 3; docs/MOTION.md §6.3): the log's poses, people
and commands go through Motion with a ReplayBase, and its readings and plans must be the log's, byte for byte. No image, no ROS, no
the simulator host. The poses are the log's, so a changed planner shows as a diff and not as another trajectory.

    python -m world.replay <V> [log]    the committed golden's log, or LOG"""
import json
import sys
import tempfile
from pathlib import Path

from . import base, motion
from .reader import read

ROOT = Path(__file__).resolve().parent.parent


def load(v, path=None):
    p = Path(path) if path else ROOT / "scenes" / v.rstrip("abc") / "golden" / "planned" / ("%s.motion.jsonl" % v)
    return [json.loads(x) for x in p.read_text().splitlines()]


def replay(v, log):
    """→ [(tick, what differs)]."""
    sc = read(ROOT / "scenes" / v.rstrip("abc") / ("%s.atoms" % v))
    out = []
    with tempfile.TemporaryDirectory(prefix="wc-replay-") as wd:
        w = motion.Motion(sc, wd, base=base.ReplayBase(log))
        for t in log:
            w.read()
            w.tick([tuple(c) for c in t["commands"]])
            mine = w.log[-1]
            keys = ("facts", "word", "told", "plan", "free", "named", "pose") + (("moved",) if t is not log[-1] else ())   # … the next pose's
            out.extend((t["tick"], k) for k in keys if mine[k] != t[k])
    return out


if __name__ == "__main__":
    diff = replay(sys.argv[1], load(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else None))
    print("replay: %s" % ("identical" if not diff else "DIFFER: %s" % diff[:12]))
    sys.exit(1 if diff else 0)
