#!/bin/bash
# Vu against Rust on the language-design benchmarks (bench/design/NAME.vu and NAME.rs, plus any
# NAME_*.rs variants: the fastest Rust we could write with std), and Go where NAME_go.go exists. Each binary's output is checked
# against Vu's, then each is run alternately ROUNDS times (default 5); prints the median wall time
# and, on macOS, the instructions retired (from /usr/bin/time -l) of the median run.
#   bench/design/run.sh NAME [ARGS...]
#   BASE=out/base/vuc bench/design/run.sh NAME [ARGS...]   # also with an earlier compiler
cd "$(dirname "$0")" || exit 1
VU=${VU:-../../vu}
ROUNDS=${ROUNDS:-5}
name=$1; shift
mkdir -p out
rflags="-C opt-level=3 -C target-cpu=native -C codegen-units=1"
$VU build "$name.vu" -o "out/${name}_vu" || exit 1
bins=("${name}_vu")
# BASE=path/to/vuc: also the same program built by another compiler (the one before a change)
if [ -n "$BASE" ]; then "$BASE" build "$name.vu" -o "out/${name}_vubase" || exit 1; bins+=("${name}_vubase"); fi
for rs in "$name".rs "$name"_*.rs; do
  [ -f "$rs" ] || continue
  # (soa_all.rs and soa_hc_hand.rs belong to soa_all.vu and soa_hc.vu, not to soa: a file is another
  # benchmark's when a longer benchmark name than NAME starts it)
  other=0
  for vu in "$name"_*.vu; do
    [ -f "$vu" ] || continue
    b=$(basename "$vu" .vu)
    case "$(basename "$rs" .rs)" in "$b"|"$b"_*) other=1 ;; esac
  done
  [ $other = 1 ] && continue
  b=$(basename "$rs" .rs)_rs
  rustc $rflags --edition 2021 "$rs" -o "out/$b" || exit 1
  bins+=("$b")
done
# NAME_go.go: the Go twin (go build defaults; GOGC unset, so 100), when go is installed
GO=${GO:-$(command -v go || echo /usr/local/go/bin/go)}
if [ -f "${name}_go.go" ] && [ -x "$GO" ]; then
  "$GO" build -o "out/${name}_go" "${name}_go.go" || exit 1
  bins+=("${name}_go")
fi
want=$("out/${name}_vu" "$@")
for b in "${bins[@]}"; do
  got=$("out/$b" "$@")
  [ "$got" = "$want" ] || { echo "$b: output differs: '$got' vs '$want'"; exit 1; }
done
echo "== $name $* (output: $(echo "$want" | head -c 60))"
for r in $(seq "$ROUNDS"); do
  for b in "${bins[@]}"; do
    /usr/bin/time -l "out/$b" "$@" 2>"out/$b.t$r" >/dev/null
  done
done
for b in "${bins[@]}"; do
  for r in $(seq "$ROUNDS"); do
    t=$(awk '/real/{print $1}' "out/$b.t$r")
    i=$(awk '/instructions retired/{print $1}' "out/$b.t$r")
    m=$(awk '/maximum resident/{print $1}' "out/$b.t$r")
    echo "$t $i $m"
  done | sort -n | awk -v b="$b" -v n="$ROUNDS" 'NR==int((n+1)/2){printf "%-14s %6.3f s  %8.3f G instr  %6.1f MB\n", b, $1, $2/1e9, $3/1048576}'
done
