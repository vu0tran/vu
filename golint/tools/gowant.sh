#!/bin/bash
# gowant.sh GOLANGCI_LINT [CASE...]: the out.want of gocases/ from golangci-lint v2.14.0's `run`, as
# gocases.sh runs vgolint (run it twice and compare: a case golangci-lint doesn't answer the same way
# every time doesn't belong there).
cd "$(dirname "$0")"
G=${1:?usage: gowant.sh GOLANGCI_LINT [CASE...]}; shift
cases=("$@")
[ ${#cases[@]} = 0 ] && cases=(gocases/*/)
export GOPROXY=off GOFLAGS=-mod=mod GOTOOLCHAIN=local
for d in "${cases[@]}"; do
  d=${d%/}
  w=$(mktemp -d)
  (cd "$d" && find . -type f ! -name out.want ! -name args ! -name env ! -path './_prime/*') | while read -r f; do
    t="$w/${f%.in}"; mkdir -p "$(dirname "$t")"
    case "$f" in *.symlink) ln -s "$(cat "$d/$f")" "${t%.symlink}";; *) cp "$d/$f" "$t";; esac
  done
  args="./..."; [ -f "$d/args" ] && args=$(cat "$d/args")
  envs=""; [ -f "$d/env" ] && envs=$(cat "$d/env")
  real=$(cd "$w" && pwd -P)
  (cd "$real" && env $envs GOLANGCI_LINT_CACHE="$w/.gclcache" "$G" run $args > out.txt 2> err.txt; echo "rc=$?" > rc.txt)
  cat "$w/out.txt" "$w/err.txt" "$w/rc.txt" | sed -e "s|$real|W|g" -e "s|$w|W|g" > "$d/out.want"
  rm -rf "$w"
  echo "made $d"
done
