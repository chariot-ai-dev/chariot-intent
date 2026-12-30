"""road_pins: the chair's pins against the road's. The road is metis-worlds `road/`: its rules at road/domains/catalog.pin, its compiler at
metis-lang.pin, its law in libs/semantic-world.

    python tools/road_pins.py METIS_DEPS      exit 1 when the chair is behind the road's main branch, or not the road it was checked against

Behind: the road's pin is not the chair's and not an ancestor of it; or a file of the law (LAW) is another on the main branch. A change
elsewhere in the library is only told. ROAD_SOURCE: where the repositories are (default https://github.com/metis-lang-dev)."""
import os
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LIB = "libs/semantic-world/semantic_world"
LAW = ("situation.py", "lane.py")                      # the responses, and the roles, pairs and classes they are asked of


def git(repo, *args):
    return subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True, check=True).stdout.strip()


def pin(text, name=None):
    lines = [ln.split() for ln in text.splitlines() if ln.strip() and not ln.startswith("#")]
    return next(w[-1] for w in lines if name is None or w[0] == name)


def main(argv):
    deps = Path(argv[0])
    source = os.environ.get("ROAD_SOURCE", "https://github.com/metis-lang-dev")
    mine = {"metis-catalog": pin((ROOT / "world" / "catalog.pin").read_text()),
            "metis-lang": pin((ROOT / "world" / "toolchain.pin").read_text(), "metis-lang")}
    bad = []
    with tempfile.TemporaryDirectory(prefix="road-pins-") as t:
        def fetched(name):
            subprocess.run(["git", "clone", "-q", "--bare", "--filter=blob:none", "%s/%s" % (source, name), "%s/%s" % (t, name)], check=True)
            return Path(t) / name
        worlds, here = fetched("metis-worlds"), deps / "metis-worlds"
        for name, f in (("metis-catalog", "catalog.pin"), ("metis-lang", "metis-lang.pin")):
            for repo, at in ((here, "the pinned metis-worlds"), (worlds, "metis-worlds' main branch")):
                road = pin(git(repo, "show", "HEAD:road/domains/%s" % f))
                if road != mine[name] and subprocess.run(["git", "-C", str(fetched(name) if not (Path(t) / name).exists() else Path(t) / name), "merge-base",
                                                          "--is-ancestor", road, mine[name]], capture_output=True).returncode:
                    bad.append("%s: the chair is at %s, the road of %s at %s" % (name, mine[name][:12], at, road[:12]))
        for f in LAW:
            if git(here, "rev-parse", "HEAD:%s/%s" % (LIB, f)) != git(worlds, "rev-parse", "HEAD:%s/%s" % (LIB, f)):
                bad.append("metis-worlds: %s/%s has changed on the main branch since %s" % (LIB, f, git(here, "rev-parse", "--short=12", "HEAD")))
        if not bad and git(here, "rev-parse", "HEAD:%s" % LIB) != git(worlds, "rev-parse", "HEAD:%s" % LIB):
            print("road_pins: the library has other changes on metis-worlds' main branch; the chair need not follow at once")
    for b in bad:
        print("road_pins: behind the road. " + b, file=sys.stderr)
    if not bad:
        print("road_pins: the chair is at the road's rules, compiler and law")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
