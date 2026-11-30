#!/bin/sh
# The experiments the tune-bench workflow runs (branch idea-self-tune-bench only).
set -e
python3 bench/tune/sweep.py --runs 5 --sizes 16000,1024000,4096000 \
  --variants "on2=VU_IPF_BYTES=1,VU_PF_KEYS=1,VU_TUNE_DUMMY=1;t64k=VU_IPF_BYTES=65536,VU_PF_KEYS=1024;t256k=VU_IPF_BYTES=262144,VU_PF_KEYS=4096;t1m=VU_IPF_BYTES=1048576,VU_PF_KEYS=16384" insert
python3 bench/tune/sweep.py --runs 5 --sizes 32000,64000,96000,128000,192000 \
  --variants "h20=VU_CHASE_HOPS=20;h21=VU_CHASE_HOPS=21;h22=VU_CHASE_HOPS=22;h23=VU_CHASE_HOPS=23" tree
python3 bench/tune/sweep.py --runs 5 --sizes 1024,4096,16384,65536 \
  --variants "l64k=VU_GPF_LBYTES=65536,VU_GPF_BYTES=4194304;l256k=VU_GPF_LBYTES=262144,VU_GPF_BYTES=4194304" bfs
python3 bench/tune/sweep.py --runs 5 --sizes 262144,524288,1048576,2097152,8388608 \
  --variants "g4m=VU_GPF_BYTES=4194304" gather
python3 bench/tune/compare.py --main /tmp/vuc_main --runs 5
