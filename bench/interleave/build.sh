#!/bin/sh
# Builds every variant into out/ (see NOTES.md). Run from this directory.
#   mp_vu: mp.vu with this compiler (its prefetching on); mp_base, mp_pfD, mp_grpG: hand edits of
#   the C that the compiler without prefetching (origin/main's seed, VUC_OLD) makes of mp.vu.
set -e
CF="-O3 -fno-stack-protector -w"
case "$(uname -m)" in arm64|aarch64) CF="$CF -mcpu=native" ;; *) CF="$CF -march=native" ;; esac
mkdir -p out
if [ ! -x out/vuc_old ]; then
  git show 69735424:compiler/vuc_seed.c > out/vuc_old.c
  cc -O2 -w out/vuc_old.c -o out/vuc_old -lm
fi
../../vu build mp.vu -o out/mp_vu
out/vuc_old build mp.vu -o out/mp_old --emit-c out/mp_old.c
python3 mk_map.py out/mp_old.c out/mp_il.c
cc $CF out/mp_il.c -o out/mp_base -lm
for d in 4 8 16 32; do cc $CF -DPFD=$d out/mp_il.c -o out/mp_pf$d -lm; done
for g in 4 8 16; do cc $CF -DGRP=$g out/mp_il.c -o out/mp_grp$g -lm; done
cc $CF bst.c -o out/bst_base
for g in 4 8 16; do cc $CF -DG=$g bst.c -o out/bst_amac$g; done
if command -v rustc >/dev/null; then
  for r in mp_rs bst_rs; do rustc -C opt-level=3 -C target-cpu=native $r.rs -o out/$r; done
fi
