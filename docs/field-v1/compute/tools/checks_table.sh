#!/bin/bash
# checks_table.sh: instructions of each development application (callgrind, the program's own, input
# from a file): Vu built by clang as vu builds on Linux, Rust as the benchmark builds it (-O, which
# makes no integer overflow checks), and Rust with the checks Vu always makes (-C overflow-checks=on).
# Run in a Linux container with vu's tree at /src, the work inputs at /in/CASE.work, clang, rustc and
# valgrind installed. -march=native is replaced (valgrind runs no newer instructions).
set -u
cd /src; mkdir -p /cc /out
printf '#!/bin/sh\nfor a in "$@"; do [ "$a" = "-march=native" ] && a="-march=armv8-a"; set -- "$@" "$a"; shift; done\nexec /usr/bin/clang "$@"\n' > /g/clang; chmod +x /g/clang
printf "%-10s %12s %12s %12s %8s %8s\n" case vu rust rust+checks vu/rust vu/checked
for c in arena billiards buildplan classify dispatch edgecache editor inventory motion pack picker segments sheet track transit; do
  CC=/g/clang ./vu build bench/field/cases/$c/app.vu -o /cc/$c.vu > /dev/null 2>&1 || { echo "$c BUILD FAIL"; continue; }
  rustc --edition=2021 -O bench/field/cases/$c/app.rs -o /cc/$c.rust 2>/dev/null
  rustc --edition=2021 -O -C overflow-checks=on bench/field/cases/$c/app.rs -o /cc/$c.rustchk 2>/dev/null
  n=""
  for w in vu rust rustchk; do
    r=$(valgrind --tool=callgrind --callgrind-out-file=/dev/null /cc/$c.$w < /in/$c.work 2>&1 >/out/$c.$w.out | awk '/Collected/{print $NF}')
    n="$n ${r:-0}"
  done
  cmp -s /out/$c.vu.out /out/$c.rust.out && cmp -s /out/$c.vu.out /out/$c.rustchk.out || echo "$c OUTPUT DIFFERS"
  echo "$c $n" | awk '{printf "%-10s %12d %12d %12d %8.3f %8.3f\n", $1, $2, $3, $4, $2/$3, $2/$4}'
done
echo TABLE DONE
