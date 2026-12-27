# Working on Vu

Vu is a language that compiles to C. There is one compiler, `compiler/vuc`, written in Vu
(`compiler/*.vu`). It's bootstrapped from `compiler/vuc_seed.c`, its own C output, so building it
needs only a C compiler. `./vu` runs it (and builds it from the seed the first time). The language
is in `SPEC.md`; `README.md` introduces it, and history and measurements are in `CHANGELOG.md`. The retired Python compiler is in
`attic/vu.py`, for reference only: don't change it or test against it.

## The loop

1. Change `compiler/*.vu` (map below) and rebuild: `compiler/build.sh` (about 22 s from nothing, 4-10 s
   after an edit on a 10-core Mac: the optimized stage is compiled in parts, in parallel, and the
   parts are kept in `~/.cache/vu/parts`). It builds
   the compiler with itself until it reaches a fixed point, then installs it as `compiler/vuc`
   and refreshes `vuc_seed.c`; on any failure the old compiler stays. Commit the new seed with
   the change.
2. A feature the compiler's own source wants to use: add it first, rebuild, then use it in
   `compiler/*.vu` and rebuild again (the installed compiler must understand the source). When a
   batch both adds built-ins and uses them in the compiler (the build fails on "unknown function"),
   build in two steps: first with the new uses stubbed out (a shim function, or that part cut),
   then with the real source once the seed knows them.
