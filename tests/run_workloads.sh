#!/bin/sh
d="$(dirname "$0")"
python3 "$d/run_workloads.py" && python3 "$d/run_workloads.py" --san
