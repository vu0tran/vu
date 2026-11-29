# Idea: values fixed at startup become compile-time constants (`stage`)

Status: design note plus one hand-made measurement. Nothing is implemented.

## The problem

Many programs read a config once (enabled lint rules, a regex, a JSON schema, buffer sizes) and
then run a hot loop that tests those values on every iteration. The C compiler can't fold them,
because they arrive at run time. If they were `const`, gcc/clang would delete dead rule branches,
turn `x % bucket` into a multiply, unroll on known sizes and specialize matchers.

## Syntax

```
stage let rules = load_rules(args()[1])?     # top level of main, or a top-level declaration
stage let bucket = int(os.env("BUCKET")) else 64
```

A `stage let` is an ordinary immutable binding in the ordinary build. In a staged build its value
is replaced by a literal.

What may be staged (checked by the front end):
- Types: Int, Float, Bool, Str, enums without payloads, and lists, maps and structs made only of
  those, so the value can be printed back as a Vu literal. No channels, handles, closures or
  `Dir`s.
- Only `let` (never `var`), and only where it runs once: in `main` before any task is spawned, or
  as a top-level declaration. Inside a loop or a function called several times it's an error.
- A staged value then flows like any value; nothing else in the program changes.

## How the specialized build is made

`vu build --stage FILE` (or `stage = true` in `vu.pkg`) emits a normal binary plus a staging
hook. At startup:

1. Evaluate every `stage let` in source order (the code before them runs as usual).
2. Serialize the values to canonical text (sorted map keys, the shortest exact Float form) and
   hash it together with the hash of the program's C source and the compiler version:
   `key = H(c_source_hash, vuc_version, cc, flags, staged_values)`.
3. Look for `~/.cache/vu-stage/<key>/bin`. If it's there, `execv` it with the same argv and env,
   passing `VU_STAGED=<key>` so the child skips step 1's work by reading the baked consts (its
   `stage let`s are now literals and their initializers aren't run, so side effects in them,
   like printing, must be rejected or repeated deliberately: v1 rejects any initializer that
   prints or writes).
4. If not: continue running the generic code now (no latency spike), and in the background run
   `vuc` on the embedded source with `-Dstage.N=<literal>` substitutions, then `cc`, into a temp
   file renamed into the cache atomically. The next start uses it. An opt-in
   `--stage=wait` builds first and execs, for long batch jobs.

Invalidation is the key itself: a new config, a new program, a new compiler or new flags give a
new key. The cache is trimmed by age/size like `~/.cache/vu-gate`.

## When the compiler isn't available at run time

Production machines often have no `vuc` or `cc`. Then:
- The hook notices (no `vuc` on PATH or in `VU_HOME`, or no `cc`) and runs the generic code,
  silently, forever. Correctness never depends on staging.
- Ahead of time: `vu build --stage-with 'mask=5,bucket=1000' FILE` (or `--stage-from cfg.json`)
  bakes the values at build time for known deployments, with a startup check that the real
  config matches the baked one; a mismatch falls back to the generic path (both are in the
  binary) rather than running wrong code.

## Risks

- Two binaries to trust: the staged one must give the same output. The gate would run every
  staged test both ways and compare.
- A binary that execs another from a cache is a security surface: the cache dir must be owned by
  the user and not writable by others, and the child is verified by hash before exec.
- Code size: one cached binary per distinct config.
- Payoff depends on the loop: see below, where instructions fell 43% but wall time only ~14%.

## Measurement (hand-staged, `bench/stage/`)

`dynamic.vu` reads a rule mask and a bucket size from argv; its 50M-iteration loop tests four
rules. `staged.vu` is the same source with `const MASK = 5` and `const BUCKET = 1000`. Both print
`-14130221`. Built with `./vu build` (release), Apple Silicon, macOS, `/usr/bin/time -l`, 5 runs,
machine shared with other jobs:

| | instructions retired | wall |
|---|---|---|
| dynamic (`./dynamic 5 1000`) | 1.120G | 0.14 s (all 5 runs) |
| staged | 0.634G (-43%) | 0.12 s (4 of 5 runs; one outlier at 0.22 s) |

The instruction count falls a lot (dead rule branches are gone, `% 1000` is a multiply), but this
loop's time is mostly the latency of the LCG's dependent multiply/modulo chain, so the wall gain
is small. A loop dominated by the config tests (a rule engine over many independent items) should
gain more; that wasn't measured.
