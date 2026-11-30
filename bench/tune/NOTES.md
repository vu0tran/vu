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
  (0.81-1.01x to 64 MB, and 0.90-0.94x at 128-256 MB in round 2): the core already overlaps those
  independent misses, and the fetch's second hash only costs. On M1 they gain 1.7-1.8x from 4-8 MB;
  on N2, 1.0-1.1x.
- Str-key lookups (three dependent misses each) gain past about 4 MB on both x86 CPUs whatever their
  L2 (2 MB or 512 KB), past 0.4-0.8 MB on N2, and past 4-8 MB on M1: on ARM, about 2/3 of the L2.
- Tree searches: interleaving pays from about 100,000 nodes on both x86 CPUs, 40,000-60,000 on N2 and
  250,000 on M1.
- Gathers are mostly a wash off M1 (within about 10% either way below 16 MB); AMD gains 1.45x at 16
  MB.
- Distances: every machine's best distance is M1's or ties it within noise (each_prefetch 16-64,
  gathers 32-128, Str stages D=8, inserts any), so they stay constants (VU_PF_AHEAD, VU_GPF_DFIX,
  VU_SPF_D, VU_IPF_AHEAD remain overridable to measure).

## Round 2: a first model, scaled by L2

Every threshold scaled by the L2 ratio (r = L2 / 12 MB; searches by sqrt(r) in bytes and ln r in
links). Right for Str maps on N2 (it picked the faster copy at every size, 1.18-2.0x over M1's
thresholds at 0.8-6.7 MB) and for list chases everywhere (Intel 3.3 MB, AMD 1.6 MB, N2 2.3 MB: each at
its crossover), wrong on x86 in both directions: it fetched ahead for Str maps of 1.7 MB on AMD (0.87x)
and searched small trees interleaved (0.69x at 16,000 nodes on AMD), kept the Int-map lookups that never
pay, and its gather and list-of-lists thresholds from the L3 (LLC / 2) lost the BFS gains (1.2-1.7x from
1.4 MB) that M1's 256 KB gets on every machine (round 2, bfs):

| BFS vertices (lists of lists) | Intel | AMD | N2 |
|---|---|---|---|
| 4,096 (0.3 MB) | 1.07 | 1.21 | 1.17 |
| 16,384 (1.4 MB) | 1.18 | 1.48 | 1.72 |
| 65,536 (5.5 MB) | 1.67 | 1.62 | 2.47 |
| 262,144 (22 MB) | 2.00 | 2.26 | 5.69 |

| chain slots (lists read) | Intel | AMD | N2 |
|---|---|---|---|
| 131,072 (1 MB) | 0.60 | 0.91 | 0.82 |
| 262,144 (2 MB) | 0.75 | 1.11 | 1.10 |
| 524,288 (4 MB) | 1.05 | 1.30 | 1.36 |
| 1M (8 MB) | 1.26 | 1.52 | 1.81 |

Inserts were the puzzle: forced on (threshold 1) was 4-19% faster than off at every size on all three
Linux machines, but M1's threshold, the scaled one, and thresholds of 64 KB, 256 KB and 1 MB (round 3)
were all as slow as off, though they fetch for all but the first few thousand keys of a 4M-key map (on
M1, threshold 1 and 64 KB retire the same instructions at 1M keys). The difference is the second copy:
a threshold of 1 is a constant that makes vu_mpf_grow always true, and gcc then drops the plain copy;
any other threshold keeps both copies, and gcc's code for the pair is 4-16% slower. The fetches
themselves gained 4-7% on N2 from 1M keys and nothing measurable on Intel.

## Round 3: the model

Tree searches at 21, 22 and 23 links (Intel; 32,000-192,000 nodes): 21 interleaves from about 64,000
nodes (0.86x there, 1.07x at 128,000), 22 from about 150,000 (0.93x at 128,000). On N2, 21 takes 64,000
(1.04x) and 128,000 (1.35x) but not 96,000 (1.25x left there; 20 takes it, and costs Intel 14% at
64,000). So 21 for both. Lists of lists at 64 KB and 256 KB: the same as
always on (Intel 1.07-1.69x from 0.3 MB). Gathers at M1's 4 MB on Intel: within 7% of off either way.

| threshold | Apple's cores | x86-64 | ARM on Linux |
|---|---|---|---|
| Int-map lookups (VU_PF_BYTES) | 8 MB x r | never (VU_PF_ON 0) | 8 MB x r |
| inserts (VU_IPF_BYTES, VU_PF_KEYS) | 8 MB x r, 131,072 keys x r | one copy; tables from 256 KB, 131,072 keys | the same |
| Str-map lookups (VU_SPF_BYTES, VU_PFS_BYTES) | 8 MB x r | 4 MB | 8 MB x r |
| gathers (VU_GPF_BYTES; lists of lists VU_GPF_LBYTES) | 4 MB x r; 256 KB x r | 4 MB; 256 KB | 4 MB; 256 KB |
| tree searches (VU_CHASE_HOPS) | 23 + ln r links | 21 | 21 |
| chases through lists (VU_CHASE_BYTES) | 8 MB x sqrt(r) | 8 MB x sqrt(r) | 8 MB x sqrt(r) |

