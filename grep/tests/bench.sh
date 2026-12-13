#!/bin/bash
# Wall-time medians and CPU time (user + sys, median) of vugrep and rg over a folder.
#   grep/tests/bench.sh VUGREP RG DIR [RUNS]
# RG_ARGV0=1: RG is a multi-call binary that must be started as "rg".
V=${1:?vugrep}; RG=${2:?rg}; DIR=${3:-.}; N=${4:-11}
rgc() { if [ -n "$RG_ARGV0" ]; then (exec -a rg "$RG" "$@"); else "$RG" "$@"; fi; }
TIMEFORMAT="%R %U %S"
med() { sort -n | awk '{a[NR]=$1} END {print a[int((NR+1)/2)]}'; }
run() {  # tool args...: prints "wall cpu" medians
  local tool=$1; shift
  local walls=() cpus=()
  for i in $(seq $N); do
    local t
    if [ "$tool" == rg ]; then t=$( { time rgc "$@" >/dev/null 2>/dev/null; } 2>&1 )
    else t=$( { time "$V" "$@" >/dev/null 2>/dev/null; } 2>&1 ); fi
    walls+=($(echo "$t" | awk '{print $1}'))
    cpus+=($(echo "$t" | awk '{print $2 + $3}'))
  done
  echo "$(printf '%s\n' "${walls[@]}" | med) $(printf '%s\n' "${cpus[@]}" | med)"
}
export RG_ARGV0
printf '%-34s %10s %10s %10s %10s\n' "pattern" "rg wall" "vugrep" "rg cpu" "vugrep"
for args in "fn_call" "-c return" "xyzzy_nothing" "fn [a-z_]+\\(" "-i error" "-w len" "[0-9]{6,}" "^import " "-l panic"; do
  set -f
  r=$(run rg $args "$DIR"); v=$(run vu $args "$DIR")
  set +f
  printf '%-34s %10s %10s %10s %10s\n' "$args" ${r% *} ${v% *} ${r#* } ${v#* }
done
