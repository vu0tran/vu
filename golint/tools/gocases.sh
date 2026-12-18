#!/bin/bash
# gocases.sh VGOLINT [CASE...]: `vgolint run --no-cache ARGS` (ARGS from the case's args file, ./...
# without one; the environment from its env file) in a copy of each gocases/ folder (NAME.go.in files
# become NAME.go), plain and with CI=true: what it prints (stdout, stderr, "rc=STATUS", the folder's
# path written W) must be out.want, which gowant.sh makes from golangci-lint v2.14.0. The cases are
# packages the go command can't build (cgo's errors, import cycles, missing modules, through
# dependencies and tests), each with one package golangci-lint reports (with several, which ones it
# reports depends on its goroutines' timing), compile errors, and the go command failing (go.mod or
# go.work that don't parse, a bad GOFLAGS, no module, GOPATH mode, no go command). Each case also runs
# with the result cache (a fresh one: cold, then warm); a case with a _prime/ folder is first linted
# (cached) as _prime/ has it, then as the case has it, in the same folder: an edit after a clean run.
# A file NAME.symlink becomes a symbolic link NAME to the path it holds.
# Needs go on PATH, pkg-config and a C compiler.
cd "$(dirname "$0")"
V=${1:?usage: gocases.sh VGOLINT [CASE...]}; shift
cases=("$@")
[ ${#cases[@]} = 0 ] && cases=(gocases/*/)
export GOPROXY=off GOFLAGS=-mod=mod GOTOOLCHAIN=local
pass=0; fail=0
# copy CASE TO [SUB]: the case's files (or its SUB folder's) into TO, NAME.go.in as NAME.go
copy() {
  (cd "$1/$3" && find . -type f ! -name out.want ! -name args ! -name env ! -path './_prime/*') | while read -r f; do
    t="$2/${f%.in}"; mkdir -p "$(dirname "$t")"
    # (NAME.symlink: a symbolic link NAME to the path the file holds)
    case "$f" in *.symlink) ln -s "$(cat "$1/$3/$f")" "${t%.symlink}";; *) cp "$1/$3/$f" "$t";; esac
  done
}
for d in "${cases[@]}"; do
  d=${d%/}
  for mode in plain ci cached; do
    w=$(mktemp -d)
    args="./..."; [ -f "$d/args" ] && args=$(cat "$d/args")
    envs=""; [ -f "$d/env" ] && envs=$(cat "$d/env")
    real=$(cd "$w" && pwd -P)
    ci=""; [ $mode = ci ] && ci=true
    if [ $mode = cached ]; then
      export XDG_CACHE_HOME="$w.cache"
      if [ -d "$d/_prime" ]; then
        copy "$d" "$real" _prime
        (cd "$real" && env $envs CI= VGOLINT_QUIET=1 "$V" run $args > /dev/null 2>&1)
        rm -rf "$real"; mkdir -p "$real"
      fi
      copy "$d" "$real"
      for run in cold warm; do
        (cd "$real" && env $envs CI= VGOLINT_QUIET=1 "$V" run $args > out.txt 2> err.txt; echo "rc=$?" > rc.txt)
        cat "$w/out.txt" "$w/err.txt" "$w/rc.txt" | sed -e "s|$real|W|g" -e "s|$w|W|g" > "$w/got.txt"
        rm -f "$w/out.txt" "$w/err.txt" "$w/rc.txt"
        if diff -u "$d/out.want" "$w/got.txt" > "$w/diff.txt"; then pass=$((pass + 1)); else fail=$((fail + 1)); echo "FAIL $d cached $run"; head -30 "$w/diff.txt"; fi
      done
      unset XDG_CACHE_HOME
      rm -rf "$w.cache"
    else
      copy "$d" "$real"
      (cd "$real" && env $envs CI=$ci VGOLINT_QUIET=1 "$V" run --no-cache $args > out.txt 2> err.txt; echo "rc=$?" > rc.txt)
      cat "$w/out.txt" "$w/err.txt" "$w/rc.txt" | sed -e "s|$real|W|g" -e "s|$w|W|g" > "$w/got.txt"
      if diff -u "$d/out.want" "$w/got.txt" > "$w/diff.txt"; then pass=$((pass + 1)); else fail=$((fail + 1)); echo "FAIL $d CI=$ci"; head -30 "$w/diff.txt"; fi
    fi
    rm -rf "$w"
  done
done
echo "$pass passed, $fail failed"
[ $fail -eq 0 ]
