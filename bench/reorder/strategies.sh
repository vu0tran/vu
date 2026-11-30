#!/bin/sh
# One program's C (rd.vu or rdf.vu, this branch's compiler), built three ways so each strategy runs
# in the same code: as chosen (part), never partitioned (-DVU_RO_BYTES huge: in order, fetched
# ahead), never reordered (-DVU_PF_BYTES huge: the unordered loop as written); then the size grid.
#   sh strategies.sh [rd|rdf]   (after build.sh; RUNS, SIZES as in grid.sh)
set -e
G=${1:-rd}
CF="-O3 -fno-stack-protector -w -std=gnu11 -fwrapv -fno-math-errno -fno-trapping-math -ffp-contract=off"
case "$(uname -m)" in arm64|aarch64) CF="$CF -mcpu=native" ;; *) CF="$CF -march=native" ;; esac
../../vu build $G.vu -o out/${G}_tmp --emit-c out/${G}_vu.c
cc $CF out/${G}_vu.c -o out/${G}_part -lm
cc $CF '-DVU_RO_BYTES=(1LL << 50)' out/${G}_vu.c -o out/${G}_pf -lm
cc $CF '-DVU_PF_BYTES=(1LL << 50)' out/${G}_vu.c -o out/${G}_asis -lm
RUNS=${RUNS:-5}
for nq in ${SIZES:-16000000:48000000 8000000:24000000 4000000:12000000 4000000:4000000}; do
  n=${nq%:*}; q=${nq#*:}
  echo "### N=$n Q=$q"
  extra=""
  if [ "$G" = rd ]; then extra="main_for=out/rd_for_main"; fi
  N=$n Q=$q python3 bench.py $RUNS as_written=out/${G}_asis in_order_pf=out/${G}_pf chosen=out/${G}_part $extra
done
