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
# Fetch shares the machine with other suites. The build-heavy workers
# are sized after suite selection below.
export VU_FETCH_JOBS=${VU_FETCH_JOBS:-1}
# the two longest suites run as this many shards each, so they don't finish long after the rest
shards=${GATE_SHARDS:-8}
out=$(mktemp -d); stamp="$out/stamp"; : > "$stamp"
trap 'rm -rf "$out"' EXIT
if [ -n "$VU_CACHE" ]; then
  mkdir -p "$VU_CACHE"
  # a binary also depends on the system's headers and libraries, which the cache key doesn't see: a
  # change to the installed packages empties the cache
  # (the packages and their versions, sorted, and the libraries' names: not `ls -l`, whose times change
  # with every install of the same packages. GATE_SYSTEM names the system instead: CI's gate gives its
  # runner image, which its stores are kept by already. Computed there, the checksum differed between
  # runners of one image in 6 parts of 16, and each of those emptied the store it had just fetched.)
  sys=${GATE_SYSTEM:-$( (dpkg-query -W -f='${Package} ${Version} ${Status}\n' 2>/dev/null | sort; ls -1 /usr/lib/x86_64-linux-gnu 2>/dev/null) | sha256sum | cut -c1-16)}
  if [ "$(cat "$VU_CACHE/system" 2>/dev/null)" != "$sys" ]; then
    # (said, so a gate that rebuilds everything every time shows why)
    [ -f "$VU_CACHE/system" ] && echo "cache: emptied (the system's packages aren't the ones it was filled with)"
    find "$VU_CACHE" -mindepth 1 -delete; echo "$sys" > "$VU_CACHE/system"
  fi
  # GATE_NOTES=FILE: what passed in earlier runs, for VU_SAME (same_c.sh): lines "SYSTEM KEY", of which this
  # system's become files in results/, older than this run; what this run used or added is written to
  # GATE_NOTES_OUT at the end. CI's parts share them so, whatever suites the plan gives each.
  mkdir -p "$VU_CACHE/results"
  if [ -n "${GATE_NOTES:-}" ] && [ -f "$GATE_NOTES" ]; then
    (cd "$VU_CACHE/results" && awk -v s="$sys" '$1 == s && $2 ~ /^[0-9a-f]+$/ { print $2 }' "$GATE_NOTES" | xargs -r touch -d 2000-01-01)
    echo "notes: $(ls "$VU_CACHE/results" | wc -l) tests passed in earlier runs"
  fi
  if [ -z "$GATE_SUITES" ] || [ "${GATE_PREBUILD:-0}" = 1 ]; then
    t=$SECONDS; r=$(VU="$VU_REAL" ./prebuild.sh 2>&1); echo "prebuild.sh: $(echo "$r" | tail -1) [$((SECONDS - t)) s]"
  fi
  export VU_RECORD="$out/builds.list" VU="$PWD/vu_record.sh"
fi

