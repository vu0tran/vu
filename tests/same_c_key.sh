#!/bin/bash
# same_c.sh for a suite written for sh: same_c_key.sh SUITE TEXT... < commands prints the key;
# same_c_key.sh SUITE --env, the variables to export first (they're the same for every test).
export SAME_SUITE=$1; shift
. "$(dirname "$0")/same_c.sh"
if [ "${1:-}" = --env ]; then echo "export SAME_SUITE='$SAME_SUITE' SAME_STORE='$SAME_STORE' SAME_ALL='$SAME_ALL'"; else same_c_key "$@"; fi
