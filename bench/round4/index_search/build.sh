#!/bin/sh
# Builds every variant into out/ (see NOTES.md). Run from this directory.
#   PROG_vu: with this compiler (../../../vu); PROG_main: with origin/main's compiler before this
#   branch (built from its seed, commit ab424acb); PROG_rs: the Rust twin; PROG_go: the Go twin
#   (fn_str's twins are find_str's).
set -e
RF="-C opt-level=3 -C target-cpu=native -C codegen-units=1 --edition 2021"
GO=${GO:-/usr/local/go/bin/go}
mkdir -p out
if [ ! -x out/vuc_main ]; then
  git show ab424acb:compiler/vuc_seed.c > out/vuc_main.c
  cc -O2 -w out/vuc_main.c -o out/vuc_main -lm
fi
for p in in_int find_str fn_str any_float; do
  ../../../vu build $p.vu -o out/${p}_vu
  out/vuc_main build $p.vu -o out/${p}_main
  t=$p; [ $p = fn_str ] && t=find_str   # (the same twins: Rust's position, Go's slices.Index)
  rustc $RF $t.rs -o out/${p}_rs
  $GO build -o out/${p}_go $t.go
done
