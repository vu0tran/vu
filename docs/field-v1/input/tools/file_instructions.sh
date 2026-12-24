#!/bin/sh
# fileins.sh SUFFIX... : instructions retired with stdin from a file (deterministic), min of 3, per case
S=${FIELD_WORK:?a scratch folder: in/CASE.work (the fixtures), diag/ (binaries and C)}
for c in arena billiards buildplan classify dispatch edgecache editor inventory motion pack picker segments sheet track transit; do
  line="$c"
  for s in "$@"; do
    best=0
    for i in 1 2 3; do
      v=$(/usr/bin/time -l $S/diag/$c.$s < $S/in/$c.work 2>&1 >/dev/null | awk '/instructions retired/{print $1}')
      if [ "$best" = 0 ] || [ "$v" -lt "$best" ]; then best=$v; fi
    done
    line="$line $best"
  done
  echo "$line"
done
