# Idiomatic graph-task versions

These are edited examples derived from the round-22 Haiku graph programs. The model outputs in
`../v2_vu_haiku/` and every recorded result remain unchanged: these files are examples of what an
ordinary cleanup can do, not new evidence about what the model wrote on its first attempt.

Three reusable patterns remove most of the setup:

```vu
let text = os.read_stdin()?
let input = [int(s)? for s in text.split()]
var graph: [[Edge]] = [[] for _ in 0..n]
var ready = [i for i in 0..n if indegree[i] == 0]
```

The first parses whitespace-separated integers once. The typed second comprehension makes `n`
independent empty adjacency lists; pushing into one does not change another. The third replaces an
initialize-then-filter loop. `std/heap` supplies the priority queue, so neither example carries heap
bookkeeping.

Measured with `tools/count_tokens.py` (comments removed, o200k tokenizer):

| task | archived Vu | edited Vu | change | archived Rust | edited Vu vs Rust |
|---|---:|---:|---:|---:|---:|
| topological sort | 356 | 275 | -81 (-22.8%) | 378 | -27.2% |
| Dijkstra | 412 | 315 | -97 (-23.5%) | 395 | -20.3% |
| total | 768 | 590 | -178 (-23.2%) | 773 | -23.7% |

The archived Vu and Rust counts are the stored round-22 measurements; recounting the two unchanged
Vu files produced the same numbers. The edited counts are new measurements, not estimates. They do
not alter the 30-pair historical result.

Run `python3 test.py` here for the original task cases plus 200 deterministic random graphs per
program. The extra cases include empty edge sets, disconnected graphs, cycles, self-loops, parallel
edges, zero-weight edges and maximum allowed weights. Every subprocess must exit zero and match the
Python reference exactly. `VU_FLAGS=--san python3 test.py` repeats them under AddressSanitizer and
UndefinedBehaviorSanitizer.

Count normalized source tokens from the repository root with:

```
python3 tools/count_tokens.py \
  bench/llm/v2_vu_haiku/topo.vu bench/llm/idiomatic/topo.vu \
  bench/llm/v2_vu_haiku/dijkstra.vu bench/llm/idiomatic/dijkstra.vu
```
