#!/bin/bash
# parity.sh DIR ARGS...: runs golangci-lint ($GCL, a fresh cache each time) and vgolint ($VGL,
# --no-cache) in DIR with ARGS, twice (text, then JSON on stdout), and compares stdout, stderr and the
# exit code. Prints SAME or DIFF with the first differences. OUT (default a temporary folder) keeps
# the outputs.
d=$1; shift
: "${GCL:?set GCL to golangci-lint 2.14.0}" "${VGL:?set VGL to vgolint}"
out=${OUT:-$(mktemp -d)}
mkdir -p "$out"
rc=0
for mode in text json; do
  extra=()
  [ $mode = json ] && extra=(--output.json.path stdout)
  (cd "$d" && GOLANGCI_LINT_CACHE=$(mktemp -d) "$GCL" "$@" "${extra[@]}" > "$out/g.$mode.out" 2> "$out/g.$mode.err"; echo $? > "$out/g.$mode.rc")
  (cd "$d" && VGOLINT_QUIET=1 "$VGL" "$@" "${extra[@]}" --no-cache > "$out/v.$mode.out" 2> "$out/v.$mode.err"; echo $? > "$out/v.$mode.rc")
  if cmp -s "$out/g.$mode.out" "$out/v.$mode.out" && cmp -s "$out/g.$mode.err" "$out/v.$mode.err" && cmp -s "$out/g.$mode.rc" "$out/v.$mode.rc"; then
    echo "SAME $mode $d $*"
  else
    rc=1
    echo "DIFF $mode $d $* (rc $(cat "$out/g.$mode.rc")/$(cat "$out/v.$mode.rc"))"
    diff "$out/g.$mode.out" "$out/v.$mode.out" | head -${LINES_SHOWN:-10}
    diff "$out/g.$mode.err" "$out/v.$mode.err" | head -6
  fi
done
exit $rc
