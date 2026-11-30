#!/bin/sh
# Builds every program into out/ (see NOTES.md). Run from this directory.
#   P_vu: with this compiler (../../../vu); P_main: with origin/main's compiler before this branch
#   (built from its seed, commit ab424acb); P_rs and P_go: the Rust and Go twins.
set -e
RF="-C opt-level=3 -C target-cpu=native -C codegen-units=1 --edition 2021"
GO=${GO:-/usr/local/go/bin/go}
mkdir -p out
if [ ! -x out/vuc_main ]; then
  git show ab424acb:compiler/vuc_seed.c > out/vuc_main.c
  cc -std=gnu11 -fwrapv -fno-math-errno -fno-trapping-math -ffp-contract=off -w -O2 out/vuc_main.c -o out/vuc_main -lm
fi
for p in outlier heavy rows worst; do
  ../../../vu build $p.vu -o out/${p}_vu
  out/vuc_main build $p.vu -o out/${p}_main
  rustc $RF $p.rs -o out/${p}_rs
  $GO build -o out/${p}_go $p.go
done
