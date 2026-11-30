# Trees laid out for their searches (branch idea-tree-layout)

The idea: once a tree stops changing, copy it into one block in search order, so that a search
touches fewer cache lines and pages. Vu can do this where Rust and Go can't: values never alias, so a
local variable holding a `T?` tree owns the only pointer to its root, and the checker knows when no
binding or view into it is alive. The copy is then invisible: the same values and shape, the old
nodes back on the free list, the variable pointed at the new root.

## How Vu stores trees

A `T?` field is a pointer to a node carved from a per-thread bump allocator (`vu_bump`, 1 MB chunks)
or taken from the node type's free list (`rt/box.c`). So a tree built bottom-up (bench/interleave's
`build`: children before parents) is in post-order, every subtree contiguous; a tree built by inserts
is in insertion order: the top levels are early nodes, everything below scattered.

## The hand experiment (bench/interleave/bst.vu's C, edited; M1 Max, load 6-10)

A relayout pasted in after the build, in four layouts, with the loops interleaved (as main compiles
them) and with interleaving switched off (the plain loop). Medians of 5, 10M nodes, 4M searches:

| layout | plain loops | interleaved loops | relayout itself |
|---|---|---|---|
| as built (post-order) | 3.69 s | 0.735 s | |
| BFS of the whole tree | 6.6 s (worse) | 0.801 s | 0.24 s |
| blocks of 5 nodes, breadth-first, blocks depth-first | 2.73 s | | 0.21 s |
| blocks of 21 | **2.55 s** (1.45x) | 0.728 s | 0.20 s |
| two levels: 680-node page groups of 5-node blocks | 2.83 s | 0.713 s | 0.73 s |

And on a tree built by 4M random inserts (insertion order), 4M searches: plain 5.82 s, blocks of 21
2.02 s (**2.9x**, relayout 0.33 s), two levels 2.16 s; interleaved 0.736 s, blocks 0.688 s, two
levels 0.709 s.

**Interleaved searches don't gain** (0.735 against 0.728 s): with 32 searches in flight the loop is
no longer waiting on memory. Its time goes to the hop's unpredictable left/right branch (by hand, a
hop with a select instead of the branch took the interleaved loop from 0.73 to 0.51-0.55 s, and with
that, the two-level layout gave 0.50 against 0.55 s: still less than its 0.77 s copy). So the
compiler doesn't lay out a tree for a loop chase_loop interleaves, and bst.vu, this round's baseline,
is unchanged (below). What gains is every search loop that can't be interleaved: searches whose key
depends on the result before (a chain), searches under a condition or `and`, two searches in one
body, Str keys from a list of Strs, loops chase_loop's shape check refuses.

Blocks of 21 nodes measured best of 5/10/21/42/85 in a first sweep; a later sweep under load 70 was
noise. 21 nodes are 504 bytes (4 of M1's 128-byte lines), about 4.4 levels of a balanced subtree.

## What the compiler does (tree_layout in compiler/c4_stmt.vu, compiler/rt/relayout.c)

Before a range loop or a for-in loop (lists and maps) whose body calls a recursive function (one
that calls itself) passing a local `T?` variable to a borrowed parameter, where `T` is a struct with
fields of type `T?`, the variable isn't changed in the body (assigned, `&`, a method), no binding or
view of it is alive (frozen empty), it isn't built in a region, the body has no break or return, and
chase_loop didn't take the loop: `vu_relayout_T(&root, passes)`. At run time:

1. at least 16,384 passes;
2. not laid out already: the root's first 21 nodes, breadth-first, are the next 21 in memory (so a
   second loop over the same tree costs 21 reads);
