#!/bin/bash
# The full gate: the self-host check and every suite. Prints one line per suite, with its time; a suite
# that fails says FAIL or shows failures in its counts. Exit status: 0 only if all passed.
#
# How it saves time (every check still runs):
#   1. Binaries are cached by what they're made from (VU_CACHE, see `vu build`), and prebuild.sh first
#      builds, on every core, what the last gate's suites built (vu_record.sh writes that down), so a
#      suite's builds are mostly copies, and a program whose C didn't change isn't compiled again.
#   2. Suites that don't time anything, run servers or start threads of their own run side by side,
#      one per core, longest first; the others then run alone, on a quiet machine.
# GATE_JOBS=1 runs every suite alone; VU_CACHE= (empty) turns the cache off.
# GATE_SUITES="run_cli.sh run_differential.sh@3of16 ..." runs only those suites (or shards: NAME@IofN), and
# reports only them: CI's gate (.github/workflows/gate.yml) runs the whole gate as such parts on many
# machines, planned by tests/gate_plan.py. Prebuilding is then off (GATE_PREBUILD=1 turns it on).
cd "$(dirname "$0")" || exit 1
start=$SECONDS
if [ -n "${GATE_SUITES+x}" ] && [ -z "$(echo $GATE_SUITES)" ]; then echo "no suite to run"; echo "GATE PASSED"; exit 0; fi
# The installed compiler must be the one the source makes: a copy of the repository moved to a newer
# commit keeps its old compiler/vuc (a gate once tested such a copy and failed on features it had).
if [ ! -x ../compiler/vuc ] || [ -n "$(find ../compiler/rt -newer ../compiler/vuc 2>/dev/null | head -1)" ] \
   || [ -n "$(find ../compiler -maxdepth 1 -name 'c*.vu' -newer ../compiler/vuc | head -1)" ]; then
  echo "the installed compiler is older than its source: rebuilding it first"
  ../compiler/build.sh || { echo "GATE FAILED: the compiler doesn't build"; exit 1; }
fi
export VU_REAL="$PWD/../vu"
export VU_CACHE=${VU_CACHE-$HOME/.cache/vu-gate}
jobs=${GATE_JOBS:-$(nproc)}
[[ $jobs =~ ^[1-9][0-9]*$ ]] || { echo "invalid GATE_JOBS"; exit 2; }
# the two longest suites run as this many shards each, so they don't finish long after the rest
shards=${GATE_SHARDS:-8}
out=$(mktemp -d); stamp="$out/stamp"; : > "$stamp"
trap 'rm -rf "$out"' EXIT
if [ -n "$VU_CACHE" ]; then
  mkdir -p "$VU_CACHE"
  # a binary also depends on the system's headers and libraries, which the cache key doesn't see: a
  # change to the installed packages empties the cache
  if [ "${GITHUB_ACTIONS:-}" = true ] && [ -n "$GATE_SUITES" ]; then
    # The archive key names the image. Compare installed package versions
    # too, ignoring timestamps from installing the same tools on a fresh VM.
    sys=$(dpkg-query -W | sha256sum | cut -c1-16)
  else
    sys=$( (cat /var/lib/dpkg/status 2>/dev/null; ls -l /usr/lib/x86_64-linux-gnu 2>/dev/null) | sha256sum | cut -c1-16)
  fi
  if [ "$(cat "$VU_CACHE/system" 2>/dev/null)" != "$sys" ]; then
    find "$VU_CACHE" -mindepth 1 -delete; echo "$sys" > "$VU_CACHE/system"
  fi
  if [ -z "$GATE_SUITES" ] || [ "${GATE_PREBUILD:-0}" = 1 ]; then
    t=$SECONDS; r=$(VU="$VU_REAL" ./prebuild.sh 2>&1); echo "prebuild.sh: $(echo "$r" | tail -1) [$((SECONDS - t)) s]"
  fi
  if [ "${GITHUB_ACTIONS:-}" = true ] && [ -n "$GATE_SUITES" ] && [ "${GATE_PREBUILD:-0}" != 1 ]; then
    # A CI part never replays a build list. Avoid a recording shell for
    # every Vu invocation and keep commands out of the shared archive.
    export VU="$VU_REAL" VU_RECORD=
  else
    export VU_RECORD="$out/builds.list" VU="$PWD/vu_record.sh"
  fi
