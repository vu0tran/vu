# Thresholds for every machine (branch idea-self-tune)

The memory-latency transformations (each_prefetch, ins_prefetch, each_str_prefetch, the gather
prefetch, chase_loop) each run a loop's fetching copy only when the data is big enough to miss the
cache; below that, fetching ahead costs time. Every threshold and distance was tuned on an M1 Max
(bench/interleave, bench/gather, bench/strmap NOTES.md). This branch measured them on CI's Linux
runners and made the runtime pick them for the machine it runs on (`vu_tune`, compiler/rt/runtime.c).

## How it was measured

`sweep.py` builds each transformation's benchmark four ways with VU_CDEFS: the threshold forced to 1
(**on**: the fetching copy at every size), forced past any size (**off**), the default (**auto**:
vu_tune) and M1's constants (**m1**: what origin/main does everywhere), and runs each over sizes from
cache-resident to far past the last-level cache: 5 alternated runs, the median of the program's own
timed loop. Every variant's output is compared (all identical, on every machine). `compare.py` runs
origin/main, this branch, the Rust twins and the Go twins (`go/`, standard library) on the default and
middle sizes, with instructions from `/usr/bin/time -l` (macOS) or `perf stat` (Linux).
The Linux runs are the `tune-bench` workflow on branch idea-self-tune-bench (a push-triggered
workflow of its own, so that the other branches' bench/ci targets aren't re-run).

Programs: map = bench/interleave/flat.vu (20M Int-key lookups, keys from 10,000 to 10M), gather =
gath.vu (16M random reads of a list of N Ints), strmap = bench/strmap/dict.vu (4M Str-key lookups),
insert = fill.vu (16M inserts into maps that grow from empty to N keys), tree = bench/interleave/bst.vu
(2M searches), chain = bench/interleave/chain.vu (walks and union-find chases through lists), bfs =
bench/gather/g3.vu (breadth-first search, lists of lists).

## Round 1: where fetching ahead pays (off/on, above 1 = fetching ahead is faster)

Runners: Intel Xeon 6975P-C (L2 2 MB, L3 480 MB), AMD EPYC 7763 (L2 512 KB, L3 32 MB), Neoverse-N2
(L2 1 MB, L3 128 MB), 4 cores each, idle; and the M1 Max (L2 12 MB shared by 4 performance cores, no
L3; load 60-90 during these runs, so its rows are the noisiest).

| map keys (table) | Intel | AMD | N2 | M1 |
|---|---|---|---|---|
| 40,000 (1 MB) | 0.93 | 0.92 | 1.12 | 0.94 |
| 160,000 (4 MB) | 0.97 | 0.91 | 1.05 | 1.82 |
| 640,000 (16 MB) | 0.92 | 0.81 | 1.00 | 1.76 |
| 2.56M (64 MB) | 0.88 | 0.90 | 1.03 | 1.67 |

| gather list | Intel | AMD | N2 | M1 |
|---|---|---|---|---|
| 1 MB | 0.86 | 1.05 | 1.39 | 0.89 |
| 4 MB | 1.07 | 1.04 | 0.89 | 1.05 |
| 16 MB | 0.92 | 1.45 | 1.17 | 1.25 |
| 64 MB | 1.07 | 1.10 | 0.88 | 1.08 |

| strmap keys (index + entries) | Intel | AMD | N2 | M1 |
|---|---|---|---|---|
| 20,000 (0.8 MB) | 0.82 | 0.82 | 1.16 | 0.92 |
| 40,000 (1.7 MB) | 0.88 | 0.89 | 1.34 | 0.83 |
| 80,000 (3.4 MB) | 0.95 | 1.05 | 2.09 | 1.01 |
| 160,000 (6.7 MB) | 1.18 | 1.48 | 3.37 | 1.27 |
| 640,000 (27 MB) | 1.87 | 2.05 | 4.16 | 2.18 |

