# Reordering lookups for locality (branch idea-reorder)

`unordered for` already tells the compiler that a sum's order doesn't matter beyond the unordered
loop's own fixed order (8 partials, a fixed tree: SPEC.md, "Unordered sums"). When the body is one
lookup into one sum (`s += m.get(xs[i], d)`, `s += m[xs[i]]`, `if xs[i] in m: s += c`), the passes
change nothing but the sum, so the lookups themselves may run in any order. A table far bigger than
the caches is read at random by the loop as written: a cache miss and a TLB miss for nearly every
probe. Partitioning the keys by the region of the table their probe starts in (a radix pass over
the top bits of the bucket) makes each part's probes land in one region that stays in cache.
Rust can't do this without the programmer rewriting the loop (and, for a Float sum, choosing an
order of their own).

## What was measured

M1 Max (10 cores, 48 MB system cache, 16 KB pages), macOS, Apple clang (`-O3 -mcpu=native
-fno-stack-protector`, plus Vu's own flags for the compiler's builds), rustc `-C opt-level=3 -C
target-cpu=native -C codegen-units=1`. The machine was shared with other sessions (load 3-13, given
with each table); every variant ran 5 times round-robin unless noted, and the tables give the
median of the timed loop (each program times its lookup loop, to stderr) and the median whole-run
instructions retired (`/usr/bin/time -l`). `bench.py` checks that every Vu variant printed the same
thing. Reproduce: `sh build.sh`, then `sh grid.sh`, `GROUP=rdf sh grid.sh`, `sh strategies.sh rd`,
`sh strategies.sh rdf`.

