#!/bin/sh
# Builds every variant into out/ (see NOTES.md). Run from this directory.
#   PROG_vu: with this compiler (../../vu); PROG_main: with origin/main's compiler before this branch
#   (built from its seed, commit 02414397); PROG_rs: the Rust twin.
set -e
RF="-C opt-level=3 -C target-cpu=native -C codegen-units=1 --edition 2021"
mkdir -p out
if [ ! -x out/vuc_main ]; then
  git show 02414397:compiler/vuc_seed.c > out/vuc_main.c
  cc -O2 -w out/vuc_main.c -o out/vuc_main -lm
fi
for p in g1 g1h g2 g2a g2w g3; do
  ../../vu build $p.vu -o out/${p}_vu
  out/vuc_main build $p.vu -o out/${p}_main
done
if command -v rustc >/dev/null; then
  for r in g1_rs g2_rs g3_rs; do rustc $RF $r.rs -o out/$r; done
fi
# PROG_go: the Go twins (go build defaults; GOGC unset, so 100)
GO=${GO:-$(command -v go || echo /usr/local/go/bin/go)}
if [ -x "$GO" ]; then
  for g in g1_go g2_go g3_go; do "$GO" build -o out/$g $g.go; done
fi