# suite NAME: runs it, keeping its output, exit status and time
# (NAME@IofN: shard I of N, as SHARD=I/N)
# (and the processor seconds it and everything it started took, for tests/gate_times.tsv: `times`
# written to a file, since in a pipe or $(...) it would report a new shell's, all zero)
cpu() { awk 'NR == 2 { n = 0; for (i = 1; i <= 2; i++) { split($i, a, "m"); n += a[1] * 60 + a[2] } printf "%d", n }' "$1"; }
suite() {
  local t=$SECONDS name=${1%@*} sh="" c0
  [ "$name" != "$1" ] && sh=${1#*@} && sh=${sh/of//}
  times > "$out/$1.tm"; c0=$(cpu "$out/$1.tm")
  SHARD=$sh ./"$name" > "$out/$1.log" 2>&1
  echo $? > "$out/$1.rc"; echo $((SECONDS - t)) > "$out/$1.t"
  times > "$out/$1.tm"; echo $(($(cpu "$out/$1.tm") - c0)) > "$out/$1.cpu"
  # (said as it happens: the report comes at the end, so a run stopped halfway showed nothing, and one
  # that took 50 minutes for 15 couldn't be told from one that hung)
  echo "  finished $1 (exit $(cat "$out/$1.rc")) [$(cat "$out/$1.t") s]"
}
export -f suite cpu; export out

# side by side, longest first (times from gates on a 10-core M1 Max, tests/gate_times.tsv): run_split.sh
# first (it runs its programs on every core, then checks that take minutes on one), then the shards of
# the suites that check one program after another
sharded=(run_differential.sh run_targeted.sh run_loops.sh run_tile.sh)
# These additional suites run whole locally and accept shards in CI.
shardable=("${sharded[@]}" run_split.sh run_split_checks.sh run_arm64.sh run_wasm.sh run_selfhost.sh run_ffi.sh)
# (one that runs alone: its shards do too)
shardable_alone=(run_mt.sh)
together=(run_split.sh run_split_checks.sh)
export SPLIT_PART=programs   # (run_split_checks.sh runs the rest)
for i in $(seq 1 "$shards"); do for s in "${sharded[@]}"; do together+=("$s@${i}of$shards"); done; done
together+=(run_cli.sh run_selfhost.sh run_fmt.sh run_arm64.sh run_macos.sh run_json.sh
          run_zlib.sh run_zstd.sh run_debug.sh run_re.sh run_re_inner.sh run_modules.sh run_tests.sh run_ffi.sh run_crypto.sh run_text.sh run_path.sh
          run_cli_std.sh run_scan.sh run_pkg.sh run_tools.sh run_tool_builds.sh run_wasm.sh run_sqlite.sh run_time_zones.sh run_profile.sh run_norm.sh run_mcp.sh run_mcp_time.sh run_mcp_fetch.sh run_mcp_vu.sh run_mcp_sqlite.sh run_mcp_git.sh run_lib.sh run_stripe.sh run_s3.sh run_mail.sh run_ai.sh run_pure.sh)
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
  al_units=$(for u in $GATE_SUITES; do for s in "${shardable_alone[@]}"; do case "$u" in ("$s@"*of*) echo "$u" ;; esac; done; done)
  together=($(pick "${whole[@]}") $sh_units); alone=($(pick "${alone[@]}") $al_units)
  unknown=$(for u in $GATE_SUITES; do case " ${together[*]} ${alone[*]} " in (*" $u "*) ;; (*) echo "$u" ;; esac; done)
  [ -z "$unknown" ] || { echo "GATE FAILED: GATE_SUITES names no suite of the gate: $unknown"; exit 1; }
fi
# The suites with a pool of workers (the targeted tests, the differential builds) share the cores with
# the other long suites beside them. A short suite doesn't count (under 100 s of a runner in
# tests/gate_times.tsv; one with no time there does): it's done when the pool has barely started.
# Counting every suite left a shard beside three one-minute suites with one worker on four cores
# for the 25 minutes it then took (CI's gate parts, Dec 25: 1576-2030 s against 636-929 s for the
# shards that had the cores). Explicit settings win; a full local gate has more long suites than
# cores and keeps one worker each.
long=0
for u in ${together[@]+"${together[@]}"}; do
  load=$(awk -F'\t' -v s="${u%@*}" '$1 == s { print int($2) }' gate_times.tsv 2>/dev/null)
  [ "${load:-100}" -ge 100 ] && long=$((long + 1))
done
workers=1
if (( long == 0 )); then workers=$jobs; elif (( jobs > long )); then workers=$((jobs / long)); fi
export VU_TARGETED_JOBS=${VU_TARGETED_JOBS:-$workers} VU_DIFF_JOBS=${VU_DIFF_JOBS:-$workers}
t_together=$SECONDS
[ ${#together[@]} -gt 0 ] && printf '%s\n' "${together[@]}" | xargs -P "$jobs" -I{} bash -c 'suite {}'
t_together=$((SECONDS - t_together))
for s in ${alone[@]+"${alone[@]}"}; do suite "$s"; done
# a sharded suite's report: its shards' lines, the counts added up, the worst exit status, the longest time
for s in "${shardable[@]}" "${shardable_alone[@]}"; do
  units=(); for u in ${together[@]+"${together[@]}"} ${alone[@]+"${alone[@]}"}; do [ "${u%@*}" = "$s" ] && [ "$u" != "$s" ] && units+=("$u"); done
  [ ${#units[@]} -gt 0 ] || continue
  rc=0; t=0; a=0; b=0; c=0
  for u in "${units[@]}"; do
    f="$out/$u"
    # Preserve skip evidence for GATE_NO_SKIPS even when counts are folded.
    if grep -a -q -E '^[0-9]+ passed.*skipped' "$f.log"; then echo "skipped: $u"; fi
    grep -a -v -E '^[0-9]+ (passed|identical)' "$f.log" 2>/dev/null
    # (run_selfhost.sh has a verdict, not a count: PASS counts as one passed)
    [ $s = run_selfhost.sh ] && { tail -1 "$f.log" 2>/dev/null | grep -qx PASS && echo "1 passed, 0 failed" || echo "0 passed, 1 failed"; } > "$f.count" && mv "$f.count" "$f.log"
    last=$(grep -a -E '^[0-9]+ (passed|identical)' "$f.log" 2>/dev/null | tail -1)
    set -- $(echo "$last" | grep -oE '[0-9]+' | tr '\n' ' ') 0 0 0
    a=$((a + $1)); b=$((b + $2)); c=$((c + $3))
    r=$(cat "$f.rc" 2>/dev/null || echo 1); [ "$r" -ne 0 ] && rc=$r
    [ -z "$last" ] && rc=1
    x=$(cat "$f.t" 2>/dev/null || echo 0); [ "$x" -gt "$t" ] && t=$x
  done > "$out/$s.log"
  if [ $s = run_differential.sh ]; then echo "$a identical across builds, $b different, $c with C warnings" >> "$out/$s.log"
  elif [ $s = run_selfhost.sh ]; then [ $rc -eq 0 ] && [ $b -eq 0 ] && [ $a -gt 0 ] && echo PASS >> "$out/$s.log" || echo FAIL >> "$out/$s.log"
  else echo "$a passed, $b failed" >> "$out/$s.log"; fi
  echo $rc > "$out/$s.rc"; echo $t > "$out/$s.t"
done

fail=0
for s in run_selfhost.sh run_tests.sh run_cli.sh run_targeted.sh run_json.sh run_differential.sh run_debug.sh run_modules.sh \
         run_text.sh run_net.sh run_memory.sh run_auto_workloads.sh run_tool_speed.sh run_cold.sh run_ffi.sh run_tls.sh run_http.sh run_web.sh run_mt.sh \
         run_crypto.sh run_re.sh run_re_inner.sh run_path.sh run_cli_std.sh run_scan.sh run_fmt.sh run_tools.sh run_tool_builds.sh run_pkg.sh run_pg.sh run_pg_hostile.sh run_workloads.sh run_pg_tls.sh run_auth.sh run_saas.sh run_jobs.sh run_sse.sh run_cors.sh run_http_client.sh run_web_sockets.sh \
         run_ws.sh run_h2.sh run_loops.sh run_tile.sh run_zlib.sh run_zstd.sh run_arm64.sh run_macos.sh run_wasm.sh run_sqlite.sh run_time_zones.sh run_profile.sh run_norm.sh run_mcp.sh run_mcp_time.sh run_mcp_fetch.sh run_mcp_vu.sh run_mcp_sqlite.sh run_mcp_git.sh run_lib.sh run_split.sh run_split_checks.sh run_stripe.sh run_s3.sh run_mail.sh run_ai.sh run_speedup.sh run_memo.sh run_pure.sh; do
  [ -n "$GATE_SUITES" ] && [ ! -f "$out/$s.rc" ] && continue   # (not in this part)
  r=$(tr -d '\0' < "$out/$s.log" 2>/dev/null); rc=$(cat "$out/$s.rc" 2>/dev/null || echo 1); t=$(cat "$out/$s.t" 2>/dev/null)
  if [ $s = run_selfhost.sh ]; then
    echo "$s: $(echo "$r" | tail -1) [$t s]"; echo "$r" | grep -a '^FAIL'
    echo "$r" | tail -1 | grep -q PASS || fail=1
    continue
  fi
  echo "$s: $(echo "$r" | grep -a -E '^[0-9]+ (passed|identical)' | tr '\n' ' ') (exit $rc) [$t s]"
  # GATE_NO_SKIPS=1 (CI's gate, where every tool is installed): a suite that skipped itself or ran only
  # a smoke test, for want of a tool or a reference, fails
  if [ "${GATE_NO_SKIPS:-0}" = 1 ] && echo "$r" | grep -a -q -E '^[0-9]+ passed.*skipped|^skipped:|smoke test only'; then
    fail=1; echo "  FAIL: skipped (GATE_NO_SKIPS): $(echo "$r" | grep -a -E 'skipped|smoke test only' | head -2 | tr '\n' ' ')"
  fi
  [ "$rc" -eq 0 ] || { fail=1; echo "$r" | grep -a -A3 -E '^(FAIL|BAD|WARN)' | head -20
    # (a suite that failed without saying FAIL, a script's exception: its last lines, else nothing shows)
    echo "$r" | grep -a -q -E '^(FAIL|BAD|WARN)' || echo "$r" | tail -12 | cut -c1-300 | sed 's/^/  | /'; }
done
if [ -n "$VU_CACHE" ]; then
  # the next gate replays what this one built; entries this one didn't use go
  touch "$VU_RECORD"   # (nothing was built when every test had passed as it is)
  sort -u "$VU_RECORD" > "$VU_CACHE/builds.list"
  find "$VU_CACHE" -maxdepth 1 -type f ! -name builds.list ! -name system ! -newer "$stamp" -delete
  find "$VU_CACHE/results" -type f ! -newer "$stamp" -delete 2>/dev/null
  [ -z "${GATE_NOTES_OUT:-}" ] || ls "$VU_CACHE/results" | sed "s/^/$sys /" > "$GATE_NOTES_OUT"
  echo "cache: $(find "$VU_CACHE" -maxdepth 1 -type f | wc -l) binaries, $(du -sh "$VU_CACHE" | cut -f1)"
fi
# each unit's seconds and processor seconds, with how it ran (t: beside the others, in T seconds on
# N cores; a: alone), for tests/gate_times.tsv (tools/shard_times.py reads CI's copies)
if [ -n "${VU_SHARD_LOG:-}" ] && [ -d "$VU_SHARD_LOG" ]; then
  for u in ${together[@]+"${together[@]}"}; do
    printf '%s\t%s\t%s\tt\t%s\t%s\n' "$u" "$(cat "$out/$u.t" 2>/dev/null || echo 0)" "$(cat "$out/$u.cpu" 2>/dev/null || echo 0)" "$t_together" "$jobs"
  done >> "$VU_SHARD_LOG/gate_units.tsv"
  for u in ${alone[@]+"${alone[@]}"}; do
    printf '%s\t%s\t%s\ta\t0\t%s\n' "$u" "$(cat "$out/$u.t" 2>/dev/null || echo 0)" "$(cat "$out/$u.cpu" 2>/dev/null || echo 0)" "$jobs"
  done >> "$VU_SHARD_LOG/gate_units.tsv"
fi
echo "total: $((SECONDS - start)) s"
[ $fail -eq 0 ] && echo "GATE PASSED" || echo "GATE FAILED"
exit $fail
