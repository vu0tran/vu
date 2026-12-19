# JSON aggregation in a server and on disk

The same Vu source runs with both compilers. The baseline is the compiler
from commit `873bb2eb6`. Use its executable as `$BASE`. Build the new compiler
with `compiler/build.sh`. The optimization requires no flags.

## POST /usage

[server.vu](server.vu) reads an array of events and returns total bytes per
service. This benchmark uses a public route and test data. Run it on an
isolated development host since the HTTP listener accepts connections on
all interfaces. The Python driver needs wrk on PATH.

```sh
"$BASE" build bench/rollup/server.vu -o /tmp/vu-server-before
./vu build bench/rollup/server.vu -o /tmp/vu-server-after
python3 bench/rollup/throughput.py /tmp/vu-server-before /tmp/vu-server-after
```

One M1 Max, one Vu worker, one wrk thread and four local keep-alive
connections. Each request contained 1,000 synthetic events from 20 services
(62,319 bytes). Each run checked that bad JSON produced HTTP 400. During
load the client checked every status and body against a Python reference.
Six pairs alternated which build ran first. wrk runs slightly longer than
requested, so each count below is normalized to two seconds.

| Build | Pair 1 | Pair 2 | Pair 3 | Pair 4 | Pair 5 | Pair 6 | Median |
|---|---:|---:|---:|---:|---:|---:|---:|
| Baseline | 26,995 | 26,155 | 26,013 | 26,107 | 26,269 | 26,525 | 26,212 |
| New | 36,855 | 34,644 | 32,418 | 36,604 | 36,431 | 35,291 | 35,861 |

Throughput increased 36.8% for this batch endpoint. The test excludes
TLS, database calls and authentication. It compares two versions of Vu.

## File to result

Use a full checkout for the Git snapshots. Install simdjson and pkg-config
and make `simdjson.pc` visible to pkg-config. Python packages are only
needed for this comparison.

```sh
python3 -m venv /tmp/vu-comparison
/tmp/vu-comparison/bin/pip install polars==2.2.0 duckdb==2.0.1
/tmp/vu-comparison/bin/python bench/rollup/compare.py --baseline "$BASE" --output /tmp/results.json
```

[compare.py](compare.py) generates JSON arrays. It checks every answer
against a Python model, including all warmups. Each engine reads the same
warm file and produces either a scalar sum or the 20 largest totals grouped
by service. Ties may come back in any order. Timings include file reads,
parsing, aggregation and collecting the result. They exclude compiling,
process startup, printing, checking and input generation. Five rounds
rotate engine order, each with one warmup and three timed runs per engine.
Use `--cases repo wide spaced compact` to reverse the dataset order.

- Compact and spaced contain the same 300,000 seeded events and 700 groups,
  with and without spaces after punctuation. Wide has 73,607 distinct groups.
- Repo projects actual file metadata from 20 first-parent snapshots ending
  at `873bb2eb6` into the event schema. Service is the top-level component.
  The 194,819 rows include unchanged files across snapshots. They measure
  a file inventory.
- [Vu](query.vu) uses typed JSON. [C++](query.cpp) uses simdjson 4.2.4
  On Demand, a reused parser, ordered field lookups and an unordered map of
  string views. Both run the query on one thread. Polars reads the requested
  fields with a supplied schema. DuckDB uses SQL with a specified schema
  and array format. Both Python libraries reported ten threads available.
  These engines do different amounts of validation on unused fields.
  Results cover these APIs and JSON arrays only. Columnar data, NDJSON,
  general SQL, arbitrary schemas and malformed input are outside this comparison.


Median elapsed milliseconds on the same M1 Max. Each cell gives the
first run and the repeat with dataset order reversed. Each median uses
15 timings. Machine load varied between runs.

| Case | Vu | Baseline Vu | simdjson | Polars | DuckDB |
|---|---:|---:|---:|---:|---:|
| compact/sum | 9.27 / 9.62 | 14.59 / 15.46 | 9.53 / 9.71 | 68.21 / 70.38 | 35.55 / 37.19 |
| compact/group | 11.05 / 11.20 | 18.66 / 17.80 | 16.19 / 15.65 | 76.80 / 71.79 | 43.02 / 42.54 |
| spaced/sum | 10.94 / 11.96 | 16.18 / 17.84 | 11.20 / 15.44 | 69.91 / 81.19 | 38.67 / 43.33 |
| spaced/group | 14.05 / 14.90 | 19.79 / 19.67 | 18.35 / 22.11 | 80.17 / 112.86 | 46.55 / 56.17 |
| wide/sum | 9.61 / 8.56 | 15.29 / 14.17 | 10.16 / 9.09 | 69.24 / 65.10 | 36.12 / 35.13 |
| wide/group | 20.04 / 26.43 | 26.30 / 32.24 | 33.59 / 37.90 | 82.16 / 108.73 | 51.52 / 64.06 |
| repo/sum | 6.87 / 6.35 | 11.07 / 10.45 | 8.90 / 8.10 | 46.29 / 45.86 | 27.94 / 27.69 |
| repo/group | 7.92 / 6.82 | 12.07 / 11.26 | 10.77 / 10.00 | 53.13 / 51.11 | 32.42 / 31.59 |

Vu had the lowest median in each row of both runs. Compact scalar sums
were within 1% of simdjson in the repeat. Treat that as a tie. The grouped
queries showed a larger margin in both runs.
