# Vu / Rust / Go on round 4's speedups (branch bench-go)

Go twins (`*_go.go`) for every benchmark of the speedups merged into main (interleave3, gather,
strmap-pf, batch-insert) that has a Rust twin. Each does the same work on the same data (the same
LCGs), prints the same output (checked on every run: all identical) and times the same loop to stderr.
They are written the way Go is usually written: `map[int]int`, `map[string]int` (the built-in map and
hash), `*Node` trees, slices and range loops, `m[w]++`; no hand prefetch, standard library only.

Setup: M1 Max (10 cores), macOS. Vu from origin/main (ab424acb, `vu build`: clang -O3 -mcpu=native).
Rust 1.85 (`-C opt-level=3 -C target-cpu=native -C codegen-units=1`). Go 1.22.5 (`go build`
defaults, GOGC unset, so 100; 1.22's maps are bucket maps, not the Swiss tables of 1.24+, which
weren't measured: nothing was downloaded). Medians of 5 runs alternating Vu / Rust / Go; the loop
time each program reports, and instructions retired and max RSS of the whole run (`/usr/bin/time -l`,
medians). About ten other agent sessions shared the machine: load 8-15 for most rows, higher where
noted. Ratios are Rust's or Go's time over Vu's (above 1: Vu is faster).

| benchmark | Vu | Rust | Go | Rust / Vu | Go / Vu | instructions Vu / Rust / Go (G) | max RSS Vu / Rust / Go (MB) | load |
|---|---|---|---|---|---|---|---|---|
| interleave bst.vu (10M-node tree, 2 loops) | 0.731 s | 4.059 s | 3.738 s | 5.55 | 5.11 | 5.15 / 6.54 / 13.72 | 495 / 455 / 416 | 14 |
| interleave chain.vu (walk + find) | 0.159 s | 0.837 s | 0.874 s | 5.26 | 5.50 | 2.45 / 1.34 / 1.81 | 383 / 383 / 386 | 10 |
| interleave mp.vu (16M Int map, 48M lookups) | 0.508 s | 0.770 s | 2.460 s | 1.52 | 4.84 | 7.31 / 4.52 / 16.36 | 1184 / 1094 / 1701 | 10 |
| interleave ins.vu (16M Int inserts) | 0.667 s | 0.794 s | 2.892 s | 1.19 | 4.34 | 4.08 / 2.83 / 10.02 | 1089 / 1096 / 1701 | 9 |
| interleave ins_str.vu (4M Str counts) | 0.179 s | 0.416 s | 0.594 s | 2.32 | 3.32 | 4.26 / 6.84 / 11.81 | 402 / 528 / 477 | 10 |
| design pf_map (whole run) | 2.68 s | 4.44 s | 14.84 s | 1.66 | 5.54 | 11.96 / 7.14 / 26.74 | 1185 / 1096 / 1700 | 29 |
| design tree_search (whole run) | 1.32 s | 8.37 s | 6.81 s | 6.34 | 5.16 | 5.10 / 6.53 / 13.73 | 496 / 455 / 416 | 38 |
| design chain (whole run) | 0.40 s | 1.26 s | 1.29 s | 3.15 | 3.23 | 2.43 / 1.30 / 1.79 | 383 / 383 / 386 | 43 |
| gather g1 (sum) | 0.074 s | 0.083 s | 0.072 s | 1.12 | **0.97** | 0.68 / 0.69 / 1.75 | 248 / 381 / 574 | 10 |
| gather g1h (work on each value) | 0.070 s | 0.158 s | 0.157 s | 2.26 | 2.24 | 0.79 / 0.81 / 2.01 | 248 / 381 / 650 | 10 |
| gather g2 (structs, ids) | 0.166 s | 0.252 s | 0.263 s | 1.52 | 1.58 | 1.33 / 0.97 / 2.73 | 444 / 414 / 1030 | 10 |
| gather g2a (structs with a Str) | 0.106 s | 0.122 s | 0.118 s | 1.15 | 1.11 | 0.82 / 0.57 / 7.03 | 302 / 302 / 688 | 10 |
| gather g3 (BFS, 4M vertices) | 0.375 s | 1.160 s | 1.122 s | 3.09 | 2.99 | 4.12 / 7.47 / 12.50 | 433 / 433 / 782 | 10 |
| strmap dict N=1M | 0.275 s | 0.444 s | 0.587 s | 1.61 | 2.13 | 5.86 / 12.59 / 14.99 | 394 / 440 / 532 | 9 |
| strmap dict N=4M | 0.280 s | 0.627 s | 0.761 s | 2.24 | 2.72 | 7.90 / 17.54 / 19.78 | 584 / 809 / 1051 | 15 |
| strmap dict N=10M | 0.374 s | 0.802 s | 0.823 s | 2.14 | 2.20 | 11.79 / 26.73 / 29.00 | 1247 / 1246 / 1673 | 11 |
| strmap join N=1M | 0.353 s | 0.460 s | 0.821 s | 1.30 | 2.33 | 6.35 / 12.72 / 16.46 | 532 / 507 / 589 | 11 |
| strmap join N=4M | 0.385 s | 0.561 s | 0.944 s | 1.46 | 2.45 | 9.24 / 17.42 / 20.31 | 776 / 732 / 909 | 10 |
| strmap join N=10M | 0.404 s | 0.609 s | 0.835 s | 1.51 | 2.07 | 14.28 / 27.28 / 29.90 | 1444 / 1549 / 1746 | 29 |
| strmap wc D=1M | 0.083 s | 0.146 s | 0.252 s | 1.76 | 3.04 | 1.52 / 3.33 / 5.16 | 149 / 158 / 188 | 12 |
| strmap wc D=4M | 0.408 s | 1.119 s | 1.951 s | 2.74 | 4.78 | 6.15 / 13.38 / 19.41 | 536 / 626 / 730 | 12-31 |
| strmap wc D=10M | 1.085 s | 2.880 s | 3.310 s | 2.65 | 3.05 | 15.63 / 34.16 / 48.99 | 1588 / 1955 / 1672 | 89 |

Rust's hasher: the one-multiply hasher for Int keys (mp, ins, pf_map), FxHash for ins_str, FNV-1a
for strmap (std's SipHash is in strmap/NOTES.md: 0.66-8.4 s, slower than Go on every dict row, join
10M and wc 4M/10M). The gather and interleave rows time the loop; design rows are whole runs.

Noise: the design rows and join 10M / wc rows ran at load 29-89. A second pass (load 50-64 for
design, 31 for wc 10M) gave pf_map 4.01 / 4.63 / 19.64 s, tree_search 1.35 / 6.66 / 8.70, chain 0.66 /
2.77 / 2.52, wc 10M 2.27 / 6.74 / 6.58 (Go/Vu 2.90): times and ratios move a lot on those rows, the
order between the three doesn't, except Rust against Go on tree_search. Instructions retired moved
under 5% between passes.

## Where Go wins

- Against Vu: only gather g1 (0.072 s against 0.074, inside the runs' spread: 0.062-0.092 for Go,
  0.066-0.082 for Vu). g1's body is so small that the M1 overlaps the misses without a prefetch, so
  every language runs the same loop.
- Against Rust: the 10M-node pointer tree (3.74 s against 4.06 for Rust's Box tree; tree_search
  whole runs 6.81 against 8.37 in one pass, 8.70 against 6.66 in the other: a tie), gather g1, g1h,
  g2a, g3 (by 1-13%: the same loops), and string maps against Rust's default SipHash (dict at every
  size, join 10M, wc 4M and 10M). Against Rust with a fast hasher Go loses every map row.
