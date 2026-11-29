#!/bin/bash
# One Vu program built with each layout of its plain-struct lists (VU_SOA=off: one list; full: a list
# per field; hotcold: the hot fields' lists and one of the rest; auto: what the compiler chooses),
# outputs checked equal, then run alternately ROUNDS times (default 5): median wall time and
# instructions retired (macOS /usr/bin/time -l).
#   bench/design/layouts.sh NAME [ARGS...]
cd "$(dirname "$0")" || exit 1
VU=${VU:-../../vu}
ROUNDS=${ROUNDS:-5}
name=$1; shift
mkdir -p out
for m in off full hotcold auto; do
  mode=$m; [ $m = auto ] && mode=""
  VU_SOA=$mode $VU build "$name.vu" -o "out/${name}_$m" || exit 1
done
want=$("out/${name}_off" "$@")
for m in full hotcold auto; do
  [ "$("out/${name}_$m" "$@")" = "$want" ] || { echo "$m: output differs"; exit 1; }
done
echo "== $name $* ($($VU check --checks "$name.vu" | grep 'lists:' | sed 's/.*lists: //'))"
for r in $(seq "$ROUNDS"); do
  for m in off full hotcold auto; do /usr/bin/time -l "out/${name}_$m" "$@" 2>"out/${name}_$m.t$r" >/dev/null; done
done
for m in off full hotcold auto; do
  for r in $(seq "$ROUNDS"); do
    awk '/real/{t=$1}/instructions retired/{i=$1}END{print t, i}' "out/${name}_$m.t$r"
  done | sort -n | awk -v b="$m" -v n="$ROUNDS" 'NR==int((n+1)/2){printf "%-8s %6.3f s  %8.3f G instr\n", b, $1, $2/1e9}'
done
