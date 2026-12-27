#!/bin/sh
# Compiles any Vu program with this backend, for the machine it runs on (x86-64 or ARM64 Linux, or a Mac):
#   compile.sh FILE.vu [-o OUT]      OUT is FILE without .vu unless given
# The first run builds the backend (front.sh, some minutes) and the C runtime (seconds). They are kept, and
# built again when their sources here change (after a change to the checker: front.sh). What the backend
# can't compile it says, and stops.
set -eu
d=$(cd "$(dirname "$0")" && pwd)
root=$(cd "$d/../../.." && pwd)
[ $# -eq 1 ] || { [ $# -eq 3 ] && [ "$2" = -o ]; } || { echo "usage: compile.sh FILE.vu [-o OUT]" >&2; exit 2; }
src=$1
out=${3:-${src%.vu}}
[ -f "$src" ] || { echo "compile.sh: no file $src" >&2; exit 1; }
[ "$out" != "$src" ] || { echo "compile.sh: $src doesn't end in .vu: say -o OUT" >&2; exit 2; }
export VU_STD="$root/std"
newer() { [ ! -e "$1" ] || [ -n "$(find $2 -newer "$1" 2>/dev/null | head -1)" ]; }
[ -x "$d/front" ] && [ -x "$d/emit" ] && [ -x "$d/arm64" ] || (cd "$root" && sh "$d/front.sh") >&2
if newer "$d/emit" "$d/emit.vu $d/regalloc.vu"; then "$root/vu" build "$d/emit.vu" -o "$d/emit" >&2; fi
if newer "$d/arm64" "$d/arm64.vu $d/macho.vu"; then "$root/vu" build "$d/arm64.vu" -o "$d/arm64" >&2; fi
w=$(mktemp -d)
trap 'rm -rf "$w"' EXIT
"$d/front" "$d/support.vu" >"$w/support"
# (a list per field, front.vu's choice, can't be made of a list declared in a loop: as written then)
export VU_X64_GLUE="$w/glue"
"$d/front" "$src" >"$w/program" 2>/dev/null || VU_X64_SOA=0 "$d/front" "$src" >"$w/program"
# (the program's own C, if it has any, is compiled with the runtime, and not kept)
lib="$d/runtime.o"
libs=$(grep '^-l' "$w/glue" || true)
if grep -v '^-l' "$w/glue" >"$w/own"; then
  lib="$w/runtime.o"
  set --
  while read -r f; do set -- "$@" "$f"; done <"$w/own"
  sh "$d/runtime.sh" "$lib" "$@"
elif newer "$lib" "$root/compiler/rt $root/std $d/runtime.sh"; then sh "$d/runtime.sh" "$lib.new" && mv "$lib.new" "$lib"; fi
arch=
case $(uname -m) in aarch64|arm64) arch=--arm64;; esac
[ "$(uname)" != Darwin ] || arch=--macos
"$d/emit" "$w/support" "$w/program" $arch >"$w/a.s"
if [ "$arch" = --arm64 ]; then
  "$d/arm64" "$w/a.s" >"$w/b.s"
  mv "$w/b.s" "$w/a.s"
fi
if [ "$arch" = --macos ]; then
  # (by way of text and the system's assembler where macho.vu can't: it says what it doesn't know)
  "$d/arm64" "$w/a.s" --macos --object "$w/a.o" || {
    "$d/arm64" "$w/a.s" --macos >"$w/b.s"
    cc -c "$w/b.s" -o "$w/a.o"
  }
  # shellcheck disable=SC2086
  cc -Wl,-dead_strip "$w/a.o" "$lib" $libs -o "$out"
else
  as "$w/a.s" -o "$w/a.o"
  # shellcheck disable=SC2086
  gcc -no-pie -Wl,--gc-sections,--wrap=malloc,--wrap=calloc,--wrap=realloc,--wrap=free "$w/a.o" "$lib" $libs -lm -pthread -o "$out"
fi
