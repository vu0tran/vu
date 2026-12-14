#!/bin/sh
# Builds every variant into out/ and writes the inputs there. Run from this directory.
#   *_main: origin/main's compiler before this branch (built from its seed), *_br: this branch's,
#   *_rs: the Rust twins (std's HashMap), *_go: the Go twins (Go 1.22, standard library only).
set -e
MAIN=${MAIN:-ab424acb}
mkdir -p out
if [ ! -x out/vuc_main ]; then
  git show $MAIN:compiler/vuc_seed.c > out/vuc_main.c
  if grep -q '^#include "vuc_seed_tail.h"' out/vuc_main.c; then
    git show "$MAIN:compiler/vuc_seed_tail.h" > out/vuc_seed_tail.h
  fi
  cc -O2 -w out/vuc_main.c -o out/vuc_main -lm
fi
for p in groupby vocab wordfreq keywords; do
  ../../../vu build $p.vu -o out/${p}_br
  out/vuc_main build $p.vu -o out/${p}_main
  rustc -C opt-level=3 -C target-cpu=native -C codegen-units=1 --edition 2021 $p.rs -o out/${p}_rs
  GOFLAGS=-mod=mod GO111MODULE=off /usr/local/go/bin/go build -o out/${p}_go $p.go
done
[ -f out/rows_big.txt ] || python3 gen.py rows 3000000 200000 > out/rows_big.txt
[ -f out/rows_small.txt ] || python3 gen.py rows 2000 300 > out/rows_small.txt
[ -f out/rows_tiny.txt ] || python3 gen.py rows 200000 6 > out/rows_tiny.txt
[ -f out/words_big.txt ] || python3 gen.py words 6000000 300000 > out/words_big.txt
[ -f out/words_small.txt ] || python3 gen.py words 3000 400 > out/words_small.txt
[ -f out/kw_big.txt ] || python3 gen.py kw 6000000 300000 > out/kw_big.txt
[ -f out/kw_small.txt ] || python3 gen.py kw 3000 400 > out/kw_small.txt
echo built
