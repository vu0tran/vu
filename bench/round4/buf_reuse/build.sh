#!/bin/sh
# Builds every benchmark into out/: PROG_main with origin/main's compiler (out/vuc_main: copy it there
# from a build of origin/main, compiler/vuc), PROG_br with this branch's, PROG_rs (rustc), PROG_go.
# Run from this directory.
set -e
R=../../..
export VU_STD=$(cd $R/std && pwd)
RF="-C opt-level=3 -C target-cpu=native -C codegen-units=1 --edition 2021"
GO=${GO:-/usr/local/go/bin/go}
mkdir -p out
for p in tl ts tk tw tm; do
  out/vuc_main build $p.vu -o out/${p}_main
  $R/compiler/vuc build $p.vu -o out/${p}_br
  rustc $RF $p.rs -o out/${p}_rs
  GOFLAGS= GO111MODULE=off $GO build -o out/${p}_go $p.go
done
echo BUILT
