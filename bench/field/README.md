# Field suite v1

This checkout contains 15 development workloads. The other five stay out of
the development tree and its history. All 20 programs, Rust references,
fixtures, examples and expected results were committed together before the
random draw. The corpus author saw the source and verified correctness.
Start tuning in a fresh session with just this checkout.

Each program reads stdin and writes its result to stdout. These are offline,
deterministic application workloads with synthetic data. They measure complete
command-line programs, including input parsing and emitting results. They do
not measure production network traffic, physical disk latency or the quality
of a trained model. Inputs follow the per-case README. The programs assume
well-formed, bounded benchmark data.

## Development

Use Python 3.12, Rust 1.85 or newer, Git and a C compiler. No external
libraries or package downloads are needed. Run from the repository root.

```sh
python3 bench/field/test_protocol.py
python3 bench/field/run.py check
python3 bench/field/run.py bench --runs 5 --output /tmp/field-before.json
```

Use `--case NAME` for a subset. Each subdirectory in `cases/` has a
description, the two programs, a small worked example, a fixture generator
and input/output SHA-256 digests. The runner verifies the inventory and all
six files per case before building. It runs the example, smoke input and
work input before timing. It checks exit status and the complete result of
every timed run. Binary results are checked as bytes. The generator runs
outside the timer. The two implementations get identical input.

The runner uses plain `vu build` and `rustc --edition=2021 -O`. It removes
Vu environment overrides from the compiler build. When changing the compiler,
run `compiler/build.sh` first to update the local compiler and seed.
Compare the same machine, toolchains and load. Run both languages in alternating
order. Record per-case medians and keep all raw samples. Wall time includes
process launch, pipes and the macOS timing wrapper. Instruction and peak
resident memory counters are reported on macOS when available. On other
systems only wall time is measured. Short cases can be dominated by startup.

Keep the application sources, compiler options, inputs and split fixed.
Optimize general compiler, runtime and standard library behavior. Check for
regressions on the whole development set, including memory. Report time,
instructions and memory separately. A lower instruction count alone does
not establish a faster program. Use the existing compiler test gate for
compiler changes.

## Draw and storage

The immutable corpus is a standalone Git bundle stored locally at
`$(git rev-parse --git-common-dir)/field-v1.bundle`. **Back it up separately.**
It is excluded from normal clones and pushes. Keep it out of tuning sessions.

`split.json` records its commit, the random seed and the 15 public case
fingerprints. `partition.py` generated 32 random bytes after the commit,
ranked names by SHA-256 of the seed bytes followed by the UTF-8 name, and
reserved the first five. It persisted the draw before materializing the
development set. The tests use a dummy archive to check reproducibility,
drift rejection, output validation and the one-commit rule.

This is procedural isolation. Anyone with filesystem access to the bundle
could inspect it. The tuning session should neither read it nor access
corpus preparation logs or the original chat.

## Final evaluation only

Once a single compiler commit and its bootstrap seed are final, run the
following in a separate evaluation session with the original bundle available.

```sh
python3 bench/field/evaluate.py --candidate "$(git rev-parse HEAD)" --output /tmp/field-final.json
```

If necessary supply `--bundle PATH`. Use the original committed runner and
split. The evaluator checks out the exact compiler commit in a temporary
directory, records that commit in the shared Git ref
`refs/vu-field/v1/evaluated` before opening the corpus, verifies the draw,
and scores only the five held-out programs. It uses five trials per language.
A retry after interruption must name the same commit. The ref applies to the
local repository and its linked worktrees. Retire these holdouts after
evaluation. Future optimization rounds need a new independently frozen set.

## Initial validation

All 20 pairs agreed on the examples, two additional small seeds and both
standard fixtures. All 20 smoke runs matched under ASan and UBSan on macOS
with leak detection off. GCC 14 accepted all generated C with the repository's
differential audit flags. A stricter audit reported a string-copy size warning
in generated runtime code for three programs. No benchmark scores were
collected before the split. No compiler source or optimization flag was
changed for this suite.
