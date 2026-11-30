# Intent operations: say the result, let the library pick the algorithm

Status: a prototype (branch `idea-intent-ops`), `std/data.vu`. Measured on an Apple M1 Max shared
with other jobs (load average 4-6 during the runs), so instruction counts are the steadier number.

## The idea

A Rust program fixes its algorithm by what it writes: a `HashMap` loop is a hash table whatever the
keys look like. An operation that says what result it wants (the sum per key, the k largest) can
choose per call, from what it sees in the data: the number of rows, the keys' range, and a sample of
how often keys repeat. On ids (keys in a small range) the best grouping is an array indexed by key;
on a few keys, one hash table that stays in cache; on many scattered keys, a radix partition first
so each part's table stays in cache. For top-k with small k, a heap whose worst is on top costs one
comparison a row; for large k, a sampled threshold and a sort of what passes it.

## Step 1: the cheapest test (`bench/intent/`)

Every program makes the same 10M rows (key, val) with the same LCG, and prints the same output
(checked equal by `run.py`). MODE 0: 1,000 keys; 1: ~2M keys in 0..2M (ids); 2: the same 2M keys
spread over 44 bits. "op" is the program's instructions minus those of `gen` (the rows alone) in the
same language; walls are medians of 5 alternated runs.

| benchmark | Rust std (SipHash) | Rust FxHash | Vu as written today | best algorithm, C | best/Rust std | best/Rust Fx |
|---|---|---|---|---|---|---|
| group-sum, 1,000 keys | 0.84 G | 0.25 G | 0.46 G | 0.14 G (dense array) | 6.1x | 1.8x |
| group-sum, 2M ids | 1.35 G, 0.47 s | 0.52 G, 0.16 s | 0.70 G, 0.20 s | 0.16 G, 0.04 s (dense array) | 8.3x / 12x wall | 3.2x / 4.2x |
| group-sum, 2M scattered | 1.32 G, 0.47 s | 0.54 G, 0.18 s | 1.24 G, 0.44 s | 0.83 G, 0.10 s (partitioned hash) | 1.6x / 4.5x wall | 0.65x / 1.7x wall |
| count distinct, 1,000 keys | 0.82 G | 0.27 G | 0.41 G | 0.14 G (bitmap) | 5.8x | 1.9x |
| count distinct, 2M ids | 1.23 G, 0.43 s | 0.49 G, 0.12 s | 0.61 G, 0.10 s | 0.14 G, 0.02 s (bitmap) | 8.7x / 22x | 3.5x / 6x |
| count distinct, 2M scattered | 1.24 G, 0.44 s | 0.50 G, 0.14 s | 1.11 G, 0.31 s | 0.40 G, 0.05 s (partitioned) | 3.1x / 9.6x | 1.2x / 3.0x |
| join 1M x 10M, ids | 1.06 G, 0.37 s | 0.39 G, 0.12 s | 0.30 G, 0.08 s | 0.13 G, 0.04 s (array) | 7.9x / 8.4x | 2.9x / 2.7x |
| join 1M x 10M, scattered | 1.07 G, 0.36 s | 0.40 G, 0.13 s | 0.81 G, 0.25 s | 0.40 G, 0.09-0.11 s (hash + filter + prefetch) | 2.7x / 3.4x | 1.0x / 1.2-1.5x |
| top-100 of 10M | sort: 2.37 G, 0.21 s; BinaryHeap: 0.07 G, 0.008 s; select_nth: 0.17 G | | sort: 1.64 G, 0.29 s | 0.11 G, 0.009 s (threshold heap) | 22x vs sort; **0.6-1x vs BinaryHeap** | |

So the best algorithm is 2x or better over idiomatic (SipHash) Rust everywhere except top-k against a
Rust programmer who already uses `BinaryHeap` (no gain: that is the best algorithm), and it is 2x or
better over FxHash Rust only where the keys are dense or few (array, bitmap), plus wall time on
scattered distinct keys. On scattered keys with ~5 rows a group, FxHash's one big table is as fast as
partitioning in instructions and within 1.2-1.7x in wall time: the 2-3x target is not met there.

## Step 2: the API

`import data` (std, so no compiler change; closure specialization inlines the key and value functions).

```
let g = data.sum_by(rows, fn(r) => r.store, fn(r) => r.amount)   # data.Groups[Int]
let c = data.count_by(rows, fn(r) => r.store)
let n = data.count_distinct(rows, fn(r) => r.user)
let top = data.top_k(rows, 10, fn(r) => r.score)                 # [Int]: row indices, best first
let low = data.bottom_k(rows, 10, fn(r) => r.score)
let w = data.sum_by_str(rows, fn(r) => r.name, fn(r) => r.n)    # Str keys; count_by_str, count_distinct_str
g.get(7, 0); g.to_map()                                           # get_str / to_map_str for Str keys
```

Semantics, the same whichever algorithm runs:
- **Order.** A `Groups` holds `keys` (each key once, increasing; Str keys in byte order) and `vals`
  (`vals[i]` belongs to `keys[i]`). Key order rather than first-appearance order: the dense array and
  the range-partitioned path produce it for free, first-appearance order would cost a sort of the
  groups on every path, and it is deterministic and independent of the input's order.
