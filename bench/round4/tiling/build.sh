#!/bin/sh
# Builds every variant into out/ (see NOTES.md). Run from this directory.
#   PROG_vu: with this compiler (../../../vu); PROG_main: with origin/main's compiler before this
#   branch (built from its seed, commit ab424acb); PROG_rs: the Rust twin; PROG_go: the Go twin.
set -e
RF="-C opt-level=3 -C target-cpu=native -C codegen-units=1 --edition 2021"
GO=${GO:-/usr/local/go/bin/go}
mkdir -p out
if [ ! -x out/vuc_main ]; then
  git show ab424acb:compiler/vuc_seed.c > out/vuc_main.c
  cc -O2 -w out/vuc_main.c -o out/vuc_main -lm
fi
for p in mm mms tr addt stc str fw; do
  ../../../vu build $p.vu -o out/${p}_vu
  out/vuc_main build $p.vu -o out/${p}_main
  if command -v rustc >/dev/null; then rustc $RF $p.rs -o out/${p}_rs; fi
  if [ -x "$GO" ]; then GOFLAGS=-mod=mod GO111MODULE=off "$GO" build -o out/${p}_go $p.go; fi
done
