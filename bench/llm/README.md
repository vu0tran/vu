# Does a model write correct Vu from the spec?

Ten tasks (`task_*.txt`), each reading standard input; `tasks.py` has a Python reference for each and
makes the test inputs. For each model, one agent wrote all ten in Vu given only `SPEC.md` (`vu/` for
Opus, `vu_sonnet/`, `vu_haiku/`), and another wrote them in Rust (`rs*/`). Neither could run anything:
one attempt per task.

Install Rust with `rustfmt`, and install the pinned tokenizer once with `npm ci --prefix tools` from
the repository root. Then
`python3 bench/llm/run.py bench/llm/vu bench/llm/rs --output /tmp/results.json` builds and tests a
pair of folders. A test passes only when the program exits zero and stdout exactly matches the Python
reference. The command refuses to overwrite a results file, requires successful formatting, records
the compiler and formatter versions, seed, timeout and token
normalization, and prints source-token totals for all pairs and for the subset where both programs
pass. `python3 bench/llm/report.py RESULT.json ...` reproduces that report from stored runs without
rebuilding or changing them. With multiple files it also reports their combined paired totals; for
example, pass the three `results_v2_*.json` files for round 22's 30 pairs. Every report lists each
program not recorded as passing.

Counts use the `o200k_base` tokenizer from the pinned `gpt-tokenizer` package after comments are
removed and Rust is formatted with `rustfmt`. The archived result files predate the exit-code check;
the reporter labels that limitation. Newly generated results require exit code zero and record it.

Results and what they mean: CHANGELOG.md, round 20. The `results_*.json` files are the runs recorded
there (`_sonnet` and `_haiku` with the compiler of the time, `_after` after the two fixes it led to).

Round 22 ran it again with a revised spec (new agents, same tasks, the same Rust programs): the Vu
programs are in `v2_vu/`, `v2_vu_sonnet/`, `v2_vu_haiku/`, their results in `results_v2_*.json`.