- Go's Int-key map is its weak spot: 16M entries, lookups 3.2x Rust's and inserts 3.6x (pf_map's
  whole run 5.5x Vu's). Go 1.24's Swiss-table maps may change that; not measured (1.22 is installed).
- Max RSS: Go's is below Vu's only on the tree (416 MB against 495; why not checked), and below
  Rust's also on ins_str and wc 10M. Elsewhere it is the heap grown to twice the live data before
  each collection (GOGC=100), up to 2.3x Vu's (g2).

Output: every Go twin printed exactly Vu's output on every run (bench.py and run.sh check it); none
differed.

## Not twinned

flat.vu (no Rust twin either: it measures Vu's own small-map cost against origin/main), groups.vu
(std/data's count_by_str, no twin), and the hand-written C variants (bst.c, mp_hand.vu edits).

## Linux (bench/ci on speed-bench-ci)

Not run: that branch wasn't edited. Its runners do have Go: the ubuntu-24.04 x64 image lists Go
1.25 / 1.26 / 1.27 in its tool cache (1.26 the default on PATH, runner image 20261122.23), and the
ubuntu-24.04-arm (partner) image has the `golang-go` package, Go 1.22. The versions differ, so pin one
with `actions/setup-go@v6` (`go-version: '1.22'` to match these numbers, or `stable`), as
release-tools.yml already does. Then, in bench/ci/bench.py:

- a `_go(src, out, port)` builder: `go build -o out src` (env `GOAMD64=v3` for the `_cg` copy when
  port is set, so cachegrind can run it), wrapped by `go_build` through `both()` as the others are;
- suite_design: after the Rust twins, `NAME_go.go` if it exists, appended as `("go", OUT/d_NAME_go, [])`
  (pf_map, tree_search and chain have one);
- a new suite (say `round4`) for the loops that aren't in bench/design: bench/interleave (bst, chain,
  mp REPS=3, ins, ins_str), bench/gather (g1, g1h via G1H=1, g2, g2a via G2A=1, g3) and bench/strmap
  (dict, join, wc at N/D = 1M, 4M, 10M), each Vu / Rust / Go with the environment its bench.py sets.
  measure() passes arguments, not environment, so it needs an `env` per binary (or the twins could
  take their sizes as arguments too).
Perf counts Go's threads (instructions:u is per process), so its GC work is in the instructions, as
here; cachegrind runs Go's threads serialized, so wall time under it means nothing (it is only counted).

Reproduce on macOS: in bench/interleave, bench/gather and bench/strmap, `sh build.sh` then their
bench.py (`python3 bench.py 5 tree|chain|mp|ins|ins_str`, `VARIANTS=vu,rs,go python3 bench.py 5
g1|g1h|g2|g2a|g3`, `python3 bench.py 5 dict N=1000000 Q=8000000 --only vu,rs,rsfnv,go`, ...); in
bench/design, `sh run.sh pf_map` (tree_search, chain).