fi

# suite NAME: runs it, keeping its output, exit status and time
# (NAME@IofN: shard I of N, as SHARD=I/N)
suite() {
  local t=$SECONDS name=${1%@*} sh=""
  [ "$name" != "$1" ] && sh=${1#*@} && sh=${sh/of//}
  SHARD=$sh ./"$name" > "$out/$1.log" 2>&1
  echo $? > "$out/$1.rc"; echo $((SECONDS - t)) > "$out/$1.t"
}
export -f suite; export out

# side by side, longest first (times from gates on a 10-core M1 Max, tests/gate_times.tsv): run_split.sh
# first (it runs its programs on every core, then checks that take minutes on one), then the shards of
# the suites that check one program after another
sharded=(run_differential.sh run_targeted.sh run_loops.sh run_tile.sh)
# These additional suites run whole locally and accept shards in CI.
shardable=("${sharded[@]}" run_split.sh run_arm64.sh)
together=(run_split.sh)
for i in $(seq 1 "$shards"); do for s in "${sharded[@]}"; do together+=("$s@${i}of$shards"); done; done
together+=(run_cli.sh run_selfhost.sh run_fmt.sh run_arm64.sh run_macos.sh run_json.sh
          run_zlib.sh run_zstd.sh run_debug.sh run_re.sh run_re_inner.sh run_modules.sh run_tests.sh run_ffi.sh run_crypto.sh run_text.sh run_path.sh
          run_cli_std.sh run_scan.sh run_pkg.sh run_tools.sh run_wasm.sh run_sqlite.sh run_time_zones.sh run_profile.sh run_norm.sh run_mcp.sh run_mcp_time.sh run_mcp_fetch.sh run_mcp_vu.sh run_mcp_sqlite.sh run_mcp_git.sh run_lib.sh run_stripe.sh run_s3.sh run_mail.sh run_ai.sh run_pure.sh)
# alone: servers and clients over real sockets, threads, memory and timing measurements
alone=(run_net.sh run_tls.sh run_http.sh run_web.sh run_h2.sh run_ws.sh run_pg.sh run_pg_hostile.sh run_workloads.sh run_pg_tls.sh run_auth.sh run_saas.sh run_jobs.sh run_sse.sh run_cors.sh run_http_client.sh run_web_sockets.sh run_mt.sh run_memory.sh run_auto_workloads.sh run_tool_speed.sh run_cold.sh run_speedup.sh run_memo.sh)
# GATE_SUITES: only the units named (a sharded suite's shards as NAME@IofN, or NAME for the suite whole)
if [ -n "$GATE_SUITES" ]; then
  pick() { local u; for u in "$@"; do case " $GATE_SUITES " in *" $u "*) echo "$u" ;; esac; done; }
  # (a sharded suite's shards as named, in any number; named whole, it runs as one unit, SHARD unset)
  sh_units=$(for u in $GATE_SUITES; do for s in "${shardable[@]}"; do case "$u" in ("$s"|"$s@"*of*) echo "$u" ;; esac; done; done)
  # Whole shardable suites are already in sh_units. Never launch two
  # copies writing the same result file when a plan requests one whole.
  whole=()
  for s in "${together[@]}"; do
    case " ${shardable[*]} " in *" ${s%@*} "*) continue ;; esac
    whole+=("$s")
  done
  together=($(pick "${whole[@]}") $sh_units); alone=($(pick "${alone[@]}"))
  unknown=$(for u in $GATE_SUITES; do case " ${together[*]} ${alone[*]} " in (*" $u "*) ;; (*) echo "$u" ;; esac; done)
  [ -z "$unknown" ] || { echo "GATE FAILED: GATE_SUITES names no suite of the gate: $unknown"; exit 1; }
