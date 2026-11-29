#!/bin/bash
# Probe for "the compiler owns representation": what storing one Int field in 32 bits would save.
# Emits each benchmark's C, rewrites the named struct's int64_t field to int32_t by hand (sed), builds
# both with the same flags and prints instructions retired (macOS /usr/bin/time -l), max RSS and the
# output (which must match). Not a compiler feature: a measurement before writing one.
#   bench/mem/narrow_probe.sh
cd "$(dirname "$0")" || exit 1
VU=${VU:-../../vu}
OUT=${OUT:-$(mktemp -d)}
F="-std=gnu11 -O3 -march=native -fwrapv -fno-math-errno -fno-trapping-math -ffp-contract=off -w -lpthread -lm"
probe() {  # bench, sed expression, args
  $VU build $1.vu -o "$OUT/$1.vubin" --emit-c "$OUT/$1.c" >/dev/null || exit 1
  sed "$2" "$OUT/$1.c" > "$OUT/${1}32.c"
  cmp -s "$OUT/$1.c" "$OUT/${1}32.c" && { echo "$1: the rewrite matched nothing"; return; }
  for v in $1 ${1}32; do
    cc $F "$OUT/$v.c" -o "$OUT/b_$v" || exit 1
    for k in 1 2 3; do
      o=$( { /usr/bin/time -l "$OUT/b_$v" $3 > "$OUT/out_$v"; } 2>&1 )
      echo "$v ins=$(echo "$o" | awk '/instructions retired/{print $1}') rss=$(echo "$o" | awk '/maximum resident/{print $1}') out=$(cat "$OUT/out_$v")"
    done
  done
}
probe points 's/int64_t f_id; bool f_alive;/int32_t f_id; bool f_alive;/' "1000000 30"
probe rows 's/struct T_Row { int64_t f_id;/struct T_Row { int32_t f_id;/' "2000000 20"
probe recs 's/struct T_Rec { int64_t f_id;/struct T_Rec { int32_t f_id;/' "200000 10"
