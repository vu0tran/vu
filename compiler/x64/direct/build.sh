#!/bin/sh
# Fresh x86-64 build of vknip. No generated C, bitcode, or object cache.
set -eu
cd "$(dirname "$0")/../../.."
d=$PWD/compiler/x64/direct
out=${1:-"$d/vknip"}
export VU_STD=$PWD/std
w=$(mktemp -d)
trap 'rm -rf "$w"' EXIT
sh "$d/runtime.sh" "$w/lib.o" &
lib=$!
"$d/front" "$d/support.vu" >"$w/support"
"$d/front" knip/vknip.vu >"$w/program"
"$d/emit" "$w/support" "$w/program" >"$w/app.s"
as --64 "$w/app.s" -o "$w/app.o"
wait "$lib"
gcc -no-pie -Wl,--gc-sections "$w/app.o" "$w/lib.o" -lm -pthread -o "$out"
