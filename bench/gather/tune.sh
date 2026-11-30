#!/bin/sh
# Builds PROG with each fixed distance into out/PROG_dD (flat gathers) or out/PROG_lD (lists of lists),
# for bench.py's VARIANTS (VARIANTS=main,vu,d16,d32 python3 bench.py 5 PROG). Run from this directory.
#   sh tune.sh PROG d 8 16 32 64     sh tune.sh g3 l 4 8 16
set -e
p=$1; k=$2; shift 2
for d in "$@"; do
  if [ "$k" = d ]; then VU_CDEFS="VU_GPF_DFIX=$d" ../../vu build $p.vu -o out/${p}_d$d
  else VU_CDEFS="VU_GPF_DLFIX=$d" ../../vu build $p.vu -o out/${p}_l$d; fi
done
