# Unordered sums: design note

Branch `idea-unordered`. The language rule is in SPEC.md ("Unordered sums"), the measurements and
attack rounds in CHANGELOG.md ("Round 39c (prototype): unordered sums"). This note says why it is
shaped as it is, and what is left.

## The wall

Vu never reorders Float math (`-ffp-contract=off`, no fast-math), and neither does Rust: `xs.iter().sum()`
is one chain of dependent additions, a new one starting only when the last has finished (3 cycles
on Apple M1, 4 on recent x86). The C compiler can't split it without changing the result, so it
doesn't; on x86 clang wouldn't even vectorize the rest of such a loop until Vu passed
`-mllvm -force-ordered-reductions`, which keeps the order and so stays a chain. Rust has no stable
fast-math to opt out with. The only way past is to let the programmer say the order doesn't matter,
and then to pick an order that is still the same everywhere.

## The cheapest test (step 1)

Hand-written C (`bench/design/unordered/red.c`): a sum, a dot product and a sum of squares, in order
and with K independent accumulators (pass t into accumulator t mod K, combined pairwise at the end),
against Rust's `iter().sum()` and `zip/map/sum` (`red.rs`). Apple M1 Max, clang -O3 -mcpu=native
-ffp-contract=off, rustc -C opt-level=3 -C target-cpu=native, median of 5 kernel times, a loaded
machine (load 4-6):

| 100,000 Floats x 2000 | Rust | C K=1 | C K=4 | C K=8 | C K=16 |
|---|---|---|---|---|---|
| sum | 0.188 s | 0.187 | 0.046 | 0.024 | 0.018 |
| dot | 0.192 | 0.187 | 0.064 | 0.038 | 0.038 |
| sum of squares | 0.187 | 0.192 | 0.047 | 0.023 | 0.018 |

| 10M Floats x 20 (from memory) | Rust | C K=1 | C K=4 | C K=8 | C K=16 |
|---|---|---|---|---|---|
| sum | 0.190 | 0.195 | 0.051 | 0.028 | 0.028 |
| dot | 0.191 | 0.191 | 0.073 | 0.056 | 0.054 |
| sum of squares | 0.190 | 0.192 | 0.051 | 0.029 | 0.031 |

Rust and in-order C are the same program (the same instruction counts within 1%). 8 accumulators are
7.8x (sum), 5x (dot) and 8x (squares) in cache and 4-7x from memory; 16 gain a little more in cache
for sums and nothing for dot products or from memory. clang vectorizes the 8 accumulators into NEON
registers itself: no intrinsics were needed.

## Syntax: `unordered for`

Three shapes were considered:

- **A reduction builtin**, `sum(xs)`, `dot(a, b)`. The narrowest, but most sums worth splitting are
  of an expression (spectral-norm's `a(i, j) * v[j]`, a matrix row times a vector, a filtered sum),
  and Vu would need `sum(map(...))` with closures to say them. A builtin also hides the cost model:
  the reader can't see that the order changed.
- **A marker on the accumulator** (`var s = 0.0 unordered`). It marks the variable, but a variable
  outlives loops: is a later `s += x` in another loop split too? What about the order between two
  loops? The scope is wrong.
- **An unordered loop**: `unordered for i in a..b: s += e`. The scope is exactly one loop, it reads
  like `par for` (which already says "the order of passes doesn't matter, the compiler may split"),
  any expression can be summed, and the body stays ordinary code.

The loop was chosen, with one refinement that makes it much easier to reason about: **the passes
still run in order; only the sums are split.** Side effects (prints, pushes, writes, a panic on pass
13) happen exactly as in a `for` loop; every variable other than the sums has the same values. So
`unordered` changes the value of the sums and nothing else, and the rules for what a body may do
are only the ones that keep a sum a sum: it is changed only by `+=`/`-=`, never read in the loop, and
the body can't leave early (a `break` after pass 13 would leave lanes 14 and 15 of that block
half-done in a way the fixed order would have to describe).

## Semantics

