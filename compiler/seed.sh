#!/bin/sh
# Store a single translation unit as two generated files, split between
# functions. The checksum in the include line also invalidates caches keyed
# on vuc_seed.c when only the tail changes. Compare both parts byte for byte.
set -eu
mode=$1
src=$2
dir=$3
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
LC_ALL=C awk -v head="$tmp/head" -v tail="$tmp/tail" '
  BEGIN { file = head }
  NR > 180000 && $0 == "/* vu-part */" { file = tail }
  { print > file }
' "$src"
test -s "$tmp/tail"
printf '#include "vuc_seed_tail.h" /* %s */\n' "$(cksum < "$tmp/tail" | awk '{print $1}')" >> "$tmp/head"
case "$mode" in
  write)
    cp "$tmp/tail" "$dir/vuc_seed_tail.h"
    cp "$tmp/head" "$dir/vuc_seed.c" ;;
  check)
    cmp "$tmp/head" "$dir/vuc_seed.c"
    cmp "$tmp/tail" "$dir/vuc_seed_tail.h" ;;
  *) exit 2 ;;
esac
