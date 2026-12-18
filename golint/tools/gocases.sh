#!/bin/bash
# gocases.sh VGOLINT [CASE...]: `vgolint run --no-cache ARGS` (ARGS from the case's args file, ./...
# without one; the environment from its env file) in a copy of each gocases/ folder (NAME.go.in files
# become NAME.go), plain and with CI=true: what it prints (stdout, stderr, "rc=STATUS", the folder's
# path written W) must be out.want, which gowant.sh makes from golangci-lint v2.14.0. The cases are
# packages the go command can't build (cgo's errors, import cycles, missing modules, through
# dependencies and tests), each with one package golangci-lint reports (with several, which ones it
# reports depends on its goroutines' timing). Needs go on PATH, pkg-config and a C compiler.
cd "$(dirname "$0")"
V=${1:?usage: gocases.sh VGOLINT [CASE...]}; shift
cases=("$@")
[ ${#cases[@]} = 0 ] && cases=(gocases/*/)
export GOPROXY=off GOFLAGS=-mod=mod GOTOOLCHAIN=local
pass=0; fail=0
for d in "${cases[@]}"; do
  d=${d%/}
  for ci in "" true; do
    w=$(mktemp -d)
    (cd "$d" && find . -type f ! -name out.want ! -name args ! -name env) | while read -r f; do
      t="$w/${f%.in}"; mkdir -p "$(dirname "$t")"; cp "$d/$f" "$t"
    done
    args="./..."; [ -f "$d/args" ] && args=$(cat "$d/args")
    envs=""; [ -f "$d/env" ] && envs=$(cat "$d/env")
    real=$(cd "$w" && pwd -P)
    (cd "$real" && env $envs CI=$ci VGOLINT_QUIET=1 "$V" run --no-cache $args > out.txt 2> err.txt; echo "rc=$?" > rc.txt)
    cat "$w/out.txt" "$w/err.txt" "$w/rc.txt" | sed -e "s|$real|W|g" -e "s|$w|W|g" > "$w/got.txt"
    if diff -u "$d/out.want" "$w/got.txt" > "$w/diff.txt"; then pass=$((pass + 1)); else fail=$((fail + 1)); echo "FAIL $d CI=$ci"; head -30 "$w/diff.txt"; fi
    rm -rf "$w"
  done
done
echo "$pass passed, $fail failed"
[ $fail -eq 0 ]
