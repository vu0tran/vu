# 32-bit references for owned trees (idea, not implemented)

Vu never shows an address, so a self-referencing struct field (`left: Node?`) or a boxed enum
payload could hold a 32-bit index into a per-type arena instead of a 64-bit pointer.

## Measurement (bst_ref.c, hand-written C, M1 Max, machine shared with 8 other agents)

`Node{key: Int, left, right: Node?}`, 10M distinct keys inserted in LCG order (unbalanced BST,
mean depth about 2 ln n = 46, far beyond cache), then 20M lookups (half hits). Both builds carve
nodes consecutively in allocation order, as `vu_bump` does. Same output (`hits 10000087`).

| build | node | instructions | wall (user) | max RSS |
|---|---|---|---|---|
| ptr | 24 B | 7.66G, 7.47G | 59.1 s (46.9), 34.2 s (33.8) | 241 MB |
| idx | 16 B | 7.99G, 8.05G | 34.8 s (34.1), 31.4 s (30.8) | 161 MB |

- Memory: -33% (exact: 24 -> 16 bytes a node).
- Instructions: +5..8% (the `base + i*16` address computation on every hop).
- Wall: the first ptr run (59 s) was starved by the other sessions and is not usable; comparing
  the steady pair, idx is about 8% faster (31.4 vs 34.2 s). Two pairs only, on a loaded machine:
  this is a hint, not a result. It is cache-miss bound (about 25 ns a hop for both), and a third
  of the size buys a smaller miss rate in the upper tree levels, not fewer misses at the leaves.

So: a real memory win, a small and noisy time win, paid for in instructions. Consistent with the
earlier finding that node size alone barely moves binary-trees on the M1.

## Which types gain

Only where references are most of the node and the 8-byte alignment doesn't eat the saving:

- bst `Node{Int, Node?, Node?}` 24 -> 16; expr `Expr` (tag + Int | two refs) 24 -> 16: gain.
- llist `Cell{Int, Cell?}` 16 -> 12, padded back to 16: **no gain** (unless the field is 32-bit).
- `VU_NODE_X` in box.c already rounds nodes up to 16 bytes (two words for the free-chunk links), so
  any type that ends at <= 16 bytes either way gains nothing.

Rule for the compiler: use 32-bit refs for a node type T only when `sizeof(T, wide) - sizeof(T,
narrow)` is >= 8 after alignment (a multiple-of-8 drop), and T is not reachable from FFI.

## What it must fit in compiler/rt/box.c

- **Contiguity.** Today nodes come from `vu_bump` (shared by every type) and region chunks from
  `vu_rgn_more`: not one range per type. Indexes need a per-type base: reserve VA once per type
  (`mmap(PROT_NONE)` of 4G * node size, e.g. 64 GB for 16 B nodes; commit on demand), and carve
  from it. Region chunks become sub-ranges of that same reservation, so a region's nodes are still
  indexable; dropping a region returns its sub-ranges to a per-type chunk free list (or
  `madvise(DONTNEED)` for large ones) instead of `free`.
- **Free lists.** `fl->head`, the region `rfree` list and the shared `vu_chunks_X` chunks link
  through the first two words of a freed node. Those links can stay pointers (they never live in
  a user field) or become indexes; nothing else changes. Poisoning (`VU_POISON`) works unchanged on
  the reserved range.
- **Threads.** Carving from the per-type range must be an atomic bump (or per-thread chunks of,
  say, 64K nodes taken atomically), mirroring `vu_take_chunk`/`vu_give_chunk`.
- **Base lookup.** One global base per type (constant after reservation) so `AT(r)` is
  `base_X + r * NODE_X`: no thread-local load per hop.
- **VU_MALLOC builds** (malloc per node) can't produce indexes: there T keeps 64-bit refs, which is
  fine since the representation is the compiler's choice per build.

## The 4G-node limit

- Index 0 is nil; 2^32 - 1 nodes of one type per process. At 16 B that's 64 GB of nodes, past
  most machines' RAM, so a checked carve (`if (next == UINT32_MAX) vu_panic("more than 4G nodes of
  type T: build with --wide-refs")`) is an honest fallback; the check is on the slow path only.
- `--wide-refs` (or a per-type attribute) brings back 64-bit refs. A silent switch at run time is
  not possible: field layout is fixed at compile time.
- If the reservation itself fails (32-bit VA, ulimit -v), fall back to a smaller reservation and
  the same panic at its end.

## Next steps

1. Re-measure on a quiet machine, 5+ runs each, also with depth-bounded workloads (balanced tree,
   expr) and on x86 (less bandwidth than the M1, where size should matter more).
2. Prototype in the generated C for bst.vu/expr.vu by hand (box.c per-type reservation + field
   type `uint32_t`), check same output and the bench/mem numbers before touching the compiler.
3. Only then: a type-layout pass in c2_types (which fields are narrowed), `g_*` emitting `AT()`,
   and the runtime reservation in box.c.