fi
# Give the slow builds the spare cores. On a four-core part, three short
# scripts used to pin a 20-minute targeted shard to one worker until it
# finished. Reserve one lane for those scripts and share the rest across
# the parallel suites. A full local gate keeps its original one per suite.
builds=(); other=(); all_cores=0
for u in "${together[@]}"; do
  case "${u%@*}" in
    run_targeted.sh|run_differential.sh|run_arm64.sh|run_mcp_fetch.sh) builds+=("$u") ;;
    run_split.sh|run_wasm.sh|run_selfhost.sh) other+=("$u"); all_cores=1 ;;
    *) other+=("$u") ;;
  esac
done
nb=${#builds[@]}; no=${#other[@]}
workers=1
# A single large build shard and at most one short script per core
# finish sooner in two waves. All cores are available for the long
# shard once the short scripts finish, without oversubscribing a runner.
waves=0
if [[ -n $GATE_SUITES ]] && (( nb == 1 && no > 0 && no <= jobs && jobs >= 3 && !all_cores )); then
  case "${builds[0]%@*}" in run_targeted.sh|run_differential.sh|run_arm64.sh) waves=1 ;; esac
fi
if (( waves )); then
  workers=$jobs
elif [[ -n $GATE_SUITES ]] && (( nb > 0 && jobs > nb && !all_cores )); then
  workers=$(( (jobs - (no > 0)) / nb ))
elif (( nb + no > 0 && jobs > nb + no )); then
  workers=$(( jobs / (nb + no) ))
fi
export VU_TARGETED_JOBS=${VU_TARGETED_JOBS:-$workers} VU_DIFF_JOBS=${VU_DIFF_JOBS:-$workers}
export VU_ARM64_JOBS=${VU_ARM64_JOBS:-$workers} VU_FETCH_JOBS=${VU_FETCH_JOBS:-$workers}

group() {
  local lanes=$1
  shift
  printf '%s\n' "$@" | xargs -P "$lanes" -n1 bash -c 'suite "$1"' _
}
if (( waves )); then
  group "$jobs" "${other[@]}"
  group 1 "${builds[@]}"
elif (( nb && no && workers > 1 )); then
  group "$nb" "${builds[@]}" & pid=$!
  group "$((jobs - nb * workers))" "${other[@]}"
  wait "$pid"
elif (( nb + no )); then
  group "$jobs" "${together[@]}"
fi
# Missing results (e.g. a worker killed by the OS) must never pass as an
# unselected suite. A normal test failure still has its log and exit code.
for u in "${together[@]}"; do
  if [ ! -s "$out/$u.rc" ]; then
    echo "FAIL  $u: no result" >> "$out/$u.log"; echo 1 > "$out/$u.rc"
  fi
