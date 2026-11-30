#!/bin/bash
# Parallel maps and filters (CHANGELOG.md, "Parallel maps and filters") against origin/main's
# compiler, Rust (in order, and rayon's par_iter) and Go (in order, and goroutines): pm.vu's four
# kernels at big sizes, and at small ones repeated (a loop of 1000 passes, which never leaves its
# thread, and one of 20000, 5 chunks, which the timing check decides). Every program prints a
# checksum of the lists it built, which must agree. Median of 5 alternated runs (wall time), and
# instructions retired, from /usr/bin/time -l (macOS).
#   MAIN_VU=/path/to/vuc   origin/main's compiler (built from its vuc_seed.c)
#   RAYON_BIN=/path        pm_rayon.rs built with rayon (a Cargo project with rayon = "1.5")
cd "$(dirname "$0")" || exit 1
VU=${VU:-../../../vu}
w=$(mktemp -d); trap 'rm -rf "$w"' EXIT
$VU build pm.vu -o $w/branch || exit 1
[ -n "$MAIN_VU" ] && { $MAIN_VU build pm.vu -o $w/main || exit 1; }
rustc -C opt-level=3 -C target-cpu=native -C codegen-units=1 pm.rs -o $w/rs || exit 1
GOCACHE=$w/gocache go build -o $w/go pm.go || exit 1
med() { sort -n | awk '{a[NR]=$1} END{print a[int((NR+1)/2)]}'; }
cols=(main branch 1thread rust rayon go goroutines)
cmd() { # column -> command
  case $1 in
    main) [ -n "$MAIN_VU" ] && echo "$w/main" ;;
    branch) echo "$w/branch" ;;
    1thread) echo "env VU_THREADS=1 $w/branch" ;;
    rust) echo "$w/rs" ;;
    rayon) [ -n "$RAYON_BIN" ] && echo "$RAYON_BIN" ;;
    go) echo "$w/go" ;;
    goroutines) echo "$w/go" ;;
  esac
}
echo "cores: $(sysctl -n hw.ncpu 2>/dev/null || nproc), load: $(uptime | sed 's/.*load averages*: //')"
printf "%-22s" "kernel n reps"; for c in "${cols[@]}"; do printf " %14s" "$c"; done; echo
for job in "collatz 2000000 1" "primes 3000000 1" "strs 3000000 1" "cheap 10000000 1" \
           "collatz 1000 3000" "primes 1000 20000" "strs 1000 3000" "cheap 1000 20000" \
           "collatz 20000 150" "primes 20000 1000" "strs 20000 150" "cheap 20000 1000"; do
  rm -f $w/t_* $w/i_* $w/sums
  for i in 1 2 3 4 5; do
    for c in "${cols[@]}"; do
      x=$(cmd $c); [ -z "$x" ] && continue
      extra=""; [ $c = goroutines ] && extra=go
      r=$( { /usr/bin/time -l $x $job $extra > $w/out; } 2>&1 )
      echo "$r" | awk '/ real /{print $1}' >> $w/t_$c
      echo "$r" | awk '/instructions retired/{print $1}' >> $w/i_$c
      cat $w/out >> $w/sums
    done
  done
  printf "%-22s" "$job"
  for c in "${cols[@]}"; do
    if [ ! -f $w/t_$c ]; then printf " %14s" "-"; continue; fi
    printf " %7ss %5sG" "$(med < $w/t_$c)" "$(med < $w/i_$c | awk '{printf "%.2f", $1/1e9}')"
  done
  [ "$(sort -u $w/sums | grep -c .)" -eq 1 ] && echo "  (same output)" || echo "  OUTPUTS DIFFER"
done
