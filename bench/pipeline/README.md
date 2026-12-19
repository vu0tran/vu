# pipeline: an order-processing batch job

One realistic program instead of a kernel: a seeded batch job that generates a day's shop data as
text (a 50,000-product CSV catalog, N orders as JSON lines, a warehouse graph, 300 business rules in
a small expression language), then parses, validates, joins, groups, sorts, routes, computes
statistics, writes invoices, applies the rules and prints one checksum line. About 1.2% of the
orders are malformed in specified ways and 0.8% are resubmissions of earlier ones.

- [SPEC.md](SPEC.md) defines the program completely, including the generator, so any language can
  implement it and must print the same line. It ends with the expected output at N = 1000 and
  N = 1,000,000.
- [rust/](rust/) is the reference implementation (std only, no crates).
- [vu/pipeline.vu](vu/pipeline.vu) is the Vu version. It was written by a separate agent from SPEC.md and Vu's
  public docs only (README, SPEC, examples, std), without seeing the compiler, its tests, the CHANGELOG
  or the Rust version, so it is ordinary Vu, not code shaped for the optimizer. Keep it that way: when
  the compiler gets better, this file shouldn't change.
- [run.sh](run.sh) builds both, checks each prints the expected line, and reports instructions retired
  (the score), wall time and peak memory: `bench/pipeline/run.sh [N] [RUNS]`.

First measurement (Apple M1 Max, plain `vu build`, load average about 50 from other work, best of 2):

| | instructions | wall | peak memory |
|---|---|---|---|
| Vu | 45.4 G | 5.1 s | 670 MB |
| Rust | 27.0 G | 3.1 s | 794 MB |

## Running

```sh
cd bench/pipeline/rust
cargo build --release
target/release/pipeline                  # N = 1,000,000
target/release/pipeline 1000 --stages    # each stage's digest, then the result
```

Expected: `pipeline N=1000000 checksum=129e86930f1b427f` (and `337da67ffae0a033` at N = 1000).

Options of the Rust version (only `N` and `--stages` are part of the spec):

| option | |
|---|---|
| `N` | number of orders, 1 to 4,000,000 (default 1,000,000) |
| `--stages` | print the ten stage lines before the result |
| `--report` | print the stage 9 JSON report |
| `--threads T` | threads for the per-region stages 3 and 6 (default: all cores; 1 = sequential) |
| `--dump DIR` | write the generated `catalog.csv`, `orders.jsonl`, `graph.txt`, `rules.txt` into DIR |
| `PIPELINE_TIME=1` | (environment) print each stage's time on stderr |

`--dump` and `--stages` are the tools for finding where another implementation diverges: the first
stage line that differs names the section of SPEC.md to look at, and the dumped inputs can be
diffed line by line.

## Scoring

1. Correctness first: at N = 1000 and at the default N, the result line (and every `--stages` line)
   must equal the values in SPEC.md section 18. A wrong checksum scores nothing.
2. Time: wall time of the whole run at the default N (generation included: it is part of the
   program), median of 5 with `bench/timeit.py`, on a quiet machine. Report the instructions retired
   too (`/usr/bin/time -l` on macOS), which a busy machine disturbs much less than wall time.
3. Stages 3 and 6 run per region in parallel (6 regions), so a run uses up to 6 threads for those
   two stages and one thread elsewhere. Report the single-threaded time (Rust `--threads 1`;
   `VU_THREADS=1` for Vu) next to the default one.

Reference numbers, Rust 1.85 (`opt-level=3`, `lto`, `codegen-units=1`), Apple M1 Max, measured while
the machine was busy with other work (load average 18 on 10 cores), best of 3:

| | wall | user | instructions | max RSS |
|---|---|---|---|---|
| `--threads 1` | 2.74 s | 2.64 s | 26.8 G | 0.83 GB |
| default threads | 2.49 s | 2.58 s | 26.8 G | 0.83 GB |

Single-threaded, by stage (`PIPELINE_TIME=1`, same conditions): generate 0.56 s, parse 0.34 s,
validate 0.36 s, group 0.21 s, rank 0.10 s, stats 0.10 s, text 0.69 s (0.26 s of it the FNV-1a
hashing of the invoices), rules 0.35 s, the rest under 0.02 s each.

## What each stage exercises

| # | stage | what it exercises |
|---|---|---|
| 0 | generate | 64-bit wrapping arithmetic (splitmix64), string building and number formatting (zero padding), a set for unique SKUs, about 240 MB of text |
| 1 | parse | CSV splitting, a hand-written JSON parser over a million lines, integer parsing |
| 2 | validate | enums for status, payment and region, an error kind per rejected row, a fixed-format date parser and calendar math, a regex (SKUs) and a regex with groups (city and postal code in the address), hash-map lookups by string |
| 3 | group | hash maps keyed by Int and by pairs, per-region work in parallel, merging, ordered iteration |
| 4 | rank | sorts with multi-key comparisons and tie-breaks (Int and string keys), top-k, a full sort of a million records |
| 5 | graph | Kahn's topological sort with a min-heap, Dijkstra with a binary heap, per-order lookups |
| 6 | stats | per-region parallel work, sorting for medians, Float arithmetic in a fixed order, sqrt, quantizing Floats to Ints |
| 7 | text | template formatting of 740,000 invoices, money formatting, FNV-1a over 180 MB |
| 8 | rules | a tokenizer, a recursive-descent parser building a tree (recursive enums), a tree-walking evaluator with Int, string and Bool values and short-circuiting `and`/`or` |
| 9 | output | a set of hashes for deduplication, JSON serialization with a fixed key order |

## How the spec was checked

Besides the Rust version, an independent Python implementation was written from SPEC.md alone (by
a reader who never saw the Rust). It matched every stage line at N = 1000 on its first run; the
points it found unclear were then reworded in SPEC.md.
