#!/bin/bash
# build.sh : every fuzz program in every flavor, with the working compiler
cd "$(dirname "$0")"
VU=${FIELD_NEXT:?the candidate checkout}/vu
LOW="VU_SINTS_MIN=1 VU_SINTS_CAP0=4 VU_RNAP_FROM=1"
for p in "$@"; do
  $VU build $p.vu -o $p.def --emit-c $p.c >/dev/null || echo "FAIL def $p"
  VU_CDEFS="$LOW" $VU build $p.vu -o $p.low >/dev/null || echo "FAIL low $p"
  VU_CDEFS="$LOW VU_SINTS_STAT" $VU build $p.vu -o $p.stat >/dev/null || echo "FAIL stat $p"
  $VU build $p.vu --san -o $p.san >/dev/null 2>&1 || echo "FAIL san $p"
  VU_CDEFS="$LOW" $VU build $p.vu --san -o $p.sanlow >/dev/null 2>&1 || echo "FAIL sanlow $p"
done
