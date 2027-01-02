#!/usr/bin/env bash
# gen_code.sh: the code artheia generates from system/rules/package.art and system/link/package.art (src/<name>/lib,
# proto/system/<name>), and the main of the link as a part of its own (deploy/part).
#   tools/gen_code.sh <chariot-contracts checkout> [--check]
# The generated files are tracked: consumers fetch this repository at a commit and cannot run code generation.
# --check: regenerate in a clean export of HEAD and compare. Needs `artheia` on the PATH (ARTHEIA overrides the command).
set -euo pipefail
[ $# -ge 1 ] || { sed -n 2,7p "$0"; exit 2; }
CONTRACTS="$(cd "$1" && pwd)"; CHECK="${2:-}"
PKG="$(cd "$(dirname "$0")/.." && pwd)"
T="$(mktemp -d)"; trap 'rm -rf "$T"' EXIT
if [ "$CHECK" = --check ]; then git -C "$PKG" archive HEAD system src proto deploy MODULE.bazel | tar -x -C "$T"; else cp -r "$PKG/system" "$PKG/src" "$PKG/proto" "$PKG/MODULE.bazel" "$T/"; fi
for d in drive mavlink; do rm -rf "$T/system/$d"; ln -s "$CONTRACTS/system/$d" "$T/system/$d"; done
for name in rules link; do
    rm -rf "$T/src/$name/lib" "$T/proto/system/$name"
    # the generator writes labels from the root, and @module ones by the MODULE.bazel it finds there
    (cd "$T" && ${ARTHEIA:-artheia} gen-fc-lib system/$name/package.art --out src/$name --proto-out proto --ns ara::$name)
    if [ "$CHECK" = --check ]; then
        diff -r "$T/src/$name" "$PKG/src/$name" -x impl
        [ ! -e "$T/proto/system/$name" ] || diff -r "$T/proto/system/$name" "$PKG/proto/system/$name"
    else
        rm -rf "$PKG/src/$name/lib" "$PKG/proto/system/$name"; mkdir -p "$PKG/src/$name" "$PKG/proto/system"
        cp -r "$T/src/$name/lib" "$PKG/src/$name/lib"
        [ ! -e "$T/proto/system/$name" ] || cp -r "$T/proto/system/$name" "$PKG/proto/system/$name"
        [ -e "$PKG/src/$name/impl" ] || cp -r "$T/src/$name/impl" "$PKG/src/$name/impl"      # the first time only: then it is ours
    fi
done

# deploy/part: the main of the link as a part of its own (system/linkpart/component.art).
(cd "$T" && ${ARTHEIA:-artheia} gen-fc system/linkpart/component.art --out apps --proto-out proto)
sed 's|"src/lib/ChairLink.hh"|"src/link/lib/ChairLink.hh"|' "$T/apps/LinkProc/main/main.cc" > "$T/main.cc"
if [ "$CHECK" = --check ]; then diff "$T/main.cc" "$PKG/deploy/part/main/main.cc"; diff "$T/apps/LinkProc/lib/Log.hh" "$PKG/deploy/part/main/lib/Log.hh"
else mkdir -p "$PKG/deploy/part/main/lib"; cp "$T/main.cc" "$PKG/deploy/part/main/main.cc"; cp "$T/apps/LinkProc/lib/Log.hh" "$PKG/deploy/part/main/lib/Log.hh"; fi
[ "$CHECK" != --check ] || echo "generated code is current"