done
# a sharded suite's report: its shards' lines, the counts added up, the worst exit status, the longest time
for s in "${shardable[@]}"; do
  units=(); for u in "${together[@]}"; do [ "${u%@*}" = "$s" ] && [ "$u" != "$s" ] && units+=("$u"); done
  [ ${#units[@]} -gt 0 ] || continue
  rc=0; t=0; a=0; b=0; c=0
  for u in "${units[@]}"; do
    f="$out/$u"
    # Preserve skip evidence for GATE_NO_SKIPS even when counts are folded.
    if grep -a -q -E '^[0-9]+ passed.*skipped' "$f.log"; then echo "skipped: $u"; fi
    grep -a -v -E '^[0-9]+ (passed|identical)' "$f.log" 2>/dev/null
    last=$(grep -a -E '^[0-9]+ (passed|identical)' "$f.log" 2>/dev/null | tail -1)
    set -- $(echo "$last" | grep -oE '[0-9]+' | tr '\n' ' ') 0 0 0
    a=$((a + $1)); b=$((b + $2)); c=$((c + $3))
    r=$(cat "$f.rc" 2>/dev/null || echo 1); [ "$r" -ne 0 ] && rc=$r
    [ -z "$last" ] && rc=1
    x=$(cat "$f.t" 2>/dev/null || echo 0); [ "$x" -gt "$t" ] && t=$x
  done > "$out/$s.log"
  if [ $s = run_differential.sh ]; then echo "$a identical across builds, $b different, $c with C warnings" >> "$out/$s.log"
  else echo "$a passed, $b failed" >> "$out/$s.log"; fi
  echo $rc > "$out/$s.rc"; echo $t > "$out/$s.t"
done
for s in ${alone[@]+"${alone[@]}"}; do suite "$s"; done

fail=0
for s in run_selfhost.sh run_tests.sh run_cli.sh run_targeted.sh run_json.sh run_differential.sh run_debug.sh run_modules.sh \
         run_text.sh run_net.sh run_memory.sh run_auto_workloads.sh run_tool_speed.sh run_cold.sh run_ffi.sh run_tls.sh run_http.sh run_web.sh run_mt.sh \
         run_crypto.sh run_re.sh run_re_inner.sh run_path.sh run_cli_std.sh run_scan.sh run_fmt.sh run_tools.sh run_pkg.sh run_pg.sh run_pg_hostile.sh run_workloads.sh run_pg_tls.sh run_auth.sh run_saas.sh run_jobs.sh run_sse.sh run_cors.sh run_http_client.sh run_web_sockets.sh \
         run_ws.sh run_h2.sh run_loops.sh run_tile.sh run_zlib.sh run_zstd.sh run_arm64.sh run_macos.sh run_wasm.sh run_sqlite.sh run_time_zones.sh run_profile.sh run_norm.sh run_mcp.sh run_mcp_time.sh run_mcp_fetch.sh run_mcp_vu.sh run_mcp_sqlite.sh run_mcp_git.sh run_lib.sh run_split.sh run_stripe.sh run_s3.sh run_mail.sh run_ai.sh run_speedup.sh run_memo.sh run_pure.sh; do
  [ -n "$GATE_SUITES" ] && [ ! -f "$out/$s.rc" ] && continue   # (not in this part)
  r=$(tr -d '\0' < "$out/$s.log" 2>/dev/null); rc=$(cat "$out/$s.rc" 2>/dev/null || echo 1); t=$(cat "$out/$s.t" 2>/dev/null)
  if [ $s = run_selfhost.sh ]; then
    echo "$s: $(echo "$r" | tail -1) [$t s]"; echo "$r" | grep -a '^FAIL'
    [ "$rc" -eq 0 ] && echo "$r" | tail -1 | grep -q PASS || fail=1
    continue
  fi
  echo "$s: $(echo "$r" | grep -a -E '^[0-9]+ (passed|identical)' | tr '\n' ' ') (exit $rc) [$t s]"
  # GATE_NO_SKIPS=1 (CI's gate, where every tool is installed): a suite that skipped itself or ran only
  # a smoke test, for want of a tool or a reference, fails
  if [ "${GATE_NO_SKIPS:-0}" = 1 ] && echo "$r" | grep -a -q -E '^[0-9]+ passed.*skipped|^skipped:|smoke test only'; then
    fail=1; echo "  FAIL: skipped (GATE_NO_SKIPS): $(echo "$r" | grep -a -E 'skipped|smoke test only' | head -2 | tr '\n' ' ')"
  fi
  [ "$rc" -eq 0 ] || { fail=1; echo "$r" | grep -a -A12 -E '^(FAIL|BAD|WARN)' | head -45
    # (a suite that failed without saying FAIL, a script's exception: its last lines, else nothing shows)
    echo "$r" | grep -a -q -E '^(FAIL|BAD|WARN)' || echo "$r" | tail -12 | cut -c1-300 | sed 's/^/  | /'; }
done
if [ -n "$VU_CACHE" ]; then
  # the next gate replays what this one built; entries this one didn't use go
  [ -n "$VU_RECORD" ] && sort -u "$VU_RECORD" > "$VU_CACHE/builds.list"
  find "$VU_CACHE" -maxdepth 1 -type f ! -name builds.list ! -name system ! -newer "$stamp" -delete
  echo "cache: $(find "$VU_CACHE" -maxdepth 1 -type f | wc -l) binaries, $(du -sh "$VU_CACHE" | cut -f1)"
fi
echo "total: $((SECONDS - start)) s"
[ $fail -eq 0 ] && echo "GATE PASSED" || echo "GATE FAILED"
exit $fail
