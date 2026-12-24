#!/bin/bash
# peelcost.sh: what gcc's loop-peeling limit costs at compile time and gives at run time, in
# instructions (callgrind, cc1 followed through gcc): picker's and billiards' C, limits 100 and 130
cd /cc
F="-std=gnu11 -fwrapv -fno-math-errno -fno-trapping-math -ffp-contract=off -w -O3 -fno-stack-protector -march=armv8-a -DVU_BITS -pthread -DVU_PAR"
for c in picker billiards sheet; do
  for p in 100 130 200; do
    ci=$(valgrind --tool=callgrind --trace-children=yes --callgrind-out-file=/tmp/cg.%p gcc $F --param=max-completely-peeled-insns=$p -c $c.c -o /tmp/$c.$p.o 2>&1 | awk '/Collected/{s+=$NF} END{print s}')
    rm -f /tmp/cg.*
    gcc $F --param=max-completely-peeled-insns=$p $c.c -o /tmp/$c.$p -lm
    ri=$(valgrind --tool=callgrind --callgrind-out-file=/dev/null /tmp/$c.$p < /in/$c.work 2>&1 >/dev/null | awk '/Collected/{print $NF}')
    echo "$c peel=$p compile=$ci run=$ri size=$(stat -c %s /tmp/$c.$p)"
  done
done
echo PEEL DONE
