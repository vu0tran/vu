#!/bin/sh
# Builds every variant into out/ (see NOTES.md). Run from this directory.
#   *_vu: this compiler; *_main: origin/main's (VUC_MAIN_REV, default ab424acb, built from its seed);
#   *_rs: rustc; *_go: go (standard library only).
set -e
RF="-C opt-level=3 -C target-cpu=native -C codegen-units=1 --edition 2021"
GO=${GO:-/usr/local/go/bin/go}
mkdir -p out
if [ ! -x out/vuc_main ]; then
  git show ${VUC_MAIN_REV:-ab424acb}:compiler/vuc_seed.c > out/vuc_main.c
  if grep -q '^#include "vuc_seed_tail.h"' out/vuc_main.c; then
    git show "${VUC_MAIN_REV:-ab424acb}:compiler/vuc_seed_tail.h" > out/vuc_seed_tail.h
  fi
  cc -O2 -w out/vuc_main.c -o out/vuc_main -lm
fi
cp ../../interleave/bst.vu out/bst.vu
for p in tl out/bst; do
  b=$(basename $p)
  ../../../vu build $p.vu -o out/${b}_vu
  out/vuc_main build $p.vu -o out/${b}_main
done
rustc $RF tl.rs -o out/tl_rs
rustc $RF ../../interleave/bst_tree_rs.rs -o out/bst_rs
$GO build -o out/tl_go tl.go
$GO build -o out/bst_go bst.go
