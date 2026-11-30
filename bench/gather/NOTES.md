# Gather prefetch (branch idea-gather)

A loop that reads a list at an index it read from another list (`s += xs[idx[i]]`,
`items[ids[i]].price`, a graph's `for w in adj[frontier[i]]`) waits on a cache miss whose address
comes from the index's own load. The compiler now starts those misses ahead on its own (gpf_plan in
`compiler/c4_stmt.vu`, the VU_GPF macros and `vu_gpf_l3` in `compiler/rt/runtime.c`): every pass
prefetches what the pass D ahead will read, from the index list's element D ahead. Rust's compiler
doesn't insert software prefetches for indirect accesses (LLVM has no such pass on by default), and
neither does clang for C.

## What was measured

M1 Max, macOS, Apple clang 21 (Vu's flags: `-O3 -mcpu=native`), rustc 1.85 (`-C opt-level=3 -C
target-cpu=native -C codegen-units=1`). The machine was shared with other sessions (load 6-11).
Every variant ran 5 times, round-robin; the tables give the median time of the timed loop (each
program times only its loop, to stderr) and the median instructions retired of the whole run
(`/usr/bin/time -l`). `bench.py` checks that every variant printed the same thing (it did, every
row). `main` is origin/main's compiler (02414397, built from its seed); `rs` the Rust twin.
Reproduce: `sh build.sh && sh all.sh`.

The programs (the Rust twins are written the way Rust is usually written: iterators, `Vec<Vec<usize>>`,
checked indexing):

- g1.vu: `for j in idx: s +%= xs[j]`, 16M Ints (128 MB), 16M random indices.
- g1h.vu: the same with work on each value (two rounds of a 64-bit finalizer, about 12 instructions).
- g2.vu: `items[k].price` summed and `items[k].stock > t` counted through 8M random ids, a plain struct
  (the struct-of-arrays rewrite splits it: `items.price[k]`, 64 MB a field), 3 times.
- g2a.vu: the same over 4M structs kept whole (a Str field: 56 bytes an element, two fields read).
- g3.vu: breadth-first search, level by level, over a random graph of 4M vertices with 8 edges each
  (adjacency lists `[[Int]]`, seen flags `[false] * n`), from 3 vertices.

### Big lists

| program | main | this branch | Rust | vs main | vs Rust | instructions main / branch / Rust |
|---|---|---|---|---|---|---|
| g1 (sum) | 0.070 s | 0.068 s | 0.075 s | 1.03 | 1.10 | 0.58 / 0.68 / 0.69 G |
| g1h (work on each value) | 0.145 s | 0.067 s | 0.155 s | **2.16** | **2.31** | 0.70 / 0.79 / 0.81 G |
| g2 (struct of arrays, 2 loops) | 0.167 s | 0.130 s | 0.230 s | 1.28 | 1.77 | 1.03 / 1.32 / 0.94 G |
| g2a (structs whole, 2 loops) | 0.113 s | 0.096 s | 0.109 s | 1.18 | 1.14 | 0.61 / 0.82 / 0.56 G |
| g3 (BFS, 4M vertices, 8 edges) | 1.067 s | 0.370 s | 1.134 s | **2.88** | **3.06** | 3.86 / 4.11 / 7.45 G |
| g3, 16M vertices, 4 edges, 1 search | 0.991 s | 0.411 s | | **2.41** | | 10.18 / 11.14 G |

Where it helps and where it doesn't, on this core: the M1's reorder window is large (about 600
instructions), so a gather loop with a tiny body (g1: 6 instructions a pass) already has dozens of its
misses in flight, and prefetching adds 6 instructions a pass for 3%. As the body grows, the window
holds fewer passes: with 12 more instructions a pass (g1h) the plain loop is twice as slow and the
prefetch takes it back to g1's time. A C microbenchmark (the same gather, K rounds of a multiply-xor
on each value, 16M elements) showed the trend: K = 0: 1.0x; K = 4: 2.4x; K = 16: 5.1x; K = 64: 2.5x
(0.92 s to 0.18 s at K = 16). The adjacency-list search gains most: each vertex's inner list is two
dependent misses (its header in adj, then its elements), and the inner loop's branch on seen[w]
mispredicts, so no window sees the next vertex's misses: 2.9x.

Not measured on x86 or Linux (smaller windows there: the flat gathers should gain more). The
instructions go up 6-8 a pass for a flat gather (the index read ahead, a bounds test, the address,
the prefetch, and the flag's test).

### Against Go (branch bench-go)

g1_go.go (G1H=1: g1h), g2_go.go (G2A=1: g2a) and g3_go.go, as the Rust twins are: slices, range
loops, bounds-checked indexing, `[][]int` and `[]bool` for the search. The same data (every row's
output identical). Go 1.22.5, `go build` defaults (GOGC 100); Vu from origin/main (ab424acb); Rust
1.85. M1 Max, load 9-10; medians of 5 alternating runs (`VARIANTS=vu,rs,go python3 bench.py 5 PROG`),
instructions and max RSS of the whole run.

| program | Vu | Rust | Go | Rust / Vu | Go / Vu | instructions Vu / Rust / Go | max RSS Vu / Rust / Go |
|---|---|---|---|---|---|---|---|
| g1 (sum) | 0.074 s | 0.083 s | 0.072 s | 1.12 | 0.97 | 0.68 / 0.69 / 1.75 G | 248 / 381 / 574 MB |
| g1h (work on each value) | 0.070 s | 0.158 s | 0.157 s | 2.26 | 2.24 | 0.79 / 0.81 / 2.01 G | 248 / 381 / 650 MB |
| g2 (struct of arrays in Vu) | 0.166 s | 0.252 s | 0.263 s | 1.52 | 1.58 | 1.33 / 0.97 / 2.73 G | 444 / 414 / 1030 MB |
| g2a (structs whole) | 0.106 s | 0.122 s | 0.118 s | 1.15 | 1.11 | 0.82 / 0.57 / 7.03 G | 302 / 302 / 688 MB |
| g3 (BFS, 4M vertices) | 0.375 s | 1.160 s | 1.122 s | 3.09 | 2.99 | 4.12 / 7.47 / 12.50 G | 433 / 433 / 782 MB |

Go's loops run as fast as Rust's (and g1's, where nothing is fetched ahead and the core overlaps
the misses itself, ties Vu's: 0.072 against 0.074 s, within the runs' spread). Its whole runs take
2-12x the instructions: slices grown by append are copied and the old ones collected, and in g2a
the collector scans 4M structs holding a string (7.0 G). Max RSS is the heap growing to twice the
live data before each collection (GOGC=100).

### Small lists (in cache: the prefetch is off)

A flag set before the loop says whether the list read takes at least 4 MB (`VU_GPF_BYTES`; a list of
lists 256 KB, `VU_GPF_LBYTES`, counting 64 bytes for each inner list); only then do the passes
prefetch. Measured without the flag (prefetching always, mb.c): 15-20% slower on 10,000 to 250,000
Ints, the crossover between 250,000 (2 MB, 15% slower) and 500,000 (4 MB, 10% faster). The search
gains from about 3,000 vertices (it is two dependent misses a vertex even in L2), 15% at 3,000.

| program | main | this branch | instructions main / branch |
|---|---|---|---|
| g1, 100,000 Ints, 300 times | 0.019 s | 0.020 s | 0.225 / 0.225 G |
| g1h, 100,000 Ints, 100 times | 0.012 s | 0.013 s | 0.155 / 0.155 G |
| g2, 100,000 structs, 100 times | 0.013 s | 0.013 s | 0.183 / 0.173 G |
| g2a, 50,000 structs, 200 times | 0.014 s | 0.014 s | 0.208 / 0.208 G |
| g3, 1,000 vertices (88 KB: off), 6,000 searches | 0.084 s | 0.082 s | 0.661 / 0.667 G |
| g3, 10,000 vertices (on), 600 searches | 0.103 s | 0.084 s (1.23x) | 0.635 / 0.766 G |
| g3, 100,000 vertices, 60 searches | 0.211 s | 0.090 s (2.34x) | 0.673 / 0.804 G |

The flat loops' instructions don't change, so clang evidently moves the flag's test out of the loop
(loop unswitching: two copies), and the copy that runs is the old loop (not checked in the assembly). (The times are to the millisecond: g1h's
0.012 against 0.013 is rounding, with the same instructions.)

One cost was found and removed: with the third stage written inline (a loop over the inner list's
first elements, in the outer loop's body), the 1,000-vertex search was 18% slower with the prefetch
off (0.098 s against 0.083 s, the same instructions): clang laid out the outer loop around a second
inner loop. As a call to a function of its own (`vu_gpf_l3`, noinline), it costs nothing (0.082 s).

### The distance

Each pass prefetches for the pass D ahead. With fixed distances (`VU_CDEFS="VU_GPF_DFIX=D"`,
`tune.sh`), medians of 3:

| | D = 8 | 16 | 32 | 64 | 128 |
|---|---|---|---|---|---|
| g1h | 0.099 s | 0.080 | 0.064 | 0.060 | 0.059 |
| g2 | | 0.183 | 0.157 | 0.147 | 0.146 |

and the microbenchmark with a big body (K = 64) was flat from 16 to 256 (0.75-0.79 s; 1.90 s without).
So the compiler takes 64 for a small body and down to 32 as the body grows (4096 / cost, cost about
the body's nodes, an inner loop's counted 8 times). The list of lists' three stages (an inner list's
header at 3 D, its first elements at 2 D, and the zs[w] an inner loop reads at up to 8 of those at
D): for g3 (`VU_GPF_DLFIX`), D = 2: 0.519 s, 4: 0.401, 8: 0.374, 16: 0.394; the compiler takes 1536 /
cost (8 for g3's search), between 4 and 16.

The element's size: a prefetch fetches one line, so a struct element whose fields lie in two lines
gets a prefetch for each field read (up to 4 a loop). g2w.vu (128-byte elements, two fields 104
bytes apart) gained nothing at any distance from 16 to 128 (0.065-0.076 s against 0.076, noisy): the
core overlaps two independent misses of a tiny body by itself. So the distance doesn't depend on the
element's size.

The third stage (the seen reads of g3) gains nothing measurable on this machine: in the 4M-vertex
search seen is 4 MB (bytes on macOS) and stays in the 12 MB L2 (0.392 s without the stage, 0.409
with); at 16M vertices (16 MB), 0.631 s without and 0.608 s with (4%, within the noise). It is kept
for bigger flag lists and smaller caches, and costs nothing when off.

## What the compiler does

In a range loop with step 1 (an each loop over a list of numbers or plain structs becomes one,
each_as_range), the sites are reads `xs[e]` (also `xs[e].f`, and `for w in xs[e]:`) where:
- xs is a variable or a chain of struct fields from one (`g.adj`, the rewrite's `items.price`),
- e is `ys[i]` (i the counter, ys a [Int]), `ys[i].f` (an Int field of a list of structs), or a name
  bound by a top-level `let` of the body to one of those (`let v = frontier[$v]`), or `v.f`,
- the body names xs's and ys's variables only to read or write elements or read the length: no method
  (push, pop), no call they're handed to, no assignment of the whole; a body with a closure, a nested
  function, a task, a match or a select isn't looked at.

At most 4 sites a loop. Before the loop, a flag for each list read (its size); on each pass, before
the first statement, `if (flag) VU_GPF(xs, VU_GPF_IX(ys, i + D), offset)`: ys's element D ahead read
only when it lies in ys (else 0), the address of that element of xs (and the field's offset) made as
an integer, and a prefetch, which never faults. For a list of lists, the header of `adj[ys[i + 3D]]`,
the first line of `adj[ys[i + 2D]]`'s elements (its header read only when the index lies in adj),
and, when an inner `for w in adj[v]:` over Ints reads `zs[w]`, `vu_gpf_l3` with `adj[ys[i + D]]`'s
first 8 elements. A [Bool] kept as bits (Linux) is prefetched at its word. `vu check --checks` notes
"reads of xs[...] fetched 64 passes ahead" and "lists in adj fetched 8, 16 and 24 passes ahead".

Why it is safe for any such body: what the prefetches read (an element of ys, a header of adj, an
inner list's elements) is read as it is on that pass, with its index checked against the length it has
then; nothing they compute is used. The body's checks, panics and their order are the loop's own,
and a tried copy (checks deferred to a flag) keeps them (the macros are allowed there: spec_name_ok).
The lists' variables are live and never moved or freed in the loop (the body can't name them whole).

## Not done

- `while` loops, loops with a step, `par for` (a par body's inner range loops are done).
- Index forms other than ys[i]: `xs[idx[i] + 1]`, `xs[idx[i] % n]`, `xs[f(i)]`, two levels
  (`xs[ys[zs[i]]]`: only the inner one is fetched), a list read through a map, `m[ids[i]]` (maps:
  each_prefetch covers `for k in keys: m[k]`).
- Lists of lists read through the counter itself (`for w in adj[i]`): the headers are in order, but the
  inner lists' elements aren't fetched.
- The third stage only for inner lists of Ints, and only the first 8 elements of each.
- Not measured on Linux or x86, where the cores' smaller windows should make flat gathers gain more,
  and seen kept as bits makes the third stage matter less.
