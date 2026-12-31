#!/usr/bin/env bash
# check.sh: the chair's behaviour rules, checked from a clean clone against the pinned Metis toolchain and road rules.
#
#   behaviour/check.sh            everything below, in this order
#   behaviour/check.sh deps       fetch the pins of world/*.pin into $METIS_DEPS, build metisc, make the Python environment
#   behaviour/check.sh scenes     the scenes parse, their renders and the README's cards are current
#   behaviour/check.sh records    the image links to domains/image.golden; S1 to S10 play to the committed records, byte for byte
#   behaviour/check.sh tests      the test suite; a skipped test is a failure
#   behaviour/check.sh align      ROAD.md, the table of the chair against the road, is complete and true, no road rule is overridden, no rule of the
#                                 chair's moves a chair the road's rules hold, and the two hosts state the same zone and lead; and the
#                                 pins are not behind the road's own (this asks metis-worlds' main branch, so it can fail with no change here)
#
# Needs git, make, an OCaml compiler (ocaml-nox) and Python 3.12 (PYTHON=<interpreter>). METIS_DEPS defaults to behaviour/.deps.
set -euo pipefail
ROOT=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
DEPS=${METIS_DEPS:-$ROOT/.deps}
REPOS="metis-lang metispy metis-agent metis-worlds metis-catalog"
export PYTHONDONTWRITEBYTECODE=1 PYTHONNOUSERSITE=1
cd "$ROOT"

pin() {
  case $1 in
    metis-worlds) grep -v '^#' world/semantic-world.pin ;;
    metis-catalog) grep -v '^#' world/catalog.pin ;;
    *) sed -n "s/^$1 //p" world/toolchain.pin ;;
  esac | tr -d '[:space:]'
}

deps() {
  mkdir -p "$DEPS"
  for r in $REPOS; do
    if [ "$(git -C "$DEPS/$r" rev-parse HEAD 2>/dev/null)" != "$(pin "$r")" ]; then
      # only what this script fetched into its own folder is replaced; somebody's checkout never is
      if [ -e "$DEPS/$r" ]; then
        if [ "$DEPS" != "$ROOT/.deps" ]; then
          echo "check.sh: $DEPS/$r is not at $(pin "$r"): check that commit out, or use an empty METIS_DEPS" >&2
          exit 1
        fi
        rm -rf "${ROOT:?}/.deps/$r"
      fi
      git init -q "$DEPS/$r"
      git -C "$DEPS/$r" fetch -q --depth 1 "https://github.com/metis-lang-dev/$r.git" "$(pin "$r")"
      git -C "$DEPS/$r" -c advice.detachedHead=false checkout -q FETCH_HEAD
    fi
  done
  make -s -C "$DEPS/metis-lang" metisc
  [ -x "$DEPS/venv/bin/python" ] || "${PYTHON:-python3.12}" -m venv "$DEPS/venv"
  "$DEPS/venv/bin/python" -m pip install -q --disable-pip-version-check -r requirements.txt
}

use_deps() {
  for r in $REPOS; do
    if [ "$(git -C "$DEPS/$r" rev-parse HEAD 2>/dev/null)" != "$(pin "$r")" ] || [ -n "$(git -C "$DEPS/$r" status --porcelain)" ]; then
      echo "check.sh: $DEPS/$r is not a clean checkout of $(pin "$r"): run behaviour/check.sh deps" >&2
      exit 1
    fi
  done
  PY=$DEPS/venv/bin/python
  export METISC=$DEPS/metis-lang/src/metisc WC_ROAD_DOMAINS=$DEPS/metis-catalog/domains/road
  export PYTHONPATH=$DEPS/metispy:$DEPS/metis-agent/py:$DEPS/metis-worlds/libs/semantic-world
}

scenes() {
  "$PY" -m pyflakes tools tests world
  "$PY" tools/scene.py check
  "$PY" -m pytest -q -p no:cacheprovider tests/test_scenes.py      # the renders are the generator's
  "$PY" tools/cards_readme.py --check
}

records() {
  local got
  got=$(cd domains && METIS_HOME=$WC_ROAD_DOMAINS METIS_CATALOG=$ROOT "$METISC" --link composition.yaml --check | sed -n 's/^image chair v-//p')
  echo "image $got, domains/image.golden $(cat domains/image.golden)"
  [ "$got" = "$(cat domains/image.golden)" ]
  "$PY" -m world.record --check
  "$PY" -m world.replay S2
  "$PY" -m world.replay S4
}

tests() {
  # one process per file, as many at a time as there are cores (JOBS): together they need more than half an hour one after the other
  rm -rf "$DEPS/tests"; mkdir -p "$DEPS/tests"; export PY DEPS; local rc=0
  ls tests/test_*.py | xargs -P "${JOBS:-$(nproc)}" -I{} bash -c '"$PY" -m pytest -q -rs -p no:cacheprovider "$1" > "$DEPS/tests/$(basename "$1").log" 2>&1' _ {} || rc=1
  cat "$DEPS"/tests/*.log | tee "$DEPS/tests.log"
  [ $rc = 0 ] || { echo "check.sh: a test file failed" >&2; exit 1; }
  if grep -q '^SKIPPED' "$DEPS/tests.log"; then echo "check.sh: a test was skipped" >&2; exit 1; fi
}

align() {
  "$PY" -m pytest -q -rs -p no:cacheprovider tests/test_road_table.py tests/test_arbitration.py tests/test_road_facts.py | tee "$DEPS/align.log"
  if grep -q '^SKIPPED' "$DEPS/align.log"; then echo "check.sh: a test was skipped" >&2; exit 1; fi
  pins
}

pins() { "$PY" tools/road_pins.py "$DEPS"; }

case ${1:-all} in
  deps) deps ;;
  scenes | records | tests | align) use_deps; "$1" ;;
  all) deps; use_deps; scenes; records; tests; pins; echo "check.sh: all passed" ;;
  *) sed -n '2,14s/^# \{0,1\}//p' "$0"; exit 2 ;;
esac
