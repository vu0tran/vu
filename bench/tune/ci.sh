#!/bin/sh
# The experiments the tune-bench workflow runs (branch idea-self-tune-bench only).
set -e
python3 bench/tune/sweep.py --runs 5
python3 bench/tune/compare.py --main /tmp/vuc_main --runs 5
