# Interleaving independent lookups (branch idea-interleave)

A loop whose passes each make an independent lookup that misses the cache (`for k in keys: s +=
m[k]`, a tree search per item) can keep several of them in flight. Database papers (AMAC, coroutine
interleaving) report 2-5x on hash probes and tree searches. This folder measures it by hand, and the
compiler now does the cheap half of it: prefetching the lookups of big Int-key maps a list's keys
ahead. The tree half (a state machine for user search loops) is designed below and not built.

## What was measured

M1 Max, macOS, Apple clang (`-O3 -mcpu=native -fno-stack-protector`), rustc 1.x with `-C
opt-level=3 -C target-cpu=native`. The machine was shared with other agents (load 3-6); every
variant ran 5 times, round-robin, and the table gives the median of the timed loop (each program
times only its lookup loop, to stderr) and the median whole-run instructions (`/usr/bin/time -l`).
`bench.py` checks that every variant printed the same thing. Reproduce: `sh build.sh && python3
bench.py 5 bst && python3 bench.py 5 mp`.

### Workload 1: 10M-node random BST, 2M lookups (half hits)

`bst.c`: `Node{key, left, right}` (24 B, consecutive in insertion order, as box.c carves them), the
tree that inserting 10M LCG keys makes (mean depth about 46, each hop a miss), built as the
Cartesian tree of (key, insertion time), which is the same tree. The plain loop is one `find` per
key; AMAC keeps G searches in flight, each advanced one hop per turn with its next node prefetched,
a finished one replaced by the next key. Hits and the sum of the found nodes' ranks are
order-independent, so the reordering doesn't show.

| variant | loop (median s) | vs plain C | vs Rust | instructions (whole run) |
|---|---|---|---|---|
| plain C (what Vu emits for this loop) | 1.816 | 1.00 | 0.95 | 7.76 G |
| AMAC G=4 | 0.725 | 2.50 | 2.39 | 7.92 G |
| AMAC G=8 | 0.543 | 3.34 | 3.19 | 8.00 G |
| AMAC G=16 | 0.387 | **4.69** | **4.48** | 8.34 G |
| Rust (`bst_rs.rs`, Vec arena, usize links) | 1.732 | 1.05 | 1.00 | 6.88 G |

An earlier run (load 3.2) gave 1.62 / 0.65 / 0.52 / 0.37 / 1.51 s: the same ratios (4.4x at G=16).
About 18 ns a hop plain, 4 ns with 16 in flight. G=16 is the most measured, not the ceiling.

### Workload 2: a 16M-key `{Int: Int}` map, 48M random lookups (half hits)

`mp.vu` built by origin/main's compiler, then the lookup loop edited by `mk_map.py`: `pfD`
prefetches the probe start (control bytes and first bucket, `vu_mpf`) of the key D places ahead
and keeps the loop in order; `grpG` hashes and prefetches G keys, then looks the G up (in order).
`mp_vu` is `mp.vu` built by this branch's compiler (16 ahead, automatic).