| insert: map grows to | Intel | AMD | N2 | M1 |
|---|---|---|---|---|
| 16,000 keys (0.5 MB) | 1.05 | 1.06 | 1.06 | 0.92 |
| 128,000 (4 MB) | 1.05 | 1.07 | 1.07 | 0.80 |
| 1M (32 MB) | 1.05 | 1.09 | 1.12 | 0.99 |
| 4M (128 MB) | 1.06 | 1.11 | 1.19 | 0.86 |

| tree nodes | Intel | AMD | N2 | M1 |
|---|---|---|---|---|
| 16,000 | 0.75 | 0.69 | 0.70 | 0.81 |
| 64,000 | 0.86 | 0.94 | 1.05 | 1.08 |
| 128,000 | 1.06 | 1.08 | 1.39 | 1.44 |
| 256,000 | 1.41 | 1.20 | 1.72 | 2.69 |

What this says:
- The crossovers don't follow one cache size. Int-key map lookups never gained on either x86 CPU
  (to 64 MB, and to 256 MB in round 2): the core already overlaps those independent misses, and the
  fetch's second hash only costs. On M1 they gain 1.7-1.8x from 4-8 MB.
- Str-key lookups (three dependent misses each) gain past about 4 MB on both x86 CPUs whatever their
  L2 (2 MB or 512 KB), past 0.5-0.8 MB on N2, and past 4-8 MB on M1: on ARM, about 2/3 of the L2.
- Inserts gain 5-19% at every size on all three Linux machines, even 16,000-key maps, and lose on M1
  below 8 MB (the reason for M1's threshold, bench/interleave/NOTES.md; noisy here).
- Tree searches: interleaving pays from about 100,000 nodes on both x86 CPUs, 40,000 on N2 and 250,000
  on M1: closer to the square root of the L2 ratio than to the ratio itself.
- Gathers are mostly a wash off M1 (within about 10% either way below 16 MB); AMD gains 1.45x at 16 MB,
  half its L3.
- Distances: every machine's best distance is M1's within noise (each_prefetch 16-32, gathers 32-128,
  Str stages D=8, inserts any), so they stay constants (VU_PF_AHEAD, VU_GPF_DFIX, VU_SPF_D,
  VU_IPF_AHEAD remain overridable to measure).

A first model, every threshold scaled by the L2 ratio, was wrong on x86 in both directions (it
fetched ahead for Str maps of 1.7 MB on AMD, 0.89x, and for small trees, 0.69x at 16,000 nodes, and it
kept the Int-map lookups that never pay). So vu_tune now has:

| threshold | ARM | x86-64 |
|---|---|---|
| Int-map lookups (VU_PF_BYTES) | 8 MB x r | never |
| inserts (VU_IPF_BYTES, VU_PF_KEYS) | 8 MB x r, 131,072 keys x r | 256 KB, 4,096 keys |
| Str-map lookups (VU_SPF_BYTES, VU_PFS_BYTES) | 8 MB x r | 4 MB |
| gathers (VU_GPF_BYTES, lists of lists /16) | 4 MB x r | LLC / 2 |
| searches (VU_CHASE_BYTES, VU_CHASE_HOPS) | 8 MB x sqrt(r), 23 + ln r links | the same |

r = the L2 of the machine's fast cores / 12 MB (clamped to 1/64..16). At M1's 12 MB every value is the
constant origin/main has (checked: 8388608, 8388608, 131072, 8388608, 4194304, 262144, 8388608, 23).

## Cost

The caches are read once per process, on the first loop that asks: sysctlbyname on macOS (two
calls), a few small files in /sys on Linux (each `index*/level` and `size` of cpu0). One thread reads;
any other that asks meanwhile waits for it (a compare-and-swap on vu_tune_state); until then the
values are M1's. A loop's setup reads a threshold with one acquire load and a branch; the insert loops'
per-pass size test reads a local set before the loop (with the global read on every pass, ins_small.vu
took 1.4% more instructions; with the local, 1% fewer than origin/main, the same time).
