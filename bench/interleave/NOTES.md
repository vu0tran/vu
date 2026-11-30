# Interleaving independent lookups (branch idea-interleave)

A loop whose passes each make an independent lookup that misses the cache (`for k in keys: s +=
m[k]`, a tree search per item) can keep several of them in flight. Database papers (AMAC, coroutine
interleaving) report 2-5x on hash probes and tree searches. This folder measures it by hand, and the
compiler now does both halves: it prefetches the lookups of big Int-key maps a list's keys ahead
(each_prefetch), and runs a loop's searches down a tree 16 at a time (tree_loop). Round 2 also made
building a big Int-key map 1.7 times as fast (its rebuilds read the old table in order). Branch
idea-batch-insert fetches inserts ahead too (ins_prefetch: big Int maps built 1.32x faster, now
faster than Rust's) and a Str-key map's lookups from a list of keys (each_str_prefetch).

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

Whole programs (bench/design/pf_map.vu with its Rust twin, 8 x 16M lookups), round 1: Vu 2.95 s,
11.4 G instructions; Rust 2.66 s, 7.1 G: the lookups were faster, the 16M inserts that build the
map about twice Rust's time. After round 2's rebuild change: Vu 1.87-1.96 s, Rust 2.31 s (below).

## What the compiler does now

### Maps: each_prefetch (c4_stmt.vu), vu_mpf (rt/map_ic.c, map_io.c)

`for k in xs:` over a list of Ints (each_as_range, so the list can't change in the body) whose body
looks k itself up in a map variable m with Int keys (`m[k]`, `k in m`, `m.get(k, d)`), where the body
names m nowhere else (no assignment to it or its elements, no method but get, no `&m`, not passed or
moved), and the loop isn't inside another loop of its function: before the loop, `vu_mpf_big(&m)`
(table at least `VU_PF_BYTES`, 8 MB) picks one of two copies. The prefetching one runs, after `let k
= xs[i]`, `vu_mpf(&m, xs.data, i + 16, xs.len)`. At most two maps per loop. `vu check --checks`
notes "lookups in m fetched 16 keys ahead".

Why it is safe for any such body, breaks and other effects included: the loop runs as before, in
order, with the same lookups. `vu_mpf` reads only m's header (a live local) and issues prefetches,
which never fault. So the conditions on the body are about usefulness, not correctness.

Round 2 removed the cost to small maps' loops. Round 1's version was 9-10% slower on cache-resident
maps in the tightest loop, though the prefetch didn't run there: the second copy of the loop cost
the plain one registers and its inlining. Three causes, found in the assembly, three fixes:
- clang read the map's fields once, above the `if`, for both copies, so they were live through the
  plain copy (it then rebuilt constants and reloaded spills on every pass): the prefetching copy now
  reaches the map through a pointer laundered by an empty asm (`__asm__("" : "+r"(p))`), and
  `vu_mpf` reads every field unconditionally so that copy still reads them once before its loop;
- with two callers, clang stopped inlining `vu_mfindv` (20 instructions a lookup): the prefetching
  copy calls twins of the lookups (`vu_mfindvp_`, `vu_mgetp_`, ...), so the originals keep one caller;
- inside another loop, both copies' values are live across the outer loop whatever is done: such
  loops are not transformed (put the loop in a function of its own; the benchmarks now do).

Measured after (medians of 5, origin/main's compiler against this branch's, instructions of the
whole run):

| program | origin/main | this branch |
|---|---|---|
| flat.vu, 20,000 keys (20M lookups) | 0.045 s, 1.011 G | 0.046 s, 1.052 G |
| flat.vu, 100,000 keys | 0.062 s, 1.041 G | 0.062 s, 1.080 G |
| flat.vu, 300,000 keys (8 MB: prefetching) | 0.079 s | 0.065 s |
| flat.vu, 1,000,000 keys | 0.164 s | 0.100 s |
| small.vu (loop inside a loop: not transformed), 20,000 to 1M keys | | same C, same times |
| bench/lib intmap 2000000 | 0.054 s, 0.291 G | 0.054 s, 0.291 G (before the rebuild change); 0.058 s, 0.297 G after |
| bench/lib idmap 2000000 | 0.034 s, 0.356 G | 0.035 s, 0.356 G |

What's left in the plain copy: 2 instructions a lookup (a constant rebuilt in the loop, from register
allocation), with no change in time. intmap's +2% instructions come from the rebuild change (two
passes), its time the same.