The programs: `rd.vu` builds a `{Int: Int}` map of N pseudo-random keys and sums `m.get(keys[i], 0)`
over Q keys (half in the map) in an unordered loop; `rd_for.vu` is the same loop as a plain `for k
in keys` (which origin/main fetches 16 lookups ahead, bench/interleave); `rdf.vu` has Float values
and a Float sum; `rd_rs.rs` and `rdf_rs.rs` are the Rust twins (std HashMap with a one-multiply
hasher like Vu's, `keys.iter().map(...).sum()`). A table's size: N keys take 2^k buckets of 16 bytes
at most 7/8 full, so 16M keys are 512 MB, 8M 256 MB, 4M 128 MB, 2M 64 MB, 500K 16 MB, 100K 4 MB.

### Step 1: by hand (proto.c, origin/main's C for rd.vu with the loop replaced)

16M keys (512 MB), 48M lookups, 3 runs each, load 4-11:

| variant | loop (median s) |
|---|---|
| origin/main's unordered loop (8 partials, no prefetch) | 0.909 |
| in order, the probe 16 keys ahead fetched (`pf`) | 0.596 |
| partitioned by the top 8 bits of the bucket (`p8`), 10, 12 bits | 0.451, 0.415, 0.422 |
| the same with the probes 16 ahead fetched (`q8`, `q10`, `q12`) | 0.406, 0.406, 0.482 |
| 6, 9, 11, 14 bits (`q6`, `q9`, `q11`, `p14`) | 0.453, 0.418, 0.430, 0.469 |

Where `q10`'s time goes (timed inside): counting 0.038 s, scatter 0.079, probes 0.309. The probes,
partitioned, cost 6.4 ns each, about what a lookup costs in a table that is all in cache (the
branch on hit or miss, half of them each way, is mispredicted half the time): partitioning finer
(up to 2^16 parts) took the probes only to 0.260 s while the scatter grew to 0.187. So the gain is
bounded by the work of the lookup itself, and the partition passes (2.4 ns a key) must cost less than
the misses they save.

Chunks (the keys partitioned CH at a time, which bounds the memory added): all 48M at once 0.440 s,
2M 0.495, 4M 0.465, 8M 0.464, 16M 0.421, against 0.620 in order (same run). The compiler takes half
the table's buckets at a time (16M here).

Other sizes, 3 runs (`main` is origin/main's unordered loop, `pf` in order fetched ahead):

| N, Q | main | pf | q8 | q10 | Rust |
|---|---|---|---|---|---|
| 16M (512 MB), 16M | 0.467 | 0.211 | 0.183 | 0.167 | 0.256 |
| 16M, 4M | 0.097 | 0.043 | 0.041 | 0.047 | 0.060 |
| 8M (256 MB), 24M | 0.396 | 0.256 | 0.216 | 0.209 | 0.279 |
| 8M, 8M | 0.187 | 0.091 | 0.084 | 0.087 | 0.136 |
| 4M (128 MB), 12M | 0.204 | 0.127 | 0.110 | 0.107 | 0.131 |
| 4M, 4M | 0.084 | 0.037 | 0.041 | 0.041 | 0.048 |
| 2M (64 MB), 6M | 0.084 | 0.051 | 0.052 | 0.055 | 0.054 |
| 500K (16 MB), 1.5M | 0.012 | 0.008 | 0.013 | 0.013 | 0.008 |
| 250K (8 MB), 750K | 0.005 | 0.003 | 0.007 | 0.007 | 0.003 |

These first runs said partitioning pays from 128 MB with at least half as many lookups as buckets.
The compiler's own code, measured again below in one binary, put the line at 512 MB.

**Gathers from a big list** (`gather.c`, `s += ys[ix[i]]`, Int): 64M elements (512 MB), 48M random
indexes: plain (8 partials) 0.268 s, fetched ahead 0.267, partitioned by the index's top 8 / 10 bits
0.238 / 0.240; 16M elements (128 MB), 16M indexes: 0.074, 0.074, 0.065, 0.059. A gather is one
independent load, which the out-of-order core already overlaps (5.6 ns each), so partitioning gains
only 1.1-1.25x, and less once a Float sum's terms must be put back in order. Not built.

## What the compiler does now

`ro_loop` (c4_stmt.vu) recognizes the unordered loop (after the parser's rewrite, it reads the
original body from the tail loop): one statement, `s += E` or `s -= E` with E `m.get(xs[i], d)` or
`m[xs[i]]`, or `if xs[i] in m: s += c`; s the loop's only sum, Int or Float; m a variable of type
`{Int: Int}` or `{Int: Float}`; xs an `[Int]` variable; d and c a literal or a variable; the bounds a
literal, a variable or `xs.len`. The loop as written is compiled first (so its errors are reported
as before), and its C becomes the `else` of:

    vu_rsum r; ok = false;
    if (0 <= lo <= hi <= xs.len) { init r; ok = vu_mro_M(&m, xs.data + lo, hi - lo, mode, ...) && vu_rsum_end(&r); }
    if (ok) s = r's result; else { the loop as written }

`vu_mro_*` (rt/map_ic.c, the Int-key, plain-value map template) picks a plan from the table's bytes
and the number of lookups: under 8 MB (`VU_PF_BYTES`, as each_prefetch) or under 64 lookups, no (the
loop runs as written); under 512 MB (`VU_RO_BYTES`), or fewer lookups than half the buckets, the
lookups in order with each probe's start fetched 16 ahead; otherwise partitioned by the top
log2(bytes) - 19 bits of the bucket (2^10 parts of 512 KB for a 512 MB table): a counting pass
(each key's part kept in 2 bytes), a scatter of the keys, then the probes part by part, fetched 16
ahead. Keys come in chunks of half the table's buckets (at least 2^20), so the memory added is
about 10 bytes a key of a chunk: about a third of a hashed table's bytes (5/8 of a values-only
dense map's, 8 bytes a bucket). A dense map's bucket is key -
base, so its parts are ranges of keys; keys outside its range go in a part of their own.

The sum (`vu_rsum` in rt/runtime.c) keeps the unordered loop's semantics exactly:
- **Float**: the terms go into the chunk's buffer in the order the lookups ran; then, in pass order,
  each pass's term is read back from its part's cursor (one read per term, from 2^10 streams that
  each advance in order) and added as the loop adds it: pass t into partial t mod 8 while t < n / 8
  * 8, the first partial starting at the sum and the others at -0.0, then
  `((p0 + p4) + (p2 + p6)) + ((p1 + p5) + (p3 + p7))` and the tail in order. The same IEEE operations
  in the same order: the same bits. A pass of `if k in m: s += c` whose key is missing adds -0.0
  (`s -= c`: +0.0), which leaves every value as it is, -0.0 and NaN included.
- **Int**: exact in any order, so the terms are added as they come (wrapping) along with the sum of
  their |values| (saturating). The loop as written can overflow only if some partial or step of the
  combining does, and each of those is a sum of some of the terms and maybe s: so if |s| + sum |term|
  fits in an Int, nothing overflows in any order and the sum is exact. Otherwise `vu_rsum_end` says
  no and the loop runs as written, from the start (the lookups changed nothing), and stops where it
  would.
- `m[k]` with a missing key: the lookups stop, and the loop as written runs and stops at that pass
  with its message. So does a range outside the list (the guard), and running out of memory.

The trap found on the way: the first version was 0.659 s and 10.98 G instructions on rd.vu's big
case, against the prototype's 0.505 s and 8.82 G. The stores into the term buffer (int64_t) could be
stores into the map's header fields (int64_t too) as far as clang knew, so it read the header again
after each one: 35 instructions a lookup. Copying the header into a local first fixed it (0.510 s,
9.27 G).

Choosing in the same binary (`strategies.sh`: rd.vu's C built as chosen, with partitioning off, and
with reordering off), 5 runs, load 5-8:

| N (table), Q | as written | in order, fetched ahead | partitioned | origin/main `for k in keys` |
|---|---|---|---|---|
| 16M (512 MB), 48M | 1.020 s, 6.99 G | 0.536 s, 7.67 G | **0.469 s**, 9.05 G | 0.514 s, 7.85 G |
| 8M (256 MB), 24M | 0.423 | **0.217** | 0.227, 4.51 G | 0.208 |
| 4M (128 MB), 12M | 0.175 | **0.095** | 0.112, 2.25 G | 0.088 |

So partitioning saved 12.5% at 512 MB and cost 5% and 18% at 256 and 128 MB, which set
`VU_RO_BYTES` at 512 MB (a table's size doubles, so there is no point between 256 and 512 to try).
For a Float sum (rdf.vu, 512 MB, 48M) putting the terms back in order costs what partitioning
saved: in order 0.555 s, partitioned 0.580 (8.60 G and 10.14 G instructions). It is partitioned
anyway by the same rule (the runs were 0.527-0.918 s, noisy); not tuned separately.

## Results: this branch against origin/main and Rust

Int sums (`grid.sh`), 5 runs, load 3-5. `main unordered`: the same rd.vu built by origin/main;
`main for`: rd_for.vu (the plain loop, fetched ahead) by origin/main; `branch`: rd.vu by this branch.

| N (table), Q | main unordered | main for | branch | Rust | branch vs main unordered | vs Rust |
|---|---|---|---|---|---|---|
| 16M (512 MB), 48M | 0.897 s, 7.02 G | 0.461 s, 7.85 G | 0.460 s, 9.01 G | 0.594 s, 5.03 G | 1.95x | 1.29x |
| 8M (256 MB), 24M | 0.387, 3.52 G | 0.202 | 0.221, 3.83 G | 0.258 | 1.75x | 1.17x |
| 4M (128 MB), 12M | 0.171, 1.77 G | 0.090 | 0.100, 1.94 G | 0.123 | 1.71x | 1.23x |
| 2M (64 MB), 6M | 0.070, 0.89 G | 0.039 | 0.040, 0.97 G | 0.054 | 1.75x | 1.35x |
| 500K (16 MB), 1.5M | 0.009, 0.23 G | 0.006 | 0.006, 0.25 G | 0.006 | 1.5x | 1.0x |
| 100K (4 MB), 20M (as written) | 0.164, 1.44 G | 0.147 | 0.165, 1.44 G | 0.180 | 1.0x | 1.09x |

Float sums (`GROUP=rdf grid.sh`), 5 runs, load 3-5; the two Vu builds print the same digits, Rust
(in order) differs in the last ones:

| N (table), Q | main unordered | branch | Rust | branch vs main | vs Rust |
|---|---|---|---|---|---|
| 16M (512 MB), 48M | 0.863 s, 7.31 G | 0.539 s, 10.13 G | 0.560 s, 5.04 G | 1.60x | 1.04x |
| 4M (128 MB), 12M | 0.166, 1.82 G | 0.106, 2.14 G | 0.107 | 1.57x | 1.0x |
| 500K (16 MB), 1.5M | 0.011 | 0.009 | 0.008 | 1.22x | 0.89x |
| 100K (4 MB), 20M (as written) | 0.166, 1.49 G | 0.164, 1.49 G | 0.177 | 1.0x | 1.08x |

What these say:
- Most of the gain over origin/main's unordered loop (1.5-1.95x) is having its lookups fetched ahead
  at all: origin/main fetches ahead only a plain `for k in keys` loop (each_prefetch), not an
  unordered loop over a range. Partitioning adds 12.5% at 512 MB (Int).
- Against origin/main's plain `for` loop, fetched ahead, the branch's unordered loop is the same at
  512 MB (partitioned) and 64 MB, and 5-10% slower at 128 and 256 MB (in order, fetched ahead, with
  fewer instructions: the difference was not found; prefetch distances of 8, 16 and 32 were tried,
  8 worse, 32 the same).
- Below 8 MB nothing changes: the same instructions as origin/main (1.44 G), the same time.

Memory: partitioned, about 10 bytes a key of a chunk of half the buckets: 160 MB for the 512 MB
table (peak footprint not measured separately).

## Not done

- Lookups of keys computed from the element (`m.get(xs[i] * 2, 0)`), keys from the range itself
  (`m.get(i, 0)`), more than one statement or one sum, a term that is more than the lookup
  (`s += m.get(k, 0) * w`), maps that are struct fields, Str keys.
- Gathers from a big list (`s += ys[ix[i]]`): measured by hand at 1.1-1.25x, not built.
- Trees: tree_loop interleaves searches for `for k in keys`; sorting an unordered loop's keys first
  would make consecutive searches share their paths' tops. Not tried.
- The Float sum's put-back pass makes partitioning no faster than fetching ahead in order at 512 MB.
- Linux and x86: not measured. The 512 MB line is the M1 Max's (48 MB system cache, a 3072-entry
  L2 TLB of 16 KB pages: 48 MB of reach); a machine with 4 KB pages and a smaller last-level cache
  likely gains earlier.
