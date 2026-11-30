#!/bin/sh
# Builds each benchmark four ways into out/: NAME_main (the compiler in $VUC_MAIN, origin/main's),
# NAME_vu (this checkout's), NAME_rs (rustc -O), NAME_go (go build).
#   VUC_MAIN=/path/to/main/vuc ./build.sh [NAME...]
cd "$(dirname "$0")" || exit 1
root=$(cd ../../.. && pwd)
export VU_STD="$root/std"
GO=${GO:-/usr/local/go/bin/go}
mkdir -p out
names=${*:-grid walk kw inset}
for p in $names; do
  [ -n "$VUC_MAIN" ] && { "$VUC_MAIN" build --release "$p.vu" -o "out/${p}_main" || exit 1; }
  "$root/vu" build --release "$p.vu" -o "out/${p}_vu" || exit 1
  rustc --edition 2021 -O -o "out/${p}_rs" "$p.rs" || exit 1
  GOCACHE="${GOCACHE:-$PWD/out/gocache}" "$GO" build -o "out/${p}_go" "$p.go" || exit 1
done
