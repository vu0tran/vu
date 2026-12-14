#!/bin/bash
# Wall time and CPU time (user + sys) of vugrep and rg searching a folder: medians of N runs, the two
# tools' runs interleaved so that a change in the machine's load hits both alike.
#   grep/tests/bench.sh VUGREP RG [DIR] [N]
# RG_ARGV0=1: RG is a multi-call binary that must be started as "rg".
V=${1:?vugrep}; RG=${2:?rg}; DIR=${3:-.}; N=${4:-11}
rgc() { if [ -n "$RG_ARGV0" ]; then (exec -a rg "$RG" "$@"); else "$RG" "$@"; fi; }
TIMEFORMAT="%R %U %S"
med() { python3 -c 'import sys,statistics; print("%.3f" % statistics.median(float(x) for x in sys.stdin.read().split()))'; }
printf '%-22s %9s %9s %9s %9s\n' "pattern" "rg wall" "vugrep" "rg cpu" "vugrep"
while IFS= read -r line; do
  eval "set -- $line"
  rw=(); vw=(); rc=(); vc=()
  for i in $(seq $N); do
    t=$( { time rgc "$@" "$DIR" >/dev/null 2>&1 </dev/null; } 2>&1 ); rw+=(${t%% *}); rc+=($(echo $t | awk '{print $2+$3}'))
    t=$( { time "$V" "$@" "$DIR" >/dev/null 2>&1 </dev/null; } 2>&1 ); vw+=(${t%% *}); vc+=($(echo $t | awk '{print $2+$3}'))
  done
  printf '%-22s %9s %9s %9s %9s\n' "$line" $(echo ${rw[@]} | med) $(echo ${vw[@]} | med) $(echo ${rc[@]} | med) $(echo ${vc[@]} | med)
done <<'PATS'
fn_call
xyzzy_nothing
-c return
'fn [a-z_]+\('
-i error
-w len
'[0-9]{6,}'
'^import '
'\w+_x\b'
-l panic
-n -C2 deadlock
PATS
