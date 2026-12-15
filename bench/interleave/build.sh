#!/bin/sh
# Builds every variant into out/ (see NOTES.md). Run from this directory.
#   *_vu: with this compiler; *_main: with origin/main's compiler before this branch (VUC_MAIN,
#   built from its seed). mp_base, mp_pfD, mp_grpG: hand edits of the C that compiler makes of
#   mp_hand.vu. bst_base, bst_amacG: bst.c by hand. *_rs: the Rust twins; *_go: the Go twins (go build
#   defaults, GOGC unset: 100).
set -e
CF="-O3 -fno-stack-protector -w"
case "$(uname -m)" in arm64|aarch64) CF="$CF -mcpu=native" ;; *) CF="$CF -march=native" ;; esac
RF="-C opt-level=3 -C target-cpu=native -C codegen-units=1 --edition 2021"
mkdir -p out
if [ ! -x out/vuc_main ]; then
  git show ${VUC_MAIN_REV:-02414397}:compiler/vuc_seed.c > out/vuc_main.c
  if grep -q '^#include "vuc_seed_tail.h"' out/vuc_main.c; then
    git show "${VUC_MAIN_REV:-02414397}:compiler/vuc_seed_tail.h" > out/vuc_seed_tail.h
  fi
  cc -O2 -w out/vuc_main.c -o out/vuc_main -lm
fi
for p in mp bst ins ins_str small flat chain; do
  ../../vu build $p.vu -o out/${p}_vu
  out/vuc_main build $p.vu -o out/${p}_main
done
out/vuc_main build mp_hand.vu -o out/mp_old --emit-c out/mp_old.c
python3 mk_map.py out/mp_old.c out/mp_il.c
cc $CF out/mp_il.c -o out/mp_base -lm
for d in 4 8 16 32; do cc $CF -DPFD=$d out/mp_il.c -o out/mp_pf$d -lm; done
for g in 4 8 16; do cc $CF -DGRP=$g out/mp_il.c -o out/mp_grp$g -lm; done
cc $CF bst.c -o out/bst_base
for g in 4 8 16; do cc $CF -DG=$g bst.c -o out/bst_amac$g; done
if command -v rustc >/dev/null; then
  for r in mp_rs bst_rs bst_tree_rs ins_rs ins_str_rs chain_rs; do rustc $RF $r.rs -o out/$r; done
fi
GO=${GO:-$(command -v go || echo /usr/local/go/bin/go)}
if [ -x "$GO" ]; then
  for g in mp_go bst_go ins_go ins_str_go chain_go; do "$GO" build -o out/$g $g.go; done
fi
