#!/bin/sh
# Bootstrap from the generated seed. VU_BOOTSTRAP_JOBS=1 keeps the single-file build.
cd "$(dirname "$0")" || exit 1
echo "vu: building the compiler from vuc_seed.c (once)" >&2
# Linux Actions spends much of a cold run compiling the seed. Clang
# at -O1 builds it sooner and also runs the resulting compiler faster
# on both standard Linux images. Respect an explicit C compiler.
opt=-O2
if [ "${GITHUB_ACTIONS:-}" = true ] && [ "${RUNNER_OS:-}" = Linux ] && [ -z "${CC:-}" ] && command -v clang >/dev/null; then
  CC=clang
  opt=-O1
fi
flags="-std=gnu11 -fwrapv -fno-math-errno -fno-trapping-math -ffp-contract=off -w $opt"
work=$(mktemp -d ./bootstrap.XXXXXXXX) || exit 1
trap 'rm -rf "$work"' EXIT
jobs=${VU_BOOTSTRAP_JOBS:-$(getconf _NPROCESSORS_ONLN 2>/dev/null || echo 1)}
case "$jobs" in
  [1-8]) ;;
  ''|*[!0-9]*|0*) jobs=1 ;;
  *) jobs=8 ;;
esac

# Use the seed's normal split-build ABI. Part zero owns main and the runtime state.
# Assign each complete function to the smallest part so far. Inline definitions
# must be visible in every translation unit.
parallel_seed() {
  LC_ALL=C awk -v dir="$work" -v n="$jobs" '
    BEGIN {
      file = head = dir "/head.h"
      for (i = 0; i < n; i++) {
        part[i] = dir "/" i ".c"
        print (i ? "#define VU_PART 1" : "#define VU_PART0 1") > part[i]
        print "#include \"head.h\"" > part[i]
      }
    }
    /^#include "vuc_seed_tail.h"/ { next }
    $0 == "/* vu-part */" { start = 1; next }
    start {
      start = 0
      if ($1 == "VU_FNI") file = head
      else {
        k = 0
        for (i = 1; i < n; i++) if (lines[i]+0 < lines[k]+0) k = i
        file = part[k]
      }
    }
    { print > file; if (file != head) lines[k]++ }
  ' vuc_seed.c vuc_seed_tail.h || return 1
  # Use the same worker pool as a self-hosted build for parallel compiler passes.
  pids=""
  for src in "$work"/*.c; do
    ${CC:-cc} $flags -pthread -DVU_PAR -c "$src" -o "${src%.c}.o" &
    pids="$pids $!"
  done
  failed=0
  for pid in $pids; do wait "$pid" || failed=1; done
  [ "$failed" = 0 ] && ${CC:-cc} $flags -pthread "$work"/*.o -o "$work/vuc" -lm
}

if [ "$jobs" -eq 1 ] || ! parallel_seed; then
  ${CC:-cc} $flags vuc_seed.c -o "$work/vuc" -lm || exit 1
fi
mv "$work/vuc" vuc
