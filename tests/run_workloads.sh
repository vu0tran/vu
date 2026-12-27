#!/bin/sh
d="$(dirname "$0")"
# (a pull request: once, under the sanitizers; tests/quick.py)
[ -z "$SUITE_QUICK" ] || { python3 "$d/run_workloads.py" --san; exit; }
python3 "$d/run_workloads.py" && python3 "$d/run_workloads.py" --san