| variant | loop (median s) | vs plain | vs Rust | instructions (whole run) |
|---|---|---|---|---|
| plain (origin/main's vuc) | 0.753 | 1.00 | 0.95 | 5.40 G |
| prefetch 4 ahead | 0.665 | 1.13 | 1.08 | 6.75 G |
| prefetch 8 ahead | 0.568 | 1.33 | 1.26 | 6.76 G |
| prefetch 16 ahead | 0.484 | 1.56 | 1.48 | 6.75 G |
| prefetch 32 ahead | 0.463 | 1.63 | 1.55 | 6.75 G |
| groups of 4 / 8 / 16 | 0.685 / 0.661 / 0.563 | 1.10 / 1.14 / 1.34 | | 6.0 G |
| **this branch's vuc** (16 ahead) | 0.482 | **1.56** | **1.49** | 6.74 G |
| Rust, std HashMap, one-multiply hasher | 0.718 | 1.05 | 1.00 | 4.72 G |
| Rust, std HashMap, default SipHash | 2.04 (3 runs) | | 0.35 | |

An earlier run (load 3.2) gave plain 0.80, 16 ahead 0.45 (1.78x), 32 ahead 0.445 (1.80x), Rust 0.66.
So 1.5-1.8x over the plain loop and about 1.5x over Rust with a fast hasher; against Rust's default
hasher it's 4x, but that is SipHash, not interleaving.

Why the map gains less than the tree: a probe is one or two misses whose addresses come from the
key alone, and the plain loop's passes are already independent, so the out-of-order core overlaps
a few of them by itself (17 ns a lookup plain, against about 100 ns for one miss). A tree search is
46 dependent misses, which no reorder window can see past, so only software interleaving overlaps
them. Rolling prefetch beat groups for maps: it keeps the same number in flight all the time.

Whole programs (bench/design/pf_map.vu with its Rust twin, 8 x 16M lookups): Vu 2.95 s, 11.4 G
instructions; Rust 2.66 s, 7.1 G. Vu's lookup loop is faster (1.21 s against 1.82 s), but its 16M
inserts and list building take about 1.7 s against Rust's 0.8 s: a separate gap, not looked at here.

### The cost where it can't help (small.vu)

A map looked up from a list of its own keys, 200 x 100,000 lookups (`if k in m: s += m[k]`), medians
of 5, origin/main's compiler against this branch's:

| map keys (table bytes) | origin/main | this branch | |
|---|---|---|---|
| 20,000 (512 KB) | 0.045 s, 0.66 G | 0.049 s, 0.81 G | small table: plain copy, +9% time |
| 100,000 (2 MB) | 0.061 s, 0.69 G | 0.067 s, 0.84 G | plain copy, +10% |
| 300,000 (8 MB) | 0.079 s, 0.71 G | 0.063 s, 1.31 G | prefetching copy, 1.25x |
| 1,000,000 (32 MB) | 0.159 s, 0.87 G | 0.089 s, 1.47 G | prefetching copy, 1.8x |

The small-map loss is not the prefetch (that copy doesn't run): the extra copy of the loop changes
clang's register allocation for the whole function, and the plain copy then rematerializes the hash
constant on every pass (7 more instructions a lookup; seen in the assembly). Two other shapes were
worse: one copy with the size test on every pass cost 15% (inline helper) and 75% (out-of-line
helper: the call, even untaken, made clang reload the map's fields every pass). This is the
tightest possible loop (2 ns a lookup); a body that does anything else hides it more. Not solved.

## What the compiler does now (each_prefetch, c4_stmt.vu)

`for k in xs:` over a list of Ints (each_as_range, so the list can't change in the body) whose body
looks k itself up in a map variable m with Int keys (`m[k]`, `k in m`, `m.get(k, d)`), where the body
names m nowhere else (no assignment to it or its elements, no method but get, no `&m`, not passed or
moved): before the loop, `vu_mpf_big(&m)` (table at least `VU_PF_BYTES`, 8 MB) picks one of two
copies; the prefetching one runs, after `let k = xs[i]`, `vu_mpf(&m, &xs[i + 16])` when i + 16 is in
range. At most two maps per loop. `vu check --checks` notes "lookups in m fetched 16 keys ahead".

Why it is safe for any such body, breaks and other effects included: the loop runs as before, in
order, with the same lookups. `vu_mpf` reads only m's header (a live local) and issues prefetches,
which never fault, even on a stale address. So the conditions on the body are about usefulness (a
map the body changes would be prefetched for nothing, and the task asked for no transformation
there), not correctness. Nested loops: the inner one is copied only once (inside the outer's
prefetching copy it uses a per-pass flag instead), so copies don't multiply.

Not done: keys computed from the element (`m[k + 1]`, `m[p.id]`), lists of structs, maps in struct
fields, Str keys (the hash reads the string: worth it only for long tables of short keys), range
loops (`for i in 0..n: m[i * 7]`), `par` loops.

## Design for the tree half (not built)

Which loops: `for x in xs:` (or a range) whose body is `acc OP= f(x, t)` / `if f(x, t): ...push`
where `f` is a user function that only reads `t` (a tree root, `Node?`), its result feeds only a
commutative accumulator (`+=` on Int with overflow checked, `|=`, `&=`, `max`, `min`, a count), or
an owned output list in order, and the body has no break, return, `?`, panics other than the
accumulator's own overflow, or other effects. f must be a loop that follows one pointer per pass
(`while c != nil: if k < c.key: c = c.left elif ...: return ...`) or a self tail-recursive function
the compiler turns into one (`return f(t.left, k)` in every recursive branch). `vu check --pure`
(round 39b) already says whether f is pure.

Generated C: a state per lookup, `struct { Node *cur; int64_t key; int64_t idx; }` (idx: the pass
it came from, for ordered output), G = 16 slots, round-robin. Each turn does one pass of f's loop
body for one slot, prefetches the new `cur`, and moves on; a slot whose loop ended applies the body's
use of the result (the accumulator update) and takes the next element. Ordered output: results go
into `out[idx]` of a list sized once (`xs.len` passes, so the push becomes a store, as push_fusable
already does), and holes are compacted after, or the body runs in pass order from a G-wide reorder
buffer. Overflow of `+=`: a 128-bit or checked partial sum per slot is not enough, since the plain
loop stops at the first overflowing pass in order; so the transformed loop sums with the overflow
check deferred (as tried copies do, vu_vf_add) and, if it overflowed, reruns plain from the start
(the "tried copy" machinery in versioned(), which already restores the assigned variables and
reruns). Same for a panic inside f: f's body in the slot is a tried copy whose checks set a flag.

Where it hooks in: in s_range/each_as_range, before versioned(): a recognizer like each_prefetch
that matches the body's one call to f, inlines f's loop as the state step (the body's variables
become slot fields), and emits the slot loop as a tried copy followed by the plain loop as its
fallback. The hand-written bst.c AMAC loop is the target C (4.7x here).

## Linux

Not measured: this branch has no access to the bench workflow's branch. To measure on the runners,
add `idea-interleave` to `bench/ci/targets` on speed-bench-ci: the design suite then builds
`bench/design/pf_map.vu` against `pf_map.rs` (whole programs; see the setup-cost caveat above). The
hand-written C has no slot there; `bench/ci/proto` would take `bst.c` as "the same program two
ways" (plain, `-DG=16`) if its runner builds `-D` variants.
