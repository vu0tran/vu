#!/bin/bash
# fixwant.sh GOLANGCI_LINT [CASE...]: the expected files of fixcases/ (NAME.go.want, out.want) from
# golangci-lint v2.14.0's `CI=true golangci-lint run --fix`, as fixtest.sh runs vgolint.
cd "$(dirname "$0")"
G=$1; shift
cases=("$@")
[ ${#cases[@]} = 0 ] && cases=(fixcases/*/)
for d in "${cases[@]}"; do
  d=${d%/}
  w=$(mktemp -d)
  cp "$d"/go.mod "$d"/.golangci.yml "$w"/
  for f in "$d"/*.go.in; do cp "$f" "$w/$(basename "$f" .in)"; done
  args=""
  [ -f "$d/args" ] && args=$(cat "$d/args")
  (cd "$w" && CI=true "$G" run --fix $args ./... > out.txt 2> err.txt; echo "rc=$?" > rc.txt)
  for f in "$d"/*.go.in; do b=$(basename "$f" .in); cp "$w/$b" "$d/$b.want"; done
  real=$(cd "$w" && pwd -P)
  cat "$w/out.txt" "$w/err.txt" "$w/rc.txt" | sed -e "s|$real|W|g" -e "s|$w|W|g" > "$d/out.want"
  rm -rf "$w"
  echo "made $d"
done
