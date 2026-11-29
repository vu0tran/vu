# Fusing pure passes: a design note

Status: an idea with one measured micro-benchmark, no compiler change yet. Written in a
10-minute time box; the counts below were taken with grep, not a profiler.

## Where it shows up in this repo

**vgolint (golint/) is the real instance.** `vet.walk_pkg` builds a package's preorder once
(`Walk.nodes`, `Walk.parent`), and then the checks each loop over all of it, skipping the kinds
they don't want:

```
fn sa5001(var g: tc.Prog, fs: Fs, var c: C, nodes: [Int]):
  for n in nodes:
    if k(g, pi, n) != ast.N_BLOCK: continue
    ...
```

`grep -E 'for [a-z_]+ in [a-z_.]*nodes' golint/*.vu` finds 152 such loops (sc.vu 64, vet.vu 20,
sc_g3.vu 17, vet_g6.vu 10, sc_g1 8, sc_g2 7, others 26). Not all run on every package (a check
can be off), but with staticcheck and govet on, a package's preorder is walked on the order of
100+ times, and almost every visit is the kind test and `continue`.

**vlint (ts/) is already fused by hand.** `rules.visit` walks the tree once and dispatches each
node to `check(&l, n, kd)` and, for the non-default rules, to `newr` through `l.nk[kd]` (each
rule's setup says which kinds it needs). That is exactly the fused, kind-dispatched form; the
separate walks left there are the rules that need their own context (`this_walk`, `pm_walk`,
rmore11's CFG walk), which are not candidates.

## What it costs (measured, synthetic)

`bench/fusion/passes.vu`: 400,000 nodes of 60 kinds, 150 checks each wanting one kind, 10 reps.
Release build, instructions retired (`/usr/bin/time -l`, macOS):

| form | instructions |
|---|---|
| 150 separate passes, each `if k[x] != K: continue` | 2.61 G |
| one pass, dispatched on kind (`passes x y`) | 0.11 G |

So a skipped visit costs about 4.3 instructions (2.61 G / 600 M visits). For vgolint that is
roughly 150 x 4.3 = 650 instructions per node per package of pure skipping. I did not measure
what share of a vgolint run that is: it needs a profile on a real module, which I didn't take.
Caveat: the "fused, no dispatch" form (`passes x`) measured 2.61 G in one build and 0.11 G in
the next (gcc saw through the constant predicate once the third branch existed); the synthetic
loop is too analyzable to say more than the per-visit skip cost.

## What the compiler must prove

Two adjacent loops `for x in xs: A(x)` then `for x in xs: B(x)` can become
`for x in xs: A(x); B(x)` when:

1. **Same iteration space.** Same list (the same variable, not reassigned or pushed to between or
   inside the loops), same range, same direction. `xs` read-only in both bodies (Vu's borrow
   check already knows when a list is frozen: a view of it held, no `&` to it).
2. **No early exit** in the first loop: no `break`, `return`, `throw`/`?`, or panic that is
   observable (a panic in A at item 5 must not let B run on items 0..4 first; if both are
   "panic-free" by the effects analysis, fine; otherwise only fuse when B has no effects either).
   `continue` is fine: it becomes a skip of A's rest only (lower to `if` or a block per body).
3. **No dependence from A to B across iterations.** B at item i may read only what A wrote at
   items <= i. Rule of thumb the compiler can check: the sets of places A writes and B reads (and
   vice versa) are disjoint, except
   - accumulators private to each loop (a local `var` only that loop touches), and
   - **append-only sinks** shared by both (`c.issues.push(...)`): fusing interleaves the pushes,
     which changes their order. Legal only if every consumer is order-insensitive. In vgolint the
     issues are sorted later (`proc.vu`), so it's legal there *if the sort's key is total*;
     otherwise equal-key issues come out in a new order and the byte-for-byte parity with
     golangci-lint breaks. The compiler can't see that; this one needs an annotation (say, a
     `bag` sink type) or must be left to the programmer.
4. **Purity of calls** in the bodies: Vu's `effects` (c3_expr.vu) classifies calls; a call that
   does I/O, touches a global, or mutates a `var` parameter both loops use blocks fusion. Calls
   that only read `g`/`t` are fine even if `g` is a `var` parameter, provided neither body writes
   the parts the other reads. The checks above take `var g: tc.Prog` and write caches in it
   (`tc.expr` fills `ety`): those writes are idempotent memoization, which is safe to reorder but
   invisible as such to the compiler. Again an annotation (`memo`) or the hand-fused form.

For two recursive walks `f(t, n)` then `g(t, n)` over the same tree:

5. Both must be **structural recursions over the same child relation** (recurse on the same
   children in the same order, nothing else), with the conditions above for their bodies.
   Fusion then makes one recursion `fg(n)` that does f's pre-work, g's pre-work, recurses, then
   both post-works (Grafter / TreeFuser's rules: a pre-order part may only depend on ancestors,
   a post-order part only on descendants; a walk that reads a sibling's result in the other walk
   isn't fusable).
6. A walk that **prunes** (doesn't descend into some kinds) fuses only with a walk that prunes the
   same way, or the fused walk descends and a guard keeps the pruning walk's part off.

## Why the payoff here is mostly not loop fusion

Fusing 150 loops in place still tests 150 kind predicates per node; the measured saving comes
from turning those tests into a dispatch on the kind (each node runs only the checks that want
it). That is a second step after fusion: when every fused body starts with
`if k(n) != K_i: continue`, group the bodies by `K_i` into a `match`-like table. The compiler can
do it when the guard is a comparison of the same pure expression against distinct constants.

A cheaper path for vgolint than a compiler pass: do what vlint did, by hand: a `Walk` gains
`by_kind: [[Int]]` (the preorder split per kind, built in `walk_pkg` at no extra walk), and each
check loops over `w.by_kind[ast.N_BLOCK]` instead of `nodes`. That keeps every check's order of
issues exactly as now (each still sees its nodes in preorder), so it sidesteps rule 3's sink
problem entirely, and gets the dispatched cost.

## Prototype

Not done in the time box. The smallest version: in `c4_stmt.vu`, when two consecutive `for x in V`
statements over the same local list `V` have bodies whose `effects` are pure apart from writes
to locals declared before them and not read by the other loop, and no `break`/`return`/`?`,
emit one C loop with both bodies (each in its own block, `continue` turned into a `goto` to the
end of that body). Test: two such loops computing a sum and a max, checked for the same output
and for one loop in the C.
