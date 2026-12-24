#!/bin/sh
# ccd.sh IN.c OUT : compile emitted C with vu's default flags
exec cc -std=gnu11 -fwrapv -fno-math-errno -fno-trapping-math -ffp-contract=off -w -fbracket-depth=1000000 -O3 -fno-stack-protector -mcpu=native -DVU_MAIN_LINKED "$1" -o "$2" -Wl,-stack_size,0x10000000 -lm
