#!/bin/sh
# m.sh BIN ARGS...: prints the output, instructions retired, max RSS and wall of one run.
"$@" > /tmp/vu_br_out.$$ 2> /tmp/vu_br_err.$$
head -c 200 /tmp/vu_br_out.$$
/usr/bin/time -l "$@" 2>&1 >/dev/null | awk '/real/ {r=$1} /instructions retired/ {i=$1} /maximum resident/ {m=$1} END {printf "  %.3f s  %.3f G  %.1f MB\n", r, i/1e9, m/1048576}'
rm -f /tmp/vu_br_out.$$ /tmp/vu_br_err.$$