r = the L2 of the machine's fast cores / 12 MB (clamped to 1/64..16). At M1's 12 MB every value is the
constant origin/main has (checked: 8388608, 8388608, 131072, 8388608, 4194304, 262144, 8388608, 23).
"Never" and "always" are decided where the C is compiled (`#if` on the target), so the copy that
can't run is left out of the binary; the rest are read at run time. Apple's cores are told apart by
`__APPLE__ && __aarch64__`; an Intel Mac is x86-64.

## Round 4: the model on five CPUs

The runners this time: AMD EPYC 9V45 (Zen 5: L2 1 MB, L3 32 MB), Intel Xeon Platinum 8573C (L2 2 MB,
L3 260 MB), Neoverse-N2. auto picked the faster copy, or came within 3%, at every size of every
program, with two exceptions: tree searches of 64,000-128,000 nodes on Zen 5 (0.77x and 0.94x: Zen 5's
crossover is about 256,000 nodes, M1's, though Zen 3's and Intel's are about 100,000 with the same kind
of caches) and of 64,000 on Intel (0.87x). Inserts, auto against M1's thresholds (origin/main):
1.04-1.14x on all three. compare.py (origin/main, branch, Rust, Go; loop seconds; instructions where
the runner counts them):

| | machine | origin/main | branch | Rust | Go |
|---|---|---|---|---|---|
| map 16M | Zen 5 | 0.545 | 0.521 | 0.313 | 0.871 |
| map 16M | N2 | 2.419 (3.61 G) | 0.870 (3.59 G) | 0.639 | 2.174 |
| insert 16M | Zen 5 | 1.142 | 1.004 | 0.811 | 1.872 |
| insert 16M | Intel 8573C | 1.821 | 1.592 | 1.029 | 3.685 |
| insert 16M | N2 | 1.732 (3.17 G) | 1.453 (2.83 G) | 1.027 | 4.127 |
| strmap 100K | N2 | 0.454 | 0.206 | 0.552 | 0.429 |
| strmap 1M | Intel 8573C | 0.340 | 0.336 | 1.048 | 0.683 |
| tree 10M | Intel 8573C | 0.983 | 0.989 | 3.930 | 4.494 |
| chain 16M | Intel 8573C | 0.272 | 0.257 | 0.801 (Rust) | |
| count 1K | Intel 8573C | 0.018 | 0.023 | | |
| count 100K | N2 | 0.064 (0.65 G) | 0.070 (0.69 G) | | |

(N2's origin/main map 16M at 2.4 s repeated in every run; its M1 thresholds fetch the 16M inserts and
lookups as the branch's do, so the difference is elsewhere, not understood.) The two count rows were
this round's finding: with every insert fetched for, counting into 1,000 groups was 28% slower on
Intel and into 100,000 groups 9% slower on N2. Now the one copy still skips tables under 256 KB and
keeps the 1,024-key sampler (131,072 keys) that sends few-group counting to the plain copy. Measured
again after that change: count 1K / 100K against origin/main 0.010 / 0.019 s both (Zen 5), 0.029 /
0.038 against 0.026 / 0.039 (Zen 3), 0.017 / 0.071 against 0.017 / 0.073 (N2); insert 16M 1.391 to
1.222 s (Zen 5), 2.004 to 1.726 (Zen 3), 1.758 to 1.388 (N2, 3.17 G to 2.83 G instructions); inserts
from 16,000 to 4M keys auto within 3% of forced on, 1.03-1.18x over M1's thresholds, on all three.

On the M1 Max (load 12-21) the branch matches origin/main on every case within noise, with the same
or fewer instructions:

| | origin/main | branch | Rust | Go |
|---|---|---|---|---|
| map 16M | 0.162 s, 5.28 G | 0.159 s, 5.17 G | 0.238 s, 3.32 G | 0.795 s, 11.98 G |
| insert 16M | 0.506 s, 3.93 G | 0.509 s, 3.93 G | 0.548 s, 2.70 G | 2.342 s, 9.79 G |
| gather 16M | 0.055 s, 0.65 G | 0.056 s, 0.65 G | 0.069 s, 0.67 G | 0.060 s, 1.89 G |
| strmap 1M | 0.259 s, 5.81 G | 0.254 s, 5.81 G | 0.617 s, 13.57 G | 0.590 s, 14.41 G |
| strmap 100K | 0.236 s, 4.62 G | 0.236 s, 4.62 G | 0.284 s | 0.318 s |
| tree 10M | 0.690 s, 5.07 G | 0.693 s, 5.06 G | 3.621 s | 3.866 s |
| tree 200K | 1.052 s, 4.21 G | 1.046 s, 4.17 G | 1.347 s | 1.791 s |
| ins_small (1,000 groups) | 0.015 s, 0.79 G | 0.015 s, 0.79 G | | |


## Cost

The caches are read once per process, on the first loop that asks: sysctlbyname on macOS (two
calls), a few small files in /sys on Linux (each `index*/level` and `size` of cpu0). One thread reads;
any other that asks meanwhile waits for it (a compare-and-swap on vu_tune_state); until then the
values are M1's. A loop's setup reads a threshold with one acquire load and a branch; the insert loops'
per-pass size test reads a local set before the loop (with the global read on every pass, ins_small.vu
took 1.4% more instructions; with the local, 1% fewer than origin/main, the same time).
