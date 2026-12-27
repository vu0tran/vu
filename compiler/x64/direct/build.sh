#!/bin/sh
# Fresh build of vknip, for this machine (x86-64 or ARM64 Linux, or a Mac). No generated C, bitcode, or object cache.
set -eu
cd "$(dirname "$0")/../../.."
d=$PWD/compiler/x64/direct
out=${1:-"$d/vknip"}
export VU_STD=$PWD/std
wrap=-Wl,--wrap=malloc,--wrap=calloc,--wrap=realloc,--wrap=free
w=$(mktemp -d)
trap 'rm -rf "$w"' EXIT
# (VU_X64_TIME=1: when each step was done, in seconds from the start)
t0=
[ -z "${VU_X64_TIME:-}" ] || t0=$(python3 -c 'import time;print(time.time())')
at() { [ -z "$t0" ] || python3 -c "import time;print('  %5.2f s  $1' % (time.time()-$t0))" >&2; }
# (dev.py passes a runtime object and an emitter it keeps; a cold build has neither)
libo=${VU_X64_LIB:-"$w/lib.o"}
[ -n "${VU_X64_LIB:-}" ] || { sh "$d/runtime.sh" "$libo"; at "C runtime (beside the rest)"; } &
lib=$!
"$d/front" "$d/support.vu" >"$w/support"
"$d/front" knip/vknip.vu >"$w/program"
at "checked"
# analyze_tc's temporaries (parser, syntax tree, walker state) live in a scratch region: only its
# result and the clock samples leave it. kw is the caller's own map: the parser swaps it out and
# back without adding to it.
arm=
mac=
case ${VU_TARGET:-$(uname -m)} in aarch64|arm64) arm=--arm64;; esac
if [ "$(uname)" = Darwin ]; then arm=--macos mac=--macos; fi
x=${VU_X64_CROSS:-}
"${VU_X64_EMIT:-$d/emit}" "$w/support" "$w/program" $arm \
  extract__analyze_tc:kw=keep,t=ast__new_ast,tm=out >"$w/app.s"
at "emitted"
if [ -n "$mac" ]; then
  # (Apple's assembler is slow: in parts, side by side)
  "${VU_X64_ARM64:-$d/arm64}" "$w/app.s" --macos --parts 4 "$w/part"
  at "lowered to ARM64"
elif [ -n "$arm" ]; then
  "${VU_X64_ARM64:-$d/arm64}" "$w/app.s" $mac >"$w/arm.s"
  mv "$w/arm.s" "$w/app.s"
  at "lowered to ARM64"
fi
if [ -n "$mac" ]; then
  all=
  for p in "$w"/part.*.s; do
    cc -c "$p" -o "$p.o" &
    all="$all $!"
  done
  for p in $all; do wait "$p"; done
  at "assembled"
  wait "$lib"
  cc -Wl,-dead_strip "$w"/part.*.o "$libo" -o "$out"
  at "linked"
  exit
fi
"${x}as" "$w/app.s" -o "$w/app.o"
at "assembled"
wait "$lib"
"${x}gcc" -no-pie -Wl,--gc-sections $wrap "$w/app.o" "$libo" -lm -pthread -o "$out"
at "linked"
