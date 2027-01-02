#!/usr/bin/env bash
# chair/check.sh WHAT: the chair's rules in C++. CONTRACTS: the folder of chariot-contracts. Everything but `test` needs the environment of behaviour/check.sh
# (METIS_DEPS: the pinned compiler, libraries and road family).
#   test       the Director, in drawn worlds; with the sanitizers; and how long a step takes
#   generate   program.hh anew from chair/rules (the PC only)
#   program    program.hh is what the rules in this tree give
#   parity     the image of behaviour/domains in the C++ evaluator against the Python runtime, S1 to S10
set -euo pipefail
cd "$(dirname "$0")/.."
here=$PWD; tmp=$(mktemp -d); trap 'rm -rf "$tmp"' EXIT
python() { PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=$METIS_DEPS/metispy:$METIS_DEPS/metis-agent/py:$METIS_DEPS/metis-worlds/libs/semantic-world "$METIS_DEPS/venv/bin/python" "$@"; }
[ "${1:-test}" = test ] || export METISC=${METIS_DEPS:?the folder of behaviour/check.sh deps}/metis-lang/src/metisc METIS_HOME=$METIS_DEPS/metis-catalog/domains/road METIS_CATALOG=$here/behaviour WC_ROAD_DOMAINS=$METIS_DEPS/metis-catalog/domains/road
image() {                                # FOLDER with a composition.yaml -> its built image
    mkdir -p "$tmp/image"; "$METISC" build "$1" -o "$tmp/image" >"$tmp/build.log" 2>&1 || { cat "$tmp/build.log"; exit 1; }
    echo "$tmp"/image/*.image.v-*
}
cxx() { g++ -std=c++17 -Wall -Wextra -I. -I"${CONTRACTS:?the folder of chariot-contracts}/include" "$@"; }
case ${1:-} in
test)
    cxx -O2 chair/tests/chair_test.cc -o "$tmp/test"; "$tmp/test"
    cxx -O1 -g -fsanitize=address,undefined -fno-sanitize-recover=undefined -DSANITIZED chair/tests/chair_test.cc -o "$tmp/san"; echo "with the sanitizers:"; "$tmp/san" | tail -1
    cxx -O2 chair/tests/time_test.cc -o "$tmp/time"; "$tmp/time" ;;
generate) i=$(image chair/rules); python chair/tools/compile.py "$i" chair/program.hh --name all ;;
program)  i=$(image chair/rules); python chair/tools/compile.py "$i" "$tmp/program.hh" --name all; cmp "$tmp/program.hh" chair/program.hh && echo "program.hh is the rules'" ;;
parity)
    i=$(image behaviour/domains); python chair/tools/compile.py "$i" "$tmp/today.hh" --name today --mixed
    g++ -std=c++17 -O2 -Wall -Wextra -shared -fPIC -I. -DPROGRAM="\"$tmp/today.hh\"" -DNAME=today chair/tests/play_c.cc -o "$tmp/today.so"
    python chair/tests/parity.py "$tmp/today.so" "${@:2}" ;;
*) sed -n '2,8p' "$0"; exit 2 ;;
esac
