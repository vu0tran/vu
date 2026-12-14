#!/bin/bash
# Runs every side of the vips benchmark, alternated, N rounds (default 5); prints the median wall time,
# CPU time (user+sys), peak memory and instructions retired (macOS /usr/bin/time -l) per side and mode.
# The govips side runs only when bench/vips/go has its modules (GO=1 ./run.sh after go mod download).
set -e
here=$(cd "$(dirname "$0")" && pwd); root=$here/../..
d=${DATA:-$here/data}; N=${N:-5}; w=$(mktemp -d)
[ -f "$d/big.jpg" ] || "$here/gen.sh" "$d"
"$root/vu" build "$here/bench.vu" -o "$w/vu"
cc -O2 "$here/bench.c" $(pkg-config --cflags --libs vips) -o "$w/c"
sides="vu c cli"
if [ "${GO:-0}" = 1 ]; then (cd "$here/go" && /usr/local/go/bin/go build -o "$w/go" .); sides="$sides go"; fi
cli() {  # the vips CLI's version of each mode
  case $1 in
    thumb) vipsthumbnail "$d/big.jpg" -s 300x300 -o "$d/out_thumb_cli.jpg" ;;
    resize) vips resize "$d/big.jpg" "$d/r.v" 0.25 && vips copy "$d/r.v" "$d/out_resize_cli.jpg[Q=80]" && vips copy "$d/r.v" "$d/out_resize_cli.webp[Q=80]" ;;
    pipeline) for i in $(seq 0 199); do vips autorot "$d/img$i.jpg" "$d/a.v" && vips resize "$d/a.v" "$d/r.v" 0.5 && vips sharpen "$d/r.v" "$d/out/cli$i.jpg[Q=80]" --sigma 0.5 --x1 2 --m2 3; done ;;
  esac
}
export -f cli; export d
for mode in thumb resize pipeline; do
  for r in $(seq $N); do
    for s in $sides; do
      if [ $s = cli ]; then cmd=(bash -c "cli $mode"); else cmd=("$w/$s" $mode "$d"); fi
      /usr/bin/time -l "${cmd[@]}" 2> "$w/t" >/dev/null
      awk -v s=$s -v m=$mode '/real/{r=$1;u=$3;y=$5} /maximum resident/{mx=$1} /instructions retired/{ins=$1} END{print m, s, r, u+y, mx, ins}' "$w/t" >> "$w/all"
    done
  done
done
python3 - "$w/all" <<'PY'
import sys, statistics as st
rows = {}
for l in open(sys.argv[1]):
    m, s, r, c, mx, ins = l.split()
    rows.setdefault((m, s), []).append((float(r), float(c), int(mx), int(ins)))
print(f"{'mode':9} {'side':4} {'wall s':>7} {'cpu s':>7} {'peak MB':>8} {'instr (G)':>10}")
for (m, s), v in rows.items():
    print(f"{m:9} {s:4} {st.median(x[0] for x in v):7.2f} {st.median(x[1] for x in v):7.2f} {max(x[2] for x in v)/1e6:8.1f} {st.median(x[3] for x in v)/1e9:10.2f}")
PY
rm -rf "$w"
