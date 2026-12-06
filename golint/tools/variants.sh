#!/bin/bash
# variants.sh VGOLINT: lints tools/variants/ with -j 1 to 4 (no caches) and checks each run finds
# nothing (go vet ./... in tools/variants is clean). x_test imports p, which imports x (and b_test,
# c and b the same way): go test compiles p again against x with its test files ("p [x.test]"). A
# worker that kept one p for every package gave the other variant's x to d (after b_test) or to
# x_test (after a, which folder order puts first), and ifaceassert reported an impossible assertion.
BIN=${1:?usage: variants.sh VGOLINT}
cd "$(dirname "$0")/variants" || exit 1
fail=0
for j in 1 2 3 4; do
  out=$(VGOLINT_DEP_CACHE=0 "$BIN" run --no-cache --no-config --default=standard -j $j ./... 2>&1)
  if [ "$out" = "0 issues." ]; then echo "ok   -j $j"; else echo "FAIL -j $j"; echo "$out" | head -6; fail=1; fi
done
exit $fail