### Trees: tree_loop (c4_stmt.vu)

The search: a function `f(t: T?, ...) -> R`, with R and the other parameters plain numbers or Bools,
whose body is `if n = t:` over one statement, a return or an if/elif/else chain whose every branch
returns either a value or `f(n.child, the same other parameters)`, and then `return value` (or an
`else: return value`) for an empty tree. Conditions and values may read n's fields, the other
parameters and literals, with arithmetic, comparisons and and/or/not: no calls, so the search is
pure. That is the form a Vu search takes (bench/mem/bst.vu's `has`), as Vu has no way to walk a tree
by reference in a `while` loop. The loop: `for k in xs:` whose body is `acc += f(root, ...)` (R Int)
or `if f(root, ...): acc += c` (R Bool, c a literal), acc an Int variable, root a variable, the other
arguments k, other variables or literals. The body changes nothing but acc, so the tree can't change.

The C: 16 slots (a node pointer and a key each). A turn advances one slot one hop: the chain's
conditions on the slot's node, then either the child, prefetched, or the result into acc and the
next element into the slot. It runs as a tried copy (as s_range's are): its checks and acc's adds
record failures in a flag (vu_vf_*); when one is set, acc is put back and the plain loop runs from
the start, so a panic comes from the same pass with the same message. The adds commute, so without a
failure the result is the plain loop's.

Small trees: interleaving costs a cache-resident tree's loop (1,000 nodes: 1.8 times slower; 30,000:
1.23). So the first 64 searches (interleaved) count their hops, and when they took fewer than 23
each the plain loop does the rest (from the 65th pass). For a random BST that's about 250,000 nodes;
a balanced tree needs about 8M. Measured on M1 (bst.vu, N nodes, 4M lookups):

| nodes | origin/main | this branch |
|---|---|---|
| 1,000 | 0.139 s, 0.459 G | 0.138 s, 0.459 G |
| 30,000 | 0.305 s | 0.301 s |
| 100,000 | 0.383 s | 0.381 s |
| 300,000 | 0.469 s | 0.467 s (interleaved) |
| 600,000 | 0.616 s | 0.492 s |
| 1,000,000 | 0.831 s | 0.498 s |

The 10M-node tree (bst.vu against bst_tree_rs.rs: the same keys, the same tree, Box nodes in Rust,
the same recursive search, which both compilers turn into a loop), 2M lookups, medians of 5:

| | lookup loop | whole run |
|---|---|---|
| origin/main | 1.241 s | 1.51 s, 2.75 G |
| this branch | 0.388 s (3.20x) | 0.67 s, 3.50 G |
| Rust | 1.394 s | 1.90 s, 6.03 G |

So 3.6x Rust's lookup loop (2.8x its whole run). The hand-written C on bst.c's tree got 4.7x at G=16:
the compiler's loop keeps the slots in arrays and tests a flag for each, and its tree is laid out
children before parent (Node(k, l, r)), which keeps more of the top levels together than bst.c's
insertion order, so the plain loop is faster there too.

Not done: lists of structs, keys computed from the element, a search that returns a field of a
struct or a Str, results pushed to a list in order (the design: results into a list sized once, by
pass), iterative searches (Vu can't write them), more than one statement in the body, G other than
16 (not tuned).

### Building big maps: vu_mrehash (rt/map_ic.c, map_io.c)

ins.vu (16M inserts of random keys, the setup of mp.vu and pf_map.vu) took 1.11 s against Rust's
0.50 s (std HashMap, the same one-multiply hasher). Timed inside, 0.49 s of the 1.11 was rebuilding
the table as it grew: in insertion order, so both the old and the new table were read at random,
four cache misses an entry. Now the old table is read in bucket order; as a bucket is the top bits
of the hash's product, each entry lands near twice its old place in the new table, so it's written
nearly in order too. The moved entry keeps its new bucket in its first 4 bytes, and the new order
list is the old one with each bucket replaced by that (one read an entry, prefetched 16 ahead; with
no removed entries the control bytes aren't read). No memory is added. Result (medians of 5):

| | inserts | whole run, max RSS |
|---|---|---|
| origin/main | 1.159 s | 1.20 s, 3.57 G, 1.257 GB |
| this branch | 0.675 s (1.72x) | 0.73 s, 3.97 G, 1.255 GB |
| Rust | 0.509 s | 0.55 s, 2.81 G, 1.147 GB |

(A first try, prefetching in insertion order, gave 0.80 s; prefetch distances from 16 to 128 made no
difference, so it was the access pattern, not latency.) The rest of the gap is the inserts themselves
(0.31 s of Vu's time outside rebuilds: three calls deep, an order list, the dense-layout checks).

pf_map (8 x 16M lookups, whole program) after both changes: Vu 1.87-1.96 s, 11.65 G; Rust 2.31 s,
7.1 G; origin/main 3.19 s. mp.vu with REPS=3: Vu 1.16 s, Rust 1.20 s.

## Round 3: chase_loop, any independent pure chase (branch idea-interleave3)

tree_loop became a special case of `chase_loop` (c4_stmt.vu, the comment above `CHASE_G_LINK` has the
rules). The function may be:
- recursive, as tree_loop's was, but over any parameters (the arguments of the recursive call are the
  new state, links followed by place, numbers by value, lists passed down unchanged);
- iterative: `var` locals, one `while cond:` whose body only assigns them (with ifs), then `return
  value`; Vu can't walk a tree by reference in a while, but it can walk `next[i]` or `parent[x]`.
Conditions, values and new states may read parameters, locals, fields, list elements and literals,
with arithmetic, comparisons, and/or/not and struct constructors; results may be numbers, Bools,
Strs or structs.

The loop: any range loop (for-in over a list becomes one) whose body calls such a function once,
unconditionally, with arguments made of the counter, the body's earlier lets of such values, and
variables the body never changes (assigned, `&`, a method called on). The body runs as written, pass
by pass, in order; only the calls run early and out of order, each result kept in a ring of 128
until its pass (`g.call_subst` makes the call read the ring). So pushes, several statements, Str and
struct results all work, and a panic in the body comes from the same pass. Calls fail the tried way
(each slot its own flag): no pass after a failed one starts, the passes before it finish and their
bodies run, and the plain loop goes on from the failed pass, which stops there with the usual message.
Results ready for passes after a failure are freed.

Guards: a chase over lists is interleaved only when its lists take 8 MB or more; a chase over links,
when its first 64 calls took 23 links or more each. Slots: 32 for links, 64 for lists. Each slot's
first read is prefetched when it starts (that alone took the list walk from 0.237 to 0.136 s), and
after each link the next node (links) or the element `list[state]` (lists).

Measured, M1 Max, but under heavy load from other sessions (load 7-12 during these runs: absolute
times are inflated and noisier than round 2's, ratios between the alternating runs hold). Medians of
5, identical output, instructions of the whole run.

bst.vu (10M nodes, 2M lookups counted, then 2M results pushed to a list with a second statement):

| | both loops | whole run | instructions |
|---|---|---|---|
| before interleaving (67d86cc6) | 3.885 s | 4.39 s | 3.50 G |
| round 2 (02414397: the count loop at 16) | 2.483 s | 3.03 s | 4.24 G |
| round 3 | 0.768 s (5.1x, 3.2x round 2) | 1.17 s | 5.13 G |
| Rust (bst_tree_rs.rs) | 4.252 s | 5.21 s | 6.52 G |

chain.vu (16M-slot lists, 2M calls each: walk 8 links of a random cycle, find a union-find root):

| | both loops | whole run | instructions |
|---|---|---|---|
| before interleaving | 0.853 s | 1.09 s | 1.22 G |
| round 2 | 0.867 s | 1.07 s | 1.22 G |
| round 3 | 0.151 s (5.6x) | 0.36 s | 2.25 G |
| Rust (chain_rs.rs) | 0.842 s | 1.04 s | 1.29 G |

Small inputs (the guards), before interleaving against round 3:

| | before | round 3 |
|---|---|---|
| tree 1,000 nodes, 4M lookups | 0.286 s, 0.942 G | 0.281 s, 0.950 G |
| tree 30,000 | 0.674 s | 0.680 s |
| tree 100,000 | 0.878 s | 0.859 s |
| tree 300,000 (interleaved) | 1.225 s | 1.071 s |
| chain 1,000 slots | 0.034 s, 0.226 G | 0.034 s, 0.226 G |
| chain 100,000 | 0.068 s | 0.067 s |
| chain 1,000,000 (8 MB: plain) | 0.116 s | 0.113 s |
| chain 2,000,000 (interleaved) | 0.214 s | 0.099 s |

Slots (gsweep.sh: the emitted C edited, 5 runs each, medians):

| slots | chain (walk + find) | bst (count + push) |
|---|---|---|
| 8 | 0.551 s | 1.321 s |
| 16 | 0.346 s | 0.899 s |
| 32 | 0.217 s | 0.712 s |
| 64 | 0.158 s | 0.687 s |

64 is best for both here (for the tree within noise of 32; an earlier, quieter single run had 32
ahead, 0.324 against 0.348 s), so links keep 32 and lists take 64. The best number depends on how
many misses a core keeps in flight; not measured on x86.

Still not handled: a call under a condition or `and`/`or`, two calls in one body, a body with break,
continue, return or `?`; arguments that call functions; searches returning a list, or a field holding
one (Vu won't move it out of a node, and copying is the caller's to write); straight-line chains
(`t3[t2[t1[k]]]` written without a loop: it has one link a stage and no state machine is made for it;
written as a while over levels it is handled); chases whose lists are fields of a struct the body
changes in any way (conservative: any method call on a variable counts as a change); par loops.

### Inserts fetched ahead: ins_prefetch (c4_stmt.vu), vu_mpfw (rt/map_ic.c, map_io.c) (branch idea-batch-insert)

A loop that inserts into or updates a big Int-key map (`m[k] = v`, `m[k] += x`, `m[k] = m.get(k, d) +
x`) waits on each insert's misses (the probe's control bytes, the bucket it writes) one at a time. The
idea was batches: hash a group of keys, prefetch, insert in order. What the compiler does is the rolling
form, as for lookups, which measured better than groups there and has no hash to go stale when the
table is rebuilt mid-group: when the key is computed from what the loop steps itself (its counter, a
list's elements, Int variables the body's top level updates by arithmetic, `x = x *% a +% c`), a copy
of that computation runs 16 passes ahead in variables of its own and starts fetching where that key's
insert will write. The inserts are the plain loop's, in its order, with its keys, so a rebuild between
a fetch and its insert, or a key repeated within 16 passes, only wastes a fetch; insertion order and
duplicates come out as in the plain loop by construction. The copy can't fail or fault: unsigned
arithmetic, masked shifts, `/` and `%` by 0 or -1 give a value (vu_pf_div), list reads past the
current length give 0 (vu_pf_at), no calls. Which loops (ipf_plan): range loops, and list loops (as
each_as_range's range form) of numbers; the insert may sit inside an if; not a loop inside another
loop, a `by` step, a key from a call, or a stepped variable changed inside an if or passed with `&`.
`vu check --checks` notes "inserts into m fetched 16 keys ahead".

The map grows as the loop runs, so the choice can't be made from its size before the loop as for
lookups. Two copies, chosen before the loop (vu_mpf_grow: the table is big, or the passes could make
it so); in the fetching copy each pass first tests the table's size (vu_mpf_on: hashed, at least
VU_PF_BYTES) and does nothing more while it's small. Small maps, measured on ins_small.vu (10M passes
into G groups):
- the first version cost a cache-resident map's loop 15-23%: the second copy made clang stop inlining
  vu_mset in both copies (a call per insert). The fetching copy now calls twins of the inserts
  (vu_msetp_, vu_mslotp_ ..., as round 1 did for lookups);
- the copy of a stepped variable's computation ran on every pass: now its variables are copied from
  the real ones, and run 16 passes ahead, only when the table is first found big;
- a list loop into a few groups still paid the size test: the plain copy is taken when 1,024 of the
  loop's keys spread over its passes repeat enough (vu_pf_smp: about n^2/2G repeats for G keys), or
  span under 4 times the passes (they will make the map dense);
- dense layouts aren't fetched for: random inserts into 1M dense keys were 1.25x faster from a list
  but 1.2x slower from a stepped variable (one miss at an address the key gives, which the core already
  overlaps).

Building big maps got three runtime changes (vu_mrehash, measured on ins.vu with the rebuilds timed):
- the new buckets kept for the order list's rebuild now go in a compact array over the start of the
  old table (4 bytes a bucket at 4b, inside an entry already read) instead of in each old entry: the
  order list's random reads hit a quarter of the memory, 0.135 s to 0.06 at the last rebuild; fetched
  64 ahead instead of 16, 0.07 to 0.05;
- the order list is rewritten in place (it kept its capacity anyway), so the rebuild allocates no
  second one: max RSS 1255 MB to 1142 (Rust: 1147);
- the mirror control byte is stored only for the first 8 buckets (for the others it was the same byte
  again), 8% of the bucket-order pass; and a new key in a table with room takes a short path in
  vu_mputx (20 fewer instructions an insert, the same time).
Tried and dropped: two or four streams through the old table at once (the compact array over it needs
the buckets in order), prefetching the old and new tables (no change: both are read in order), a probe
that skips the control bytes above the highest bucket written (it almost never applies), a bitmap of
the new table's buckets for the probe (slower). The bucket-order pass is about Rust's whole resize
(0.10 s against 0.116 for the last one); what's left is the dependence of each probe on the bytes the
one before wrote.

Results (M1 Max, load 6-8 from other sessions, medians of 5 alternating runs, identical output,
instructions of the whole run):

| program | origin/main | this branch | Rust |
|---|---|---|---|
| ins.vu, 16M random Int inserts (insert loop) | 0.661 s | **0.500 s** (1.32x) | 0.520 s |
| ins.vu, whole run, instructions, max RSS | 0.69 s, 3.95 G, 1255 MB | 0.52 s, 4.03 G, 1142 MB | 0.56 s, 2.80 G, 1147 MB |
| ins_str.vu, 4M Str counts, 2M keys (loop) | 0.183 s | **0.144 s** (1.27x) | 0.299 s (FxHash) |
| ins_str.vu, whole run | 0.42 s, 3.75 G | 0.33 s, 4.16 G | 0.68 s, 6.84 G |
| bench/design/pf_map (whole run) | 1.86 s, 11.6 G, 1354 MB | 1.71 s, 11.9 G, 1242 MB | 2.21 s, 7.1 G |
| mp.vu (whole run) | 0.86 s | 0.68 s | |
| ins_small.vu G=1000 / 100,000 / 1M | 0.012 / 0.017 / 0.053 s | 0.012 / 0.018 / 0.056 s | |
| ins_small.vu instructions | 0.70 / 0.72 / 0.91 G | 0.79 / 0.80 / 0.97 G | |
| flat.vu (20,000 keys) | 0.052 s, 1.06 G | 0.053 s, 1.12 G | |
| bench/lib intmap / idmap 2000000 | 0.300 / 0.357 G | 0.300 / 0.362 G | |
| bench/lib wordfreq / knucleotide | 0.32 / 2.32 s | 0.33 / 2.29 s | |

ins.vu went from 1.27 times Rust's time to 0.96. ins_small's extra instructions are the size test on
each pass (about 4 a pass) and the sample; its times are the same within the noise. Earlier runs of
ins.vu in the same session gave 0.501 / 0.531 (Rust) and 0.508 / 0.533.

### Str keys: each_str_prefetch (c4_stmt.vu), vu_mpfs (rt/map_sc.c, map_so.c)

`for w in words:` over a list of Str whose body looks w up in or inserts it into a Str-key map (`m[w]`,
`m.get(w, d)`, `w in m`) starts fetching the index slot of the key 32 elements on (vu_mpfs), once the
map's index and entries take 8 MB. One copy of the loop (the call doesn't change inlining there). A
Str map's lookup reads the slot, then the entry, then the key's bytes; only the slot's address comes
from the key alone. By hand on ins_str.vu: the slot 32 ahead 0.223 to 0.160 s; also the entry 16 ahead
(reading the slot then), 0.188, so it isn't done.

Not done for std/data: sum_by and count_by with Int keys never build a big map (a dense array, one
small table, or parts of 4,096 rows that stay in the cache), so there is nothing to fetch. sum_by_str
and count_by_str key their map by a closure's result; a version that gathered 4,096 rows' keys into a
list and added them with a fetched loop (only past a sample of many keys) measured 1.2x on one run and
the same as origin/main on the next ones with 13% more instructions (group_str.vu, 4M rows, 1M names:
0.93 s either way; the time is in copying the names and sorting the keys), so std/data is unchanged.

Still not handled: keys computed by calls (count_by_str's closure, `m[hash(x)]`), Str keys in range
loops (`m[words[i]]`) and computed Str keys, struct lists and fields as keys, more than one map in a
loop's inserts (only the first insert's key is fetched), loops inside other loops, Linux (not
measured).

## Go (branch bench-go)

Go twins next to the Rust ones (`*_go.go`), written the way Go is usually written: `map[int]int` and
`map[string]int` (the built-in map and hash), `*Node` pointer trees, slices, `m[w]++`; no hand
prefetch. The same LCGs, so the same data: every row printed the same output as Vu's. Go 1.22.5
(`go build` defaults, GOGC unset, so 100; Go 1.22's maps are the bucket maps, not 1.24's Swiss
tables), against Vu from origin/main (ab424acb) and Rust 1.85. The searches in bst_go.go are `for`
loops down the tree (gc doesn't turn bst.vu's recursive form into a loop, and a Go programmer would
write the loop). M1 Max, load 8.5-14.5 from other sessions; medians of 5 alternating runs
(`python3 bench.py 5 GROUP`), instructions and max RSS of the whole run from `/usr/bin/time -l`.

| program | Vu loop | Rust loop | Go loop | Rust / Vu | Go / Vu | whole run Vu / Rust / Go | instructions Vu / Rust / Go | max RSS Vu / Rust / Go |
|---|---|---|---|---|---|---|---|---|
| bst.vu (10M nodes, both loops) | 0.731 s | 4.059 s | 3.738 s | 5.55 | 5.11 | 1.13 / 4.61 / 4.96 s | 5.15 / 6.54 / 13.72 G | 495 / 455 / 416 MB |
| chain.vu (walk + find) | 0.159 s | 0.837 s | 0.874 s | 5.26 | 5.50 | 0.36 / 1.04 / 1.13 s | 2.45 / 1.34 / 1.81 G | 383 / 383 / 386 MB |
| mp.vu, REPS=3 (48M Int lookups) | 0.508 s | 0.770 s | 2.460 s | 1.52 | 4.84 | 1.18 / 1.51 / 5.09 s | 7.31 / 4.52 / 16.36 G | 1184 / 1094 / 1701 MB |
| ins.vu (16M Int inserts) | 0.667 s | 0.794 s | 2.892 s | 1.19 | 4.34 | 0.71 / 0.85 / 3.05 s | 4.08 / 2.83 / 10.02 G | 1089 / 1096 / 1701 MB |
| ins_str.vu (4M Str counts) | 0.179 s | 0.416 s | 0.594 s | 2.32 | 3.32 | 0.41 / 0.91 / 1.10 s | 4.26 / 6.84 / 11.81 G | 402 / 528 / 477 MB |

(Rust: the one-multiply hasher for Int keys, FxHash for ins_str, as above.) Go's Int-key map is the
slow one here: 16M entries in Go 1.22's bucket map, lookups 3.2x Rust's and inserts 3.6x, with
GC on top (its instructions count every thread). Its pointer tree is a little faster than Rust's Box
tree (both plain loops); the chases match Rust's. Go's extra instructions are bounds checks, the
map's hashing (aeshash) and the collector.

Whole programs (bench/design, `sh run.sh NAME`: pf_map_go.go, tree_search_go.go and chain_go.go are
copies of mp_go.go with REPS 8, bst_go.go and chain_go.go; median wall time of 5 alternating runs).
These ran at load 28-43; a second pass at load 50-64 is in brackets:

| program | Vu | Rust | Go | Rust / Vu | Go / Vu | instructions Vu / Rust / Go | max RSS Vu / Rust / Go |
|---|---|---|---|---|---|---|---|
| pf_map (8 x 16M lookups) | 2.68 s [4.01] | 4.44 s [4.63] | 14.84 s [19.64] | 1.66 | 5.54 | 11.96 / 7.14 / 26.74 G | 1185 / 1096 / 1700 MB |
| tree_search | 1.32 s [1.35] | 8.37 s [6.66] | 6.81 s [8.70] | 6.34 | 5.16 | 5.10 / 6.53 / 13.73 G | 496 / 455 / 416 MB |
| chain | 0.40 s [0.66] | 1.26 s [2.77] | 1.29 s [2.52] | 3.15 | 3.23 | 2.43 / 1.30 / 1.79 G | 383 / 383 / 386 MB |

## Linux

Not measured: this branch has no access to the bench workflow's branch. To measure on the runners,
add `idea-interleave` to `bench/ci/targets` on speed-bench-ci: the design suite then builds
`bench/design/pf_map.vu` against `pf_map.rs`, `tree_search.vu` (bst.vu) against `tree_search.rs`
and `chain.vu` against `chain.rs` (copies of bench/interleave's)
(whole programs). For the hand-written C, add `("bst.c", ["10000000", "2000000"], ["amac"], "AMAC, 16
in flight")` to suite_proto's list with bst.c copied into bench/ci/proto (it takes `amac` as its third
argument for that).
