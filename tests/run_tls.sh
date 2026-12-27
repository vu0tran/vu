#!/bin/sh
# See run_tls.py. Runs every check on plain builds, then under AddressSanitizer/UBSan, then under ThreadSanitizer (with clang).
d="$(dirname "$0")"
# (a pull request: once, under the sanitizers; tests/quick.py)
[ -z "$SUITE_QUICK" ] || { python3 "$d/run_tls.py" --san; exit; }
python3 "$d/run_tls.py" && python3 "$d/run_tls.py" --san && \
  { ! command -v clang >/dev/null || CC=clang TSAN_OPTIONS="suppressions=$(cd "$d" && pwd)/tsan.supp" python3 "$d/run_tls.py" --tsan; }