3. big: at least 8 MB of nodes, counted, and only when that's at most 2 nodes a pass (so a tree just
   under 8 MB costs a loop little). An estimate from 64 random root-to-leaf walks (Knuth's) was tried
   first: on a random 400,000-node tree it said 53,000 (its mean is right, but the walks that would
   find the big subtrees are rare), so it was dropped;
4. copy, blocks of 21 nodes breadth-first, each block's subtrees depth-first after it, each node into
   the next one the bump allocator carves; each old node goes to the free list as its copy is made.
   The tree is whole at every step, so the copy stops after 8 nodes a pass (the top first);
5. with a region on for the type (a call building a let's tree), nothing.

`vu check --checks` notes "tree root laid out in search order first, when big" on the loop (and, in
chase_loop's plain copy, "... if the calls run one at a time"). `VU_CDEFS=VU_RL_DEBUG` makes a build
report each relayout and why one didn't happen.

Memory: the old nodes stay on the free list (as every freed node does), so a laid-out tree holds
twice its size until the program builds more nodes of that type: tl.vu's max RSS went from 130 to
226 MB. An in-place permutation (no second copy) needs the old addresses sorted or a side table of
the same size, which costs as much at its peak; not done.

## Results (M1 Max, load 10-15 from other sessions: medians of 5 alternating runs, identical output)

tl.vu: 4M random inserts, then 2M searches each keyed by the result before (floor) and 2M searches
under `and`; twins tl.rs (Option<Box<Node>>, recursive) and tl.go (*Node, loops). The loop time
includes the relayout. Whole run includes the 4M inserts (about 3.5 s in every language).

| | origin/main | this branch | Rust | Go |
|---|---|---|---|---|
| both loops | 4.144 s | **1.943 s** (2.13x) | 4.755 s | 4.083 s |
| (one run: chain / cond) | 2.29 / 1.90 s | 1.17 / 0.84 s | 2.53 / 1.99 s | 2.54 / 2.09 s |
| whole run | 7.84 s | 5.44 s | 8.57 s | 7.81 s |
| instructions | 1.99 G | 2.22 G | 2.70 G | 6.72 G |
| max RSS | 130 MB | 226 MB | 164 MB | 172 MB |

The baseline, bench/interleave/bst.vu with 10M nodes (interleaved: not laid out) and its twins
bst_tree_rs.rs and bst.go (this folder):

| | origin/main | this branch | Rust | Go |
|---|---|---|---|---|
| lookup loops | 0.703 s | 0.719 s | 3.690 s | 3.554 s |
| whole run | 1.08 s | 1.09 s | 4.40 s | 5.64 s |
| instructions | 5.14 G | 5.13 G | 6.52 G | 20.78 G |

Small inputs (tl.vu, N inserts, 2M + 2M searches; under 8 MB nothing is copied; at 300,000 nodes,
7 MB, the count runs each loop):

| N | origin/main | this branch | Rust | Go |
|---|---|---|---|---|
| 1,000 | 0.133 s, 0.37 G | 0.134 s, 0.37 G | 0.133 s | 0.139 s |
| 30,000 | 0.323 s, 0.53 G | 0.325 s, 0.53 G | 0.332 s | 0.338 s |
| 100,000 | 0.465 s, 0.60 G | 0.477 s, 0.60 G | 0.516 s | 0.472 s |
| 300,000 | 1.065 s, 0.71 G | 1.170 s, 0.72 G | 1.293 s | 1.163 s |
| 1,000,000 (24 MB: laid out) | 3.059 s, 0.97 G | 2.030 s, 1.03 G | 5.552 s | 5.898 s |

The 300,000 and 1M rows were measured at load 40 (the runs spread from 0.85 to 1.31 s and 1.1 to
8.7 s): the instruction counts are the reliable part (+1% at 300,000: two counts of 300,000 nodes).

Reproduce: `sh build.sh && python3 bench.py 5 main=:out/tl_main vu=:out/tl_vu rust=:out/tl_rs
go=:out/tl_go` (and `N/1000:` etc. for the small rows, `bst_*` for the baseline).

## Not handled

- trees held in parameters (a `var` or borrowed parameter: the caller owns the root), struct fields,
  list elements, globals; `own` parameters could be;
- nodes in a list linked by index: reordering them changes the indices, which the program can see;
- while loops (no pass count before the loop) and loops with break or return;
- generic search functions (their parameter types aren't the instance's), mutually recursive ones;
- interleaved loops (no gain measured, see above);
- the old nodes' memory (twice the tree until reused); trees just under 8 MB are counted at each loop.
