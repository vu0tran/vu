#!/bin/bash
# The HTTP benchmarks, with wrk: 50 keep-alive connections for 10 seconds.
#   TEST=hello  GET / -> "Hello, World!" (mostly measures the network path)
#   TEST=json   POST /order with order.json (5.8 KB): parse it, total it, reply with JSON
# Each server is pinned to one core and wrk to another, so every language gets the same single
# core. Before measuring, check.py confirms the server's answers (the JSON reply byte for byte).
# Each server runs 3 times; the report is the median run (by requests/second). On a 2-core machine
# wrk itself can be the limit for the fastest servers, so the report also gives the server's CPU
# use and requests per CPU-second: the work each server needs per request.
#   bench/http/run.sh [vu vustd vutree go goraw node bun noderaw bunraw]   (default: all that are installed)
# Optional comparisons: rust (Hyper/Tokio and serde_json), vumain (the same server_std.vu built
# with BEFORE=/absolute/path/to/another/checkout/vu and that checkout's standard library).
# go/node/bun use each language's standard HTTP server; goraw/noderaw/bunraw do the same minimal
# HTTP handling as server.vu over plain TCP. The JSON work is each language's standard JSON.
# THREADS=2 SRV_CPUS=0,1 WRK_CPUS=2,3 WRK_THREADS=2: the servers with 2 threads each (VU_THREADS,
# GOMAXPROCS) on cores 0 and 1, wrk with 2 threads on cores 2 and 3 (default: 1 thread on core 0,
# wrk's 1 on core 1). Server CPU is then a share of one core: 200% is both of two.
cd "$(dirname "$0")" || exit 1
THREADS=${THREADS:-1}; SRV_CPUS=${SRV_CPUS:-0}; WRK_CPUS=${WRK_CPUS:-1}; WRK_THREADS=${WRK_THREADS:-1}
VU=${VU:-../../vu}
DUR=${DUR:-10s}
CONNS=${CONNS:-50}
TEST=${TEST:-hello}
work=$(mktemp -d) || exit 1
pid=
stop_server() {
  if [ -n "$pid" ]; then
    kill "$pid" 2>/dev/null || :
    wait "$pid" 2>/dev/null || :
    pid=
  fi
}
trap 'stop_server; rm -rf "$work"' EXIT
names=("$@"); [ ${#names[@]} -eq 0 ] && names=(vu vustd vutree go goraw node bun noderaw bunraw)
case $TEST in
  hello) load=() ;;
  json)  load=(-s post.lua); [ -f order.json ] || python3 gen_order.py >/dev/null ;;
  *) echo "TEST is hello or json"; exit 1 ;;
esac
port=18080
ticks() { awk '{print $14 + $15}' /proc/$1/stat; }
ts=(node --no-warnings --experimental-strip-types)
echo "TEST=$TEST, $CONNS connections, $DUR, server threads $THREADS on cores $SRV_CPUS, wrk -t$WRK_THREADS on cores $WRK_CPUS"
for n in "${names[@]}"; do
  case $n in
    vu)      $VU build --release server.vu -o "$work/vu" || exit 1; cmd=("$work/vu" $port) ;;
    vutree)  $VU build --release server_tree.vu -o "$work/vutree" || exit 1; cmd=("$work/vutree" $port) ;;
    vustd)   "$VU" build server_std.vu -o "$work/vustd" || exit 1; cmd=("$work/vustd" $port) ;;
    vumain)  VU_STD= "${BEFORE:?set BEFORE to the baseline vu executable}" build server_std.vu -o "$work/vumain" || exit 1
             cmd=("$work/vumain" $port) ;;
    rust)    target=${CARGO_TARGET_DIR:-"$work/rust"}
             RUSTFLAGS="${RUSTFLAGS:-} -C target-cpu=native" cargo build --manifest-path rust/Cargo.toml \
               --release --quiet --locked --target-dir "$target" || exit 1
             cmd=("$target/release/http-reference" $port "$THREADS") ;;
    go|goraw) command -v go >/dev/null || continue
             [ -x "$work/go" ] || (cd go && go build -o "$work/go" .) || exit 1
             mode=http; [ $n = goraw ] && mode=raw
             cmd=(env GOMAXPROCS=$THREADS "$work/go" $port $mode) ;;
    node)    command -v node >/dev/null || continue; cmd=("${ts[@]}" ts/node_http.ts $port) ;;
    noderaw) command -v node >/dev/null || continue; cmd=("${ts[@]}" ts/raw.ts $port) ;;
    bun)     command -v bun >/dev/null || continue; cmd=(bun ts/bun.ts $port) ;;
    bunraw)  command -v bun >/dev/null || continue; cmd=(bun ts/raw.ts $port) ;;
    *)       echo "unknown server $n"; exit 1 ;;
  esac
  rates=()
  for run in 1 2 3; do
    VU_THREADS=$THREADS taskset -c "$SRV_CPUS" "${cmd[@]}" >/dev/null & pid=$!
    for _ in $(seq 100); do
      kill -0 "$pid" 2>/dev/null || { echo "$n exited early" >&2; exit 1; }
      curl --max-time 1 -fs -o /dev/null "http://127.0.0.1:$port/" && break
      sleep 0.05
    done
    c=$(python3 check.py "$port") || { echo "$n: wrong answers: $c" >&2; exit 1; }
    load_test=(taskset -c "$WRK_CPUS" wrk "-t$WRK_THREADS" "-c$CONNS" "${load[@]}")
    url=http://127.0.0.1:$port/
    warm=$("${load_test[@]}" -d1s "$url") || exit 1
    t0=$(ticks "$pid") || exit 1; s0=$(date +%s.%N)
    out=$("${load_test[@]}" "-d$DUR" --latency "$url") || exit 1
    t1=$(ticks "$pid") || exit 1; s1=$(date +%s.%N)
    stop_server
    rate=$(echo "$out" | awk '/Requests\/sec/ {print int($2)}')
    p50=$(echo "$out" | awk '$1=="50%" {print $2}'); p99=$(echo "$out" | awk '$1=="99%" {print $2}')
    if printf '%s\n' "$warm" "$out" | grep -E 'Socket errors|Non-2xx' >&2; then exit 1; fi
    # the server's CPU use (all its threads), as a share of the one core it has
    cpu=$(echo "$t0 $t1 $s0 $s1" | awk -v hz=$(getconf CLK_TCK) '{printf "%d", ($2-$1)/hz/($4-$3)*100}')
    if [ "${rate:-0}" -le 0 ] || [ "${cpu:-0}" -le 0 ] || [ -z "$p50" ] || [ -z "$p99" ]; then
      echo "$n: incomplete result: $out" >&2; exit 1
    fi
    eff=$(( rate * 100 / cpu ))
    rates+=("$rate $p50 $p99 $cpu $eff")
  done
  read -r rate p50 p99 cpu eff <<< "$(printf '%s\n' "${rates[@]}" | sort -n | sed -n 2p)"
  all=$(printf '%s\n' "${rates[@]}" | awk '{printf "%s ", $1}')
  printf '%-8s %7s req/s  p50 %-9s p99 %-9s server CPU %3s%%  %7s req per CPU-second   runs: %s\n' \
    "$n" "$rate" "$p50" "$p99" "$cpu" "$eff" "$all"
done
