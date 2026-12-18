#!/bin/bash
# A pre-commit hook's run, each one a fresh process with both tools' caches otherwise warm: a copy of
# a module is made a git repository, a new function (with an ineffassign and an unused issue, and a
# comment unique to the run, so no result cache holds it) is appended to each FILE, the diff written
# as a patch, and `run --fix --new-from-patch=PATCH --whole-files` lints the FILEs' folders. Best of N
# for wall time, least instructions retired (macOS /usr/bin/time -l).
# Usage: VG=vgolint GCL=golangci-lint CFG=golangci.yml bench_hook.sh MODULE_DIR N FILE...
set -u
src=$1; n=$2; shift 2
w=$(mktemp -d)
cp -R "$src" $w/m && chmod -R u+w $w/m
cd $w/m && git init -q && git add -A && git -c user.email=b@b -c user.name=b commit -qm base
dirs=""
for f in "$@"; do dirs="$dirs ./$(dirname $f)"; done
edit() {
  git -C $w/m checkout -q -- .
  for f in "$@"; do printf '\n// edit %s\nfunc vglHookEdit(s string) int {\n\tx := len(s)\n\tx = 2\n\treturn x\n}\n' "$RANDOM$RANDOM" >> $w/m/$f; done
  git -C $w/m diff > $w/hook.patch
}
for tool in "$VG" "$GCL"; do
  edit "$@"; $tool run -c "$CFG" --fix --new-from-patch=$w/hook.patch --whole-files $dirs > /dev/null 2>&1
  bw=999999; bi=999999999999999
  for i in $(seq $n); do
    edit "$@"
    /usr/bin/time -l $tool run -c "$CFG" --fix --new-from-patch=$w/hook.patch --whole-files $dirs > /dev/null 2> $w/time.txt
    x=$(awk '/ real /{printf "%d", $1*1000}' $w/time.txt); y=$(awk '/instructions retired/{print $1}' $w/time.txt)
    [ "$x" -lt "$bw" ] && bw=$x; [ "$y" -lt "$bi" ] && bi=$y
  done
  printf "%-16s %6s ms %7.2f G\n" "$(basename $tool)" $bw $(awk -v x=$bi 'BEGIN{print x/1e9}')
done
rm -rf $w
