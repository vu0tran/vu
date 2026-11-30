#!/bin/sh
# Builds every variant into out/ (see NOTES.md). Run from this directory.
#   *_vu: with this branch's compiler; *_main: with origin/main's (VUC_MAIN, built from the seed of
#   02414397, the commit this branch starts from). rdp: the hand-written prototype (proto.c put into
#   origin/main's C for rd.vu by mk_proto.py; RO= picks the variant). gather: list gathers by hand.
set -e
CF="-O3 -fno-stack-protector -w"
case "$(uname -m)" in arm64|aarch64) CF="$CF -mcpu=native" ;; *) CF="$CF -march=native" ;; esac
RF="-C opt-level=3 -C target-cpu=native -C codegen-units=1 --edition 2021"
mkdir -p out
if [ ! -x out/vuc_main ]; then
  git show 02414397:compiler/vuc_seed.c > out/vuc_main.c
  cc -O2 -w out/vuc_main.c -o out/vuc_main -lm
fi
for p in rd rd_for rdf; do
  ../../vu build $p.vu -o out/${p}_vu
  out/vuc_main build $p.vu -o out/${p}_main
done
out/vuc_main build rd.vu -o out/rd_tmp --emit-c out/rd_main.c
python3 mk_proto.py out/rd_main.c out/rdp.c
cc $CF out/rdp.c -o out/rdp -lm
cc $CF gather.c -o out/gather
if command -v rustc >/dev/null; then
  for r in rd_rs rdf_rs; do rustc $RF $r.rs -o out/$r; done
fi
