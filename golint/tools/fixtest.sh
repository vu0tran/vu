#!/bin/bash
# fixtest.sh [VGOLINT]: `CI=true vgolint run --fix ./...` (plus the flags in args, if the folder has one)
# on each folder of fixcases/ (go.mod, .golangci.yml, NAME.go.in): the files after the fix must be
# NAME.go.want, and what it printed (stdout, then stderr, then "rc=STATUS", the folder's path written
# W) must be out.want. The expected files are golangci-lint v2.14.0's: fixwant.sh makes them.
cd "$(dirname "$0")"
V=${1:-$PWD/../main}
pass=0; fail=0
for d in fixcases/*/; do
  w=$(mktemp -d)
  cp "$d"/go.mod "$d"/.golangci.yml "$w"/
  for f in "$d"/*.go.in; do cp "$f" "$w/$(basename "$f" .in)"; done
  args=""
  [ -f "$d/args" ] && args=$(cat "$d/args")
  (cd "$w" && CI=true "$V" run --fix $args ./... > out.txt 2> err.txt; echo "rc=$?" > rc.txt)
  ok=1
  for f in "$d"/*.go.want; do
    b=$(basename "$f" .want)
    if ! diff -u "$f" "$w/$b" > "$w/diff.txt"; then ok=0; echo "FAIL $d$b"; cat "$w/diff.txt"; fi
  done
  if [ -f "$d/out.want" ]; then
    real=$(cd "$w" && pwd -P)
    cat "$w/out.txt" "$w/err.txt" "$w/rc.txt" | sed -e "s|$real|W|g" -e "s|$w|W|g" > "$w/got.txt"
    if ! diff -u "$d/out.want" "$w/got.txt" > "$w/diff.txt"; then ok=0; echo "FAIL ${d}out.want"; cat "$w/diff.txt"; fi
  fi
  if [ $ok = 1 ]; then pass=$((pass + 1)); else fail=$((fail + 1)); fi
  rm -rf "$w"
done
echo "$pass passed, $fail failed"
[ $fail -eq 0 ]
