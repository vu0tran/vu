#!/bin/bash
# run_split.sh's checks that aren't one per program: a suite of its own, whose shards the blocks are dealt to.
cd "$(dirname "$0")" && SPLIT_PART=checks exec ./run_split.sh
