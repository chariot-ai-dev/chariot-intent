#!/usr/bin/env bash
# gen_code.sh: the code artheia generates from system/rules/package.art (src/rules/lib, proto/system/rules).
#   tools/gen_code.sh <chariot-contracts checkout> [--check]
# The generated files are tracked: consumers fetch this repository at a commit and cannot run code generation.
# --check: regenerate in a clean export of HEAD and compare. Needs `artheia` on the PATH (ARTHEIA overrides the command).
set -euo pipefail
[ $# -ge 1 ] || { sed -n 2,6p "$0"; exit 2; }
CONTRACTS="$(cd "$1" && pwd)"; CHECK="${2:-}"
PKG="$(cd "$(dirname "$0")/.." && pwd)"
T="$(mktemp -d)"; trap 'rm -rf "$T"' EXIT
if [ "$CHECK" = --check ]; then git -C "$PKG" archive HEAD system src proto MODULE.bazel | tar -x -C "$T"; else cp -r "$PKG/system" "$PKG/src" "$PKG/proto" "$PKG/MODULE.bazel" "$T/"; fi
rm -rf "$T/src/rules/lib" "$T/proto/system/rules" "$T/system/drive"
ln -s "$CONTRACTS/system/drive" "$T/system/drive"
# the generator writes labels from the root, and @module ones by the MODULE.bazel it finds there
(cd "$T" && ${ARTHEIA:-artheia} gen-fc-lib system/rules/package.art --out src/rules --proto-out proto --ns ara::rules)
if [ "$CHECK" = --check ]; then
    diff -r "$T/src" "$PKG/src"; diff -r "$T/proto" "$PKG/proto"; echo "generated code is current"
else
    rm -rf "$PKG/src/rules/lib" "$PKG/proto/system/rules"; mkdir -p "$PKG/src/rules" "$PKG/proto/system"
    cp -r "$T/src/rules/lib" "$PKG/src/rules/lib"; cp -r "$T/proto/system/rules" "$PKG/proto/system/rules"
    [ -e "$PKG/src/rules/impl" ] || cp -r "$T/src/rules/impl" "$PKG/src/rules/impl"      # the first time only: then it is ours
fi
