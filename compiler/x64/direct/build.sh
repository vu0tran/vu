#!/bin/sh
# Fresh x86-64 build of vknip. No generated C, bitcode, or object cache.
set -eu
cd "$(dirname "$0")/../../.."
d=$PWD/compiler/x64/direct
out=${1:-"$d/vknip"}
export VU_STD=$PWD/std
wrap=-Wl,--wrap=malloc,--wrap=calloc,--wrap=realloc,--wrap=free
w=$(mktemp -d)
trap 'rm -rf "$w"' EXIT
# (dev.py passes a runtime object and an emitter it keeps; a cold build has neither)
libo=${VU_X64_LIB:-"$w/lib.o"}
[ -n "${VU_X64_LIB:-}" ] || sh "$d/runtime.sh" "$libo" &
lib=$!
"$d/front" "$d/support.vu" >"$w/support"
"$d/front" knip/vknip.vu >"$w/program"
# analyze_tc's temporaries (parser, syntax tree, walker state) live in a scratch region: only its
# result and the clock samples leave it. kw is the caller's own map: the parser swaps it out and
# back without adding to it.
arm=
case ${VU_TARGET:-$(uname -m)} in aarch64|arm64) arm=--arm64;; esac
x=${VU_X64_CROSS:-}
"${VU_X64_EMIT:-$d/emit}" "$w/support" "$w/program" $arm \
  extract__analyze_tc:kw=keep,t=ast__new_ast,tm=out >"$w/app.s"
if [ -n "$arm" ]; then
  "${VU_X64_ARM64:-$d/arm64}" "$w/app.s" >"$w/arm.s"
  mv "$w/arm.s" "$w/app.s"
fi
"${x}as" "$w/app.s" -o "$w/app.o"
wait "$lib"
"${x}gcc" -no-pie -Wl,--gc-sections $wrap "$w/app.o" "$libo" -lm -pthread -o "$out"
