# Narrow Int lists (branch idea-narrow-lists)

An `[Int]` whose values all fit in 1, 2 or 4 bytes is kept that narrow, chosen as the program runs
and widened in place by the first value that doesn't fit. Vu can do this where Rust and Go can't:
values never alias, so nothing but the list's owner can see its buffer, and its layout is the
compiler's business (as with `[Bool]` kept as bits and the struct-of-arrays rewrite).

## What the compiler does

- **Which lists** (nl_ok, `compiler/c4_stmt.vu`): `var xs: [Int] = []` or `var xs = [v] * n` (v a
  literal) whose name the rest of its block uses only as `xs[i]` (read, stored, `op=`), `xs.len`,
  `xs.push(v)`, `xs.pop()`, `xs.truncate(n)`, `xs.reserve(n)`, `xs.sort()`, `for x in xs`, and as an
  argument to a function's borrowed `[Int]` parameter that does the same (nl_prepare in
  `c5_build.vu`: the largest such set of parameters; a call passing a narrow list calls a copy of
  the function made for it, `name__N<k>`, which takes the list and its width). Anything else (a move,
  a slice, `&xs[i]`, a closure or `par` loop naming it, a builtin given it, a return) keeps it a list.
- **The representation** (`compiler/rt/runtime.c`, vu_nl): `{p, len, cap}` and the width in a C
  local of its own, passed in and returned by every operation that may change it, so the C compiler
  sees exactly where it changes.
- **When it narrows**: a list starts at 8 bytes and is looked at once, when it has VU_NL_MIN (2^20)
  elements: after a loop whose pushes took it there (in its own buffer, element i moved down to
  i << w, so memory never grows; the buffer is kept whole as room), or in the push that takes it there
  when the loop runs its general copy. `[v] * n` of at least 2^20 starts as narrow as v allows.
  A store or push of a value that doesn't fit widens the list (every element copied, room for half as
  many again), to 4 then 8 bytes at most: three copies in a list's life.