With K = 8, for a loop of n passes and a sum s:

    p0 = s, p1 .. p7 = -0.0
    for t in 0 .. n - n mod 8:  p[t mod 8] += e(t)        (passes in order)
    s = ((p0 + p4) + (p2 + p6)) + ((p1 + p5) + (p3 + p7))
    for t in n - n mod 8 .. n:  s += e(t)

- **Fixed K, fixed tree.** K is part of the language, not chosen per target, so the result is the
  same IEEE operations in the same order on every machine and every run: deterministic across runs,
  threads (a `par for` pass's sum is its own) and machines, which `-ffast-math` never is (its order
  depends on the vector width the C compiler picks). The tree pairs lane i with lane i + K/2 first,
  which is what a SIMD horizontal add does, so a vectorized build needs no shuffles. 8 rather than 16:
  16 helped only in-cache sums (0.024 -> 0.018 s), not dot products or sums from memory, and costs
  twice the body copies and up to 15 passes in the in-order tail; spectral-norm by hand was slower
  with 16 (0.67 s against 0.53 s).
- **-0.0 as the partials' start**: x + (-0.0) is x for every x including -0.0, so it is an exact
  identity, and the sign of a zero result is the same as in order (a sum is -0.0 exactly when every
  term and the start are -0.0, in any order). A start of +0.0 would turn an all-(-0.0) sum into +0.0.
- **NaN and infinities**: a NaN term makes the result NaN either way; +inf and -inf anywhere give NaN
  either way. What differs is overflow: finite terms can reach infinity in one order and not the
  other (`tests/targeted/1065`).
- **Error**: each term goes through at most n/8 + 1 additions in its lane, 3 in the tree and 7 in the
  tail, so |result - exact| <= gamma(n/8 + 11) * sum |x| (gamma(d) = d u / (1 - d u), u = 2^-53),
  against gamma(n) in order. It is a bound, not a promise of more accuracy: in
  `tests/targeted/1066` (each term followed by almost its negative, so the pair meets only in the
  tree) the split sum of 4099 terms is further from math.fsum than the in-order one (4.4e-6 against
  6.9e-8). (At 100,003 terms it was closer, 8.7e-8 against 7.8e-7, before loops past 4096 passes
  were cut into chunks; now 3.1e-6: see Threads, below.)
- **Int sums** are split too (a counter next to a Float sum is common). Int addition is associative,
  so the result is exact either way; checked overflow is not: a partial can overflow where the running
  sum doesn't (MAX, -1, ..., 1 in lane 4: `tests/targeted/1073`) or the other way round. The
  overflow check still runs, so the program stops rather than give a wrong answer.

## Implementation (the narrowest version)

The parser rewrites the loop into plain Vu (`unordered_loop` in `compiler/c1_front.vu`), so the
checker, the loop versioning, the range proofs and the C emitter see only ordinary loops: 7 partials
declared at -0.0 (made `-0` for an Int sum in `stmt`, which knows the type), a `for t in lo..m by 8`
whose body is 8 copies of the loop body (each in a scope of its own, the counter replaced by `t + k`
and the sums by partial k), the tree, and the tail loop with the body as written. Code outside
unordered loops is unchanged: the C main's compiler and this one emit for the 7 examples and the 596
targeted tests that build is byte-identical.

One change below the rewrite: range proofs (`rprove`) normally compute `float(Int expression)` in
double arithmetic when it is exact, so the C compiler can vectorize it where 64-bit integer multiplies
don't vectorize. In the 8 lane copies that was the wrong trade: clang ran the lanes as scalars side by
side, and the double form has more Float operations than the integer one (spectral-norm 0.80 s with
it, 0.53 s without, the same as the hand-written C). The lane copies keep Int arithmetic
(`g.unord_lanes`).

## Not built (designed)

- **`*=`, `min`, `max`.** The same lanes with identities 1.0, +inf and -inf. Products would carry a
  relative bound gamma(n/8 + 11). `min`/`max` are exact in any order for numbers, so the result would
  equal the plain loop's except where Vu's `min` (a < b ? a : b) is itself order-dependent: NaN and
  -0.0 against 0.0. Worth defining as "the same fixed tree" rather than promising the in-order answer.
