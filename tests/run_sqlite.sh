#!/bin/sh
# See run_sqlite.py. Plain builds, then under AddressSanitizer/UBSan.
d="$(dirname "$0")"
# (a pull request: once, under the sanitizers; tests/quick.py)
[ -z "$SUITE_QUICK" ] || { python3 "$d/run_sqlite.py" --san; exit; }
python3 "$d/run_sqlite.py" && python3 "$d/run_sqlite.py" --san
