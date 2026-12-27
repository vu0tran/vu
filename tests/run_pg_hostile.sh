#!/bin/sh
# See run_pg_hostile.py: plain builds, then under AddressSanitizer/UBSan.
d="$(dirname "$0")"
# (a pull request: once, under the sanitizers; tests/quick.py)
[ -z "$SUITE_QUICK" ] || { python3 "$d/run_pg_hostile.py" --san; exit; }
python3 "$d/run_pg_hostile.py" && python3 "$d/run_pg_hostile.py" --san