- **Loops** (nl_versions): a loop that names such lists is made in copies, chosen before it runs by
  their widths, for the most used lists (weighted by loop depth; a store or push counts a quarter),
  at most 16 copies for a loop nest. A list the loop only reads gets a copy for each width, where its
  reads are plain loads of that size (which the C compiler vectorizes: sum.vu's scans take about 1.2
  instructions an element, counted, not read in the assembly). A list the loop changes gets
  an 8-byte copy, which is the loop as it always was (a store can't widen an 8-byte list; a push
  doesn't narrow there, the list is looked at after the loop instead), and copies that guess 1, 2 or
  4 bytes, where each access tests that the width is still the guess (one compare; a widening store
  makes it fail for the rest of the loop, which then takes the general way). When some lists get no
  copies of their own, one more copy comes first, with every list at 8 bytes. Lists that never get
  big stay at 8 bytes, so their loops run that copy: the old code after a test or two.
- Sorting a narrow list sorts its elements at their width (radix sort, 1/2/4 key bytes). Gathers
  (`xs[idx[i]]`), lookups and inserts fetched ahead read a narrow index list at its width
  (VU_GPF_IXN, vu_mpfn, vu_pf_atn).

## Measured

M1 Max, macOS, clang -O3 -mcpu=native (Vu's flags), rustc 1.85 (`-C opt-level=3 -C
target-cpu=native -C codegen-units=1`), Go 1.22.5. About ten agents shared the machine (load 9-20 while
these ran: the load is printed with each table, and the instruction counts don't depend on it). Each
variant ran 5 times, round-robin (`bench.py`); the tables give the median time of the timed part (each
program times it, to stderr), the median wall time, the median instructions retired and maximum
resident memory of the whole run (`/usr/bin/time -l`). Every variant printed the same output, every
row. `main` is origin/main's compiler (ab424acb, built from its seed); the twins are written as a Rust
or Go programmer would (`Vec<i64>`/`Vec<usize>`, `[]int`, iterators, `sort_unstable`, `slices.Sort`).
Reproduce: `sh build.sh && python3 bench.py 5 PROG [N=... REPS=...]`.

The programs:

- sum.vu: 16M values below 1,000 (2 bytes), pushed; summed and counted 20 times (`for v in xs`).
- hist.vu: 16M values 0..255 (2 bytes: a byte holds -128..127), counted into `[0] * 256`, 10 times.
- gather.vu: bench/gather's g1, `s +%= xs[j]` for j in 16M random indices (4 bytes) into 16M wide
  values, in a function the lists are passed to, 3 times.
- sort.vu: 8M values below 2^31 (4 bytes), pushed and sorted, 3 times.
- graph.vu: breadth-first search over a random graph of 4M vertices kept as flat lists (offsets and
  32M targets: 4 bytes each; distances `[-1] * n`: 1 byte; a queue `[0] * n` written at its tail,
  widened to 4 bytes by the vertices it takes), 4 searches.

### Big inputs

Load 2-5 (the quietest stretch of the day). Time of the timed part; instructions and memory of the
whole run.

| program | origin/main | this branch | Rust | Go | vs main | vs Rust | instructions main / branch / Rust / Go | max RSS main / branch / Rust / Go |
|---|---|---|---|---|---|---|---|---|
| sum (16M, 2 B) | 0.084 s | 0.068 s | 0.084 s | 0.229 s | **1.24** | 1.24 | 1.01 / 1.29 / 1.08 / 4.78 G | 124 / 124 / 126 / 274 MB |
| hist (16M, 2 B) | 0.060 s | 0.057 s | 0.059 s | 0.064 s | 1.05 | 1.04 | 1.44 / 1.56 / 1.67 / 2.82 G | 124 / 124 / 126 / 368 MB |
| gather (16M, idx 4 B) | 0.152 s | 0.154 s | 0.173 s | 0.163 s | 0.99 | 1.12 | 1.07 / 1.33 / 0.89 / 2.02 G | 248 / 248 / 381 / 626 MB |
| sort (8M, 4 B) | 0.163 s | 0.104 s | 0.324 s | 1.776 s | **1.57** | 3.12 | 2.44 / 2.09 / 4.63 / 10.54 G | 124 / 93 / 187 / 160 MB |
| graph (4M vertices, 32M edges) | 2.588 s | 1.639 s | 2.078 s | 1.993 s | **1.58** | 1.27 | 3.31 / 4.93 / 2.28 / 3.89 G | 339 / 301 / 357 / 842 MB |

Whole runs (wall, with building the lists): sum 0.11 / 0.10 / 0.12 / 0.31 s; hist 0.09 / 0.09 / 0.09 /
0.14; gather 0.21 / 0.22 / 0.23 / 0.28; sort 0.21 / 0.17 / 0.39 / 1.88; graph 2.66 / 1.73 / 2.16 / 2.16.
Under load the gains were larger, memory bandwidth being what the other sessions took: at load 10-12
sum was 1.76 times main (0.074 s against 0.130) and sort 1.51.

### Small inputs (below the threshold: nothing narrows)

Load 2-3, origin/main and this branch, 5 runs each.

| program | origin/main | this branch | instructions main / branch |
|---|---|---|---|
| sum, N=10,000, REPS=20,000 | 0.031 s | 0.031 s | 0.514 / 0.514 G |
| sum, N=100,000, REPS=2,000 | 0.037 s | 0.037 s | 0.514 / 0.514 G |
| sum, N=1,000,000, REPS=200 | 0.038 s | 0.039 s | 0.525 / 0.524 G |
| hist, N=10,000, REPS=20,000 | 0.071 s | 0.071 s | 1.613 / 1.613 G |
| gather, N=10,000, REPS=5,000 | 0.017 s | 0.017 s | 0.363 / 0.363 G |
| sort, N=10,000, REPS=1,000 | 0.048 s | 0.048 s | 1.013 / 1.003 G |
| graph, N=10,000, S=1,000 | 0.210 s | 0.219 s (0.96) | 1.041 / 1.265 G |
| graph, N=500,000, S=10 (targets narrow, 4M) | 0.264 s | 0.279 s (0.95) | 0.572 / 1.098 G |

The flat programs below the threshold run the same code as main (the same instructions). graph.vu
doesn't: its loop copies make one function of 13,000 lines of C, and clang keeps four lists' lengths
and buffers on the stack in the small graph's inner loop (four more loads an edge, read in the
assembly), 4% more time. At 500,000 vertices the 4M targets narrow while the distances and the queue
don't, the look after the build costs a pass, and the search gains nothing yet.

### The threshold

sum.vu at several sizes (the threshold is VU_NL_MIN, 2^20 elements; `VU_CDEFS="VU_NL_MIN=..."`
changes it at build time). With the threshold at 32,768 (an earlier build, load 12), a list of
100,000 (800 KB, in cache) narrowed and lost: 0.045 s to 0.053 (0.85), 0.514 G to 0.615 G
instructions; 1M was even. With 2^20:

| N, REPS | origin/main | this branch | vs main |
|---|---|---|---|
| 1,000,000 x 200 (not narrowed) | 0.038 s | 0.039 s | 0.97 |
| 2,000,000 x 100 | 0.048 s | 0.042 s | 1.14 |
| 4,000,000 x 50 | 0.052 s | 0.043 s | 1.21 |
| 16,000,000 x 20 | 0.084 s | 0.068 s | 1.24 |

(At load 12-14: 2M 1.76, 4M 1.49.) A C sketch of the same sums (out of this tree) gave 2.0x for 4-byte
and 3.0x for 2-byte elements over 128 MB, so the Vu loop's scans (two per pass, one with a
comparison) don't reach what the bytes alone would allow.

## What doesn't pay, and what it costs

- gather: the indices take 4 bytes instead of 8, but the loop waits on xs's random reads (already
  fetched ahead on main), not on streaming the indices.
- hist: the counting loop is bound by its read-modify-write of `counts[v]`, not by reading `data`.
- More instructions everywhere a list narrows: reading 1, 2 or 4 bytes and widening them is more work
  than reading 8 when the data is in cache, the look after a pushing loop is a pass over the list,
  and a loop that changes a narrow list tests its width on each access. graph.vu's search runs 1.5
  times main's instructions, and is still faster where the lists are big.
- Code size: the loop copies. graph.vu's C grows from 4,700 lines to 13,300, and the C compiler takes
  3 times as long on it (0.24 s to 0.76 s); with 64 copies a nest instead of 16 it was 20,000 lines.
- Lists that are pushed to in a loop are narrowed after it, so the build's peak memory is the same as
  main's (sort.vu with REPS=1: 92 MB against 124 MB, the sort's buffer being narrow); a list made by
  `[v] * n` is narrow from the start (tests/memory/narrow_list.vu: 42 MB against 82 MB).

## Not handled

- Lists of lists (`[[Int]]`, an adjacency list per vertex), `[Int]` fields of structs, values of maps:
  only list variables are narrowed.
- Lists returned from functions, moved, passed to `var` or `own` parameters, sliced, captured, or
  used by a `par` loop, a task, JSON, FFI or a builtin: they stay lists of 8-byte Ints.
- Initializers other than `[]` and `[literal] * n` (a list literal, a function's result, a
  comprehension).
- Functions that chase_loop interleaves, or that take a function value (kspec specializes those for
  the closure passed), take their lists as lists, so a list passed to one stays 8 bytes. A call that
  rprove would send to a copy with its arithmetic unchecked (`fn__nc`) calls the narrow copy instead,
  with its checks.
- Unsigned widths: values 0..255 take 2 bytes (a byte holds -128..127).
- Not measured on Linux or x86 (where caches are smaller, a lower threshold may pay).