- **Not a map.** Building a hashed Vu map of 2M scattered keys costs ~104 ms (measured), more than
  grouping the 10M rows; two sorted lists cost nothing, support binary-search `get`, and `to_map()`
  builds a map in key order when one is wanted (for dense keys that's Vu's values-only dense map).
- **Overflow.** A sum that overflows stops the program, as `+=` does (Rust's release build wraps).
- **top_k** returns indices (no copies of rows, any row type), largest key first; equal keys keep
  their row order (stable); k larger than n gives all rows; negative k stops the program.
- Key and value functions are called once per pass (2-4 times a row): they must be cheap and pure.
- Int keys get the algorithm choice; Str keys always hash and sort (std Vu can't branch on a type
  parameter, hence the `_str` names; as built-ins they would be one name).

How the algorithm is chosen (Int keys): one pass finds min and max. Range <= 2n: dense array (count
distinct: bitmap, range <= 8n). Else, n <= 4,096 or 1,024 sampled keys give a Chao estimate of
<= 32,768 groups: one hash table (Vu's map), keys sorted at the end. Else: partition by the top bits
of key - min into parts of ~4,096 rows (so parts come in key order), sum each in an open-addressing
table at most a quarter full that stays in L1/L2, sort the part's keys, append. top_k: heap while
k <= n/1000; otherwise a sampled threshold at the k-th best (rank + 3 sqrt(rank) + 16 in the sample),
the rows at least that good radix-sorted (stable), with a full sort as fallback when the guess lets
fewer than k through.

## Step 3: what was built, and its numbers

`sum_by`/`count_by`, `count_distinct` and `top_k`/`bottom_k`, in Vu (`std/data.vu`, ~420 lines).
Op instructions and wall, same runs as the table above:

| | Vu as written | `data.*` | Rust std | Rust Fx | C best | data vs Rust std | data vs Rust Fx |
|---|---|---|---|---|---|---|---|
| group-sum, 1,000 keys | 0.46 G | 0.20 G | 0.84 G | 0.25 G | 0.14 G | 4.2x instr | 1.25x instr |
| group-sum, 2M ids | 0.70 G, 0.20 s | 0.28 G, 0.057 s | 1.35 G, 0.47 s | 0.52 G, 0.16 s | 0.16 G, 0.039 s | 4.9x / 8.3x wall | 1.9x / 2.9x wall |
| group-sum, 2M scattered | 1.24 G, 0.44 s | 1.29 G, 0.126 s | 1.32 G, 0.47 s | 0.54 G, 0.18 s | 0.83 G, 0.10 s | 1.0x / 3.7x wall | 0.42x / 1.4x wall |
| distinct, 1,000 keys | 0.41 G | 0.16 G | 0.82 G | 0.27 G | 0.14 G | 5.1x | 1.7x |
| distinct, 2M ids | 0.61 G, 0.10 s | 0.17 G, 0.015 s | 1.23 G, 0.43 s | 0.49 G, 0.12 s | 0.14 G, 0.019 s | 7.1x / 28x wall | 2.8x / 8x wall |
| distinct, 2M scattered | 1.11 G, 0.31 s | 0.63 G, 0.065 s | 1.24 G, 0.44 s | 0.50 G, 0.14 s | 0.40 G, 0.046 s | 2.0x / 6.8x wall | 0.8x / 2.1x wall |
| top-100 of 10M | 1.64 G (sort) | 0.08 G, 0.007 s | 2.37 G (sort) | | 0.11 G | 30x vs sort | ~1x vs BinaryHeap (0.07 G) |

(Wall times this small are within noise of each other; total program walls are in `run.py`'s output.)
`top_k` across k (10M random rows, timed inside the program with `os.clock`, not committed): k=100 7 ms, 10K 9 ms, 100K 15 ms
(the heap was 55 ms there), 625K 40 ms (heap 285 ms), all 10M 240-300 ms (a full stable radix sort).

**Join was measured and not kept.** A `data.join` returning index pairs, and a `data.lookup` (for each
right row the left row with its key, unique keys), were slower than the fused idiomatic loop: pairs
mode 1/2 0.156 s / 0.395 s against Vu's map loop 0.067 s / 0.200 s; lookup 0.089 s / 0.179 s against
FxHash Rust 0.112 s on scattered keys. Materializing 5M pairs (or 10M indices) and reading the left row
again afterwards costs what the better probe saved, and Vu code can't prefetch. A join that pays off
would need to be fused with its consumer (an aggregate over the pairs), and Vu closures can't
accumulate into captured variables, so that's a different API (or a compiler built-in).

## Caveats

- The scattered-key paths are the weak spot: Vu's `sum_by` is at parity with SipHash Rust in
  instructions there (faster in wall time, 3.7x, because the partitions stay in cache) and slower than
  FxHash Rust in instructions. The Vu version runs ~1.5x the C version's instructions (bounds and
  overflow checks, the second lookup after sorting a part's keys).
- `gen` is subtracted to get the op's cost; the join's 1M dimension rows aren't in `gen`.
- Rust's outputs are unordered; `data.*` also sorts its groups by key, a cost Rust doesn't pay.
- The dense limits (range <= 2n, bitmap <= 8n), the 32,768-group cut and 4,096-row parts were tuned
  on these benchmarks only, on one machine.
