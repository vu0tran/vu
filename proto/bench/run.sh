#!/bin/sh
# Encodes and decodes bench.proto's Order (1,024 bytes: nested, repeated, strings) 200,000 times with
# vuprotoc's Vu code and with protoc's C++ code (libprotobuf, if Homebrew's is installed), and prints
# the instructions retired (/usr/bin/time -l, macOS) of each.
set -e
here=$(cd "$(dirname "$0")" && pwd)
root=$(cd "$here/../.." && pwd)
n=${1:-200000}
work=$(mktemp -d); trap 'rm -rf "$work"' EXIT
"$root/vu" run "$root/proto/vuprotoc.vu" --out "$work" "$here/bench.proto" > /dev/null
cp "$root/proto/wire.vu" "$here/bench.vu" "$here/bench.cc" "$here/bench.c" "$work/"
cd "$work"
"$root/vu" build bench.vu -o bench_vu > /dev/null
progs="bench_vu"
if cc -O2 bench.c -o bench_c 2>/dev/null; then progs="$progs bench_c"; fi
if [ -f /opt/homebrew/include/google/protobuf/message.h ] && protoc --cpp_out=. -I"$here" bench.proto &&
   c++ -O2 -std=c++17 -I/opt/homebrew/include -I. bench.cc bench.pb.cc -L/opt/homebrew/lib -lprotobuf -o bench_cc 2>/dev/null; then
  progs="$progs bench_cc"
fi
for p in $progs; do
  for m in enc dec; do
    /usr/bin/time -l ./$p $m $n 2> t.txt > out.txt
    printf '%-9s %s %14s instructions  %s\n' "$p" "$m" "$(awk '/instructions retired/ {print $1}' t.txt)" "$(cat out.txt)"
  done
done
