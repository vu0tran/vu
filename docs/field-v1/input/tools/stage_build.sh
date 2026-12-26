#!/bin/sh
# build.sh CASE COMPILER_ROOT : emit default C, instrument, compile with the default flags (no PCH)
set -e
S=${FIELD_WORK:?a scratch folder: in/CASE.work (the fixtures), diag/ (binaries and C)}
c=$1; root=$2
(cd $root && ./vu build bench/field/cases/$c/app.vu --emit-c $S/diag/$c.raw.c -o $S/diag/$c.default >/dev/null)
python3 $S/diag/instrument.py $S/diag/$c.raw.c $S/diag/$c.diag.c
F="-std=gnu11 -fwrapv -fno-math-errno -fno-trapping-math -ffp-contract=off -w -fbracket-depth=1000000 -O3 -fno-stack-protector -mcpu=native -DVU_MAIN_LINKED"
cc $F $S/diag/$c.raw.c -o $S/diag/$c.plain -Wl,-stack_size,0x10000000 -lm
cc $F $S/diag/$c.diag.c -o $S/diag/$c.diag -Wl,-stack_size,0x10000000 -lm
