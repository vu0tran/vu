#!/bin/bash
# tc_cmp.sh VGOLINT DIR PKG...: for each package and linter set (revive alone, misspell alone, the
# standard set, gofmt as a formatter alone), golangci-lint vs VGOLINT (CI=true, and plain): stdout,
# stderr, status. Prints SAME or the diff per case.
V=$1; D=$2; shift 2
GCL=${GCL:?set GCL to golangci-lint 2.14.0}
cd "$D"
O=$(mktemp -d)
n=0; bad=0
for p in "$@"; do
  for set in revive misspell standard fmtonly; do
    case $set in
      revive) args=(--no-config --default=none -E revive);;
      misspell) args=(--no-config --default=none -E misspell);;
      standard) args=(--no-config);;
      fmtonly) printf 'version: "2"\nlinters:\n  default: none\nformatters:\n  enable: [gofmt]\n' > $O/fmt.yml; args=(-c $O/fmt.yml);;
    esac
    GOLANGCI_LINT_CACHE=$O/c "$GCL" run --allow-parallel-runners "${args[@]}" $p > $O/g.out 2>&1; echo "rc=$?" >> $O/g.out
    for ci in true ""; do
      n=$((n+1))
      CI=$ci "$V" run --no-cache "${args[@]}" $p > $O/v.out 2>&1; echo "rc=$?" >> $O/v.out
      if ! cmp -s $O/g.out $O/v.out; then bad=$((bad+1)); echo "=== $p $set CI=$ci"; diff $O/g.out $O/v.out | head -${LIM:-14}; fi
    done
  done
done
echo "$((n-bad))/$n same"
rm -rf $O