- **`unordered for x in xs`.** A rewrite to an index loop over a list variable; refused for now
  (`tests/targeted/1070`).
- **`break`/`continue`.** `continue` could be allowed (a pass that skips adds nothing); `break`
  needs a rule for the half-finished block.

## Threads (branch idea-auto-par)

Built, without a keyword: an unordered loop whose body can't conflict with anything runs its chunks
on Vu's pool by itself (SPEC.md, "Unordered sums"; CHANGELOG.md, "Parallel unordered loops").

- **Chunks of a fixed size, not a fixed count.** The range is cut into chunks of 4096 passes, each
  reduced with the 8 lanes (chunk 0's lane 0 starting at the sum, everything else at -0.0), and the
  chunk results are added in a tree of adjacent pairs, level by level. A fixed count (64 chunks) was the
  first design; a fixed size was chosen instead because a loop of at most 4096 passes then keeps the
  exact semantics it had (one chunk: the 8 lanes), so the existing tests and every short loop are
  unchanged, and because the pool needs enough chunks to balance at any size. The result depends
  only on n: the same for 1 thread or 10, and the same when the body has effects and the chunks run
  in order. The error bound gains the tree's levels and loses the long lanes:
  gamma(min(n, 4096)/8 + 11 + ceil(log2(chunks))) * sum |x|.
- **Which loops.** The compiler (autopar in `compiler/c4_stmt.vu`) reads the chunk loop's body: it
  must write only names it declares (and the generated partials), pass `&` only to those, call only
  effect-free built-ins and functions `autopar_info` (c5_build.vu, from `vu check --pure`) finds pure,
  pure but may panic, or writing a var parameter, and name no handle. The rewrite already has the
  chunk loop as a `par for` over chunk indexes; a body that fails is turned back into a plain `for`.
  The `par for` rules (rule 6) still check the loop that stays a `par for`, so a mistake in autopar
  would be a compile error, not a race.
- **When.** The first chunk runs on the caller's thread and is timed; the pool is woken only if the
  remaining chunks would take more than 0.2 ms at that rate (VU_AP_WAKE). Waking 9 threads and
  waiting for them cost about 40 us a loop on the loaded M1 Max, and the measured break-even was
  100-200 us of work. A compile-time threshold from the body's size was tried first and mispredicted
  by 10x either way (a call with a small loop counted as cheap, a vectorized sum as dear).
- **Panics.** Each chunk on the pool runs under a sigsetjmp (`vu_ap_jmp`, checked first by
  `vu_report`); the first failing chunk index is kept, the caller waits only for the chunks before it
  and runs it again uncaught, so the program stops as the loop in order would, with the same message
  and backtrace. A worker's stack overflow parks the worker forever (it can't safely jump out of the
  handler: the fault may be inside malloc) and the caller reruns that chunk the same way; pool threads
  now have main's 256 MB of stack so that a pass that fits in order fits on the pool.
- **Cost outside the pool.** A program with such a loop is a threaded program (-pthread, VU_PAR, the
  runtime's per-thread state in TLS), as one with `par for` is. The chunk path costs a list of
  partial results per loop of more than 4096 passes; at 4104 to 32768 passes it measured 0.25 s
  against 0.26 s for main's single 8-lane loop (2.1-2.3 G instructions against 3.5 G: the chunk's
  function, with restrict parameters, compiles tighter).

## Caveats

- Chunk 0 runs in place with the one-chunk code; the chunks after it are a function of their own
  (cold_else), with their own copies of range-proved calls (CHANGELOG.md, round 5).
- The rewrite copies the body 18 times (8 lanes and the tail, once for a loop of one chunk and once
  for the chunks); an unordered loop nested in another copies 324 times. The C compiler copes with
  small bodies; a big one costs compile time.
- `vu check --checks` lists an unordered loop once (its 8 lanes' loop), with a note on threads.
- Numbers are from Apple M1 Max only (NEON, 2 doubles a vector). On AVX2 (4 a vector) 8 partials are 2
  vectors, fewer chains than the 2 FMA ports x 4 cycles could take, so the gain may be smaller there
  than here; not measured.
