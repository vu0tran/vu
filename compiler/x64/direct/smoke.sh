#!/bin/sh
set -eu
cd "$(dirname "$0")"
w=$(mktemp -d)
trap 'rm -rf "$w"' EXIT
./front support.vu > "$w/support"
./front smoke.vu > "$w/program"
./emit "$w/support" "$w/program" > "$w/app.s"
as --64 "$w/app.s" -o "$w/app.o"
sh runtime.sh "$w/lib.o"
gcc -no-pie -Wl,--gc-sections -Wl,--wrap=malloc,--wrap=calloc,--wrap=realloc,--wrap=free "$w/app.o" "$w/lib.o" -lm -pthread -o "$w/app"
"$w/app" > "$w/out"
printf 'id-8 8 -1 36\n' | cmp - "$w/out"
cat "$w/out"
