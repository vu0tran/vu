#!/bin/sh
# Builds every variant into out/ (see NOTES.md). Run from this directory.
#   *_vu: this branch's compiler; *_main: origin/main's before this branch (built from its seed);
#   *_rs: the Rust twins (run with FAST=1 for FNV-1a from ~/.cargo's fnv crate, else std's SipHash).
set -e
RO="-C opt-level=3 -C target-cpu=native -C codegen-units=1"; RF="$RO --edition 2021"
MAIN=${MAIN:-02414397}
mkdir -p out
if [ ! -x out/vuc_main ]; then
  git show $MAIN:compiler/vuc_seed.c > out/vuc_main.c
  if grep -q '^#include "vuc_seed_tail.h"' out/vuc_main.c; then
    git show "$MAIN:compiler/vuc_seed_tail.h" > out/vuc_seed_tail.h
  fi
  cc -O2 -w out/vuc_main.c -o out/vuc_main -lm
fi
# (origin/main's std too, for groups.vu's data module)
mkdir -p out/std_main
git show $MAIN:std/data.vu > out/std_main/data.vu
for p in dict join wc groups; do
  ../../vu build $p.vu -o out/${p}_vu
  VU_STD=out/std_main out/vuc_main build $p.vu -o out/${p}_main
done
FNV=$(ls -d ~/.cargo/registry/src/*/fnv-1.0.7 | head -1)
rustc $RO --crate-type=lib --crate-name fnv --edition 2015 $FNV/lib.rs -o out/libfnv.rlib
for r in dict_rs join_rs wc_rs; do rustc $RF --extern fnv=out/libfnv.rlib $r.rs -o out/$r; done
# *_go: the Go twins (go build defaults; GOGC unset, so 100)
GO=${GO:-$(command -v go || echo /usr/local/go/bin/go)}
if [ -x "$GO" ]; then
  for g in dict_go join_go wc_go; do "$GO" build -o out/$g $g.go; done
fi