3. Try a program: `tests/try.sh FILE.vu [ARGS]` (check, quick run, ASan/UBSan/LSan run with the
   same output, and the C audited with the gate's warning flags).
4. `tests/run_quick.sh PATTERN...` rebuilds the compiler and runs the targeted tests whose names
   match.
   Before pushing a compiler change: `python3 tools/changed_tests.py --run` runs every targeted
   test whose C or error the change altered (it compares what this compiler and `origin/main`'s
   write for each test; a minute or two), so a test with an unrelated name isn't missed and CI
   isn't the first to run it.
5. Attack the feature: write targeted tests (see "Writing tests"), and keep doing rounds until
   one finds nothing. Report every round's findings honestly, and don't count your own test
   mistakes as findings. Audit new C in each round (`try.sh` does): the gate fails on any warning,
   and newer gcc turns some (incompatible pointer types) into errors.
6. Run the **full gate** (in the background) once per batch of features, before syncing or
   packaging, not after each one: `tests/gate.sh`. It must print GATE PASSED. It takes about 12
   minutes when most programs' C hasn't changed since the last gate (binaries are cached in
   `~/.cache/vu-gate` by what they're made from) and about 26 when everything is rebuilt, as after a
   runtime change. Nothing CPU-heavy runs while it does: it already uses every core, and several
   checks measure time and fail on a starved machine.

CI on a pull request is the quick tier (`tests/quick.py`), meant to take 5 minutes: only the suites and targeted
tests whose C the change alters, each program built once with the sanitizers (`SUITE_QUICK=--san`), and a
sample when nearly every program's C changes (its summary says how many affected tests were left out). It never
runs `run_split.sh`, `run_differential.sh`, `run_mt.sh`, `run_wasm.sh` or `run_memo.sh` whole. A merge then has the
whole gate run on main (one at a time, for the newest merge). For a risky change, run it all first:
`gh workflow run gate.yml --ref BRANCH`. A new suite that only builds programs of the repository goes in
`PROGRAMS` in `tests/quick.py`, and its time in `tests/quick_times.tsv`.

Batching branches: `tools/combine.sh [--prs 12,14] NEW BRANCH...` merges several pushed
branches into one new branch (worktree `../vu-NEW`, off `origin/main`) with one rebuild, so the
batch costs one CI run. CHANGELOG conflicts keep both sides, the generated files take ours and are
rebuilt, any other conflict stops it; new targeted tests whose numbers clash are renumbered above
the highest. It prints the `run_quick.sh` pattern and the `gh pr create` command without running
them. `--no-build` skips the rebuild (then build and commit the seed yourself).

## Speed rules

- Check, don't build: `./vu check FILE` (milliseconds; every compile error comes from the
  front end). For the compiler's own source: `compiler/vuc check compiler/vuc.vu` (0.4 s).
- **Never edit the repo while a gate runs.** The suites read `compiler/vuc` and the test files
  mid-run; edits make the results meaningless. Work in a copy (`cp -r` into the scratchpad) or a
  worktree, and copy back after.
- Don't re-run the full gate to check one fix: use `run_quick.sh` with a pattern.
- Long suites go in the background; wait with a `run_in_background` `until grep ...; do sleep 10; done`.

## The compiler's source

- `compiler/build.sh` joins the parts into `compiler/vuc.vu` (Vu has no modules for the
  compiler's own source yet): edit the parts, never `vuc.vu`.
- The C runtime and the code templates (lists, maps, boxes) are plain C in `compiler/rt/`.
  `tools/gen_runtime.vu` turns them into `runtime_gen.vu` (build.sh runs it); holes in templates
  are written `@@NAME@@`.
- vuc caches types by `node.id`; nodes it creates itself get negative ids (`synth_node`), and each
  module's parser starts at `index << 32`.
- Types are strings: `Int`, `[T]`, `{K: V}`, `T?`, `Chan[T]`, struct and enum names, `!T` for a
  result (`!T#E` for throws E), `~void`, `~nil`.

| file | what |
|---|---|
| `c1_front.vu` | lexer, parser, string helpers, `report` |
| `c2_types.vu` | checker state, `collect`, `tn`, `ct`, `resolve`, generics, scopes, `declare`, `read_check`, `write_check`, `move_place` |
| `c3_expr.vu` | `place`, `gen`, `value`, `coerce`, `bw_begin`/`bw_end` (borrowing), `effects`, `g_*`, `g_call` |
| `c3b_calls.vu` | `call_user`, `fs_call`, `os_call`, built-ins, `str_method`, JSON |
| `c4_stmt.vu` | `stmts`, `hoist_tries`, `s_*`, `if_chain`, `last_use`, `stmt_value` |
| `c5_build.vu` | `gen_fn`, `gen_consts`, `build`, `load_program`, module resolution (`res_*`), `main` |
| `c6_pkg.vu` | packages: `vu.pkg`, `vu get`, `vu.lock`, capability grants; `native_flag` |
| `c7_fmt.vu` | `vu fmt`, `vu test`, `vu lsp` |
| `c8_report.vu` | `vu build --report`: the table of optimizations and the runtime names each leaves in the C (add a row with a new optimization) |
| `rt/*.c`, `rt/help.txt` | the C runtime, templates, and the help text |

## Writing Vu (including the compiler's own source)

- Every string interpolates: literal braces are doubled, even inside nested strings
  (`"{id("}}")}"`). Strings may appear inside `{...}`.
- `else` (a fallback for a call that can fail, or for a nil optional) binds loosest: inside a
  larger expression, put it in parentheses: `print((f() else "?") + "!")`. Not in a condition.
- `a if c else b` is an if expression (only the chosen value is computed).
- `match` works on enums, calls that can fail, and Int, Byte or Str values (literal arms and a `_`).
- Moving: `let y = x` moves lists, structs and enums. `let y = s.field` of a non-Str value is
  a read-only view that freezes `s` until the block ends (so `s.push`/`s = ...` fail). Copy
  the fields you need (`let n = s.name + ""` for a Str, an index loop for lists) when you'll
  change `s` in the same block.
- Passing a variable to an `own` parameter moves it; a Str used again is copied.
- `var` parameters need `&` at the call, and a `&` argument can't appear twice in one call
  (use a separate statement).
- Locals may shadow functions and built-ins, but then those functions can't be called in that
  scope.
- Not allowed as names: `type`, `throws`, `by` (keywords). Consts are numbers, Bools or text.
  Code after `while true:` (with no break) is unreachable, and that's an error.

## Writing tests

- Targeted tests (`tests/targeted/N_name.vu`) start with two header lines:
  `# attack: ...` and `# expect: output TEXT` / `reject MSG` / `panic MSG` (a kind and a
  message: `# expect: reject` alone is read as an output test). The header shifts every
  reported line by **2**: write expected line numbers after counting it.
- `output` compares stdout exactly, as one string: print one line, mind trailing spaces.
- Compute expected values by running a Python equivalent, never by hand.
- Multi-file programs go in `tests/modules/NAME/` (`main.vu` has the header).
- Debugging and command-line behavior: `tests/run_debug.py`, `tests/run_cli.sh`.
- Memory that must stay bounded (resident memory read from /proc): `tests/memory/*.vu`, run by
  `tests/run_memory.sh` (plain release builds only: sanitizers keep freed memory in quarantine).
- Network servers: `tests/net/*.vu`, driven by Python clients in `tests/run_net.py`. A server's
  stdout reaches a pipe only at exit, so wait for the listening socket, not a "ready" line.
- Lexer and parser edge cases go in `tests/selfhost/`, with their expected result in
  `tests/selfhost/expected.tsv` (`tests/run_selfhost.sh` explains the columns).
- Calling C: `tests/ffi/NN_name/main.vu` with glue in `tests/ffi/glue/`, checked by `tests/run_ffi.py`.
- JSON: `tests/run_json.sh` runs the json example on generated documents, and `from_json`/`to_json`
  (`tests/json/typed.vu`) against a Python model of the same types (`typed_model.py`). Run fuzz
  builds with the suites' options (`LSAN_OPTIONS=use_poisoned=1` for pool builds; TSan with
  `CC=clang` and Archer, as `run_targeted.sh` does), or they report false leaks and races.

- Protocols: `run_ws.py` (WebSockets, against Python's `websockets` asyncio client: its threaded
  client loses handshakes over TLS on its own), `run_h2.py` (HTTP/2 with hand-built frames and the
  known attacks), `run_pg.sh` (a throwaway PostgreSQL cluster), `run_pkg.sh` (git repositories as
  package sources), `run_tools.py` (vu test, vu lsp).
- Other machines: `run_arm64.sh` (qemu-user; it can't report a failed exec from posix_spawn, so
  one test is skipped there) and `run_macos.sh` (builds only, with zig).
- A test server's stderr goes to a pipe read only at its exit: logging a lot from one fills the
  pipe (64 KB) and blocks the server, which looks like a hang. Send it to a file when debugging.

- Tasks run on several threads: `tests/run_mt.sh` repeats every task program under
  ThreadSanitizer (`CC=clang ./vu build --tsan`). A sanitizer run that can't start (a wrong
  suppressions path makes TSan exit with 66 before running anything) must count as a failure,
  never as "no reports": check the exit code and the output, not just the absence of warnings.

## The tools written in Vu

`ts/` (vtsc, vlint, vknip) and `golint/` (vgolint) each have a `NOTES.md`: where every rule and
helper lives, how their pipelines fit together, and the parity loop against the tool they
replace. Read it before exploring the sources. For vlint, `ts/oxprobe.sh` runs oxlint and vlint
on probe folders and prints only the differences (`./oxprobe.sh --saved probes/*` checks the
saved ones). To find a definition: `./vu def NAME FILE.vu` (every module the program loads);
`./vu check --dups FILE.vu` lists functions defined under the same name in several modules.

## Docs

After a feature: `SPEC.md` (the language, short, examples first) and `CHANGELOG.md` (what
changed, measured numbers, the attack rounds with what each found). `README.md` is an
introduction, not a history: update it only when what it says about the language stops being true
(a feature, a limit, a current benchmark number). Claims must be measured
or checked. Say so when something wasn't.
