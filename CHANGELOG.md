# Vu changelog

How Vu got where it is, round by round: what each round added, what the attack rounds found, and
the numbers as they were measured at the time. Later rounds sometimes changed earlier numbers, and
notes marked **Later** say so. For an introduction to the language, see [README.md](README.md);
for the language itself, [SPEC.md](SPEC.md).

The first sections (Results through LLM tokens) are the comparison from rounds 1 and 2.

## Releases

**0.4.0** (2026-12-01): rounds 31 to 34 and the speed rounds after them. Every web route says who may call it (`web.Anyone`,
`web.SignedIn`, `web.Only`), or it doesn't compile; packages can't get a capability they weren't
granted through callbacks, interfaces, closures or the command line; the HTTP client never connects
to cloud metadata addresses, and `get_public` keeps user URLs off private networks. **Breaking:**
`web.get` and the other route functions take a Who before the handler. `vu speedup FILE.py:FUNC`: a slow Python function ported
to Vu (by a model, a coding agent or you), checked to give the same answers as the original on
thousands of generated inputs (floats to the last bit), measured, and swapped in only when it's
faster, with everything the Vu version can't take still running the Python. Ports of
`difflib.get_close_matches` and of jellyfish's string distances measured 6.7 to 13.2 times faster than
the Python (and faster per call than jellyfish's Rust extension). The language gained `s.codes()` and
Float methods for the C math library (the same bits as Python's `math`), and an exported function
that throws returns a panic as its error instead of ending the program that loaded it. `pg` keeps a
prepared statement per SQL text (point selects 2.90 s to 1.66 s), and under concurrent load it served
1.1 to 1.26 times the queries of Go's pgx on a third less CPU (`bench/pg/concurrent.sh`). CI runs in
parallel (47 minutes to about 10).

Since the first notes for 0.4.0 (round 34, and the speed rounds): struct fields take defaults (`limit: Int = 10`),
so a field added at the end needs no change where the struct is built; `vu def NAME FILE.vu` finds a
definition in every module a program loads and `vu check --dups` lists functions defined in several;
`vu check --pure` and read-only `Shared` values. Most of the work went into making the same programs
faster without changing them, each measured against the release before it (instructions retired on
an Apple M1 Max): a loop that searches a list through an index (14.5 G instructions to 0.024 G), pure
calls computed once outside the loop (19.2 G to 0.2 G), loop nests tiled (a 1024 matrix product
22.6 G to 2.2 G), maps and unordered loops run in parallel, Int lists kept narrow, byte scans 16
bytes a step (a byte search 90% fewer instructions, header parsing 37%), `from_json` reading only the
fields the program reads (an HTTP server answering JSON +16% requests a second), JSON decoded a word
at a time (1.30x on varied documents), `s = s[a..b]` reusing the string's own buffer (a tokenizer
1.24x), bounds checks taken out of loops whose counters step by a constant (a two-list strided loop
1.15x with clang, 1.38x with gcc), and thread-locals reached without a call on macOS.

**0.3.0** (2026-10-31): rounds 25 to 30. The first release with prebuilt binaries (Linux x86-64
and ARM64, and macOS on Apple silicon, all three tested in CI on every push), an installer
(`curl -fsSL https://vulang.org/install | sh`) and a Homebrew formula. For backends: `vu new app`
and `vu new api` write an app with accounts on PostgreSQL, ready for Railway; the standard library
gained `auth` (Django-compatible password hashes, sessions, CSRF), `jobs` (background jobs in
PostgreSQL), `migrate`, `stripe`, `s3`, `mail` (SMTP and Resend), `ai` (Anthropic and OpenAI, with
streaming), server-sent events, CORS, rate limits and metrics in `web`; and `pg` gained connection
pools, transactions, rows read into structs (`query_as`), COPY and LISTEN/NOTIFY, reading 200,000
rows 2.6 times faster than asyncpg. MCP servers in Vu, each checked answer by answer against the
reference server: filesystem, time, fetch, git and sqlite, with the modules they needed (`dir`
folders as capabilities, `mcp`, `stdio`, `json`). Builds: an edited 20,000-line program rebuilds in
0.83 s (split, cached C), `vu build --lib` makes shared libraries, and lists pass to C as pointers.
The language: `else` after a call that sets a value or returns nothing, function values with `var`
parameters, and `?` inside a call's own arguments. Changes that can break 0.2.0 code:
`http.Request` has a `peer` field (a `Request` built by hand needs one more argument, `""`).

**0.2.0** (2026-10-28): rounds 17 to 24. The language gained methods (`x.f()`), `"""` strings and
text constants, wrapping operators and list slices, `own` parameters in function types, moving what
a `match` on a call binds, `select` over channels and a connection, and generic interfaces. The
standard library: `sqlite`, PostgreSQL over TLS, time zones, an HTTP client that keeps connections
and speaks HTTP/2 (with requests multiplexed by `fetch_all`), WebSocket routes in `web`, zlib
compression, file uploads, `heap`, `sort(by:)` and `sort(key:)`, Unicode normalization and character
classes. Tools: `vu build --wasm`, `vu build --profile`, a package registry (`vu search`, `vu add`,
`vu publish`), and hover, definition and completion in `vu lsp`. Changes that can break 0.1.0 code:
`h2.serve_conn` takes an `http.Site` (`http.serve` and `web.serve` are unchanged); `ws.Socket` and
`web.App` have more fields (made with `ws.accept`/`ws.connect` and `web.app()`, as before, they're
unaffected); a `match` on a call that binds a value now owns it (code that compiled still does).

**0.1.0** (2026-10-28), the first tagged release: everything through round 16. The language
(ownership without annotations, enums, generics, interfaces, closures, typed errors, capabilities,
tasks and `par` loops, JSON, C calls), the compiler (self-hosted, compiling to C; `check`, `run`,
`build`, `fmt`, `test`, `get`, `lsp`, `new web`, and a WebAssembly build for the browser), and the
standard library (`http` with HTTP/2 and TLS, `web`, `ws`, `pg`, `re`, `zlib`, `path`, `cli`, `time`,
`log`). Linux on x86-64 and ARM64. Versions below 1.0 may change the language incompatibly; the
changelog says when they do. `vu version` prints the release.

## Rounds 1–2: results

All runs: Linux cloud VM, 2 vCPUs, single-threaded, median of 5, `-O3 -march=native`.
C, C++, Rust and Go are the same programs as the earlier comparison (the upstream sources
from hanabi1224/Programming-Language-Benchmarks, plus single-threaded C and C++
binary-trees ports in `bench/`). Every program's output matches the reference output.

### Speed

| | binary-trees (depth 20) | n-body (50M steps) |
|---|---|---|
| C | 6.43 s, 130 MB | 2.36 s |
| C++ | 7.16 s, 132 MB | 2.55 s |
| Rust | 8.22 s, 130 MB | **1.71 s** |
| Go | 15.29 s, 186 MB | 2.85 s |
| **Vu** | **2.50 s, 66 MB** | 2.46 s |
| Vu `--malloc` | 5.44 s, 130 MB | — |

- **binary-trees: Vu is about 2.6x faster than C and uses half the memory.** Most of
  that comes from the default allocator: freed tree nodes go onto a per-type free list
  and are reused, and new nodes are carved from 1 MB blocks. Because the compiler
  proves no node is referenced after it's freed, this needs no checks and is always safe.
  With plain `malloc`/`free` (`--malloc`), Vu is still faster than C here. I haven't
  isolated why; likely candidates are that each tree's root lives on the stack and
  children are allocated before their parent.
- **n-body: Vu matches C but is about 45% behind Rust.** I tested where the gap comes
  from. Restructuring the Vu program the way the Rust one is written, removing bounds
  checks, and fixing the body count at 5 each changed little. A hand-written C
  translation of the Rust program, compiled with gcc or clang 18, lands at 2.2–2.7 s,
  not Rust's 1.7 s. The most likely explanation is that rustc 1.97's newer LLVM optimizes
  this loop better, but I haven't confirmed that. Building with `CC=clang` gives 2.1–2.4 s.
- **Update: Vu now uses strict floating point** (no fused multiply-add), so a program
  gives bit-identical results on every machine, as in Rust. This was required for
  mandelbrot's output to be correct, and it slows Vu's n-body to 3.10 s (C 2.42 s,
  Rust 1.82 s in the same session).
- **Later (2026-10-26): the strict-FP explanation above was wrong.** Rust also uses strict
  floating point and was the fastest, so the lack of fused multiply-add isn't what puts Vu behind.
  Re-measured with `bench/compare.sh`, Vu's n-body is 5.33 s against C 3.08 s and Rust 2.59 s:
  slower than in these rounds, and being investigated.

### Four more benchmarks

Every language runs the same algorithm, single-threaded. Sources are in `bench/`:
upstream programs where they matched (spectral-norm C/Rust/Go, nsieve all four),
straight ports otherwise. C and C++ mandelbrot are built with `-ffp-contract=off`,
because without it they print the wrong hash.

| | spectral-norm 8000 | nsieve 13 | fannkuch-redux 11 | mandelbrot 8000 |
|---|---|---|---|---|
| C | 3.14 s | 1.57 s | 2.44 s | 3.44 s |
| C++ | 3.44 s | **1.42 s** | 2.68 s | **3.33 s** |
| Rust | **3.03 s** | 1.68 s | 2.65 s | 3.39 s |
| Go | 3.21 s | 1.50 s | 2.60 s | 3.47 s |
| **Vu** | 3.18 s | 1.58 s | **2.35 s** | 3.40 s |

All five land within about 15% of each other on every one of these four, which is
expected for simple loops that the C compiler and LLVM both optimize well. Vu's one
weak spot is memory: mandelbrot used 124 MB against about 13 MB for the others, because
Vu has no byte type and stores each pixel byte as an 8-byte `Int`. **Later:** round 3 added `Byte`, and mandelbrot
now uses 18 MB.

Tokens (same method as below):

| | spectral-norm | nsieve | fannkuch-redux | mandelbrot |
|---|---|---|---|---|
| C | 491 | 194 | 379 | 426 |
| C++ | 437 | 320 | 317 | 421 |
| Rust | 450 | 173 | 316 | 367 |
| Go | 399 | 174 | 385 | 353 |
| Vu | **351** | **115** | 366 | 1520 (296 without MD5) |

Vu writes MD5 itself because it has no library yet. fannkuch-redux is longer in Vu than
in C++ or Rust because those use built-in `reverse` and `rotate`.

### Compile time (full build, optimized)

| | binary-trees | n-body |
|---|---|---|
| C | 0.20 s | 0.13 s |
| C++ | 0.61 s | 0.35 s |
| Rust | 0.20 s | 0.23 s |
| Go | 0.17 s | 0.20 s |
| Vu | 0.24 s | 0.17 s |
| Vu `--debug` | 0.11 s | 0.13 s |

Vu's own front end takes about 2 ms. The rest is gcc. These programs are too small
to show the compile-time differences that appear in large projects.

### The edit-and-test loop

What matters day to day is the time from a change to a result. `vu check` stops after
Vu's front end, which is where every compile error comes from, and `vu run` now builds
unoptimized (`-O0`) because gcc compiles that several times faster. `vu run --release` and
`vu build` still optimize. Measured with the self-hosted compiler (`compiler/vuc`):

| | before | now |
|---|---|---|
| check the JSON parser for errors (~300 lines) | 0.95 s (only a full build would tell you) | **0.008 s** (`vu check`) |
| check the compiler itself for errors (6,000 lines) | 17 s | **0.14 s** (`vu check`) |
| change the JSON parser, rebuild and run it | 0.95 s (`-O3`) | **0.26 s** (`vu run`, `-O0`) |
| `tests/run_tests.sh` (34 programs, all through `vu run`) | 13.4 s | 11.7 s (`vu.py`), 8.2 s (`vuc`) |

The trade-off: an `-O0` program runs slower, often 3–10x, so for timing or heavy tests use
`--release`. `tests/run_cli.sh` checks these rules with a stand-in C compiler that records
the flags it gets, so it would catch `check` calling gcc or `run` building optimized.

### LLM tokens

Comments stripped, each file run through its standard formatter (clang-format, rustfmt,
gofmt), then counted with the GPT-4o (o200k) tokenizer. Claude's tokenizer isn't
public, so this is a proxy.

| | binary-trees | n-body |
|---|---|---|
| C | 376 | 1413 |
| C++ | 327 | 1675 |
| Rust | 440 | 1551 |
| Go | 363 | 1362 |
| **Vu** | **255** | **1074** |

Vu needs about 22–42% fewer tokens than the other four. About 600 of the n-body tokens
in every version are the same planet constants.

## Round 3: bytes, strings, threads, overflow checks, capabilities

New in the language: `Byte`, `Str`, `write()` for raw output, `par for` loops that the
compiler proves free of data races, integer overflow that stops the program, and the `Fs`
file capability (see `SPEC.md`).

**Mandelbrot memory: 124 MB to 18 MB.** The bitmap is now `[Byte]` instead of `[Int]`.

**Cost of overflow checks: about zero, except nsieve.** Same programs, built by the
compiler before and after this round (median of 5):

| | wrapping | checked |
|---|---|---|
| binary-trees 20 | 2.78 s | 2.44 s |
| n-body 50M | 3.04 s | 3.08 s |
| nsieve 13 | 1.68 s | 1.87 s |
| fannkuch-redux 11 | 2.74 s | 2.66 s |

Differences under about 5% are within run-to-run noise here. nsieve's 11% is the one
measurable cost.

**Multithreaded, 2 vCPUs** (same algorithm everywhere; C and C++ use OpenMP, Rust scoped
threads, Go goroutines):

| | mandelbrot 8000 | spectral-norm 8000 |
|---|---|---|
| C | **1.69 s** | 1.92 s |
| C++ | 1.72 s | 1.93 s |
| Rust | 1.79 s | **1.80 s** |
| Go | 1.88 s | 2.32 s |
| Vu | 1.82 s | 2.08 s |

Both are close to a 2x speedup over one thread in every language. Vu's `par for` costs
something when it can't use more threads: spectral-norm built with `par` and run on one
thread takes 4.07 s, against 3.40 s without `par`. The loop body optimizes less well once
OpenMP moves it into a separate function. A static schedule was slower still (2.77 s on
2 threads), so Vu keeps the dynamic one.

## Round 4: enums, errors, maps, and a real program

Three features the self-hosted compiler will need, then one real program to see whether
the ownership rules are livable. Details are in `SPEC.md`.

- **Enums with `match`:** `type Token:` with variants like `Num(value: Int)` or `End`.
  `match` must cover every variant (or have `_`), and its bindings borrow like `if v = ...`.
- **Error values:** a function marked `throws` can `fail "message"`. Callers must handle
  it with `f(x)?` (pass it on), `f(x) else default`, or `match f(x):` with `ok(v)` and
  `err(e)` arms; an unhandled call doesn't compile. File operations now fail this way
  instead of panicking.
- **Maps:** `{Str: Int}`, insertion-ordered, with a random-keyed SipHash so attacker-chosen
  keys can't force collisions.

### The real program: a JSON parser

`examples/json.vu` reads a JSON file, prints a summary, and can print it back in compact
form (255 lines without comments). Malformed input gives `error: <what> at byte N` and exit
code 1. It's an enum tree (`Obj` holds a `{Str: Json}` map), a recursive-descent parser in
functions marked `throws`, and a depth limit of 1000 so hostile input can't exhaust the
stack.

**Correctness.** `tests/run_json.sh` (84 checks) does three things:
- generates random documents (all escapes, surrogate pairs, emoji, ints, floats from 1e-30
  to 1e30, nesting) and checks the parser reads exactly the values Python's `json` reads,
  with floats compared bit for bit;
- feeds 15 malformed documents, each of which must give its specific error;
- feeds 100,000 levels of nesting.

Every run is also checked under AddressSanitizer, LeakSanitizer and UBSan, with both
allocators. That includes the error paths, where `?` unwinds through recursive frames
holding half-built trees.

**Speed** on a 50 MB file of 160,000 records, parsing into a generic tree and counting the
nodes, single-threaded. Times are ranges over interleaved runs on a noisy machine:

| | time | memory |
|---|---|---|
| Rust (serde_json, insertion-ordered maps) | 0.90–1.07 s | 550 MB |
| **Vu** | **1.13–1.47 s** | 520 MB |
| Go (encoding/json) | 1.11–1.37 s | 330 MB |
| Python (json, C scanner) | 1.55–2.05 s | 424 MB |

Vu and Go trade places between runs. Vu's memory is high because every map key is its own
allocation and every object is a hash map: about 100 bytes per entry, plus an index. (The
memory follow-up below brings Vu to 392 MB.)

#### Memory follow-up: why Vu used more than Go, and two compiler fixes

Measured sizes: one Vu `Json` value took 56 bytes, Go's 16. Rust's `serde_json::Value` is
32 bytes by default and 72 with insertion-ordered maps, which is what my Rust benchmark
used. Vu's value was big because an enum is as large as its largest variant, and `Obj`
held the 48-byte map header inline, so even `null` cost 56 bytes. Each key was also copied
into the map and the original freed, and my parser copied the whole 50 MB file.

- **Large enum payloads go behind a pointer.** In an enum that moves (rather than being
  copied), a variant whose payload is over 24 bytes, when some other variant is smaller, is
  allocated separately from Vu's per-thread node pool. `Json` shrank from 56 to 32 bytes;
  only objects pay one extra allocation. Plain-data enums are still copied inline.
- **Map keys move on their last use.** `m[k] = v` moves `k` into the map when `k` is a
  string owned by the current block and not mentioned again in it. Otherwise it's copied.
  If the check were ever wrong, `k` is marked moved, so a later use is a compile error, not
  a memory error.
- **My program:** `parse` took the text as a borrowed parameter, so the `Parser` needed its
  own copy. `main` now moves the file contents into the `Parser`.

Interleaved runs on the same file, on a more loaded machine than the table above, so the
absolute numbers are higher:

| | time | memory |
|---|---|---|
| Rust (serde_json default: sorted maps) | 0.77–0.92 s | 370 MB |
| Rust (serde_json, insertion-ordered maps) | 1.21–1.31 s | 550 MB |
| **Vu, after** | **1.33–1.34 s** | **392 MB** |
| Vu, before | 1.54–1.89 s | 520 MB |
| Go (encoding/json) | 1.67–1.86 s | 331 MB |

Vu now matches insertion-ordered serde_json on time, is faster than Go, and is about 1.55x
behind default serde_json (it was 1.8x). Of the 128 MB saved, 81 MB came from the two
compiler changes and 47 MB from not copying the file. Two things still separate Vu from
Go's 331 MB: every short string is its own allocation of at least 32 bytes (Go has no
per-allocation header), and a map entry is 96 bytes against Go's 32. Keeping short strings
inside the string value itself, and slimming map entries, are the next steps.

#### Speed follow-up: where Rust's lead came from

Against default serde_json, all of the gap was CPU time in the program (system time was
equal). Vu made 4.4 million mallocs and 1.0 million reallocs; Rust made 2.9 million and
0.1 million. Three changes:

- **`for k, v in m:`** goes through keys and values together. The JSON walk had used
  `for k in m: m[k]`, which hashed every key a second time. `for k, var v in m:` changes
  values in place (the map is locked for the loop), which also removes the old friction
  that values couldn't be updated while looping.
- **Strings start at exactly the size needed** instead of 16 bytes, so a string built once
  (a slice, a parsed token) is one allocation; one that keeps growing doubles from there.
- **`int(s[a..b])` and `float(s[a..b])` read the slice in place** instead of copying it into
  a temporary string first: 1.5 million fewer allocations in this file.

| | time | allocator calls |
|---|---|---|
| Rust (serde_json default) | 0.78–0.87 s | 3.0 million |
| **Vu, now** | **1.04–1.23 s** | 5.2 million (2.9 M malloc, 1.3 M realloc) |
| Vu, before | 1.24–1.41 s | 6.4 million |
| Rust (insertion-ordered) | 1.27–1.42 s | — |
| Go | 1.76–2.15 s | — |

Vu is now about 1.4x behind default serde_json (it was 1.8x), and faster than both
insertion-ordered serde_json and Go. Reallocs went up: strings with escape sequences grow
piece by piece from an exact first allocation. What's left is mostly the scanner itself:
every byte read is bounds-checked, often twice through `peek()`, where serde_json's string
scanner is a tight table lookup.

#### Closing the gap: parity with serde_json

Callgrind on a 5 MB file put Vu at 460 million instructions against Rust's 304 million.
The difference was in three places: `strtod`/`strtol` (72 M), the allocator (150 M against
95 M), and the byte scanner. Five changes:

- **Number parsing without libc.** `int(s)` is a direct digit loop. `float(s)` tries
  Clinger's exact fast path, then the Eisel–Lemire algorithm (its 128-bit power-of-ten table
  is only emitted into programs that parse floats), and only falls back to `strtod` for the
  rare cases neither can decide. Checked against Python's `float()` on 3 million random
  hard cases: 0 mismatches.
- **Small maps don't hash.** A map with at most 16 entries is a plain array searched
  linearly, with no index and no hashing. Most JSON objects are small. It switches to the
  hashed index at the 17th entry.
- **Cheaper checks gcc can remove.** Adding a constant uses `a > INT64_MAX - c` instead of a
  general overflow check, and an index check is `i < 0 || i >= len`. gcc now hoists both out
  of the scanner loops: about 4 instructions per input byte.
- **Fewer reallocations.** Maps grow 4 → 12 → ×1.5, and `s.reserve(n)` / `xs.reserve(n)`
  exist. String reallocations on the file went from 255,000 to 11, and list reallocations
  now match Rust's almost exactly (97,468 against 97,472).
- **Stack canaries:** measured, made no difference, kept.

Twelve interleaved runs on the 50 MB file:

| | median | fastest | memory |
|---|---|---|---|
| Rust (serde_json default) | 0.607 s | 0.573 s | 370 MB |
| **Vu** | **0.607 s** | **0.572 s** | **370 MB** |

The six benchmarks were unchanged or slightly faster (for example binary-trees 2.78 →
2.65 s, nsieve 2.63 → 2.50 s, fannkuch 2.57 → 2.50 s; mandelbrot 3.46 → 3.51 s is noise).
The program itself changed in small ways: local indexes in the inner loops, and reserving
at the first escape sequence in a string.

**Was it livable?** Mostly yes. Building the tree was natural: children are moved into
their parents, `match` borrows, and the parser threads `var p: Parser` through every call
(25 `&p` at call sites, which is noisy but makes every mutation visible). I fought the
checker once: a helper took a `Json` parameter and tried to return it, which is moving out
of a borrow. Restructuring it made the code clearer. The rest of what I hit:

| Friction | Resolution |
|---|---|
| No `'\r'` escape | **added** `\r` to strings and Byte literals |
| Couldn't read a file path from the command line | **added** `arg(i, "default")` returning a Str |
| `fs.read` of a missing file crashed the program | **changed:** file operations are now error values |
| `{x}` printed Floats with 6 digits (1234567.891 → `1.23457e+06`) | **changed:** shortest text that reads back exactly, as in Python |
| No way to turn text into a number, so my float parsing was off in the 17th digit | **added** `float(s)` and `int(s)`, which can fail and round correctly |
| `m["k{i}"] = v` was rejected | **fixed:** computed keys work for inserting and for reading plain values |
| `out += s[a..b]` copied the slice twice | **optimized:** appends straight from the source, safe even when it's the same string |
| `items.push(value(&p)?)` isn't allowed | kept: `?` must start a statement (one extra line) |
| A variant can't be called `Bool`; a local can't be called `text` when a function is | kept: renamed to `Flag` and `lit` |
| String literals can't go inside `{...}` | kept for now; it caught me 4 times writing tests |

### Other fixes from this round

- **Stack overflow:** deep recursion (a recursive-descent parser on `[[[[...`) used to die
  with a bare SIGSEGV. It now stops with `panic: stack overflow (recursion too deep)` and
  exit 101, on `par` worker threads too. It uses an alternate signal stack, the way Rust
  does it.
- **Maps** grow by 1.5x from 4 entries instead of doubling from 8. On the JSON file that
  cut memory from 650 MB to 520 MB and time by about 10%.
- **A regression I caused and fixed:** the stack guard first ran once per `par` iteration,
  which made spectral-norm 2.2x slower (gcc stopped optimizing across the call). It now
  runs once per thread. All six benchmarks are back within noise of the previous compiler.

## Self-hosting

`compiler/vuc.vu` is a Vu compiler written in Vu: lexer, parser, type and ownership
checker, C code generator and build driver. Vu has no modules for the compiler's own source yet,
so it lives in six parts (`compiler/c1_front.vu` … `c5_build.vu`) plus the runtime, which
`compiler/build.sh` joins into one file. The C runtime and code templates are plain C files in
`compiler/rt/`; `tools/gen_runtime.vu` (a Vu program) embeds them.

```
compiler/bootstrap.sh       # cc compiler/vuc_seed.c -> compiler/vuc (what ./vu does the first time)
compiler/build.sh           # vuc builds itself, the result builds itself, and that builds itself
                            # again: the last two must give identical C. Then it's installed, and
                            # its C becomes the new seed.
tests/run_selfhost.sh       # the fixed point, the seed rebuilding the same compiler, and 67 edge cases
```

**History: two compilers.** Until 2026-10-26 the language also had a Python compiler, `vu.py`,
the original bootstrap. Every feature was written in it first and then ported, and the two had
to produce byte-identical C and error messages for every test, example, module program and
`vuc.vu` itself (the last full comparison: 665 of 665 files identical). That comparison found
real bugs early on (rounds 22 and 23 below), but later it mostly caught places where the two
copies had drifted apart, at the cost of writing every feature twice. The compiler is now only
`vuc`. The edge cases from those rounds stay as tests, with their results recorded in
`tests/selfhost/expected.tsv`. `vu.py` is in `attic/`, retired.

**Speed.** The front end (everything except gcc):

| Input | `vu.py` | `vuc` |
|---|---|---|
| `compiler/vuc.vu` (6,059 lines) | 400 ms | 167 ms |
| `examples/json.vu` | 15 ms | 7 ms |
| `examples/nbody.vu` | 4.3 ms | 1.2 ms |

Building the compiler itself takes 14 s at `-O3` and 3.4 s with `--debug`. Nearly all of
that is gcc compiling 14,600 lines of C.

### What writing a compiler in Vu was like

A compiler is the kind of program Vu was least designed for: one big mutable state, trees
everywhere, lots of strings moving between tables. It worked, and the friction was
specific enough to fix:

| Friction | Resolution |
|---|---|
| `let name = node.name` was rejected (moving a Str out of a field); 67 `+ ""` copies are still in the source from before the fix | **changed:** a Str that can't be moved is copied |
| `let kids = node.kids` was rejected for the same reason, so I copied lists or indexed in place | **added** let views: a read-only view, with the owner frozen until the block ends |
| No way to take a value out of a `var` parameter | **added** `swap(&a, &b)` |
| No `pop`, no exit codes, no stderr, no argument list, couldn't run gcc | **added** `xs.pop()`, `exit(code)`, `eprint(s)`, `args()` and the `Os` capability (`os.run`, `os.env`, `os.clock`), plus `fs.temp_dir()` |
| With the default 8 MB stack, `vuc` stopped with a stack-overflow panic on 3,500-level nesting and on a 20,000-term `+` chain, both of which `vu.py` accepts | **changed:** `main` runs on a 256 MB stack (reserved, not committed); both now compile |
| Parameters can't be owned (moved in) | kept: a `var` parameter plus `swap`, or the caller builds the value |
| A local can't share a name with a top-level function (`stmts`, `arg`) | kept: renamed |
| Literal braces in strings must be doubled (`"{{"`) | kept: 117 lines of the C generator need it, and forgetting is a compile error, not a silent bug |
| No modules | kept for now: `build.sh` joins the parts |

Writing a second compiler was also the best test of the first. Comparing the two found
real `vu.py` bugs that 23 rounds of attacks hadn't (see rounds 22 and 23):

- `0x_` crashed `vu.py`, and `vuc` accepted it as 0. Now it's an error in both.
- `vu.py` accepted Unicode digits (`٣`) as numbers and Unicode spaces as whitespace,
  because Python's regular expressions and `strip()` are Unicode-aware by default.
- Errors inside `{...}` in a string were reported on line 1.
- A long `a + a + ... + a` chain hit Python's recursion limit.

## Round 5: built for the model that writes it

A model doesn't mind typing; what costs it is a wasted compile-and-fix round, an unfamiliar
name, or a bug it can't see. This round goes after those.

### Debugging: errors and panics a model can act on

- **Panics name the line and the chain of calls.** In quick builds (`vu run`, `--debug`)
  each function keeps a frame on a per-thread shadow stack, so a panic prints
  `at deep.vu:5 in third`, then `called from deep.vu:9 in second`, and so on. Deep recursion
  is collapsed into one line with a count, and a panic in a `par` worker leads back to the loop.
  Optimized builds compile the frames away and report the panic's own line.
- **`--json`** turns compile errors and panics into one JSON object per line on stderr, with
  file, line, message, the source line, and the backtrace. `VU_PANIC=json` does the same for
  any binary at run time.
- **gdb, sanitizers and core dumps point at Vu lines**: the generated C carries a `#line`
  directive before every line. That grew the C for the compiler from 14,600 to 37,700 lines
  and `-O0` builds by about 8%.

Rounds 25–31 attacked this. They found, and I fixed:

| Round | Found |
|---|---|
| 25 | a panic in a `par` worker didn't show where the loop was; a file over 16.7 million lines could make the reporter read past its file table (the line is kept in 24 bits; such files are now an error); an off-by-one in my own new limit |
| 26 | JSON with invalid UTF-8 in a message wasn't valid JSON; `vu.py` crashed on a source file that wasn't UTF-8 while `vuc` accepted it; `vu.py` crashed on a missing file; a lone `\r` and raw carriage returns in strings meant different things to the two compilers |
| 27 | **a data race in the new reporter:** several `par` workers panicking at once shared its buffer, which could garble the report or overflow the buffer. Reports now take a lock, and exactly one is printed |
| 28 | my round-27 fix cleared the buffer in the stack-overflow handler before taking the lock, so a second overflowing thread could wipe the first one's report |
| 29 | `exit(3)` in one worker racing a panic in another could print a panic report but exit with 3. `exit` takes the same lock now |
| 30 | `panic()` cut its message at the first zero byte (an old bug: it went through `printf`'s `%s`) |
| 31 | **0** |

### Python's helpers, with Python's names

`s.split()`, `s.split(sep)`, `sep.join(items)`, `s.strip()` (and `lstrip`, `rstrip`, with an
optional set of characters), `s.startswith(p)`, `s.endswith(p)`, `sorted(xs)`,
`sorted(xs, reverse: true)`, `xs.sort()`, `min(xs)`, `max(xs)`, and `min`/`max` of more than
two numbers. They behave as in Python, including the edge cases: `"".split(",")` is `[""]`,
`"aaa".split("aa")` is `["", "a"]`, an empty separator is an error, sorting is stable even
reversed, and strings sort by code point. A call to a Python method Vu doesn't have yet, like
`s.lower()`, gets a message listing what `Str` does have.

Rounds 32–33 attacked them with 38 programs: every edge case above checked against Python,
20,000 random Ints, NaN and negative zero, zero bytes, sorting while a loop borrows the list,
sorting inside `par`, temporaries under AddressSanitizer, and a million-piece split to rule out
quadratic time. Round 32 found that Vu printed a NaN with its sign bit set as `-nan` (Python
prints `nan`), and that the unknown-method message talked about lists when the value was a
string. Round 33 found nothing.

### Owned parameters

`fn add(var lx: Lexer, own tok: Token)` takes ownership of `tok`: the function can store it,
return it or change it, and frees it otherwise. The argument is moved, exactly as by `let`.
Three details make it hard to trip over:

- A `Str` variable that is used again is copied instead of moved, so `shout(name)` followed
  by `print(name)` just works; a string used for the last time is moved, with no copy.
- The move happens after the other arguments are evaluated, so the very common
  `consume(items, items.len)` works. Borrowing the same list in another argument is still an
  error, since the callee would hold a pointer into a list it owns.
- Moving a borrowed parameter now says how to fix it: "declare the parameter
  'own xs: [Int]' to take ownership".

The self-hosted compiler uses an owned parameter itself, where it used to need a workaround.

### Modules

`import geo` reads `geo.vu` next to the importing file; `from geo import area, Point` brings
names in bare. Inside the compiler, everything module `geo` defines becomes `geo__name`, so
the checker and code generator see one program and nothing clashes, and a single-file
program compiles to exactly the C it did before. Errors, panics, backtraces, JSON reports and
gdb all name the right file: a line number carries its file's index in its top bits, the
same encoding the runtime uses. Modules may import each other in cycles; `match` arms name
variants bare (or `geo.Circle(r):`, as models used to Rust's `Shape::Circle` write them); and
constants are evaluated in the order they use each other, across files. `tests/run_modules.sh`
runs 37 multi-file programs and 6 generated cases (up to the 127-module limit).

### Small frictions, gone

- **`?` anywhere in an expression.** `items.push(parse(&p)?)` and `add(num(a)?, num(b)?)`
  now compile. Each `?` becomes a hidden `let` just before its statement, in the order
  written. Where that would change what runs, it's an error that says so: after a call to
  its left, on the right of `and`/`or`, in an `else` fallback, or in a `while` condition. An
  `elif` condition's `?` runs only when the earlier conditions were false.
- **Locals can shadow functions, constants and built-ins** (`let text`, `let max`). This
  rule cost me four compile errors while writing this round's changes to the compiler.
  Calling the shadowed function says exactly that.
- **String literals inside `{...}`**, as in Python 3.12: `"{m["k"]} {", ".join(xs)}"`.

### Rounds 34–44

| Round | Focus | Found |
|---|---|---|
| 34 | owned parameters (16 attacks) | a string passed to two owned parameters of one call was "moved twice"; moving a `let` view gave a message about borrowing |
| 35 | owned arguments moved last (7) | **an accepted double move:** `take(items, take(items, 0))`. Memory-safe only because moves zero their source; the deferred move now re-checks |
| 36 | owned arguments with `?`, `else`, `match` (5) | **0** |
| 37 | modules (25) | a module defining `print` would silently replace the built-in inside it; constants from imported modules weren't known yet; a module used but not imported gave "unknown name" |
| 38 | module ordering, qualified arms (6) | constants across modules depended on import order |
| 39 | constants across cycles (5) | ordering by file can't be right for cycles: constants are now ordered by what they use |
| 40 | names with underscores (4) | `geo.__helper` was shown as `geo..helper` |
| 41 | module types, gdb across files (3) | **0** |
| 42 | the frictions (21) | a `?` in an assignment's target would have run before the value, which Vu computes first |
| 43 | `?` with `elif`, `&` arguments, nested strings (5) | `?` in an `elif` wasn't supported; a hoisted call was still counted as changing a borrowed argument |
| 44 | `?` in chains, matches, nested strings, owned parameters (5) | **0** |

As before, my own test mistakes are not counted. There were several: wrong line numbers
after the test header, and `else` used inside an expression, where it has never been allowed.

## Round 6: networking and an HTTP benchmark

Vu had no networking, so a web server needed a new capability. `Net` (`fn main(net: Net)`) is
a TCP server as an event loop: `net.listen(port)`, `net.wait()` returns a connection with data,
`net.recv(c)`, `net.send(c, data)`, `net.close(c)` (see SPEC.md). The runtime uses epoll; the
Vu program does the HTTP. It follows the other capabilities: a function can only reach the
network if it's handed the `Net`. Connections are Int ids, so the runtime checks every id it's
given: a made-up or closed id stops the program instead of reading another file.

`bench/http/server.vu` is a 40-line HTTP/1.1 server (keep-alive, pipelining, requests split
across reads) that answers "Hello, World!".

### The benchmark

One test for every language: 50 keep-alive connections requesting `/` for 10 seconds, measured
with wrk. This machine has 2 cores, so the server is pinned to one and wrk to the other.
`bench/http/run.sh` runs each server 3 times and reports the median run.

The comparison that's fair to the languages is "raw": the same minimal server (find the
blank line, send the canned reply) written over plain TCP in Go and TypeScript. The standard
HTTP servers (Go's `net/http`, Node's `http`, `Bun.serve`) parse every header and add their
own, so they do more work per request; they're listed for reference.

| Server | Requests/s | p50 | p99 | Server CPU | Requests per CPU-second |
|---|---|---|---|---|---|
| **Vu** (`server.vu`) | **96,360** | **0.28 ms** | **1.41 ms** | 79% | **121,974** |
| Go, raw TCP, 1 thread (`goraw/`) | 85,373 | 0.41 ms | 2.40 ms | 91% | 93,816 |
| TypeScript on Bun, raw TCP (`server_raw.ts`) | 66,633 | 0.57 ms | 3.41 ms | 94% | 70,886 |
| TypeScript on Node 22, raw TCP (`server_raw.ts`) | 54,085 | 0.73 ms | 2.80 ms | 96% | 56,338 |
| TypeScript on Bun, `Bun.serve` | 58,014 | 0.70 ms | 2.47 ms | 95% | 61,067 |
| Go `net/http`, `GOMAXPROCS=1` | 26,587 | 1.82 ms | 5.41 ms | 97% | 27,409 |
| TypeScript on Node 22, `http` | 18,334 | 2.80 ms | 10.13 ms | 98% | 18,708 |

How to read it:
- At this speed, the load generator is part of the limit: wrk used 94% of its core while
  driving the Vu server, and Vu's server used 79% of its own. So the requests/second column
  understates the gap at the top, and the last column (requests divided by the server's CPU
  time) is the better measure of the work each server needs per request.
- Runs vary by about 10% on this machine (Vu's three runs: 99,709, 80,442 and 96,360). Vu
  against raw Go is within that noise on requests/second; it isn't on CPU per request or p99.
- Raw Go starts a goroutine per connection and the Go scheduler multiplexes them; Vu's loop
  is a single thread calling epoll directly. That's most of the difference, and it's a
  difference of design as much as of language.

### Rounds 45–47

| Round | Focus | Found |
|---|---|---|
| 45 | `Net` in the checker, and runtime basics (16 targeted programs, a new suite of 18 checks with Python clients: 3000 connections, 3 MB echoes, 8 MB replies to a slow reader, resets, pipelining, requests sent one byte at a time) | net calls inside a `par` loop were refused with a misleading message about half the time, when the loop's iteration ran on the main thread; the check now asks OpenMP whether it's inside a parallel region. My first test for closing connections with events still queued **passed even with the fix removed**, because epoll happened to deliver events in a harmless order; it now stops the server and orders the events so that, without the fix, it fails every time |
| 46 | running out of file descriptors, modules, all checks under AddressSanitizer/UBSan | **at the descriptor limit, `wait` spun at 100% CPU** on a listener it couldn't accept from; the listener now pauses until a connection closes (measured: 97 ticks of CPU per second before, 0 after) |
| 47 | half-closed connections, both compilers again | **0** |

`tests/run_net.sh` runs 21 checks, on plain builds and again under AddressSanitizer/UBSan,
with either compiler.

### The JSON benchmark

The second test makes each language do real work per request: `POST /order` with a 5.8 KB
order (`bench/http/order.json`, 30 items, escapes and non-ASCII text). The server parses it,
totals it, and replies with a JSON summary that must match `expected.json` byte for byte
(`check.py` verifies every server before it's timed). Each language uses its standard JSON:
Vu's `json` module (written in Vu, from `examples/json.vu`), Go's `encoding/json`, and
JavaScript's built-in `JSON.parse`/`JSON.stringify`. `TEST=json bench/http/run.sh`. Every
server here used 97–99% of its core, so these numbers measure the servers, not wrk.

| Server | Requests/s | p50 | p99 |
|---|---|---|---|
| **Vu** | **15,679** | **2.74 ms** | **6.15 ms** |
| TypeScript on Bun, `Bun.serve` | 12,258 | 4.14 ms | 6.71 ms |
| TypeScript on Bun, raw TCP | 10,903 | 4.41 ms | 9.33 ms |
| TypeScript on Node 22, raw TCP | 9,543 | 4.81 ms | 9.25 ms |
| Go, raw TCP | 8,409 | 6.03 ms | 15.77 ms |
| TypeScript on Node 22, `http` | 7,328 | 6.44 ms | 23.36 ms |
| Go `net/http` | 6,025 | 8.34 ms | 20.14 ms |

What this does and doesn't show:
- Go's `encoding/json` decodes through reflection and is known to be slow; faster Go JSON
  libraries exist and weren't tried. Rust (serde_json) isn't in the table yet, and on the
  50 MB file earlier it was as fast as Vu.
- Vu's HTTP handling is about 100 lines: no chunked bodies, timeouts, header limits or TLS.
  The raw-TCP servers in Go and TypeScript do the same minimal handling.
- Everything ran on one core, which suits single-threaded event loops.

**Short strings were the cost.** Before this round Vu served 11,316 requests/s. Callgrind on
the parse showed about half the instructions in malloc and free: some 400 calls per order,
mostly short strings (keys, values). Strings of up to 256 bytes now take their buffers from
per-thread free lists by size class (16 to 256 bytes): parsing the order went from 43 to
27 µs, and the server from 11,316 to 15,679 requests/s (+39%). On the 50 MB file nothing
changed: 369 MB both ways, and the same time within noise.

### Memory

`bench/http/mem.sh`: resident memory idle, at the peak of 5 seconds of the JSON test, and
the extra per connection with 5,000 idle keep-alive connections open.

| Server | Idle | JSON peak | Per idle connection |
|---|---|---|---|
| **Vu** | **1.7 MB** | **1.8 MB** | **~0 KB** |
| Go, raw TCP | 6.5 MB | 16.9 MB | 14.4 KB |
| Go `net/http` | 7.1 MB | 13.2 MB | 18.7 KB |
| TypeScript on Bun, `Bun.serve` | 26.6 MB | 39.3 MB | 0.1 KB |
| TypeScript on Bun, raw TCP | 30.9 MB | 49.8 MB | 1.7 KB |
| TypeScript on Node 22, raw TCP | 69.1 MB | 83.1 MB | 2.2 KB |
| TypeScript on Node 22, `http` | 72.1 MB | 91.0 MB | 7.4 KB |

Vu has no runtime beyond a small C library and no garbage collector (values are freed when
their owner goes out of scope), so peak memory stays near the live data. Its server keeps
nothing per connection unless a request is half-received. Go's ~15 KB per connection is
mostly the goroutine's stack. Kernel socket buffers aren't in any of these numbers.

### A memory leak in the node free lists

Checking the new string free lists against `par` loops found an older bug. Each type of
tree node has a free list per thread. When `par` workers built trees and the main thread
freed them, the main thread's list kept growing while the workers carved new nodes: a test
went from 6 MB to 250 MB over 360 rounds, without end. The new string lists had the same
flaw.

- **Nodes:** at the start of every `par` loop each thread hands its free lists to a shared
  pool, and a thread that runs out takes up to 1,024 nodes from it before carving new ones.
  The same test now stays at 4.3 MB. A first version counted nodes on every allocation and
  free; that cost 30% on a parallel tree benchmark and about 20% on binary-trees, so it was
  replaced. The final version costs nothing per operation: binary-trees and the parallel
  tree benchmark run at their old speed.
- **Strings:** in a program with `par` loops, each list keeps at most 4,096 buffers and
  returns the rest to `free`.

`tests/run_memory.sh` runs both cases and fails with either fix disabled. ThreadSanitizer
reports no races in the shared pool, and reports 8 when its lock is removed.

### Rounds 48–49

| Round | Focus | Found |
|---|---|---|
| 48 | the JSON server: bodies by `Content-Length`, pipelined POSTs, requests in 1 KB pieces, mixed-case headers, malformed and oversized lengths, a JSON error followed by a good request; seven servers checked byte for byte against a Python reference | **0** in Vu. One friction for a model that knows Python: a format spec is `{x:.1}`, and Python's `{x:.1f}` is a parse error |
| 49 | the string free lists: every size class, growth across classes, `s += s` at boundaries, reuse across lengths, strings and nodes moving between `par` threads | **the unbounded node free list above** (a bug from an earlier round), and the same flaw in the new string lists |

My own test mistakes this time: a made-up expected hash, a wrong sum, and an attack line
that wrapped onto a second line, which the runner then read as the expectation.

## Round 7: what a production backend needs

Asked what Vu would need to run a real backend service, I listed five things and built them in
this order: calling C, lightweight tasks, outbound connections with timeouts and TLS, types for
errors and data (optionals of any type, typed errors, JSON), and a standard library (time,
logging, an HTTP server and client).

### Calling C

```
extern "sqlite_glue.c":
  link "sqlite3"
  type Db drop vu_db_close
  fn db_open(ffi: Ffi, path: Str) -> Db throws
```

C functions are declared in Vu and their glue is compiled with the program. Calling one needs
the `Ffi` capability, which only `main` can hand out, so a function's signature still shows
everything it can reach. Opaque handles get a destructor and follow the same ownership rules
as other values. `tests/run_ffi.sh` runs 33 checks.

### Tasks

`spawn f(args)` starts a task: a coroutine with its own 8 MB stack (reserved, not touched until
used, with a guard page), scheduled on the main thread (since round 8, on one thread per core:
see "Tasks on every core"). Network calls, `os.sleep` and channel
operations wait without blocking other tasks, so a server is written one connection at a time
in plain blocking style. Channels (`chan(n)`) carry values between tasks; a deadlock is
reported with the line where each task waits. The benchmark server now uses one task per
connection, and serves as fast as the event-loop version it replaced (101.7k vs 96k
requests/s on the hello test).

### Outbound connections and timeouts

`net.connect(host, port)` (DNS runs on a helper thread so other tasks keep going), and every
`accept`, `connect`, `recv` and `send` takes `timeout:` in seconds.

### TLS

`net.tls_connect(host, port, ca:, timeout:)` and `net.tls_listen(port, cert:, key:)` give the
same `Conn` and `Listener` as plain TCP, so `recv`, `send` and `accept` don't change. It's
OpenSSL, linked only into programs that use TLS. Certificates and keys are PEM text, so reading
them from disk still needs `Fs`. The client always checks the certificate and the host name;
there is no switch to turn that off. A server's handshake happens in the connection's own task,
so a slow client can't stall `accept`. OpenSSL's socket layer writes with `write()`, which raises
SIGPIPE when the peer is gone, so Vu gives it a small BIO that sends with `MSG_NOSIGNAL`, as
plain `send` does.

`tests/run_tls.sh` (30 checks, plain and under ASan) uses Python's `ssl` module as the other
side: interop both ways, chains through an intermediate CA, ECDSA keys, SNI, wrong or untrusted
certificates, plain HTTP sent to the TLS port, a silent client, a handshake cut off halfway, a
reset while the server is sending 2 MB, 200 connections at once, and 100 Vu client tasks.

Memory, measured with `bench/http/tls.sh` (1000 idle TLS connections, after one request each):

| Server | Idle | Per idle TLS connection |
|---|---|---|
| **Vu** | **6.6 MB** | **26.2 KB** |
| Go, `crypto/tls` | 7.4 MB | 43.7 KB |

Vu's figure is with `SSL_MODE_RELEASE_BUFFERS`, which hands OpenSSL's buffers back while a
connection is idle (36.6 KB without it), at a cost within run-to-run noise.

Speed, from the same script: `GET /` over HTTPS with keep-alive (50 connections, one core
each, median of three 10 s runs) on a quiet machine: **Vu 80,897 requests/s, Go 76,108**. An
earlier run while the test gate was using the same cores gave 43k and 44k, so this is the
number taken alone. One fix came from looking at it: after each TLS record, `recv` read again
and found the socket empty, one wasted system call per request; it now stops after a short
record with nothing left to decrypt (in the numbers above; its effect alone wasn't measured).

### Types for errors and data

- **Optionals of any type:** `Int?`, `Str?`, `[T]?`... (before, only structs and enums).
- **Typed errors:** `throws E` with an enum `E`, `fail Bad(...)`, and `match` on the value
  (see SPEC, Typed errors).
- **JSON for any type:** `from_json(text, Order)` and `to_json(x)`, with the decoder and
  encoder for each type generated at compile time (see SPEC, JSON).

The JSON benchmark's server now reads the order with `from_json` into four small types and
writes the reply with `to_json`, in 44 lines instead of 65, types included (`bench/http/server.vu`; the
version that walks a tree of JSON values is `server_tree.vu`). Same machine and settings as
before (one core, 50 connections, 3 runs of 10 s, median):

| Server | Requests/s | p50 | p99 |
|---|---|---|---|
| **Vu, `from_json`/`to_json`** | **25,792** | **1.89 ms** | **3.94 ms** |
| Vu, tree of JSON values | 17,858 | 2.60 ms | 6.11 ms |
| TypeScript on Bun, raw TCP | 15,559 | 2.92 ms | 6.89 ms |
| Go, raw TCP | 9,932 | 5.05 ms | 11.85 ms |

The typed decoder is 44% faster than the tree because it builds no intermediate values:
fields go straight into the struct, and fields the type doesn't have are skipped without
being stored. Go and Bun still use their standard JSON (`encoding/json`, `JSON.parse`), which
is how most code in those languages is written; Go has faster libraries that weren't tried.

### The standard library

`std/` holds modules written in Vu, found by `import` when there's no file of that name next to
the importing one (see SPEC, The standard library):

- `time`: UTC dates from `os.time()`, ISO 8601 and HTTP dates, and RFC 3339 parsing. It was
  checked against Python's `datetime` on 20,000 random times from year 1 to 9999.
- `log`: timestamped lines on standard error, or one JSON object per line.
- `http`: an HTTP/1.1 server (request by request, without closures) and client, over TCP or
  TLS. `tests/run_http.sh` runs 64 checks, plain and under ASan. curl works with it too: a
  3 MB upload, a chunked upload, HTTP/1.0, HEAD, and query decoding.

`bench/http/server_std.vu` is the benchmark server written on `http`. The cost of the library,
in instructions per request counted with callgrind (one connection, 2000 requests, so the
counts don't depend on machine load):

| | Hello | JSON order |
|---|---|---|
| `server.vu` (its own minimal HTTP code) | 3,732 | 165,465 |
| `server_std.vu` (`http` module) | 8,700 | 174,802 |

The library does more per request: it checks every header line, lowercases names, enforces the
limits, and builds a `Request` value. Against the JSON work that's 6%. Through wrk on one core (quiet machine, median of three runs):

| Server | Hello req/s | Hello req per CPU-second | JSON req/s |
|---|---|---|---|
| Vu, own HTTP code (`server.vu`) | 121,467 | 148,130 | 25,506 |
| Vu, `http` module (`server_std.vu`) | 132,421 | 147,134 | 23,986 |
| Go, raw TCP | 112,124 | 118,025 | 9,488 |

The hello test is limited by wrk (the servers use 82–95% of their core), so its requests per
CPU-second are the fairer figure: the two Vu servers are the same there. The JSON test, where
each server uses its whole core, shows the library's 6%.

**Interpolating an Int no longer calls printf.** The profile showed `vfprintf` as the biggest
single cost in the std server. A plain `{n}` (an Int or Byte with no format spec) now appends
its digits directly, and other conversions format into a stack buffer in one pass instead of
two. That takes the raw server's hello from 4,771 to 3,732 instructions per request (−22%),
and helps every program that builds strings with numbers.

### Attack rounds since round 49

As before, each feature got targeted attacks until a whole round found nothing. My detailed
notes of the earlier rounds were lost when the session's context was reset, so this table
lists findings by feature rather than by round number.

| Feature | Found |
|---|---|
| Calling C | a forged handle (an integer passed where a handle goes) gave an unclear message; a C function named like a C keyword or with Vu's reserved prefixes (`vu_`, `fn_`, `drop_`) broke the generated C. Both are now compile errors that say why |
| Tasks | **a deadlock report showed one task's line with another task's backtrace**; LeakSanitizer reported false leaks when `main` exited with tasks still waiting (their stacks are now registered as root regions); in pool mode, ASan's fake stacks hid task locals from the leak checker |
| Optionals | list and map literals didn't work where an optional was expected (`let xs: [Int]? = [1]`) |
| Ownership | a value bound by `if`/`match` couldn't be moved out, and the message ("this function only borrows it") was wrong for match bindings; the message now says what happened and `else return` / `else break` / `else continue` were added so the usual fix reads naturally |
| JSON, round 1 | **a module's enum variants were written as `"geo.B"`** instead of `"B"`; `from_json(s, Int?)` didn't parse (the second argument is now parsed as a type, so `Int?`, `[T?]` and `{Str: [geo.Point]}` all work); messages for enums listed the wrong variants; an error deep in nested data built a 15 KB path (now cut to the innermost 200 bytes); a type with no JSON form deep inside a struct didn't say which field |
| JSON, round 2 | **0**: boxed enum variants, places and slices as arguments, `?` hoisted out of `push`, a loop that fails halfway, a `par` loop (clean under ASan, pool mode and TSan) |
| JSON, found by the gate | **two problems both rounds missed**, caught by the gate's audit of the generated C with `-Wall -Wextra`: encoders took `const T *`, which for an optional `T` is an incompatible pointer type (a warning in gcc 13, an error in gcc 14); and a program that used `to_json` but no `from_json` called the float parser without declaring it (also an error in gcc 14). Both fixed, and the audit is now part of every attack round |
| TLS, round 1 | an unhandled `net.tls_connect(...)` said "Net has no .tls_connect()" instead of "can fail, so handle its error" (a second list of net functions didn't have the new names) |
| TLS, round 2 | **0**: chains, ECDSA, SNI, 100 concurrent Vu clients, ASan and pool-mode builds |
| `http`, round 1 | **a header section over 64 KB was accepted when it arrived in one read** (the limit was only checked while waiting for more); HTTP/1.0 keep-alive replies didn't say `Connection: keep-alive`, and HEAD replies carried a body (`reply` now takes the request) |
| `http`, round 2 | **a pipelined request could hang its connection**: after a read moved the buffer, the server waited for a byte count measured from the old start; **reading a request piece by piece rescanned everything each time** (a 60 KB header section sent one byte per read: 2.32 s of CPU before, 0.81 s after); a second `Transfer-Encoding` header was ignored (request smuggling) |
| `http`, round 3 | `Expect: 100-continue` wasn't answered, so curl paused a second before every upload over 1 MB; a request with two `Host` headers was accepted; a connection kept the buffer of its last request while idle (20 connections after 5 MB uploads: 181 MB, now 25 MB) |
| `http`, round 4 | **0** in the module; the round used the new `else fail` in the library itself |

The JSON work is also checked by a differential fuzzer in `tests/run_json.sh`: 12,000
generated documents (byte-level mutations, and well-formed documents with wrong types,
missing, extra and repeated fields) decoded by Vu and by a Python model of the same types,
which must agree on every document, in plain, ASan and pool-mode builds.

`else fail value` was added because I reached for it twice while writing `std/http`: after a
call that can fail, `else` can now also fail the enclosing function, like `else return`.

Frictions noticed while writing the library, not yet changed: `x += f()?` is refused for a Str
`x` but accepted for an Int; a `var` argument needs the whole variable, so `&r.rs` next to
`r.buf` in one call is refused (a `swap` around the call works); a call that returns nothing
can't be written `return f()`.

My own mistakes in these rounds, none counted as findings: a fuzz harness run without the
LeakSanitizer option the suites use, which reported the string free lists as leaks; a model
that accepted numbers too large for a Float; a checker comparing `3e10` with `30000000000` as
text; TSan run with gcc instead of clang and Archer, which reports libgomp's barriers as
races; several expected strings typed by hand instead of computed; test certificates without
the key-usage extensions Python 3.13 requires; a test whose client and server timeouts were
equal, so either could fire first; `else` inside an argument and an interpolation; a
Content-Length overflow I introduced while restructuring (caught before it was tested); and
measuring HTTPS speed while the gate was using the same cores.

## Round 8: generics, closures, tasks on every core, shared values, and one compiler

### One compiler

Every feature used to be written twice, in `vu.py` and in `vuc`, which had to make byte-identical
C. Most of my turns went to the second copy and to keeping the two in step, so the Python
compiler is retired (to `attic/`) and `compiler/*.vu` is the only compiler. It is bootstrapped
from `compiler/vuc_seed.c`, the C it makes of itself (65,000 lines, 3.7 MB), so a C compiler is
all that's needed. `compiler/build.sh` rebuilds it in about 40 s and only installs the result if
it reaches a fixed point. Before closures were added, the full gate passed on the single compiler
(every suite; the one failure was a test written for closures).

`tests/try.sh FILE.vu` now runs the steps every attack test needs (check, a quick run, an
ASan/UBSan/LeakSanitizer run that must print the same, and the C audited with the gate's
warning flags) and prints one summary.

### Generics

`fn largest[T](xs: [T], better: fn(T, T) -> Bool) -> T?` and `type Pair[A, B]:` (see SPEC.md).
Type arguments are inferred from arguments and from the expected type, and each use makes a
separate copy of the function or type, checked on its own. The generic parts of
`tests/targeted/` (410–427), `tests/modules/42_generics` and `43_generic_layout` cover them.

| Round | Found |
|---|---|
| 1 | `match` arms in a generic enum's copies used the wrong name prefix; passing `Fs` or a call that returns nothing gave a misleading inference message; the hint named the wrong type parameter; **a function calling itself with ever bigger types (`f[[T]]` from `f[T]`) took 91 s to be refused** (now: nesting is limited to 32, copies to 2,000) |
| 2 | the expected type didn't reach a generic call through `?` and `else` (`let xs: [Int] = load()?`) |
| 3 | **0** |

### Closures

`fn(x) => x * k` borrows what it captures and can't outlive it; `own fn(x) => x + n` owns
copies and is an ordinary value (fields, lists, maps, channels, `spawn`). Named functions are
values too, and nested `fn name(...):` statements are closures with a block body (SPEC.md has
the rules). A function value is three words (the C function, the captured variables, and the
function that frees them); a call through one is an indirect C call. On a 200-million-step
loop of a dependent multiply and modulo, calling the step function directly, through a named
function value, and through a closure capturing a local all took 0.87 s. gcc can see which
function is called there, so this shows the calls add nothing when it can, not the cost of a
call it can't resolve.

| Round | Found |
|---|---|
| 1 | **a closure that returned a borrowing closure (`fn() => fn() => k`) returned a pointer into its own stack frame**: its result type was inferred as the borrowing type, so nothing refused it; **a list or map literal of borrowing closures made a list that could outlive them** (it was only refused later, by a mismatch reading "expected [fn() -> Int], found [fn() -> Int]"); a generic call couldn't infer `T` from a closure passed for a plain `T` parameter; copies of generics made for function types were shown by their C names (`ident.G12_FP1_3_IntInt`); a closure as a `const` was accepted and then reported as an unknown function. Messages: a closure's arguments were named `'#1'`, `?` in a closure said "a function marked throws", and a closure for `fn()` whose body is a value said "this line computes a value" |
| 2 | **`spawn f(x)`, where `f` is a local closure, would have spawned the top-level function named `f`** instead (found reading the code; the test only showed a misleading message). Now an error that says how to run a closure in a task |
| 3 | a borrowing closure given an optional type got a type-mismatch message instead of the one that explains borrowing |
| 4 | **0**: closures in generic structs and maps, typed errors passed on through a closure field, function values of functions taking capabilities, extern signatures |

47 targeted tests cover closures (428–474), each run under ASan, UBSan and LeakSanitizer and
audited with `-Wall -Wextra`. One rule is stricter than it needs to be: a closure inside a
`par` loop can't capture the list the loop splits, even if it reads only its own element.

Frictions from writing the closure code in Vu itself, not yet changed: `throws` is a keyword,
so it can't be a field name; `m.get(k, default)` refuses Str values; and passing a Str
variable to a struct literal moves it, so `oty + ""` is needed to keep using it.

### Tasks on every core

Tasks used to share the main thread. Now there is one task thread per core the program may use
(it follows `taskset`; `VU_THREADS=n` overrides it), each with its own scheduler, poller and
timers. New tasks go to the threads in turn and stay on theirs, so a task's thread-local state
(its call stack for backtraces, its allocator free lists, OpenSSL's error queue) never changes
under it, and the code generated for tasks didn't change. What threads share is locked or atomic:

- channels have a lock, and waking a task on another thread puts it on that thread's queue and
  signals the thread's eventfd if it's asleep in `epoll_wait`;
- a socket is watched by the poller of the thread whose task last waited on it, and moves when a
  task on another thread uses it; the waiting task and the pollers hand off through atomics, so
  readiness that arrives just before a task starts waiting isn't lost;
- a socket freed while another thread's poller might still hold an event for it is freed only
  after every poller has finished the batch of events it was handling;
- deadlock detection counts the tasks that can still run, across all threads;
- `print` and `eprint` write each line in one piece.

| Measured (2 vCPUs, quiet machine) | 1 thread | 2 threads |
|---|---|---|
| 8 tasks, each 50 M steps of an LCG, results over a channel | 1.14 s | 0.57 s (2.0x) |
| HTTP hello, `bench/http/mc.sh` (median of 3 × 10 s, wrk -t2 -c50 on the same 2 cores) | 125,747 req/s | 147,173 req/s |
| HTTP JSON (5.8 KB order parsed, totalled, answered) | 25,934 req/s | 59,335 req/s |

Go on the same runs: raw TCP hello 121,664 (GOMAXPROCS=1) and 125,786 (2); JSON 10,167 and
21,393; `net/http` with GOMAXPROCS=2: 53,771 hello and 14,966 JSON. On two cores wrk competes with
the server for the same cores, so these show how each scales, not its peak; the JSON gain past
2x for Vu is likely an artifact of how the two wrk threads and the server's threads share the
cores, not something to expect elsewhere. The single-core numbers above (Results) are unchanged:
`bench/http/run.sh` pins each server to one core, and Vu then starts one task thread.

| Round | Found |
|---|---|
| 1 | **values freed on a thread whose task never waits piled up**: a task receiving boxed values from another thread kept their nodes on its own free list while the sender carved new ones (158 MB after 200,000 messages; now a list past 4,096 nodes goes back to the shared pool: bounded, and `tests/memory/tasks_cross_thread.vu` checks it); the thread count ignored `taskset`, so a server pinned to one core ran two task threads on it; **the DNS helper thread could write to its eventfd after the task had closed it and freed the lookup** (a race that predates multi-core: the helper was always a real thread), and my first fix of it lost the wake-up instead (lookups timed out); a socket made from a dup'ed eventfd stayed in the epoll set after it was closed, so a later event could name freed memory (found reading the code; sockets now leave the epoll set explicitly); the remote queue's head was read atomically but written plainly (reported by ThreadSanitizer, harmless on x86-64, fixed). **And the test suite's ThreadSanitizer checks had never run**: `run_targeted.sh` passed the suppressions file by a relative path after changing directory, so every TSan run exited at startup and counted as clean. Fixed; all 38 par and spawn programs with output now pass under TSan for real |
| 2 | **0**: tasks spawning tasks from every thread (a 4,095-task tree), a deadlock reached by the last sender exiting, a listener accepting on a worker thread, `eprint` from 16 tasks, under ASan and TSan 5 times each |
| 3 | **0**: a sender blocked on a full channel while the only receiver sleeps on another thread, and 40 runs each of the producer, ping-pong, close, timeout and sleep tests in optimized builds looking for a false deadlock or a hang |

`tests/run_mt.sh` runs every task program with output 10 times under ThreadSanitizer and 10 times
optimized, and checks that 16,000 lines printed by 8 tasks at once all arrive whole. The network
suites (`run_net.sh`, `run_tls.sh`, `run_http.sh`) now also run under ThreadSanitizer.

### Shared values, signals, and stopping gracefully

`share(v)` makes a `Shared[T]`: one value that tasks on every thread read at once, with no locks,
because nothing can change it (writes, `push`, `&`, `var` bindings and moves out of it are compile
errors). It's freed with its last handle. That's what a server needs for its configuration and,
with closures, for its handler: `http.serve(net, os, port, handler, grace)` is now in the standard
library. It runs one task per connection on every core, and on SIGTERM or SIGINT stops accepting,
lets requests in progress finish, closes idle connections, and returns. Under that, `os.signals()`
delivers SIGTERM, SIGINT and SIGHUP on a channel instead of ending the program, and `ch.closed()`
lets one closed channel tell many tasks to stop.

`run_http.py` checks the graceful stop with both signals: a request in progress gets its whole
answer, an idle keep-alive connection is closed, new connections are refused, and the server returns
(exit 0); a request that never finishes is given up after the grace period. Stopping a server
built on `http.serve` under wrk load (50 connections) took 0.08 s from SIGTERM to exit. The hello
benchmark's `server_std.vu` rewritten on `http.serve` (pinned to one core, 3 runs of 5 s each) did
155k, 177k and 116k requests/s against 167k, 115k and 144k for its own accept loop: no difference
this machine can measure (runs vary by about 25%).

| Round | Found |
|---|---|
| 1 | **watching for signals turned deadlock detection off for the whole program** (my first design counted the signal thread as a task that could always wake someone, so a task stuck on any other channel hung silently). Now only a task waiting on the signal channel itself counts as wakeable; the message for a borrowing closure in a `Shared` value talked about connections |
| 2 | **0**: `if var`, `for var`, `match var`, `swap` and a generic function reaching into a `Shared` value (all refused), a channel kept in a `Shared` value used from every thread, a tree of `Shared` nodes sharing a leaf read by 10 tasks, optional and generic `Shared` fields, 40 signals at once, a stop under load |

My own mistakes in these rounds, not counted: a test of `closed()` whose tasks never waited, so it
hung (a task that never waits keeps its thread, as SPEC.md says); and, worse, a change I made to
`tests/gate.sh` that read the suites' exit codes wrongly, so a failing suite could still print
GATE PASSED. One `run_debug.sh` check failed once in that run, while my hung test was using both
cores; it passed in 3 reruns. The gate now fails on any suite's failure again.

## Round 9: what was missing for real services

The list after round 8, in order: the slowdowns, interfaces, Unicode text, packages, a PostgreSQL
client; then ARM64 and macOS, `vu fmt`/`vu test`/`vu lsp`, tasks that move between threads, hashing,
regular expressions, paths, argument parsing, WebSockets and HTTP/2.

### Language

- **Interfaces** (`interface Shape:` / `impl Shape for Circle:`): calls are resolved at compile time
  when the type is known, through a table of functions when it isn't (`[Shape]`), and generic
  bounds (`[T: Shape]`) check that a type implements one.
- **Text as UTF-8**: `upper`/`lower` with Python's full case mapping (Unicode 15.1 tables),
  `chars`, `char_count`, `ord`, `chr`, `find`, `count`, `replace`, `sub in s`, `is_utf8`, each
  checked against Python on random text.
- **`opt else default`** reads an optional the way `else` already handled a failing call, with the
  same ways to leave (`else return`, `continue`, `fail`, `panic`); and `else` now works inside
  arguments, parentheses, list and map literals and interpolations. I added it because I kept
  writing it while building the standard library in this round (four times before it existed),
  which is the best evidence I have that an agent will too.
- **`x in xs`** for lists of numbers, Bools and strings.
- **`const` parameters**: the argument must be text written in the program. `pg.query` takes its
  SQL this way, so SQL built from input doesn't compile.
- Hashing and encoding built-ins (SHA-256, SHA-1, HMAC, PBKDF2, random bytes, base64, hex), `fs.list`,
  `mkdir`, `exists`, `remove`, `rename`, `os.output`, `os.read_stdin`, and `assert`.

### Tools and packages

- **Packages**: `vu.pkg` lists sources (any git URL or a folder) and versions; `vu get` fetches them
  and writes `vu.lock` with each package's commit and a SHA-256 of its files, which every build
  checks. A package only gets the capabilities its line grants (`fs net os ffi`), and an `extern`
  block needs `ffi`, so a dependency that starts reading files stops the build until you allow it.
- **`vu fmt`**, **`vu test`** (each `fn test_...` in its own process), **`vu lsp`** (diagnostics
  and formatting for editors).
- **Machines**: Linux on ARM64 (the whole targeted suite under qemu) and macOS on ARM64 and x86-64
  (built with zig's cross compiler, linked except for TLS; not run on a Mac yet).

### Standard library

`pg` (PostgreSQL: SCRAM sign-in, parameters only), `re` (Python's syntax and results in linear
time), `path`, `cli`, `ws` (WebSockets), and HTTP/2 in `http` (prior knowledge, and ALPN over TLS).
`re` is slower than Python's C engine on ordinary patterns: `findall` over 870 KB of text took
0.18 s for `[a-z]+` (Python 0.07 s) and 0.20 s for `\w+@\w+\.com` (0.055 s), and 0.028 s for
`(\d+)` (0.051 s); skipping to bytes a match can start with made it 1.4–8x faster than it first was.

### Tasks that move

A thread with nothing to do now takes new tasks (ones that haven't started) from a busy thread.
Measured with 200 short tasks queued behind one that computes for 0.9 s on a 2-core VM: they all
finish after 0.28 s with this, and after 1.03 s without (`tests/mt/steal.vu`, which checks the
order in `run_mt.sh`). Only tasks that haven't started move: a C compiler may keep the address of a
thread-local variable in a register across a call, so a task stopped partway through a function
must resume on its own thread. ARM64 showed this; x86-64 had hidden it.

### The slowdowns

`bench/compare.sh` again, same 2-vCPU VM (about 10% slower than in round 8 for every language), median
of 5, seconds:

| | binary-trees 20 | n-body 50M | fannkuch-redux 11 | nsieve 13 | mandelbrot 8000 (2 threads) | spectral-norm 8000 (2 threads) |
|---|---|---|---|---|---|---|
| C | 12.32 s, 130 MB | 3.47 s | 2.90 s | 4.95 s | 2.90 s | 2.38 s |
| C++ | 12.62 s, 132 MB | 4.89 s | 3.52 s | 2.06 s | 2.87 s | 2.04 s |
| Rust | 13.84 s, 130 MB | 2.78 s | 3.30 s | 4.92 s | 2.89 s | 2.53 s |
| Go | 24.94 s, 223 MB | 5.48 s | 3.28 s | 4.80 s | 2.94 s | 3.46 s |
| Vu | 4.06 s, 66 MB | 4.84 s | 3.50 s | 4.75 s | 2.84 s | 3.69 s |

Against C, n-body went from 1.73x to 1.39x, fannkuch-redux from 1.35x to 1.21x and spectral-norm
from 1.77x to 1.55x: a list index check had grown from one unsigned comparison into two, and gcc
couldn't tell that lengths are far below 2^63 (now it's told). What's left, measured by building
Vu's generated C with one thing taken out (3 runs each):

| | as built | without | C |
|---|---|---|---|
| spectral-norm, without overflow checks | 3.29 s | 2.30 s | 2.38 s |
| fannkuch-redux, without bounds checks | 3.50 s | 2.86 s | 2.90 s |
| n-body, with fused multiply-add | 4.6–4.8 s | 3.9 s | 3.47 s (4.49 s without) |

So each remaining gap is one of Vu's choices: checked integers (they keep gcc from vectorizing
spectral-norm's inner loop; round 3's measurement of their cost didn't include spectral-norm),
checked indexing, and no fused multiply-add, so a program gives the same results on every machine.
Taking the overflow checks out of fannkuch-redux saves 3%, and neither check matters to n-body.
A way to keep the checks and still vectorize would be to check a loop's arithmetic once at its end
when the loop has no other effects (the program stops either way); that's not done yet.

### What the attack rounds found

My own mistakes in tests aren't counted here; these are bugs in Vu.

1. **`std/h2` didn't compile, so no HTTP program did** in the working copy, from when HTTP/2 was
   added until the first build of this batch (an unreachable `return`). The gate would have caught
   it; nothing shipped with it.
2. **ARM64 task switching was broken**: GCC ignores the `naked` attribute on ARM64 (with a warning
   that `-w` hid), so the switch function got a prologue that corrupted the stack. Every program
   that spawned a task crashed there. Now it's a plain assembly function, and `run_arm64.sh`
   compiles the runtime with ignored attributes as errors.
3. **Moving started tasks between threads was unsafe** (above): five multi-threaded tests crashed
   on ARM64 (a double free among them).
4. **Work stealing missed most of the work**: tasks spawned from another thread wait in the busy
   thread's inbox, which it never reads while busy, and the stealing code skipped a thread whose own
   queue was empty. Measured before the fix: no difference at all with and without stealing.
5. **Every `vu build` and `vu run` left a folder in `/tmp`** with the generated C (and, for `run`,
   the binary), since the first version: about 97,000 of them on the test machine. Now removed on
   every way out. (`vu test` left one too.)
6. **HPACK bomb**: a 16 KB HTTP/2 header block of references to one 4 KB header would have decoded
   to 64 MB before the size check; now decoding stops at 64 KB.
7. **HTTP/2 request bodies**: 100 open streams could each buffer 10 MB (1 GB per connection); now
   20 MB in all. Also: stream window overflows weren't errors, request trailers closed the
   connection, empty CONTINUATION frames could arrive forever, and a response with a line break in
   a header closed the whole connection instead of resetting its stream.
8. **The ALPN list of a TLS listener leaked** (14 bytes per listener, and on error paths).
9. **macOS didn't compile**, though SPEC said it did: a Linux-only call, a `pipe2` that newer SDKs
   declare, and a weak OpenMP symbol Mach-O can't leave undefined.
10. **`re`**: a pattern starting with `\b` gave up after the first position; loops whose body can
    match nothing gave different groups from Python (now the same on 10,000 random patterns);
    `a{1,2}{3}` was accepted (Python refuses it) and possessive repeats were read as nested ones.
11. **The WebSocket test's "server hangs"** turned out to be the Python client: `websockets`'
    threaded client loses its handshake over TLS now and then, against its own server too. The Vu
    server handled 6,000 TLS upgrades in a row with the asyncio client. Not a Vu bug, but it took
    a while to show that, and my extra logging created a second, fake hang (a full stderr pipe).
12. **Two races in the new scheduler code** (ThreadSanitizer, in the gate): the `started` flag was
    read by other threads without atomics, and after handing a task to another thread, the waker
    read the task's fields, by which time that thread could have run it and freed it.
13. **`vu get` would have run commands from a dependency**: a source like `git+--upload-pack=...`
    in any package's `vu.pkg` reached `git clone` as an option. Now only https, http, ssh, git and
    file URLs are accepted, after `--`, with git's `ext::` transport off.
14. **A version could lead outside the package cache**: `v1/../../somewhere` passed the version
    check and named the folder `vu get` cloned into, deleted (`rm -rf`) and renamed onto. Versions
    are now `v` with digits and dots and an optional `-suffix`, also when read back from vu.lock.
15. **Symbolic links in a package** made the hash walk recurse forever (a link to its own folder)
    or read files outside it; `vu get` now refuses packages that contain any.
16. **`pg` against a hostile server**: a short data or row-description message crashed the client
    program (an index out of range) instead of failing the query; after a protocol error the
    connection stayed usable, so the next query could read the previous one's leftovers as its
    results; a server could skip proving it knows the password once SCRAM had started; and any
    server could ask for the password in clear text and get it (now only with `allow_plain`).
    `tests/run_pg_hostile.py` is a fake server that tries each.

The last round (optional elements of lists and maps, `else` in `par` loops, `const` through
interfaces, generics and interpolation, `re` patterns that match nothing, compared before and
after its speed-up on text that isn't UTF-8) found nothing.

## Round 10: regular expressions as fast as Python's

`std/re` was 2.6 to 7 times slower than Python's `re` on ordinary patterns. Python's is a
backtracking engine in C; Vu's ran every match through a Pike VM written in Vu, which is what keeps
matching linear in the text (a pattern like `(a|a)*b` takes Python exponential time, and Vu 0.03 s on
30,000 characters). Now it works as RE2 does, still linear:

- **Two DFAs and a reverse one, built by `re.compile`.** The forward DFA's states are the VM's
  ordered thread lists, so it finds where the leftmost-first match ends, as the VM would; the
  reversed pattern, run backwards from there, finds the leftmost position the match can start at,
  which is where it starts. Assertions (`^ $ \b \B \A \Z`) are part of the states: each carries
  what's on the side already read (the text's start, a word character or not; backwards, the text's
  end or a final newline), and the next symbol includes "a newline that ends the text" for `$`. After
  an empty match, Python's rule (no second empty match there, and the threads after it not cut off)
  has its own transitions for the first step.
- **Groups**: none (`\w+`) or groups around the whole pattern (`(\d+)`): nothing more to do;
  groups at fixed places (`(\d{3})-(\d{4})`): counted off in characters; others: a backtracking
  search over the match alone that never visits an (instruction, position) twice (RE2's bit state).
- **Skipping ahead**: to the next place the text every match starts with occurs (`memmem`, through a
  new `s.find(sub, start)`), or else the next byte a match can start with.
- Loops whose body can match nothing (`(a*)*`), and patterns whose DFAs would pass 50,000 table cells
  (`(a|b)*a(a|b){12}`), keep the VM. Building the DFAs takes up to about 50 ms (that worst case:
  when the limit is reached); ordinary patterns compile in 0–5 ms.

Same 870 KB of text, best of 3, seconds (Python 3.13, `re.ASCII`):

| | `findall` Vu | Python | | `search`, no match in 3.5 MB | Vu | Python |
|---|---|---|---|---|---|---|
| `[a-z]+` | 0.038 | 0.040 | | `qqq` | 0.0016 | 0.0018 |
| `\w+@\w+\.com` | 0.009 | 0.027 | | `\d{5}` | 0.0095 | 0.0709 |
| `(\d+)` | 0.008 | 0.048 | | `x\w+y` | 0.0029 | 0.0042 |
| `(\w+)@(\w+)\.com` | 0.029 | 0.043 | | `(alpha\|beta)\s+zz` | 0.0214 | 0.0447 |
| `\b\w+\b` | 0.025 | 0.038 | | `\bzeta\b` | 0.0025 | 0.0501 |
| `[a-z]*` | 0.066 | 0.077 | | `[A-Z]{3}` | 0.0054 | 0.0663 |
| `\d{1,3}` | 0.006 | 0.021 | | `é` | 0.0037 | 0.0011 |
| `(?:alpha\|beta\|gamma)\w*` | 0.011 | 0.016 | | | | |
| `[^ \n]+` | 0.021 | 0.030 | | | | |
| `.` | 0.117 | 0.079 | | | | |
| `(a)(l)(p)(h)(a)` | 0.014 | 0.007 | | | | |
| `^\w+`, `a$`, `e-?mail`, `x1\|delta` | 0.000–0.006 | 0.000–0.008 | | | | |

Before: `[a-z]+` 0.18 s, `\w+@\w+\.com` 0.20 s. Vu is behind on `.` and `(a)(l)(p)(h)(a)`, where
each match is one or a few characters and CPython hands back the same cached string objects for
one-character strings while Vu makes new ones, and on the two-byte literal `é`.

What the testing found, in my new code: the backward search started without knowing it was just
before a final newline, so `$` there failed and `(.)*$` found no start; the capture pass's fallback
didn't apply the after-an-empty-match rule, which made `finditer` loop forever on `\b(\.*?)`; and the
first version's transitions always cut threads at a match, wrong right after an empty one (72 random
patterns disagreed with Python). All three were caught by the comparison with Python, which now
agrees on all 17,507 random patterns and texts of 7 seeds (on two more seeds, the 4,997 cases Python
could finish agreed; on 3, Python's backtracking ran past 2 seconds), and the new code gives the same
results as the VM-only version on 5,260 cases over text that isn't UTF-8. `finditer` now also refuses a match that doesn't move on,
so a disagreement can't turn into a loop again.

## Round 11: the checks stay, the loops get fast

Vu checks every list index and every Int operation, and those checks were what kept three
benchmarks 1.2–1.6x behind C (README.md, before this round): spectral-norm's overflow checks kept gcc
from vectorizing its inner loop, fannkuch-redux paid for bounds checks, and C's n-body used fused
multiply-add, which Vu leaves out. This round keeps every check and makes them cheap where it matters:

- **Hoisted index checks.** When a range loop's counter indexes a list the loop can't resize
  (`xs[i]`, `ys[i + 1]`), or any loop uses a constant index (`xs[0]`) or the two sides of
  `while lo < hi` that only move toward each other by one, one comparison before the loop checks
  every such index for every pass (in 128 bits, so bounds near the largest Int are exact). If it
  holds, a copy of the loop runs with those elements read and written directly; if not, the checked
  copy runs and stops where it always did.
- **Tried loops.** A range loop that only computes numbers (it assigns scalar variables, reads
  lists, and calls only functions that do the same) first runs as a copy whose checks record
  failures in a flag instead of stopping (`vu_vf_add` and the rest in the runtime): they don't
  branch, so gcc vectorizes the loop. If the flag is set at the end, the variables the loop assigned
  are put back and the checked copy runs from the start, so the program stops at the same check with
  the same message and line. A product of two operands over 2^31 counts as a failure in the tried
  copy (vectorized code can't check it exactly), so the checked rerun decides; a loop whose try
  failed once isn't tried again. Functions such loops call get tried copies too (`fn_a__vf`), never
  for recursion. A tried copy whose C does anything but the deferred checks, math and other tried
  copies is thrown away when it's generated, and an inner loop doesn't start once the flag is set,
  so a wrapped value can't make it run for ages.
- **`fma(a, b, c)`**: `a * b + c` rounded once, the same on every machine. Float math is still never
  fused unless a program asks; the n-body example now asks where C's compiler fuses by itself.
- `VU_NO_VERSIONING=1` turns the copies off, and `tests/run_loops.sh` uses it: 300 random programs
  (loops with overflowing arithmetic, out-of-range offsets, division by zero, shifts, calls,
  two-pointer loops, break and continue), built both ways, must print the same and stop the same
  way. It's in the gate.

The same programs, the build before this round against this one, run back to back (median of 5):

| | before | after | C (`bench/compare.sh`) |
|---|---|---|---|
| spectral-norm 8000, 2 threads | 3.23–3.30 s | 2.39–2.45 s | 2.45 s |
| n-body 50M | 4.47–4.58 s | 3.55–3.69 s | 3.16 s |
| fannkuch-redux 11 | 3.40–3.43 s | 3.10–3.26 s | 2.85 s |

mandelbrot's hot function compiles to the same C as before (2.91 s before and 2.93–2.97 s after,
which is noise), and binary-trees and nsieve have no loops these apply to. The compiler's own C grew
from 88,327 to 95,913 lines, and its release build takes 67.8 s instead of 64.0 s (one run each);
`vu check` didn't change measurably (0.42–0.48 s both).

What's left: fannkuch-redux's flips index the list by values read from it (`perm[0]`), which no check
before the loop can cover. Unchecked by hand, the flip loop with that read gives 2.75–2.9 s, but a
precheck before each flip costs as much as it saves (flips are a few swaps each). Rust (3.26 s) pays
the same. n-body's remaining gap to C (3.56 s against 3.16 s in the comparison) wasn't investigated.

Attack rounds, each against the compiler before this round (same output, stderr and exit status) or
against this one with `VU_NO_VERSIONING=1`:

1. 15 programs aimed at the tried copies (overflow, a false failure that must not double a total,
   division by zero, an index the counter doesn't bound, a negative offset, a list resized in the
   loop, bounds near the largest Int, break, a wrapped inner-loop bound, calls, var parameters,
   int() of NaN, shifts by 64, par loops): all the same. Found: a tried copy using an `INT64_C`
   literal was thrown away (a missed speedup, not a wrong result). My own mistake: an inner loop
   bound of 2^62 that doesn't overflow (it would take as long without the change).
2. 15 more (views, lists passed to functions, nested lists, Str and struct elements, maps, par loops
   with split lists, four nested loops, continue, `..=` and `by`, mutual recursion, early returns,
   big bodies, generics and `?`, Bytes, NaN): all the same. Found: a list indexed by anything other
   than the counter wasn't hoisted at all (a missed speedup). My own mistakes: a `swap` the checker
   refuses, and two expected values.
3. 400 random programs against the old compiler, with about 2.4 tried and 1.5 hoisted loops each:
   all the same.
4. Modules, nested functions, a generic function, tasks on several threads, and clang's warnings on
   the new C: nothing found.
5. 420 random programs, versioning on against off: nothing found.
6. Two-pointer loops added to the generator: 103 of them hoisted in 150 programs, the same as the
   old compiler on the 129 it can build (the others use `fma`), and 600 more versioning on against
   off: nothing found.

The full gate then found two more. In my code: the tried-read helper declared its zero element as
`const T *`, which for a list of pointers made the pointed-to values const instead of the element, a
C warning in 11 programs (gcc -Wall). Not in this change: a task's panic could end the program with
status 0 when `main` returned at the same moment, because `main` returning didn't wait for a panic
report in progress the way `exit()` does (test 347 failed once, under load). Both fixed.

Targeted tests 610–628 keep these cases.

## Round 12: zlib, and what it taught the compiler

`std/zlib` decompresses DEFLATE in the zlib and gzip formats or raw, with `crc32` and `adler32`:
about 436 lines of Vu (536 with comments). It's a showcase on purpose: almost everything reads compressed data, the input
is whoever sent it, and decompressors written in C have a long record of memory bugs (zlib itself:
CVE-2022-37434, a heap overflow in inflate). In Vu, damaged or hostile data can only make it fail. It
takes no capability, so the compiler guarantees it can't open a file, use the network or run a
command, whatever it's given (a compression library that did, in 2024, was xz). `gunzip_max(data, n)`
and the other `_max` forms stop at a size limit before using the memory: a 200 MB zip bomb (204 KB of
gzip) fails in 0.08 s in 13 MB.

**Correctness**: `tests/run_zlib.py` makes random data (text, random bytes, runs, repeated patterns,
mixtures; up to 400 KB), compresses it with Python's zlib at every level and strategy, every window
size and with flushes in the middle, into the zlib, gzip (with every optional header field, header
CRC included) and raw formats, damages 40% of it (bits flipped, cut short, header bytes changed, junk
appended, plain junk), and requires std/zlib to succeed exactly when `zlib.decompress` does, with the
same bytes. In the gate's run, 2,400 cases, and 800 more under ASan and UBSan, all agreed (and about
4,600 more while it was written), and every error message was zlib's (cases with a size limit aside: there std/zlib stops at the limit, before the damage zlib
reports).

**Speed**, `bench/zlib/compare.sh`: zlib-format decompression of 40 MB of Python source (text),
40 MB of /usr/bin (binary) and 8 MB of random bytes, median of 5 runs, each result checked:

| | C zlib | Rust (flate2, pure Rust) | Go | **Vu** | Vu, versioning off | Python (C zlib) |
|---|---|---|---|---|---|---|
| text, 5 times | 0.76 s, 51 MB | 1.08 s, 84 MB | 1.94 s, 133 MB | **1.60 s, 219 MB** | 2.04 s | 1.03 s |
| binary, 2 times | 0.51 s, 58 MB | 0.66 s, 91 MB | 1.11 s, 161 MB | **0.88 s, 154 MB** | 1.07 s | 0.54 s |
| random, 5 times | 0.04 s | 0.04 s | 0.17 s | **0.11 s** | 0.25 s | 0.09 s |

Vu takes 1.7–2.1x C zlib's time on data that compresses, and is ahead of Go on all three; C zlib
writes into a buffer of exactly the right size (its best case), the others grow theirs. Vu uses the
most memory: the result is built in a `[Byte]` that doubles, then copied into a `Str`.

**What the library needed from the compiler.** The first version took 2.3x C's time on text. Profiled
(callgrind), the time went to checks that the code shows can't fail, so the compiler learned to see
them (each version checked once before the loop, as in round 11):

- `t[x & 1023]`: an index masked by a constant is in range once the list has that many elements (the
  Huffman tables, CRC tables). The decoder pads its 29- and 30-entry tables to 32 and masks with 31.
- `out[k - d]` with `d` fixed in the loop (LZ77's copy): an index that is the counter plus or minus a
  variable is bounded by the first and last pass.
- `Str` indexes, like list indexes; loops with a `by` step or `..=` (with the last value the counter
  really reaches: the first version used the bound, which made `data[i + 7]` in a `by 8` loop look out
  of range, so it was never hoisted).
- Accumulators: when an Int changes only by `s += e`, with `e` of known range (a Byte, `x & c`, a
  literal, the counter, a fixed variable, another accumulator), one 128-bit check that
  `s0 + passes * (most per pass)` stays an Int lets the loop add without checks. adler32's
  `a += int(b); b += a` went from about 10 instructions a byte to 3.
- Shifts by `x & c` (c < 64) need no check of the amount.
- `xs.truncate(n)`, new: keeping the first n elements was a loop of `pop()`.
- Tried loops (round 11) now read `[Byte]` and `Str` elements, but aren't made when the loop carries an
  Int from pass to pass: those deferred checks can't be vectorized (the flag depends on every partial
  sum), and unvectorized they cost more than checks that stop. adler32 was 5 instructions per add
  slower that way.

All of it together: 2.04 s to 1.60 s on text, 0.25 s to 0.11 s on random (the "versioning off" column).
The library also does its part: CRC-32 eight bytes at a time.

Attack rounds:

1. std/zlib against Python, 600 cases, then 1,200 with sanitizers: all agreed. Found: nothing in the
   library. My mistakes: the data generator recursed forever on mixtures, and the message count
   included cases with a limit.
2. The compiler's new forms: the loop generator (`tests/loops_gen.py`) now writes `xs[i + k]`,
   `xs[e & c]`, `Str` reads, stepped and `..=` loops, accumulators and masked shifts (in 40 programs,
   53 accumulators, 44 masked or constant indexes, 16 offsets by a variable, 14 `Str` indexes): 600
   programs versioning on against off, and 179 against the compiler before this round (the other 21
   use `fma`): all the same.
3. Targeted tests 629–637: accumulators near both ends of Int and a chain that overflows, more than
   2^31 passes (never bounded, since the 128-bit products could overflow), a mask wider than the list,
   offsets by a variable that's negative or changes in the loop, a stepped loop near the largest Int,
   `truncate` (frees Str and list elements; refuses -1 and past the end), masked shifts of negative
   and wrapping values: all as the compiler before this round, which agrees on the seven that don't
   use `truncate`. My mistakes: two tests' own expected values.
4. Test 363 (a par loop in a task) failed once under TSan: a "thread leak", libomp's worker threads
   not joined at exit. The compiler before this round does the same (2 runs in 40; this one 1 in 40):
   not a Vu thread, so it's suppressed now (0 in 60).

## Round 13: bytes in bulk

std/zlib was 1.7–2.1x C zlib's time, and Rust's pure-Rust decoder (flate2 with miniz_oxide, memory-safe
like Vu) 1.4x. The difference was things Rust can say and Vu couldn't: read 8 bytes at once, copy a
range, and keep a buffer as the result. Three built-ins, each one checked operation:

- `s.read_le(at, n)` and `s.read_be(at, n)`, on a `Str` or `[Byte]`: n bytes (1 to 8) as an Int. The
  decoder refills its bit buffer from one 8-byte read instead of one byte at a time.
- `xs.copy_within(to, from, n)`: memmove, after one check that both ranges are in the list (plain
  values only). The decoder copies a long match in blocks, and a short one as a fixed 16 bytes, which
  gcc turns into two moves (the output keeps 16 bytes to spare; what lands past the match is
  overwritten later).
- `bs.take_str()`: a `[Byte]` list's bytes as a `Str`, the list left empty. A buffer over 256 bytes is
  handed over as it is (with its unused end given back with realloc); smaller ones are copied, since
  short `Str` buffers live in the allocator's size classes and need buffers of their size. The result
  isn't copied any more.

The decoder also unrolls adler32 by 8 (every add still checked once before the loop), and the Int
helpers (`vu_add` and the rest) are now always inlined: in the decoder's big function gcc had been
calling `vu_add`.

`bench/zlib/compare.sh`, same inputs as round 12 (this run's C is a little faster than then):

| | C zlib | Rust (flate2, pure Rust) | Go | **Vu** | Vu, versioning off | Python (C zlib) |
|---|---|---|---|---|---|---|
| text, 5 times | 0.69 s, 51 MB | 0.76 s, 84 MB | 1.65 s, 133 MB | **0.84 s, 147 MB** | 1.04 s | 0.83 s, 140 MB |
| binary, 2 times | 0.42 s, 58 MB | 0.40 s, 91 MB | 0.93 s, 167 MB | **0.53 s, 154 MB** | 0.62 s | 0.45 s, 148 MB |
| random, 5 times | 0.04 s | 0.02 s | 0.09 s | **0.06 s** | 0.13 s | 0.07 s |

Vu is now 1.22–1.26x C zlib on data that compresses (from 2.1x), level with Python (which is C zlib
under a thin wrapper) and twice as fast as Go; Rust is still ahead, at 0.95–1.1x. Memory is about what
Python and Go use, still about 3x C's: the output grows by doubling, and while the benchmark
decompresses again, the previous result is still alive.

Testing: targeted tests 638–642 (read_le/read_be ending exactly at the end, one byte past, counts of 0 or 9;
copy_within overlapping both ways, n = 0, past the end, owned elements refused; take_str of big,
small and empty lists, the list usable after, LSan clean), and `tests/run_zlib.py`'s 3,201 cases
(800 with sanitizers, which watch the 16-byte copies): all as expected, nothing found.

## Round 14: the gate in 12 minutes

The full gate took 49 minutes (2,959 s on the 2-core VM), every suite one after another, and most of
it was building: about 4,600 programs, each built with gcc from scratch every time, one at a time,
though a small program's C is mostly the runtime and changes only when the compiler does.

- `vu build` keeps binaries when `VU_CACHE=DIR` is set: under the SHA-256 of the C, the C compiler's
  arguments (minus file names), its `--version`, and the CPU's model and flags when building for the
  native CPU. The same build again is a copy: 18 ms instead of 534 for a targeted test under the
  sanitizers, the same bytes. Programs with extern C files aren't cached (their C includes files the
  hash doesn't see), and the gate empties the cache when the system's packages change (headers and
  libraries aren't in the hash either).
- The gate runs every suite with `VU` set to `tests/vu_record.sh`, which notes each build (its folder,
  the settings that change the binary, its arguments). The next gate's `tests/prebuild.sh` replays that
  list on every core first, so the suites' own builds are copies. Builds in folders a suite made for
  itself can't be replayed; run_loops' generated programs are generated again for the purpose.
- Suites that don't run servers, threads or timing checks run side by side, one per core, longest
  first; the network, TLS, HTTP, HTTP/2, WebSocket, PostgreSQL, thread and memory suites then run alone
  as before.
- run_fmt compares the C a program makes before and after formatting and never used the binaries: it
  now builds with `CC=true`, which writes the C and compiles nothing (the compiler's own source was two
  full builds of 99,000 lines of C).
- run_cli turns the cache off: its checks watch the C compiler being called.

| | before | first gate (empty cache) | next gate |
|---|---|---|---|
| prebuild | | 79 s (600 builds) | 58 s (4,663 builds, mostly copies) |
| run_targeted | 663 s | 608 s | 122 s |
| run_differential | 728 s | 559 s | 161 s |
| run_arm64 | 272 s | 277 s | 66 s |
| run_fmt | 226 s | 143 s | 41 s |
| run_loops | 155 s | 14 s | 14 s |
| run_selfhost | 135 s | 107 s | 24 s |
| the suites that run alone | 587 s | 551 s | 418 s |
| **total** | **2,959 s** | **1,571 s** | **733 s** |

(The first gate's run_fmt was before the `CC=true` change; the next one's is after it.) Every suite
passed in all three. The next gate is the usual case: a change to the compiler leaves most programs'
C as it was, and those are copies. A change to the runtime changes every program's C, which makes the
gate a first gate again.

What's left is mostly the suites that run alone (418 s, which includes real waiting on sockets and
threads) and running the targeted programs under the sanitizers. Not done: compiling the runtime once
as its own object. It's about 80% of compiling a small program (a hello-world takes 176 ms of gcc at
-O3, a typical targeted test 212 ms), so it would make first gates and every `vu run` faster, but the
runtime changes with each program's flags and features, and its small functions must stay inlinable;
that's a change to the compiler, not the gate.

## Memory safety evidence

- `tests/reject/`: 21 programs, each containing a bug Vu must refuse: use after move, a
  value moved on only some paths, a move inside a loop, iterator invalidation, aliased
  mutation, returning a borrowed value, freeing a node while it's borrowed, nil
  dereference, uninitialized variable, hidden mutation, writing to an immutable value,
  mixed number types, missing return, four data races in `par` loops, a forged and a
  missing file capability, an out-of-range Byte, and changing a string in place. Each
  fails to compile with a specific message.
- `tests/panic/`: out-of-bounds indexing and slicing, division by zero, Int overflow and
  Byte overflow stop the program with a message and exit code 101.
- `tests/valid/`: four programs with exact expected output, covering ownership, strings
  and files, `par` loops, and the formatting features.
- AddressSanitizer, LeakSanitizer and UBSan (`--san`) report nothing for the valid tests,
  binary-trees, spectral-norm and mandelbrot. To check that LeakSanitizer would catch a
  mistake, I deleted one generated `drop` by hand and it reported the exact 32-byte leak.
- ThreadSanitizer (`--tsan`) reports no data races for the threaded programs, in three
  runs each. Making it trustworthy took three adjustments:
  - It needs clang's OpenMP library with its Archer add-on (`OMP_TOOL_LIBRARIES=.../libarcher.so`).
    With gcc's library, a correct program and a racy one both showed 2 "races".
  - `tests/tsan.supp` silences reports raised inside the OpenMP library's own
    uninstrumented memory allocator.
  - `--tsan` builds use a static schedule, because the dynamic schedule's chunk hand-off
    looks like synchronization to TSan and can hide real races.

  With all three, a race I injected into generated code (every iteration writing
  `out[0]`) was reported in all three runs, pointing at the exact line.

### Targeted attacks on the checker

`tests/targeted/` holds 70 programs, each aimed at a specific place where I suspected the
checker or code generator could be wrong. Each states what it attacks and what must
happen: rejected at compile time, or run with exactly the expected output and no sanitizer
report. Run them with `tests/run_targeted.sh`.

Run against the compiler as it was, 6 were blocked and 2 got through:

1. **Real memory bug, now fixed:** `show(xs[0], grow(&xs))` compiled. The generated code
   computed a pointer to `xs[0]` before evaluating `grow`, which enlarged the list and
   moved its storage, so `show` read freed memory (AddressSanitizer: heap-use-after-free).
   The aliasing rule only compared a call's arguments directly with each other. Now a call
   is rejected if any argument changes (through `&x` or `.push`) a variable that another
   argument is passed by reference.
2. **Infinite loop, now fixed:** a loop counter stepping past the largest Int wrapped
   around and the loop never ended. Range loops that could step past the end now stop
   instead; the common `0..n` form can't overflow and keeps its fast code. `par` loops
   count their iterations up front instead.

After the fixes all 8 pass, the 30 earlier tests still pass, ThreadSanitizer still reports
no races, and benchmark times are unchanged within noise.

**Second round: 21 more attacks (09–29).** First I went through the code generator for the
same bug pattern as #1: a pointer computed, then other code run before it's used. That
predicted two holes. Then I ran the attacks against the unfixed compiler:

| Attack | Before the fix | Now |
|---|---|---|
| 12 An index expression grows the list (`names[0] += names[g(&names)]`) | accepted | rejected: indexes can't change variables |
| 25 A function returns an `Fs` it was never given | accepted | rejected: only a function given a capability can return one |
| 27 `[0] * n` where n × 8 bytes wraps to a tiny size | **wrote past the end of the buffer** (UBSan) | stops: "too large" |
| 28 Freeing a 3-million-node chain | **crashed: stack overflow** | frees with a loop; works |
| 29 Borrow a value in one argument, move it in another | (found by the code review) | rejected |

The other 16 were already blocked or ran correctly: moves in `and`, `while` conditions and
`if v = ...` subjects, moving out of a field, returning a binding into a temporary,
`break` with live bindings, changing a bound value through a function, order of
evaluation in constructors, list literals and interpolation, `par` with the same element
passed twice, nested lists, strings, the `.len` shortcut under a lock, capabilities
stored in structs, and `INT64_MIN / -1`. Three of those initially failed because my tests
were wrong (one moved a field instead of a whole value, one had a miscalculated expected
output, one used `Int`, which is copied and so can't alias); I corrected them.

Freeing chains with a loop costs nothing measurable: binary-trees 2.66 s against 2.60 s.

| Attack | Result |
|---|---|
| Borrow `xs[0]` while another argument grows `xs` | rejected (was accepted: use-after-free) |
| Move a value, then `continue` into the next iteration | rejected |
| Hold a binding into a list element, then empty the list | rejected |
| `s += s`, `xs.push(xs[0])`, grow a list while appending to its element | runs correctly, sanitizers clean |
| `par` loop reads the whole list its iterations write | rejected |
| `par` loop writes a list an enclosing loop is reading | rejected |
| Fake file access with a look-alike type | rejected |
| Loop counters stepping past the largest Int | stops correctly (was an infinite loop) |

### Rounds until a round finds nothing

I kept going in rounds, fixing what each found, until a whole round found no real
problem. Each round mixed a review of the code (to predict where bugs were) with attacks
run against the unfixed compiler. Mistakes in my own tests are not counted.

| Round | Focus | Real problems found |
|---|---|---|
| 1 | checker rules | 2: use-after-free through a borrowed argument; infinite loop on counter overflow |
| 2 | evaluation order, moves, capabilities, limits | 5: index that grows its list; capability from nowhere; `[v] * n` heap overflow; stack overflow freeing long chains; borrowed value moved in the same call |
| 3 | runtime library, deep nesting | 4: null pointer passed to `memchr` for an empty path; stack overflow for chains alternating between two types and for structs nested through lists; command-line number silently clamped |
| 4 | double evaluation, printing | 3: NUL byte cut `print` short; side effects ran twice in `write()` arguments and in `if v = ...` subjects |
| 5 | compiler edges, generated names | 5: format width/precision overflow; compiler crash on deep nesting; colliding C field names; struct named `Cap` colliding with generated names |
| 6 | compiler robustness (50 malformed programs), names | 2: `_` variable's C name could collide with a user name; float literal silently became infinity |
| 7 | compiler performance, identifiers | 3: exponential compile time on long `+` chains; long expressions hit Python's recursion limit; non-ASCII names (look-alike "homoglyph" risk) |
| 8 | sanitizer coverage | 1: `panic()` with a message over 2 GB could overflow `printf`'s length argument. Also closed a test gap: Vu's own node allocator had never run under AddressSanitizer. Freed nodes are now poisoned and every program also runs in that mode (`--san-pool`). No bugs found there. |
| 9 | warnings audit, differential testing, `par` combinations | **0** |
| 10 | new: enums, errors, maps (25 attacks) | 1: recursion with input-controlled depth died from a signal |
| 11 | maps in `par`, `match` in `par`, self-moves, compaction (12) | **0** (one usability fix) |
| 12 | features added for the JSON parser (9) | 1: the shortest-float printer was wrong for subnormal numbers (`5e-324`) |
| 13 | map lifetimes, deep trees through maps, errors in fallbacks (7) | 1 (usability): reading `m[s[0..2]]` was rejected |
| 14 | attacking the round-13 fix (5) | 1: **double free.** Reading an owned value through a computed key handed out the map's own list as a copy. Found before it shipped; owned values now need the key in a variable |
| 15 | computed keys, capabilities in maps and enums, map typing (7) | **0** |
| 16 | the memory changes: key moves, boxed payloads (11) | 1: the last-use check rescanned the rest of the block at every insert, so 4,000 inserts took 2 minutes to compile. Now it makes one pass (0.4 s), and attack 146 checks the front-end time |
| 17 | borrowed keys, key moves in `par`, boxed payloads through optionals and error results (4) | **0** |
| 18 | `for k, var v in m`, slice parsing, exact-size strings (11) | **0** |
| 19 | the JSON-gap changes: small maps, float parsing, reserve, cheaper checks (10) | **0** |
| 20–21 | features added for self-hosting: `pop`, `exit`, `args`, `eprint`, `Os`, `swap`, the Str copy rule, let views (attacks 172–198) | counts weren't kept in my notes; every attack passes |
| 22 | `vu.py` against `vuc`: lexer and parser edges, 25 files written to make the two disagree | 5: `0x_` crash; Unicode digits and spaces accepted; interpolation errors on line 1; recursion limit on long chains |
| 23 | `vu.py` against `vuc`: literals at their limits, escapes, C-name collisions, deep types (33) | **0** |
| 24 | let views, `swap`, `pop` and `exit` together (20) | **0** memory bugs; 1 usability fix: writing through a view suggested `var v`, which is itself an error. It now explains what a view is |

Round 9 checked:
- **Warnings audit:** gcc and clang with full warnings, including the evaluation-order
  checks, over the generated C for 38 programs. Nothing beyond harmless style warnings.
- **Differential testing:** the same 38 programs built 5 ways (gcc -O0, gcc -O3,
  clang -O3, and two malloc builds), with identical output from every build.
- **5 new attacks** on `par` loops with bindings, `continue` and panics, and deep
  freeing inside threads.

All 70 attacks (`tests/run_targeted.sh`) and 30 tests (`tests/run_tests.sh`) pass. The
tests that run programs do so under AddressSanitizer, LeakSanitizer and UBSan, with both
malloc and Vu's allocator; `par` programs also run under ThreadSanitizer.

Rounds 10–15 covered the round-4 features. Round 14 is the reason to keep attacking
fixes: my round-13 usability fix introduced a double free, and only a deliberate attack on
that fix found it. Current totals, all passing:

| Suite | Checks |
|---|---|
| `tests/run_tests.sh`: reject, panic and exact-output tests (including every example in SPEC.md) | 34 |
| `tests/run_targeted.sh`: targeted attacks (sanitizers in both allocator modes, TSan for `par`, front-end time limits) | 218 |
| `tests/run_json.sh`: the JSON parser against Python, malformed input, deep nesting | 84 |
| `tests/run_differential.sh`: 116 programs built 5 ways with identical output, generated C warning-free under `-Wall -Wextra` | 116 |
| `tests/run_selfhost.sh`: bootstrap, fixed point, and identical output from `vu.py` and `vuc` | 319 files |
| `tests/run_cli.sh`: `check`, `run` and `build` modes, and argument passing | 8 |

Every suite passes with both compilers (`VU=compiler/vuc tests/run_targeted.sh`).

**What this does and doesn't show.** It's strong evidence, not proof. The hit rate fell
from 4–5 real problems per round to zero, which suggests the bugs I know how to look for
are mostly gone. A round finding nothing doesn't rule out bugs nobody has thought of. The
next step up would be random program generation (fuzzing) to search for those, and a
written formal definition of the ownership rules to check the checker against.

Run the tests with `tests/run_tests.sh`. For the thread check:

```
export OMP_TOOL_LIBRARIES=/usr/lib/llvm-18/lib/libarcher.so TSAN_OPTIONS=suppressions=$PWD/tests/tsan.supp
CC=clang python3 vu.py build examples/mandelbrot.vu --tsan -o mb && ./mb 500
```

## Round 15: the compiler in a browser

The compiler builds to WebAssembly, so vulang.org can check and format Vu as you type, with nothing
installed and nothing sent anywhere.

- `tools/wasm.sh` compiles `vuc_seed.c` with zig for `wasm32-wasi`. The runtime needed a WASI case in a
  few places (`#ifdef __wasi__`, so native builds are unchanged): no stack-overflow handler (no signals),
  no thread for `main` (it runs on the wasm stack, 64 MB), `flockfile` as a no-op (one thread),
  `getentropy` for random bytes (as on macOS), and `fs.temp_dir`, `os.output` and `os.run` fail with
  "not available in WebAssembly". So `vuc check` and `vuc fmt` work, and `build` and `run` stop at
  the temporary folder they can't make.
- Size: 1.9 MB with `-Os` (12.5 MB at `-O2` with symbols), 477 KB gzipped. Checking a small program in
  Chrome takes 2 to 60 ms after the first load; `import http` (which reads std/http.vu and h2.vu) 0.5 s.
- `tests/run_wasm.sh` (in the gate, skipped without zig and Python's `wasmtime`) runs `check` and `fmt`
  under wasmtime on all 637 targeted programs and the examples and compares exit status, messages and
  the formatted file with the native compiler: 1,288 of 1,288 the same.
- The one difference it found: the compiler recurses as deep as the program nests, and a wasm stack is
  small (wasmtime's at most 2 MB, a browser's about 1 MB), so 52_deep_nesting traps instead of reporting
  "nested too deeply". The suite counts that trap as the error; the playground reports it as "nested too
  deeply to check in the browser". In Chrome that happens past about 500 levels of nested parentheses
  (native: 4,000).
- Node 22's built-in `wasi` module crashed (a segmentation fault in node) when the compiler exited with
  status 1; wasmtime and browser_wasi_shim (what the playground uses) don't. Not chased further.

## Round 16: web basics

What it takes to write and ship a web app, on top of `http`:

- `std/web.vu` (about 470 lines of Vu): routes with `:name` and `*rest` parameters, 404 and 405
  (with `Allow`), HEAD answered by GET routes; middleware that wraps what follows and can pass values
  on (`web.with`, `web.val`); `web.logger` and `web.same_origin` (refuses cross-site requests that
  change things, by `Sec-Fetch-Site` or `Origin`); forms; cookies with safe defaults (HttpOnly,
  Secure, SameSite=Lax), percent-encoded values, and signing (HMAC-SHA256, constant-time check);
  redirects that can't leave the site; static files; and HTML templates.
- Templates take a `const` template, the same idea as `pg`'s SQL: the markup is written in the
  program, so text from a request can only ever be a value, and values are always escaped unless
  they're `web.Html` (made by `render`, `join` or an explicit `trust`). `web.html` takes only a
  `web.Html`, so a `Str` can't be sent as a page by mistake (a compile error).
- `vu new web NAME` writes a starter (main.vu, public/style.css, a Dockerfile, .dockerignore, fly.toml,
  README.md); the files live in `compiler/rt/new_web/` and are carried in the compiler like the runtime.
  `vu build --static` passes `-static` (OpenSSL included; glibc warns that name lookups in a static
  binary need its libraries at run time, which the help and README repeat).

Attack rounds (`tests/run_web.sh`, plus targeted tests 643 to 649):

1. Reading the code before testing it: `web.redirect` set its target to `/` inside a loop over the
   target's bytes when it found a control character, so the loop went on indexing the shortened
   string and would have panicked on the next byte. Fixed before any test ran (it marks the target
   and replaces it after the loop). Then the tests: 7,500 random cases of routes, forms, escaping,
   cookies and templates against a Python model (urllib.parse, the HTML escapes), and an app against
   30 hostile requests (escaping in text and attributes, tampered signatures, redirects to
   `//host`, `https://`, `/\`, a CRLF; cross-site posts; 16 ways out of the static folder), plain,
   under ASan/UBSan and under TSan: nothing found in web.vu. My own test mistakes: the harness read
   HEAD responses as having a body (twice), one targeted test interpolated `{b}` by accident, one
   expected the wrong wording.
2. 400 random static paths built from `..`, `%2e%2e`, `%2f`, `%5c`, `%00`, hidden names and real
   files, each checked against a model of what may be served; 8 clients at once, 320 requests, each
   checking its own parameter and signed-in user: nothing.
3. Size: a 9 MB form value decodes in 0.09 s, a body of 2 million fields parses in 0.36 s, 6 MB of
   text escapes in 0.11 s, a 60 KB path against 101 routes routes in 5.4 ms (release build): nothing
   quadratic.
4. The starter: built and run as its README says (GET, a form post with its 303 and cookie, the page
   it leads to with the name escaped, the cookie remembered, /health, CSS, a cross-site post refused,
   SIGTERM). Building it showed the binary links OpenSSL dynamically (`libssl.so.3`), which the
   Dockerfile's runtime image didn't install: it does now.

5. The full gate: every suite passed except the ARM64 one, on targeted test 646, which imports `web`.
   That suite cross-compiles with no OpenSSL headers for ARM64 and already skipped programs calling
   `tls_` functions; `web` reaches TLS through `http`. It now also skips programs importing `http`,
   `web`, `ws`, `h2` or `pg` (551 passed, 0 failed after). Gate: 1,152 s.

Not done here: the Dockerfile was never built (no Docker daemon on this machine; its build commands
were run by hand, including `VU_MARCH=x86-64-v2`), and nothing was deployed to Fly.io. Not in `web`
yet: multipart forms (file uploads), sessions stored on the server, and a CSRF token (SameSite
cookies and `same_origin` cover browsers from the last several years).

## Round 17: methods

`x.f(args)` now calls `f(x, args)` for any function `f` whose first parameter takes `x`, so a model
(or a person) can write `a.dist(b)`, `st.grow(3)` and `"hi".shout().len` the way most languages read.
It's only another way to write the call: the checker sees `f(x, args)`, with `&x` when the first
parameter is `var` and a move when it's `own`, so every ownership and borrowing rule applies unchanged.

- Lookup: the function visible where the call is written, else the one in the module that defines the
  receiver's type (so `p.norm()` works on a `geo.Point` with only `import geo`). Built-in methods come
  first, then a struct field holding a function, then a function; capabilities, channels, optionals and
  function values keep only their built-in methods. A local variable of the same name doesn't hide a
  method.
- The places that look at a call's shape before checking it (whether it can fail, hoisting `?`, which
  variables an index may change) see through method calls too.

Attack rounds:

1. Tests 650 to 659: structs, enums, Int, Str, lists, generic and interface functions, chained calls;
   a var receiver inside an index (refused), on a computed value (refused, with a message that doesn't
   mention the `&` nobody wrote), an own receiver used again (refused), a failing method unhandled
   (refused) and with `?`, `else` and `match`; built-in Str and list methods not taken over by functions
   of the same name; a field holding a function winning over a function. One real bug found while
   writing them: the loop optimizer (round 7) learns that a variable changes from the `&` in `f(&k)`, and
   `k.bump()` has no `&` to see, so `xs[i + k]` in a loop that bumps `k` that way would have been checked
   once before the loop instead of on every pass. A method call's receiver is now treated as changed, and
   test 654 shows the out-of-range read stopped at the right index. (Checked: a compiler built without
   the fix runs test 654 to the end and prints 66381, a sum that includes memory past the list's end.)
2. Modules, `par` loops (a receiver changed through `pts[i]` is fine, through `pts[0]` refused), interface
   values with var methods, `for var`, read-only views, `st.merge(st)` with a var first parameter
   (refused as two uses of `&st`): nothing new; the exclusive-access message now says that `x.f()` passes
   `&x`. Test 246 expected the old "Vu has functions, not methods" message and was updated.

## Round 18: """ strings and text constants

Writing the web starter in round 16 showed two gaps: an HTML page had to be a chain of
`"...\n" +` pieces inside parentheses (a `+` can't end a line), and `const SECRET = "..."` didn't
compile (constants were numbers only).

- `"""` strings: the text on the lines between an opening `"""` (ending its line) and a closing one (on
  a line of its own); the closing `"""`'s indentation is removed from every line, and the last line
  break goes, as in Swift. Quotes need no escaping. They're turned into ordinary strings before lexing,
  on their first line, with the lines they took left blank, so every later line keeps its number and
  every string rule (escapes, interpolation, `{{ }}`) applies unchanged. `vu fmt` moves the string's
  lines with its statement and changes nothing inside them.
- Text constants: `const NAME = "text"`, or literals and text constants joined with `+`. Using one is
  using its literal (it's inlined), so it's text written into the program: `web.render(LAYOUT, ...)` and
  `pg.query(net, &db, QUERY, args)` accept it, as they accept a literal. An interpolating one is refused.
- The `vu new web` starter now keeps its page and form in `"""` constants.

Attack round (tests 660 to 668): the indentation rule, quotes, `{{ }}`, escapes, blank lines and the last
line break; a `"""` string as an argument with the call going on after the closing `"""`, and as a const
template; unclosed, under-indented, text after the opening, an interpolation over two lines (all refused
at the right line); `"""` inside an ordinary string, beside a `'"'` Byte literal and in a comment (not an
opening); text constants joined with `+` and passed to a const parameter; an interpolating constant
(refused). `vu fmt` on a file whose statement moves from 4 to 2 spaces: the string's lines move with it,
the program prints the same, and formatting again changes nothing. Nothing found in the compiler; two of
my tests were wrong (one expected `\t` as two characters, one put a `"""` string inside an interpolation,
which isn't supported: an interpolation is one line).

## Round 19: compression and file uploads

- `zlib.compress`, `zlib.gzip` and `zlib.deflate` (and `_level` forms, 0 to 9): DEFLATE as zlib makes
  it. Strings repeated within 32 KB are found through hash chains (with lazy matching from level 4:
  a match is held one byte to see whether the next position has a longer one), and each block of up to
  16,384 symbols is written with whichever costs fewest bits: Huffman codes built for the block
  (lengths capped at 15, or 7 for the code-length code, by halving the frequencies until the tree is
  shallow enough), the fixed codes, or stored as is. About 400 lines of Vu in std/zlib.vu.
- On 3 MB of C (the compiler's seed), best of 5, one core:

  | level | Vu size | C zlib 1.3.2 size | Vu time | C zlib time |
  |---|---|---|---|---|
  | 1 | 622,801 | 682,887 | 33.5 ms | 19.3 ms |
  | 6 | 530,605 | 531,273 | 118.7 ms | 72.4 ms |
  | 9 | 513,231 | 512,523 | 401.4 ms | 248.0 ms |

  (Level 1 is smaller than zlib's because zlib's level 1 uses a faster matcher than the one here.)
- `web.parts(req)` reads `multipart/form-data` bodies (file uploads), `web.file` and `web.part_value`
  pick from them, and `web.safe_filename` makes a browser's file name safe to store under.

Attack rounds:

1. `tests/run_zlib_compress.py`: every level and format on empty input, one and two bytes, 100 KB of
   zeros, random bytes, words, a run-heavy pattern, source code, 3 MB of C and mostly-two-letter data;
   Python's zlib and gzip must give back exactly the input. The first run failed 87 of 141: the last
   partial byte was never written (a stream ending mid-byte lost its end-of-block code), and the match
   search read one byte past the input when a match already reached its end (a bounds-check panic,
   not a wrong read). Both fixed; 141 of 141. Making the length and distance codes table lookups
   (they were searched, and their tables rebuilt for every symbol) took level 1 on 3 MB from 219 to
   50 ms.
2. Multipart: 400 random forms (names with `;`, `=`, quotes and backslashes, files with paths in their
   names, data holding CR, LF, dashes and almost-the-boundary, a preamble, padding after a boundary)
   compared with what made them, and 9 broken bodies (no closing boundary, a part without a name,
   headers over 8 KB, 1,001 parts, no boundary parameter, another content type, a boundary run into
   the next text, a part that isn't form-data): all right the first time.

## Round 20: a model writes Vu

The claim the site leads with, that a model writes correct Vu from the spec alone, had never been
tested. Ten tasks (word frequencies, bracket matching, Dijkstra, an LRU cache, an expression
calculator, Life on a torus, a binary search tree with deletion, topological order, Roman numerals,
CSV with quoted fields), each reading standard input, with a Python reference and 4 to 7 test inputs
(edge cases and large ones). For each of three models (Claude Opus 5.5, Sonnet 5.5, Haiku 5.5), one
agent wrote all ten in Vu with only SPEC.md, and another wrote all ten in Rust; neither could run a
compiler or anything else (one attempt each). `vu build` and `rustc -O`, then every test.

| model | Vu: compiles | Vu: passes every test | Rust: compiles | Rust: passes every test |
|---|---|---|---|---|
| Opus | 10/10 | 10/10 | 10/10 | 10/10 |
| Sonnet | 9/10 | 9/10 | 10/10 | 10/10 |
| Haiku | 8/10 | 8/10 | 10/10 | 10/10 |

All three failures were the compiler's fault rather than the programs', and are fixed:

- Two programs named a variable `par` (a tree node's parent), which was a keyword for `par for`. It's
  now a keyword only right before `for`.
- One program pushed a string onto a list inside an `if`, then used it after the `if`: "'region' may
  have been moved". The spec said a `Str` used again is copied, but only own parameters did that. Now
  every place that takes a `Str` variable (push, a map value, a field, `let`) moves it only at its last
  use in the block that declared it and copies it otherwise. Test 91, which expected `m[s] = s` to be
  refused, now expects it to work (s is copied; the sanitizers find nothing wrong).

With those fixes the same 30 programs all compile and pass. Every program was correct; no test failed
on a program that compiled.

Tokens (GPT-4o tokenizer, comments stripped, formatted): Vu took 5% more than Rust for Opus' programs,
16% more for Sonnet's, 2% more for Haiku's. That's not the 21-42% fewer of the benchmark programs, and
the differences show why: Vu's standard library has no priority queue (Dijkstra and topological order
were 200-350 tokens longer, with heaps written by hand) and no sort by key (word frequencies), and
every program spent ~30 tokens on a loop reading standard input. The agents also listed what the spec
left them unsure of: whether `and`/`or` short-circuit, whether maps have `.len`, whether a Byte literal
`'{'` interpolates.

What this shows and doesn't: on tasks of this size, models write working Vu from the spec as reliably
as Rust they've seen millions of examples of, once two sharp edges were gone. It's one run per model,
10 tasks, written blind; it doesn't measure larger programs, or repair with compiler feedback, which is
where Vu's error messages are meant to help.

## Round 21: wrapping arithmetic, list slices, `vu check --checks`, streaming zlib

Four pieces written after round 13 and left unbuilt, now built, tested and finished.

- `+% -% *%` (and `+%= -%= *%=`) wrap at 64 bits, and `>>>` (and `>>>=`) shifts right filling with
  zeros: what hashes (FNV, xxHash), checksums and random number generators need, while `+ - *` keep
  stopping on overflow. A shift amount outside 0..63 stops the program.
- `xs[a..b]` on lists: `let v = xs[a..b]` is a read-only view (no copy; the list is frozen while it
  lives), `for x in xs[a..b]` loops over the range, `var v = xs[a..b]` copies.
- `vu check --checks FILE` lists, for each loop, the checks it still makes on every pass (the ones the
  optimizer couldn't move before the loop): where to look when a hot loop is slower than C.
- `zlib.stream`, `feed`, `finish`: decompression of data that arrives in pieces, with the same results
  and errors as the whole-buffer functions.

Attack rounds:

1. Building it: the code had never been compiled. Three errors the checker caught (a borrowed `g`
   passed with `&g` in the same call, twice; a parameter named like the function `report`), and two
   uses of `x += f()?` in the streaming test driver (not allowed: `?` takes a whole value).
2. `tests/run_zlib.py`'s streamed modes (every test stream fed in random-sized pieces, with and
   without a size limit, then the input after its end): all 400 answers of every seed failed with a
   panic. When a piece arrived, the input already read was dropped, including whole bytes the bit
   buffer had read ahead, so a trailer (the checksum after the last block) that started in those bytes
   was read at a negative index. A bounds-check panic, not a wrong read. `feed` and `finish` now keep
   those bytes; 3,201 of 3,201.
3. Tests 671 to 676 (wrapping against Python's results, a plain `+` still checked next to `+%`, a shift
   by 70, a view freezing its list, a copy growing on its own, a slice past the end) and a `--checks`
   CLI test: nothing found.

## Round 22: what the experiment asked for

Round 20 left a list: programs spent tokens on things the standard library didn't have, and the agents
named what the spec didn't say. This round adds those, plus the language server's missing half.

- `os.read_stdin()` with no argument reads all of standard input.
- `xs.sort(by: fn(a, b) => ...)`: a stable sort of any element type by a comparison (whether a goes
  first), with `reverse:` too. The comparison runs while the list is rearranged, so it can't use the
  list (refused, by name or through a closure that borrows it).
- `xs.swap(i, j)`, and `std/heap.vu`: `heap.push`, `heap.pop`, `heap.heapify` on a list, ordered by
  a comparison.
- The spec now says what the agents had to guess: `and`/`or` short-circuit, maps have `.len`, a Byte
  literal `'{'` is a brace, and `'\"'` is a Byte (the spec listed `\"` as an escape for Bytes, but the
  compiler refused it: fixed).
- A last `return` (or `fail`, `break`, `continue`) that can't be reached, as after a `while true:`
  that returns from inside, is now left out instead of being an error ("unreachable code").
- `vu lsp`: hover (a function's signature and the comment above it, a variable's type, a field),
  go to definition (in the file or a module), and completion (a module's items after `mod.`, a
  variable's fields and methods after `x.`, otherwise what's in scope), from `vu check --index`, kept
  from the last version that compiled while the buffer has errors.

The experiment again, with this spec, new agents, the same tasks and the same Rust programs:

| model | Vu passes every test (round 20 → now) | Vu tokens vs Rust (round 20 → now) |
|---|---|---|
| Opus | 10/10 → 10/10 | +5% → +1% |
| Sonnet | 9/10 → 7/10 | +16% → 0% |
| Haiku | 8/10 → 10/10 | +2% → -4% |

Sonnet's three failures were again the compiler's: two `return` statements after a `while true:` loop
that returned from inside (now allowed), and a `'\"'` Byte literal (now accepted). With this round's
compiler, all 30 programs pass every test. Tokens moved from 5-16% more than Rust to between 4% fewer
and 1% more: still not the 21-42% fewer measured on the benchmark programs, which are
computation-heavy; here most of the difference left is in Dijkstra and topological order, where the
agents still packed (distance, node) pairs into one Int instead of using a struct with `heap`.

Attack rounds:

1. Tests 677 to 680: sort by comparison against Python's sorted (stable both ways), a comparison that
   reads the list (refused), the heap against Python's heapq over 2,000 random operations, swap of
   elements that own memory and out of range; `os.read_stdin()` in run_cli: nothing found.
2. `tests/run_tools.py` drives the language server: hover on a method, a variable, a module's function
   and a field, definition into a module file and within the file, completion after `x.` and `mod.`,
   all on a buffer edited to have an error after its last good version: all right the first time.

## Round 23: SQLite, PostgreSQL over TLS, programs built to WebAssembly, time zones, an HTTP client that keeps connections, WebSocket routes, a package registry, a profiler

- `std/sqlite.vu`: SQLite through the sqlite3 C library (`extern` glue in `std/sqlite_glue.c`), with
  the same rule as `pg`: the SQL is a `const` parameter and values go only as parameters.
- `pg` speaks TLS: `cfg.tls = true` asks the server for it (an SSLRequest) and then checks its
  certificate like `sslmode=verify-full`, against the system's certificates or `cfg.ca`. The new
  `net.start_tls(&conn, host, ca:, timeout:)` turns an open connection into a TLS one.
- `vu build --wasm` builds a program to a WASI module with zig's C compiler. What WASI can't do
  (threads, sockets, processes, OpenSSL, C files) is refused at build time with the reason.
- Time zones in `std/time.vu`: `time.zone(fs, "Europe/Paris")` reads the tz database's TZif file
  (versions 1 to 4, with the POSIX rule at the end for times after the table), and `local`,
  `offset`, `iso_in` and `from_local` work in it. All in Vu: about 370 lines.
- `http.Client`: `client.fetch(net, req)` keeps connections open between requests (HTTP/1.1
  keep-alive) and speaks HTTP/2 to https servers that choose it through ALPN (`std/h2.vu` gained a
  client half: HPACK both ways, flow control both ways, SETTINGS, PING, GOAWAY, RST_STREAM,
  CONTINUATION, padding, 1xx responses and trailers). For it, `net.tls_connect` takes `alpn:` and
  `net.protocol(conn)` says what was chosen.
- Fixed: `arg(i, "text")` compared with `==` or `!=` was refused ("can't compare Str with Str"):
  the checker's quick type guess said Int for every `arg`. Found writing the client's test driver.
- `own` parameters in function types: `fn(own ws.Socket, http.Request)` takes ownership of its
  first argument (a call moves it in), a closure says `fn(own s) => ...`, and a named function with
  `own` parameters is now a value. Before, a function value could only borrow, so nothing could hand
  a connection to a stored handler.
- WebSocket routes in `web`: `app.websocket("/rooms/:room", handler)`; the handshake goes through the
  middleware, the handler owns the socket, and cross-origin pages are refused unless
  `allow_origin` names them. Underneath, `http.Site` lets a handler's 101 hand the connection to a
  function (`http.serve_site`); `ws.accept_request` does the handshake for a request already read,
  and `ws.poll` waits for a message for a given time, so a handler can also send what other tasks
  queue for it. `web.serve_tls` serves an app over TLS.
- What `ok(v)` and `err(e)` bind in a `match` on a failing call now belongs to the arm, so it can be
  moved (`ok(c): spawn serve(net, c)`); before, it was a view into the result, which the error
  said to take out with `else`. Test 357 expected that refusal and now checks the move works.
- A package registry: `need clock v1.2.0 os` names a package by its registry name; the index
  (`https://vulang.org/registry/index.txt`, a text file served with the site, or `VU_REGISTRY`)
  records each version's commit and file hash, and `vu get` refuses anything else. `vu search`,
  `vu add`, `vu publish`. The index starts empty: publishing is a pull request to it.
- `vu build --profile`: a sampling CPU profiler (SIGPROF on the kernel's CPU timer, reading the
  shadow call stack the quick builds keep for backtraces), reporting by function and line at exit,
  with stacks for flame graphs.

Attack rounds:

1. `tests/run_sqlite.py` against Python's sqlite3: random inserts, updates, deletes and selects with
   quotes, semicolons and NULLs, a bad statement, a reopened file, SQL that isn't const. Found one bug:
   an empty Str has no buffer, so it was bound as NULL instead of `''` (fixed in the glue).
2. `tests/run_pg_tls.py`, a fake server: the test CA, the system's CAs (which don't include it), a
   certificate for another host, a self-signed one, `N`, an `S` followed by bytes (the buffer
   stuffing of CVE-2021-23222: they must not be read as if they came over TLS), an error message
   instead of an answer, a server that ignores the request, and one that hangs up. Found one thing:
   a server that hung up was reported as "an unexpected answer"; it now says the server closed the
   connection. Certificate errors now start with `network: tls:`.
3. `tests/wasm_programs.py` builds all 7 examples and every targeted output and panic test (371
   programs) with `--wasm`, runs them under wasmtime and compares with the expected (or native)
   output: 318 the same (313 when this round started), 56 refused at build time as they should be (tasks, the network), and 3
   known differences: `os.run` can't start programs in WASI, WASI reports an empty path as "Bad file
   descriptor", and clang turns test 465's endless recursion into a loop, so it ends with an integer
   overflow instead of a stack overflow. A too-deep recursion stops with wasmtime's trap ("call stack
   exhausted"), not the panic. One mistake of mine on the way: the first comparison didn't drop NUL
   bytes from the output as the shell's does, so test 44 looked different.
4. `tests/run_time_zones.py` against Python's zoneinfo (its own reader of the same files), over all
   498 zones: 45,688 local times (random instants from 1800 to 2200, and the second before, at and
   after changes found by bisection) and 23,061 wall-clock times around changes for `from_local`
   (gaps and repeated hours, fold=0), and the same with three more seeds; then 21 broken files (bad magic, cut short,
   counts past the end, transitions out of order, indexes out of range, an offset of a week, bad
   POSIX rules), 4 unusual valid ones (a `<+0330>` name, a rule without dates, DST all year, a
   version 1 file), and 300 randomly corrupted files, plain and under ASan/UBSan. All agreed the
   first time. Not covered: the `right/` zones' leap seconds are skipped, as Unix time has none.
5. `tests/run_http_client.py`, 34 checks: keep-alive against Python's http.server (20 GETs on one
   connection, as the server counted; mixed methods, chunked and HEAD; `Connection: close`; a body
   read to the close; a server that hangs up after answering); HTTP/2 against Vu's own server (GETs
   up to 3 MB, POSTs up to 1 MB through its 64 KB window, HTTP/1.1 over TLS with `http2` off, an
   untrusted certificate) and against the h2 package with a 16-byte window, GOAWAY after every
   three requests, REFUSED_STREAM and a 103 before the 200; then 22 hand-built servers: push,
   DATA before HEADERS, a stream never opened, undecodable HPACK, a 20,000-byte frame, a short
   body, 33 CONTINUATION frames, bad or misplaced `:status`, uppercase names, bad padding, bad
   SETTINGS, a window past 2^31-1, RST_STREAM, a close mid-body, 65 MB, an HPACK bomb (a 4 KB
   entry referenced 100 times), GOAWAY before answering (sent again on a new connection, then
   given up), silence (the timeout), and PING, trailers and padding that must work. Found one bug:
   a GOAWAY that arrived just after a response left the connection in the pool, and the next
   request (a POST, not repeatable) failed on it; kept HTTP/2 connections now read what arrived
   before they're used. Two mistakes of mine in the test: the "refuse once" flag was per
   connection, and the HPACK bomb's length prefix was wrong (it failed for the wrong reason).
6. Tests 682 to 689 on `own` in function types: named functions, closures, a list of them, a field,
   a generic parameter, one that fails (LeakSanitizer checks the argument is freed), use after the
   move, the same variable twice, `fn(Box)` and `fn(own Box)` mixed up both ways, and a borrowing
   closure: nothing found.
7. `tests/run_web_sockets.py`, 24 checks with the websockets package over TCP and TLS: echo up to
   1.2 MB, route parameters and middleware values, middleware that refuses, origins (another
   refused, an allowed one and the app's own accepted), a WebSocket request to a plain route and to
   no route, a chat of 5 sockets fed by a hub task while one drops out without closing, a frame in
   the same packet as the handshake, four broken handshakes, plain requests meanwhile, and a clean
   stop: nothing found. What got in the way, three times while writing this: a value bound by
   `match` on a call's result couldn't be moved out (`ok(m): x = m`). Now it can: the arm owns it
   (test 690: into a variable, a list and a struct, in a loop, under the sanitizers).
8. The registry, in `tests/run_pkg.sh` (25 checks): publish from a clone (origin, commit, hash), an
   unknown tag, search, add (latest version, the capabilities granted, vu.pkg and vu.lock, run),
   add twice, an unknown name, version or a name that isn't one, an older version by
   `need NAME`, a tag moved to another commit after publishing (refused, and nothing kept), files
   whose hash differs, six broken index lines (an option as a source, a name in capitals, a short
   commit, lines before their package, unknown lines, a name twice) and an http:// index. Found:
   `vu publish` dropped `.git` from every origin, which broke `file://` sources (git found the
   folder anyway, so `vu add` had passed); now only from github.com and gitlab.com URLs. And my
   test expected `ext::sh` to be refused as a source, but it can't reach git's ext transport:
   it's read as https://ext::sh.
9. `tests/run_profile.py` (11 checks): a program with a hot, a warm and a cold function (shares
   about 85/15/0, as built), the lines named, the two files, and a program with tasks on every
   thread, a par loop, a sleep and a loopback connection run 21 times while sampled. Found two
   things, both the optimizer's: the per-line stores were sunk out of loops (every sample said
   line 0), and with the small functions inlined their frame pushes were removed as dead stores
   (all time went to main). The profiled build now keeps both with volatile stores and compiler
   barriers. Measured cost, best of 3: binarytrees 0.58 -> 1.00 s, spectralnorm 0.12 -> 0.30 s,
   nbody 1.08 -> 1.51 s, fannkuch and mandelbrot (par loops, no line stores) about the same.

## Round 24: select, generic interfaces, Unicode text, sort by key, multiplexed HTTP/2

- `select` waits for the first of several things: a value from a channel (`let v = ch.recv():`), room
  in one (`ch.send(x):`, moving `x` only if that arm runs), a channel closed and empty
  (`ch.closed():`), data on a connection (`net.readable(conn):`), or a timeout. Any arm can carry
  `if condition`. In the runtime, a select registers on each channel's list of watchers (and, with a
  connection, waits on the socket's reader slot, so the poller, the timer and the channels hand off
  the one wake-up the way they already did for a timed read); when several arms are ready one is
  picked at random. `ch.send(v, timeout:)` fails instead of waiting forever, and on a closed channel
  it fails instead of stopping the program. The WebSocket chat in `tests/web/sockets.vu` now waits on
  its socket and its inbox at once instead of polling every 20 ms.
- Generic interfaces: `interface Store[T]`, `impl Store[Int] for Ints`, bounds `[S: Store[T], T]` (T
  found from the instance S implements), and values of an instance (`[Store[Str]]`). One instance
  per type, so a call needs no annotation.
- `xs.sort(key: fn(x) => x.age)`.
- `s.normalize("NFC" / "NFD" / "NFKC" / "NFKD")`, and `is_alpha`, `is_digit`, `is_space`,
  `is_alnum`, `is_upper`, `is_lower`, `is_decimal`, with tables generated from Python's unicodedata
  (`tools/gen_norm.py`, Unicode 15.1).
- `client.fetch_all(net, requests)`: every request to an HTTP/2 server goes out at once on one
  connection, up to the server's stream limit, and the responses are read as they interleave
  (`h2.requests`, which `h2.request` now calls with one).

Attack rounds:

1. Tests 691 to 698 on `select`: two producers and closed arms that sit out once seen, a send arm on
   a full channel (the list stays) and its use after (refused: may have been moved), send timeouts
   (full, then closed, the value freed), a connection with nothing and then data, a closed
   connection, a nil `Conn?`, two connections in one select, a recv arm without `let`, every arm off
   with no timeout (stops the program), 8 producers and 4 consumers across threads passing 16,000
   numbers through three channels (each arrives exactly once; also under ThreadSanitizer), and two
   tasks bouncing a number 20,000 times through selects with no timeout (a lost wake-up would hang;
   30 runs). Found while writing them: a closed channel's arm was ready on every pass, so a loop
   over it spun and starved the producer on the same thread; that's what the `if` guard is for, and
   `closed()` now means closed and empty (it fired with a value still in the channel, which was then
   lost to the loop). The modules pass didn't resolve names inside select arms (`ws.send_text` was
   "unknown"): fixed.
2. Tests 699 to 705 and module test 47 on generic interfaces: two instances, static and method
   calls, interface values, both kinds of bound, a type of the wrong instance (refused), one type
   implementing two instances (refused), a wrong signature for the instance, an unmet bound, a
   generic interface named without arguments, two type parameters implemented by generic struct
   instances, and an interface from a module implemented in main. Found: a bound's type argument
   couldn't be worked out from the instance (`first_of[S: Store[T], T]`); now it is.
3. `tests/run_norm.py`: every assigned code point (in lines of 64) and 30,000 random mixes in all four
   forms, against `unicodedata.normalize` on four seeds, plain and under ASan/UBSan; bytes that
   aren't UTF-8 kept; and the seven class tests on 1,142,065 lines (every code point alone, and the
   mixes) against Python's `str` methods. All agreed the first time, apart from my test splitting
   on tabs that were in its input, and counting the empty line after the input's last newline.
4. Tests 706 and 707 on `sort(key:)` against Python (`reverse=True` keeps equal keys in order, as
   Python does) and a key that can't be ordered. In `tests/run_http_client.py`, 4 more checks: 30
   GETs and 2 POSTs at once on one connection to Vu's server, two servers and a bad URL mixed, and a
   server (the h2 package) that answers nothing until 8 requests are open at once, which it saw:
   nothing found.

## Limits of v0

- Strings are bytes, read as UTF-8 by the text functions. Linux on x86-64 and ARM64;
  macOS builds but hasn't been run on a Mac.
- Only new tasks move between threads: a task that has started stays on its thread, so two tasks
  that never wait on the same thread still take turns only when one waits.
- The safety rules are deliberately conservative. For example, a `var` argument blocks
  every other use of the same variable in that call, even of a different field.
- Tested once (round 20) on 10 small tasks: models wrote correct Vu from `SPEC.md` as often as Rust.

## Round 25: an MCP server, folders as capabilities

The question: can a Vu program stand in for a tool people already run? The Model Context Protocol's
filesystem server (`@modelcontextprotocol/server-filesystem` 2.0.1, Node) was rewritten as
`mcp/filesystem`, with what it needed added to the standard library:

- `dir`: `dir.open(fs, path)` gives a `Dir` that reaches only what's inside one folder. Paths are
  resolved by the kernel (`openat2` with `RESOLVE_BENEATH` on Linux; elsewhere each name is opened
  with `O_NOFOLLOW` and symlinks and `..` are refused). Only regular files are read or written.
  The server's `main` opens its folders and passes on only the Dirs, so its tools can't reach
  anything else, and have no `Net` or `Os` at all.
- `stdio` (standard input by lines, no capability), `json` (JSON of any shape, written as
  `JSON.stringify` writes it) and `mcp` (the protocol, in both of its eras).
- The compiler lets the standard library's own modules make the `Ffi` their C needs (programs and
  packages still can't).

Measured against the reference on Node 22 (2-vCPU VM, `mcp/filesystem/bench.py`): one 352 KB binary
against Node plus 25 MB of packages; 1.7 ms from start to the `initialize` answer against 203 ms;
2.1 MB of memory idle against 72 MB; 8.7x the `read_text_file` calls per second; `search_files`
over 2,000 files in 2.6 ms against 149 ms.

What the rounds found:

- **Glob matching against minimatch** (random paths and patterns): round one, 2 of 3,013 differed
  (`a/**` doesn't match `a` in minimatch); round two, 1 in 20,000 (minimatch drops `x/..` from a
  pattern); round three, adding `.`, `..` and `//` to the patterns, about 9 in 5,000 (minimatch
  squeezes runs of `/` and keeps `.`). After reading minimatch's preprocessing and matching it:
  40,000 cases, no differences.
- **The server against the reference** (every tool, errors, argument errors, both protocol eras,
  random edits, names and globs, each server on its own copy of the files): the first run failed on
  modern requests on a connection that had sent `initialize`: the reference picks one era per
  connection, this server answers each request by its own `_meta`. That's kept (the 2026-07-28
  revision is stateless) and documented; the test uses a connection per era. The next failure was
  the test's (random file sizes drawn separately for the two copies). Then nine seeds, about 12,600
  answers, all the same, plain and under AddressSanitizer.
- **A compiler bug**: `to_json` of a lone `Str` or `Float`, in a program with no struct to encode,
  didn't link (the JSON runtime was included only for types with codecs of their own). Fixed;
  `tests/targeted/710`.
- **The brace footgun from round 24**: `"{"` silently starts an interpolation, so
  `s.startswith("{") and s.endswith("}")` is one string. A string that is nothing but one
  interpolation of a string literal is now an error that says to double the brace (`708`, `709`).
  It caught one in this round's own code (`"{~"` in the glob classes). The first version refused
  any interpolated string literal, and the full gate failed on two older tests that use one on
  purpose (`[{"lit"}]` in `302`, `"é{"\0"}x"` in the C tests): narrowed to the whole-string case.
- The gate also failed once in the MCP comparison: `get_file_info`'s `accessed` time differed by a
  second, because the other server's read had moved it. It's no longer compared.
- Not found by a test, but met while writing: there's no statement that does nothing (an arm that
  needs none had to be restructured), and `write` and `fail` can't name functions even in a module.

Not done this round: an attack suite against `Dir` itself. Its guarantee rests on `openat2`'s
`RESOLVE_BENEATH` (and the walk elsewhere); the tests here check that it behaves as the reference
does on ordinary trees, including symlinks that stay inside.

## Round 26: the time and fetch servers, three platforms in CI

Two more of the reference MCP servers, both Python, rewritten in Vu and checked against them:
`mcp/time` (`mcp-server-time`) and `mcp/fetch` (`mcp-server-fetch` 2026.10.28). For them:

- `net.resolve(host) -> [Str]`: a name's addresses as text, looked up off the task's thread, in the
  order `connect` tries them (`tests/targeted/715`, `716`). The fetch server checks those
  addresses and connects to the same ones.
- `mcp` serves prompts (`set_prompts`, `PromptGet`, `prompt_result`, `error_reply`).

The fetch server is built from parts that each answer as a library the reference uses, each with a
generator and a comparison (`tests/mcp_fetch/parts.py`): URLs as pydantic's `AnyUrl` rewrites them
(the WHATWG parser of the Rust url crate, with a UTS #46 table made by asking pydantic about every
code point: `tools/gen_idna.py`), robots.txt as Protego reads it, the address guard as the
reference's `_is_public_address`, HTML tokens as Python's `html.parser` makes them, text as httpx and
the reference's `decode_page` decode it (Python's codec names and single-byte tables:
`tools/gen_fetch_tables.py`). Measured (2-vCPU VM, local HTTP server): 3.6 ms to start against 730,
5 MB against 83, 1,020 fetches of a text file a second against 49, 107 of an HTML page against 8
(pure Python) or one every 881 ms (Readability.js under Node). The time server: 1.8 ms against 683,
1.9 MB against 69, 12,212 `convert_time` calls a second against 773.

What the rounds found:

- **URLs against pydantic** (5,000 generated URLs a round): round one, 71 differed: a combining
  mark can't start a label, a punycode label must decode to something valid, the host is checked
  before the port, an empty URL has its own message, `file:` drops extra slashes. Round two, 22:
  combining marks were dropped instead of kept (the table's probe composed them with the letter
  beside them; it now probes beside `q`, which composes with nothing), and Windows drive letters
  in `file:` hosts. Round three, 2, both quirks of the crate (it never pops a drive-letter segment
  with `..`, in any scheme; it takes `foo://:@` with nothing after it). Then 40,000 the same.
- **robots.txt against Protego**: none differed from the first run (20,000 cases; the generator was
  then biased so about 13% are refusals).
- **The guard against `_is_public_address`**: none differed (40,000 addresses, half near the edges
  of the special ranges).
- **The tokenizer against `html.parser`**: round one, 187 of 3,000: `<plaintext>` makes the rest of
  the input text. Round two, 79: `html.parser` holds back trailing text that might end in a cut-off
  reference. Then 12,000 the same.
- **Decoding against `decode_page`**: RFC 2231 charsets (`charset*=utf-8''latin1`) are read by
  Python's email parser; and in Python 3.13 a UTF-16 or UTF-32 charset in the header with no byte
  order mark raises instead of decoding, so the reference fails on such a page (matched). Then
  about 9,000 the same.
- **The whole server against the reference** (requests to a local server: pages, charsets, gzip,
  chunked, redirects, robots files and statuses, hang-ups, cut-off bodies, bad arguments, the
  prompt, the guard): the prompt's URL is httpx's, not pydantic's, so `0x7f.1` and
  `[::ffff:127.0.0.1]` stay as written in its messages; a body cut short reports the bytes received
  and expected; a redirect to `mailto:` makes the reference fail with an exception its SDK shows as
  "Error executing tool fetch" and nothing more. Then eight seeds, about 2,500 answers, the same
  (the Markdown of HTML pages compared by words: median F1 0.98–0.99).
- **A difference kept on purpose**: the reference resolves a name to check it and again to
  connect, so a name can answer differently the second time; this server connects to what it
  checked. Bodies are limited to 64 MB, gzip included.

CI now runs on Linux x86-64 and ARM64 and on macOS ARM64. What macOS found: there is no
LeakSanitizer there (the scripts now ask for leak checking only where it exists); Apple's clang has
no OpenMP (par loops use Homebrew's libomp when installed, and otherwise run on one thread) and
OpenSSL isn't where the compiler looked (it now looks in Homebrew's); and one targeted test of
unbounded recursion ran until its counter overflowed, because clang turned the tail call into a loop
(the test now recurses without a tail call). The time server's comparison found that the reference's
answers depend on the Python it runs on: on 3.12, `strptime` doesn't take `" 9:59"`, and with the
`tzdata` package installed a folder name fails with that package's path in the message; CI now uses
Python 3.13, and the test skips those names when `tzdata` is installed. On ARM64 two targeted tests
(a million-piece split and map churn) ran past the 20-second limit; why is being measured in CI.

Also this round: `mcp/vu`, Vu's checker as an MCP server for a model writing Vu (`vu_check` on one
file or several, `vu_docs` with `llms.txt`); `tests/run_mcp_vu.sh`. Releases now carry `llms.txt`
and the time, fetch and vu servers.

And `mcp/sqlite` (`mcp-server-sqlite` 2025.4.25): 2.1 ms to start against 443, 3.4 MB against 57,
15,683 `read_query` calls a second against 457. The reference is archived and no longer starts with
the current Python MCP SDK (2.x); it's compared on `mcp<2`. For it: `sqlite.run_sql` (SQL given as
text, values with their types; it refuses several statements in Python's words) and
`sqlite.in_transaction`; `mcp` lets a program answer other methods (`s.extra`, `Request`, `reply`,
`notify`) and unknown tools itself; `pyrepr` became a local package shared by the fetch and SQLite
servers (`need ../pyrepr`). What the comparison found (random sessions of tool calls, about 450
answers a seed): Python's sqlite3 opens a transaction before an INSERT, UPDATE, DELETE or REPLACE
even after a comment, so `/* c */ INSERT ...` through `write_query` (which commits only SQL that
starts with INSERT) is rolled back there, and here too now; the SDK answers a request without the
params it needs with its own -32602; and the two SQLite libraries (Python's bundled 3.53, the
system's) report different errors first for a statement that is wrong twice over, which the test
now avoids. Then six seeds, about 2,700 answers, the same, plain and with AddressSanitizer.

And `mcp/git` (`mcp-server-git` 2026.10.28): 2.7 ms to start against 649–702, 2.2 MB against 73, and
157 `git_status` calls a second against 123 (both run the git program for the work). The reference
leans on GitPython, so its revision parser, commit writer, patch reader and ref-name rules are
ported, the rest done with git. The first version answered *more slowly* than the reference, 66
`git_status` calls a second against 193: it ran a program for every file test and every commit it
read; reading files directly and fetching commits in one `git cat-file --batch` made it 302 (on a
two-commit repository). What the comparison found (random sessions on two copies of one repository):
GitPython rejects the ISO dates with a colon in the zone that git takes in `GIT_COMMITTER_DATE`
("Unsupported date format"); opening a `.git` folder gives the folder above it as the working tree;
GitPython makes a branch from an annotated tag by writing the tag object's sha into the branch,
which `git update-ref` refuses (so this server writes the file as GitPython does); and the test's
own paths had to be the same text for both (pydantic shows long argument values cut in the middle).
Then about 3,300 answers on twelve seeds, two of them confined, the same, plain and with
AddressSanitizer.

CI, all three platforms: the run after the round's CI fixes passed on Linux x86-64, Linux ARM64 and
macOS ARM64 (the ARM runner's slow AddressSanitizer given 120 seconds a test).

Scripts: `vu run` now keeps each program's binary, under a hash of its path and options, with a key
made from the options, the C compiler and the program's C. Running the same program again skips the
C compiler, so a script with `#!/usr/bin/env -S vu run` as its first line starts in 9 ms instead of
234 ms (the median of 20 runs on Linux x86-64; the front end still runs every time, to see whether
the program changed). Before committing, a review found that the first version kept a binary for
every program ever run, including ones run from temporary folders (as the tests do). Now it keeps
the 64 programs used last and drops one whose file is gone. `tests/run_cli.sh` checks these cases:
a second run calls no C compiler; an edit rebuilds; other options keep their own binary;
`VU_RUN_CACHE=off`; the pruning. `VU_CACHE` (the build cache the gate uses) turns it off.

Lists to C: an extern function can take a `[Byte]`, `[Int]` or `[Float]`, which C gets as a pointer
to the elements and their count (no copy), and a `var` one, whose elements C may change in place.
That is what wrapping most C libraries needs (a checksum over bytes, a numeric routine over an
array, a buffer for C to fill). The ownership checks cover these calls as they do Vu calls: a list
passed both read and `var` in one call, or changed by C while a view of it lives, is rejected
(`tests/ffi/32`, `34`). `tests/ffi/31` and `35` pass lists from every kind of place (a literal, a
call's result, parameters, a map value, an optional, an enum field, a closure, a slice, a list
element, an empty list, whose pointer may be NULL) with AddressSanitizer and UBSan, and the C is
clean under the gate's warning flags with gcc and clang. The SPEC's zlib example (`crc32` over a
`[Byte]`) gives the same checksum as Python's `zlib.crc32`. Results stay scalars, `Str` or handles:
a list doesn't come back from C.

Libraries: `export fn` makes a function a plain C function too, and `vu build --lib` builds a file's
exported functions into a shared library (`.so`, `.dylib` on macOS) with a C header. Strings and
lists of numbers go in as a pointer and a length, read in place; strings and lists come out as
`malloc`'d copies; a failing function hands back its message. An exported function gets no
capabilities, so a library can't reach files, the network or programs. `tests/run_lib.sh` builds
`tests/lib/words.vu` (every kind of parameter and result) and calls it from C, from one thread and
eight at once (57,625 checks, clean under AddressSanitizer, LeakSanitizer, UBSan and
ThreadSanitizer), and from Python through ctypes against the same functions written in Python (about
26,700 answers a seed, three seeds, also with AddressSanitizer preloaded into Python). Only the
exported names are visible in the library.

What attacking it found:
- ThreadSanitizer: the task runtime starts itself on the first task operation, assuming that's the
  program's main thread. Called from eight threads of a C program, they all started it at once.
  Making tasks work in a library is a larger change, so `--lib` refuses a program that uses tasks or
  channels, and says why.
- An exported function with type parameters was quietly left out of the library (generic functions
  are kept apart until used). It's now an error.
- The wrapper's own locals (`r`, `p`) could clash with a parameter of the same name, and a parameter
  named `size_t` or `NULL` broke the header. The wrapper's names now start with `vu_`, and such
  parameter names get a `_` in C.
- A parameter `s_len` next to a `Str` named `s` would have collided with the length C passes for
  `s`. It's an error now, with the reason.
- An export named like a C library function (`puts`) failed with "internal error". It now says the
  name is already the C library's and should be renamed.
- My own test mistakes, not findings: a `Byte` that went past 255 (Vu checks), Python's `sum()` of
  floats (it compensates, and Vu's loop doesn't), and an overflowing `Int` sum in the model.

Tracing CI's AddressSanitizer crashes: the MCP time server crashed under AddressSanitizer on the
Linux x86-64 runner a second time. The crash was a segmentation fault at its first request, and
neither crash happens locally (800 starts). Vu's own handler had reported both as "segmentation
fault", hiding where they happened. In AddressSanitizer builds, a fault that isn't a stack overflow
now goes on to AddressSanitizer's handler, which prints the stack. The cause is still unknown.

A Python package template (`packaging/python`): `pip install .` runs `vu build --lib` while it
builds the wheel, and the package calls the library through ctypes. The example is edit distance:
11 times faster than the same code in pure Python for single calls (half of that time is ctypes
calling), and 25 times faster for `closest()` over 5,000 words (`tests/bench.py`, Python 3.13, 2
cores). Its test matches pure Python on 6,001 answers with accents, CJK and emoji. `run_lib.sh`
installs it into a fresh venv with pip and runs the test. The first version decoded UTF-8 with
`.chars()`, which makes a Str per character; decoding the bytes by hand made `closest()` 1.7 times
faster (56.5 ms to 32.6).

Rebuild times against Rust (`bench/rebuild`): `gen.py` writes the same program in Vu and Rust, N
functions in M modules, and `run.sh` times a clean build and a rebuild after a one-line edit (the
median of 3, on 2 cores, with gcc 13.3, clang 18.1 and rustc 1.97). At 2,000 functions (20,000 lines
of Vu, 24,000 of Rust), Vu lost badly at first. An edit and a quick build took 12.97 s, against 0.85 s
for `cargo build`: Vu compiles the whole program as one C file, and Rust compiles incrementally. Three
changes:

- Quick builds use clang when it's there. On this program's 131,000 lines of C, clang -O0 takes
  3.4 s and gcc -O0 10.2 s. `vu run` also stopped passing `-g`, which cost clang another 4 s: its
  binary is deleted after the run, and panics get their backtraces from the shadow call stack.
  `vu build --debug` keeps `-g`. An edit and `vu run` then took 4.48 s.
- Split builds. A quick build of a program with more than about 6,000 lines of C in its functions
  compiles them as separate C files, grouped by source file into parts of about 6,000 lines, as
  many at once as there are cores. It keeps each part's object file under the hash of its C, so a
  rebuild compiles only the parts that changed. This needed two changes. The runtime's state
  (61 globals, among them the node pools' free lists) is now written `VU_G`: static in a one-file
  build, defined in part 0 and declared `extern` in the others. And temporaries are numbered within
  each function, not across the program, so an edit leaves the other functions' C as it was.
- After both: an edit and `vu run` takes 0.83 s, against 0.74 s for `cargo run`. The first build
  takes 4.66 s for both. `vu check` takes 0.30 s against `cargo check`'s 0.45 s. Optimized builds
  are unchanged and still lose: 9.4 s against 7.1 s.

`tests/run_split.sh` checks split builds. It builds every targeted test that runs, and every
example (about 400 programs), both split (`VU_SPLIT=always`) and as one file, and compares their
output, exit code and stderr. It also builds the compiler split (5 to 7 s), checks that no part
defines writable data of its own, checks that the split-built compiler writes the same C as the
installed one, and checks that an edit rebuilds the compiler in about 1.1 s. `compiler/build.sh` now
builds stage 1 split, so every rebuild of the compiler goes through a split build.

What testing split builds found:
- The split markers first appeared in the compiler's own string literals (it writes them), and a
  split of the compiler's C broke a string in half. They are now whole lines, which a C string
  can't be.
- `vu_files` (the names panics print) was declared `static const char *const *`, so the rewrite to
  `VU_G` skipped it as a constant. The duplicate-data check found it. The first comparison had looked
  only at the first line of stderr, so it missed the wrong file names that only part 0 could print;
  it now compares all of stderr.
- The compiler that has split builds builds itself, so a bug in them stops the next build. The first
  version declared `vu_main` twice (`VU_FN` and `static`). `VU_SPLIT=off compiler/build.sh` got past
  it.

Capabilities, shown: `vu check --caps FILE` prints what a program can reach, meaning the
capabilities `main` asks for, since nothing else can make one. For example, `mcp/fetch` can use
only the network, and `mcp/git` only files and programs. An agent skill (`packaging/skill/vu`) uses
it: write the tool, `vu check` it, show the person what `--caps` prints, then `vu run` it (kept
binary, about 10 ms a start after the first). The skill hasn't been tried in an agent session yet.

What the full gate found after the clang change:
- clang refuses brackets nested more than 256 deep. Vu writes that much nesting for a long chain of
  operators (`tests/selfhost/r22_13`, a sum of 20,000 terms). Past a few thousand levels, even
  `-fbracket-depth` doesn't help: clang's parser runs out of stack and crashes. Quick builds now
  measure how deep the C nests and use clang only below 200 levels. Scanning the 131,000-line
  program takes no measurable time. A clang build (macOS's `cc`, or `CC=clang`) also gets
  `-fbracket-depth`.
- Split and whole builds of the stack-overflow tests stop at different depths, because their
  frames differ in size. The comparison now checks only the first line of a stack overflow's
  report.

What CI found on the ARM64 runners (macOS and Linux), which the x86-64 gate couldn't:
- Split builds of programs that use tasks failed to link: the ARM64 context switch is a top-level
  `asm` function, which every part defined. It's now defined in part 0 only. (Checked here by
  building the network tests split for ARM64 with a cross compiler and running them in qemu.)
- On macOS a `--lib` library recorded its own name as where to load it from, so a program linked
  against it found it only in the current folder. It's now `@rpath/libNAME.dylib`, as on Linux,
  where the loader searches the program's rpath.
- On macOS, split builds of programs that use TLS didn't find OpenSSL's headers. Homebrew's `-I`
  folder is given with the libraries, after the C file, and the parts were compiled with only the
  options before it. Each part now gets the `-I` options too.

## Round 27: where Vu still lost to Rust

The question was where Vu still loses to Rust, and the aim was to fix each case. The first finding
was about the measurement itself.

**The rebuild benchmark was wrong.** `bench/rebuild/gen.py` says each function calls another "on a
path the run never takes, so nothing is dead code". But `main` passed constants, so gcc's
interprocedural constant propagation proved those paths dead and deleted them in a whole-program
build. The optimized-build numbers published last round (9.4 s against Rust's 7.1 s) measured
that. `main` now passes a number read from the command line. With that, a whole-program optimized
build took 44 s against `cargo build --release`'s 14.3 s, and the README and SPEC numbers are
replaced.

What changed:
- **Optimized builds are split too**, as quick builds were: parts of about 6,000 lines compiled in
  parallel and kept. Calls across parts aren't inlined, as with Rust's default 16 codegen units.
  The tried copies of functions (`VU_FNI`) go in the header, so every part can still inline them
  into its loops. The compiler built this way checks its own source 6% slower (median of 5, 489 ms
  against 451). On the 20,000-line program, the first optimized build takes 29.6 s (Rust: 14.3 s),
  and a rebuild after an edit takes 3.2 s (Rust: 14.1 s, since its release builds aren't
  incremental).
- **Quick builds' parts are 3,000 lines** (optimized ones keep 6,000), and the header and options
  are hashed once instead of once per part.
- **A precompiled header with clang.** Every part but part 0 uses one header compiled once and kept
  with the parts. On the 20,000-line program, an edit and `vu run` went from 0.92 s to 0.68 s
  (Rust: 0.79 s), and the first `vu run` from 4.99 s to 4.32 s (Rust: 5.16 s).
- **`vu build --debug` with clang adds `-fno-standalone-debug`**, which writes type information
  only where it's used, a third less time per part. An edit then takes 0.78 s against Rust's
  0.76 s, and the first build 6.39 s against 5.67 s, still a loss.
- **The front end makes fewer strings.** A chain `a + b + c + ...` of `Str` builds one string,
  with its length reserved once, instead of a string per `+`. `s + ""` of static text shares the
  text instead of copying it. Together they cut 13% of the instructions the front end runs on the
  20,000-line program (1.73 billion to 1.51 billion, callgrind). The wall time went from a minimum
  of 303 ms to 289 ms over 15 runs.

Where Vu still loses, and why:
- **The first optimized build**, by about 2x. gcc takes 20 to 30 ms a function at -O3 on Vu's C,
  spread over all its passes. No flag tried that keeps the code fast (less inlining, no
  vectorization, no unrolling, -O2) saved more than 15%; turning inlining off saved 39%. clang -O3 is slower still on this C, 97 s for the whole program. Leaner
  generated C is the likely fix, and it hasn't been tried.
- **n-body**, by 29% (`bench/compare.sh`, re-run today with every language on this VM). The Rust
  program's bodies are a fixed-size array, which LLVM unrolls fully and vectorizes in pairs. gcc
  doesn't do that even for C with a fixed-size array (2.53 s). clang does for Vu's C once the count
  is a constant and an unroll hint is added by hand (1.76 s), but clang makes binary-trees 40% and
  spectral-norm twice as slow (callgrind: clang's binary-trees runs 1.6 times the instructions,
  without gcc's partial inlining of the base case; for spectral-norm, clang reports that it can't
  vectorize the sum's loop without reordering the additions, and gcc's build runs twice as fast). So optimized builds stay with gcc.
- The others are now ties or wins on this VM. Spectral-norm (1.63 s against 1.78 s) and
  binary-trees are Vu's. fannkuch-redux (3%), nsieve (1%) and mandelbrot (1%) are close.

### Leaner C for faster optimized builds

The goal was to bring down the first optimized build (29.6 s, against Rust's 14.3 s on
`bench/rebuild`'s 20,000-line program). The method: measure what gcc spends its time on, in parts
of 50 to 200 of the program's functions and in programs of 100 functions of one kind each (the
minimum of 5 compiles).

- **What costs.** A function with an 8-pass loop of arithmetic costs gcc about the same as the same
  loop written by hand in C (9 ms a function at -O3): the arithmetic Vu writes isn't the problem.
  The costs are gcc's own: copying out short loops (complete peeling), and inlining the runtime's
  string helpers at every use. One `s + "a"` cost 9 ms a function, mostly from `vu_sfree_` (the
  small-string free list) inlined at every drop of a string.
- **`vu_sfree_` and `vu_str_concat` are no longer inlined.** `drop_Str` stays inline and checks
  for a buffer before calling. A string-building function compiled in half the time. The compiler's
  own front end, which frees strings constantly, wasn't slower (a minimum of 398 ms against 416 over
  9 runs).
- **`--param=max-completely-peeled-insns=100` for gcc** (the default is 200): 16% less time on
  functions with short loops. It didn't change five of the six benchmarks' binaries at all, and
  mandelbrot's ran in the same time.
- **Optimized split builds use parts of about 12,000 lines**, so the header is parsed half as many
  times: 10% less time than 6,000.

Together: the first optimized build went from 29.6 s to 21.2 s (Rust: 13.8 s). A rebuild after an
edit went from 3.2 s to 2.4 s (Rust: 14.0 s).

Tried, and not kept:
- A precompiled header with gcc: no faster (it loads a 15 MB file per part).
- Checking a whole arithmetic statement's overflow once instead of each operation (the tried
  loops' `vu_vf_*`): no faster.
- `-O2`, no vectorization, less GVN: 3 to 10% each.
- Limiting inlining of `inline` functions (`max-inline-insns-single=40`): 14% faster to compile, but
  spectral-norm ran 2.8 times as long.
- `noinline` on lists' growth and freeing: no change.

What's left is the measured gap: gcc does 1.8 times the CPU work on Vu's C that rustc does on the
Rust (42 s of CPU against 24 s, measured with `time`). Vu checks every Int operation and Rust's release builds don't,
which is about a fifth of gcc's time on arithmetic-heavy functions (19% on the program's typical
function when the checks are taken out).

### A benchmark on Railway

Railway is where people who build with AI deploy their backends, so the next measurement is there.
`bench/railway` has the same URL shortener on PostgreSQL twice: in Vu (`web`, `pg`) and in Node
(Express and node-postgres, the stack an agent usually picks). A load generator runs inside the
Railway project, and a workflow (`bench-railway`, run by hand) deploys all three and reports
requests/s, latency, memory, CPU and the monthly cost at Railway's prices. It needs the project's
token as the `RAILWAY_TOKEN` secret. On this machine first (`local.sh`, 2 cores shared with
PostgreSQL and wrk), Vu answered 7,093 requests/s in 5 MB and Node 3,689 in 138 MB, with Node using
3.4 times the CPU.

Building it found one gap: `net.listen` took IPv4 only, and Railway's private network reaches a
service over IPv6. A listener now takes both on one socket where the system has IPv6, and IPv4
alone where it doesn't. The http, net, web and WebSocket suites pass.

### Kept binaries and a new CPU

This machine's VM moved to a different CPU, and `vu run --release` began failing with "Illegal
instruction". Optimized builds use `-march=native`, but the keys of what Vu keeps (the `vu run`
binary cache, `VU_CACHE` and the split build's objects) didn't include the CPU, so a binary made for
the old CPU's AVX-512 instructions was reused on the new one. Those keys now include the CPU's model
and feature flags when a build uses `-march=native` (`/proc/cpuinfo` on Linux, `sysctl` on macOS).
The installed compiler had the same problem, being an optimized build itself; `compiler/build.sh`
recovers from that only by bootstrapping again from the seed (move `compiler/vuc` away first).

## Round 28: accounts for backend apps

The goal: an app with accounts on PostgreSQL, from `vu new api NAME` to Railway, with nothing
security-sensitive left for the person (or the model) writing it to get right.

**`std/auth`.** Password hashes are PBKDF2-HMAC-SHA256 with 600,000 iterations in Django's format
(`pbkdf2_sha256$600000$SALT$HASH`), so users can move between a Django app and a Vu app with their
passwords. Checking compares in constant time and refuses malformed hashes and ones asking for more
than 10 million iterations. Sessions are 32 random bytes; PostgreSQL keeps only their SHA-256.
`current_user` reads a Bearer token or the session cookie (HttpOnly, Secure, SameSite=Lax). CSRF
tokens are an HMAC of the session token. `tests/run_auth.sh` checks hashes both ways against Django
6.1 (60 random passwords per run, including Unicode, empty, 1,000-byte and invalid UTF-8 ones, and 14
malformed hashes), and sessions against PostgreSQL 16, plain and under the sanitizers.

**A hash no longer stalls a server.** A task runs until it waits, and a password hash takes 0.4 s
of CPU, so every connection on the same thread waited for it. `pbkdf2_sha256` now lets the other
tasks run every 16,384 iterations. Measured with one task thread: a task ticking every 2 ms saw a
longest gap of 14 ms during a 600,000-iteration hash, instead of the hash's 390 ms. (Targeted test
728 checks this with 64 tasks, so some share the hashing thread whatever the number of cores.)

**`pg.from_url`, `pg.pool`, `pg.give_back`.** Platforms give `DATABASE_URL`; parsing it was 40
lines in every app. The Railway benchmark's own parser had a bug the new tests found in the first
version of `from_url` too: a `%` two bytes from the end read past the string. `give_back` replaces a
connection that broke, so a database restart doesn't leave a pool of dead connections.

**`Shared` values can hold channels of anything.** The checker refused a `Shared` struct holding a
`Chan[pg.Db]`, because a `pg.Db` holds a connection. But a task takes a value out of a channel to own
it, so no two tasks use a connection at once. Targeted test 730 runs a pool of connections in a
`Shared` value from 10 tasks.

**`vu new api NAME`** writes a JSON API with sign-up, sign-in, sign-out, `/me` and per-user notes,
plus a Dockerfile and `railway.json` (`vu new web` gets a `railway.json` too). It hashes passwords
before taking a database connection, so a burst of sign-ins doesn't hold the pool. `run_auth.sh`
drives it over HTTP with 32 checks: cookies and Bearer tokens, wrong passwords, unknown emails,
another user's notes, a cross-site POST (403), logout, and a stored hash with 1,000 iterations
being upgraded at sign-in. CI runs `run_pg.sh` and `run_auth.sh` on Linux now (with Django).

A language gap showed up: a function value can't take a `var` parameter (by design: a closure could
hold the same variable), so handlers can't be `fn(var pg.Db, ...)` values. The template names its
routes in an enum and calls each handler with `&db` from one function.

Attack rounds: (1) malformed hashes, iteration limits, a 1 MB password (2,000 iterations in 6 ms:
the key is hashed once), tokens' alphabet and uniqueness over 2,000, CSRF with the wrong token,
session, secret or none: no findings. (2) `pg.from_url` on 13 URLs: found the `%` read past the end.
(3) the API template over HTTP: no findings beyond my test harness (it expected JSON from a 403).

**`std/stripe`.** Checkout sessions, any API call (form fields with Stripe's nested names, an
idempotency key, Stripe's error message on a refusal), and webhook verification. `run_stripe.sh`
checks the calls against a fake Stripe server (the exact fields and headers that arrive, that a
call to a URL other than a `/v1/` path never leaves, and that one without a key doesn't either) and
86 webhook cases per run against what Stripe's Python library (16.1) decides: the right signature,
one of two `v1`s, another secret, a changed body or timestamp, `v0` only, no timestamp, upper-case
hex, a digit short, timestamps from 5,000 s ahead to 1,000 s old, and bodies that aren't events.
One deliberate difference: Stripe's libraries accept a timestamp any distance in the future, and
`verify_webhook` refuses one more than 5 minutes ahead. Attack round: no findings.

**`std/s3`.** Put, get, exists, delete and presigned URLs, signed with AWS Signature Version 4.
The signer matches AWS's documented example (the presigned GET of `test.txt` in `examplebucket`,
signature `aeeed9bb...`) and, in `run_s3.sh`, botocore's signatures for 120 random requests per run.
The first version sorted the query as `name=value` strings, which puts `a-b=` before `a=` (`-` sorts
before `=`); SigV4 sorts by name. No request made it wrong (the presign parameters don't collide that
way), but it's fixed. moto's S3, with signature checks on, runs put, get, exists and delete, and
refuses a wrong secret. moto answers 500 to every presigned URL while it checks signatures (boto3's
own included), so a second moto without checks shows where they lead. Attack round: no findings
beyond moto's quirks (that, and urllib's default form type on a PUT making moto drop the body).

**`std/mail`.** SMTP (STARTTLS or TLS from the start, PLAIN or LOGIN sign-in) and Resend's API, with
messages that can't carry injected headers: a line break in an address, name or subject is refused.
`run_mail.sh` checks it against aiosmtpd 1.4 (STARTTLS required with sign-in, TLS from the start, a
local relay) and reads each delivered message with Python's `email` package: decoded From, To, Cc,
Reply-To and a long subject in UTF-8 that wraps, no Bcc header while the Bcc recipient gets it, the
text and HTML bodies byte for byte (including lines that start with a dot), and no line over 998
bytes. It also checks the refusals: a wrong password (the server's 535), a remote server without
STARTTLS, a server that sends a reply between its 220 to STARTTLS and the handshake, bad addresses,
and a bad Resend key. Attack round: no findings in `mail.vu`. The test harness needed two fixes for
aiosmtpd (it can't take port 0, and it hides AUTH on a TLS-from-the-start connection unless told).

**`?` after calls in its own arguments.** Writing these modules ran into the same refusal four
times: `share(pg.from_url(os.env("DATABASE_URL"))?)` was "a `?` inside an expression that already
did something before it", because of `os.env`. But a `?` is moved ahead of its statement together
with its arguments, so calls inside them run in the same order either way; only a call to the
left of the whole `?` would be reordered. The checker now counts only those. Targeted test 731
checks the order of every call in nested and side-by-side `?`s, and on both failing paths; tests 292
and 296 (a call to the left, and in an assignment's value) are still refused.

**`examples/saas`.** The modules together: accounts, a subscription through Stripe Checkout whose
webhook switches the user's plan, a welcome email sent from its own task, and avatars uploaded from
the browser to S3 with presigned URLs. `run_saas.sh` runs it against PostgreSQL, a fake Stripe and
Resend, and moto's S3, through a customer's whole path in 27 checks: the email's sender, recipient
and link, the exact fields Stripe receives, a forged webhook, one replayed an hour later and one
without a signature (all 400, plan unchanged), the real one, cancelling, the avatar's bytes back
through the redirect, another user who sees neither, and a cross-site POST. It passed on its first
run, so I checked that the checks bite: with the app given another webhook secret, the real webhook
gets 400 and the plan checks fail.

**Sign-in limits, and the client's address.** Nothing in Vu could say where a request came from,
so a login route couldn't be protected from password guessing. `net.peer(conn)` gives the other
end's address (an IPv4 client of a dual-stack listener as IPv4: targeted test 733), and
`http.Request` has a `peer` field, filled for HTTP/1.1 and HTTP/2. That's a change that breaks code
building a `Request` by hand (tests, mostly): add `""` at the end. `web.client_ip(req, proxies)`
reads `X-Forwarded-For` from the right, so behind Railway's proxy (`proxies` 1) a client that sends
its own header doesn't choose its address. `web.limit` is middleware that answers 429 past a number
of requests per client per window, on chosen paths; the per-client counts live in a channel of one,
so tasks on different threads take turns. Test 732 checks addresses behind 0 to 2 proxies, the
429s, Retry-After, other clients and other paths. `vu new api` and `examples/saas` limit sign-ins
and sign-ups to 20 a minute per client (`PROXIES`, which their Dockerfiles set to 1), and
`run_auth.sh` checks that the 21st gets 429 while other routes still answer.

**`std/jobs`.** Background jobs in PostgreSQL: enqueue with a delay, workers that take jobs with
`FOR UPDATE SKIP LOCKED` and a lease, retries with doubling waits, and failed jobs kept with their
error. `run_jobs.sh` runs 200 jobs through 6 workers sharing 4 connections, every tenth failing on
its first try: all 200 succeed exactly once, and the 20 failures wait to be tried again. It also
checks a delayed job that isn't taken early, kinds, a lease that ends (the job is taken again, on
its second attempt) and a job that fails 5 times (kept, failed, with its last error, until
`retry_failed`). It passed on its first run. `examples/saas` now sends its welcome email as a job:
`run_saas.sh`'s fake Resend refuses the first try, and the email arrives on the second, 10 s later.

**`std/migrate` and `pg.run_sql`.** Migrations from `migrations/*.sql`, each applied once in name
order, in a transaction with its record, under an advisory lock so replicas starting together take
turns; a file that ran and then changed stops the app. Since `pg.query` takes only SQL written in
the program, files go through `pg.run_sql` (the simple query protocol: several statements, no
parameters). `run_jobs.sh` checks two files, a rerun that applies nothing, a failing file whose
table is rolled back, the fixed file, an edited one (refused), and two instances started at once
(one applies the new file, the other waits and applies nothing). `vu new api` now writes
`migrations/001_init.sql`, and `run_auth.sh` tests the project `vu new api` writes rather than the
template's source.

**Function values can take `var` parameters.** The templates named their routes in an enum and
dispatched in one function, because a handler couldn't be a `fn(Net, Os, var pg.Db, ...)` value. The
rule against it protected one thing: a closure that borrows a variable must not also be handed that
variable with `&`, or there would be two ways to change it. An own closure has its own copies of what
it captures, and a named function captures nothing, so only borrowing closures were ever a risk.
Function types now have `var` parameters (`fn(var pg.Db, Str) -> Int`), named functions with `var`
parameters are values, and closures can declare `var` parameters when they're `own fn`. Calls pass
`&` and get the same exclusive-access checks as calls to named functions. Targeted test 734 runs
named functions, own closures, a generic `apply[T](f: fn(var T), var x: T)`, a list of handlers and
a `Shared` closure; 735-739 refuse a borrowing closure with a `var` parameter, a missing `&`, a
`fn(var Int)` where `fn(Int)` is expected, the same variable passed twice, and an own closure
handed what it captured (moved). Test 462, which checked the old refusal, now checks the call. `vu
new api` and `examples/saas` route to handlers with `route(net, os, env, me)`, with no enum.

**`vu new app NAME`.** A web app with accounts rendered on the server, for people who want pages
rather than a JSON API: sign-up and sign-in forms, a page of notes for each user, sign-out, all as
templates in `main.vu`. Forms carry CSRF tokens (tied to a short-lived cookie before sign-in, and to
the session after). It uses migrations, the sign-in limit and the same cookies as `vu new api`.
`run_auth.sh` drives it as a browser: 25 checks on cookies, tokens read from the pages, redirects;
forms without a token, with another one, or from another site (403); a note with markup (shown
escaped); another user's notes (neither shown nor deletable); wrong passwords, unknown emails,
sign-out and sign-in again.

**Metrics.** `web.track` and `web.metrics_page` count requests by method and status and time them
into a histogram, in Prometheus's text format (`prometheus_client`'s parser reads it: checked by
hand). Unknown methods are counted as `OTHER`, so a client can't create labels. Targeted test 740.

**`call() else x = value`.** Twice in the new modules a failing call only needed to set a flag, and
`call() else ok = false` didn't parse, so it became a four-line `match`. It's now a statement: the
assignment (any of `=`, `+=`...) runs when the call fails, and the call's value, when it succeeds,
is freed. Using it where the call's value is wanted (`let n = f() else bad = true`) is refused, and
so is `opt else x = v` on an optional (the message says to use `if v = opt`). Targeted tests
741-743, under the sanitizers (a `Str` result is freed: LeakSanitizer reports nothing).

**`std/ai`.** Most of what people build and deploy now calls a language model, so the backend
modules include a client for Anthropic's Messages API and OpenAI's Chat Completions: a system prompt,
a conversation, the answer's text and token counts, retries after 429/5xx/529 that follow
`Retry-After`, and the service's own error message. `run_ai.sh` checks it against a fake of both
APIs. I compared the requests with what the official Python libraries (anthropic, openai) send for
the same conversation, by pointing them at a small server: the same paths and JSON bodies. OpenAI's
reasoning models get `max_completion_tokens` with `m.limit_field`. Not yet: streaming, tool calls,
images.

**`pg.transaction`**, now that a function value can take `var db: pg.Db`: it runs the function
between `begin` and `commit`, or rolls back and passes the error on. `run_jobs.sh` moves money
between two rows twice; the second would overdraw, fails, and leaves both rows as the first left
them.

`examples/saas` has the pattern most AI products have: `/ask` sends a question to Claude for users
on the paid plan (402 otherwise) and counts the tokens per user. `run_saas.sh` checks the 402
before paying, the answer after, and what the (fake) Anthropic API received.

**Server-sent events.** Streaming a language model's answer token by token, live dashboards and
notifications all want a response that keeps going. `web.stream(&app, path, handler)` runs the
middleware (so a stream can require sign-in), sends the `text/event-stream` headers, and hands the
handler the connection; `web.event` sends an event, with data of any number of lines. It reuses the
path WebSockets take: the route answers 101 inside the app, and the server gives the connection to
the app instead of writing a response. `run_sse.sh` reads the streams with the HTML standard's
parsing rules: named and unnamed events, multi-line data with `\r\n` and `\n`, Unicode, a 401 from
middleware, 30 clients at once, 5 clients that leave an endless stream (all 5 handlers notice and
end), and HTTP/2 (505).

**Streaming a model's answer.** `http.stream` gives a response's body to a function as it arrives
(decoding chunked transfer coding), and `ai.stream` uses it to read Anthropic's and OpenAI's event
streams, sending each piece of text on a channel. A reader that closes the channel (a browser that
left) stops the request. `run_ai.sh` streams from a fake of both APIs that splits its output in the
middle of lines and of UTF-8 characters and sends it slowly: the pieces arrive as written (the first
well before the end), with `\r\n` lines too, after a 529 retried before any text, and with an error
event in the middle; a reader that stops after two pieces stops it. `examples/saas` has
`/ask/stream`, relaying the pieces to the browser as server-sent events, and `run_saas.sh` checks the
events and the refusal when signed out.

`call() else other()`, where `other` returns nothing, is now a statement as well (test 744).
`run_sse.sh` also opens a page in Chromium (when Playwright is installed) whose `EventSource` reads a
stream: the browser gets the six events, multi-line data and Unicode as sent.

**CORS.** A frontend on another domain (a React app on Vercel calling an API on Railway) couldn't
call a Vu app: there was no CORS, and `web.same_origin` refused its posts. `web.cors(origins,
credentials)` answers preflights for listed origins, adds the headers, and marks the request so
`web.same_origin` lets it through; other origins get nothing. Test 745 checks the headers, the
403s and `*`; `run_cors.sh` loads a page in Chromium whose script calls an API on another port that
allows it (a preflight with `Authorization` and credentials: the API answers) and one that doesn't
(blocked). `vu new api` turns it on with `CORS_ORIGINS`.

**An independent review of the new modules.** A separate agent, which hadn't seen them being
written, read `auth`, the new parts of `web`, `stripe`, `s3`, `mail`, `jobs`, `migrate` and the two
starters, looking for attacks. It confirmed the PBKDF2 format, the constant-time compares, the CSRF
binding (including the pre-session cookie), Stripe's signature and time checks, the SigV4
canonical form, mail's header and STARTTLS handling, and SSE's line handling. It found:

1. **`web.cors` opened `web.same_origin` too widely (confirmed).** Every allowed origin was marked,
   including `"*"` and origins allowed without credentials. A browser sends cookies on a cross-site
   form post whatever CORS says, so any site could make a signed-in user change things. Now only
   origins listed by name with credentials pass `same_origin`. Test 745 adds the `"*"` post: 403.
2. **Jobs had no fencing.** A worker that ran past its lease could delete or reschedule a job that
   another worker had taken since. And a job whose worker always crashed was taken forever. Each
   take is now numbered (`attempts`), and `done`, `retry` and the new `jobs.extend` only act on the
   take that's current. A last attempt whose lease ends marks the job failed. `run_jobs.sh` adds a
   stale `done` and `extend` (no effect) and a lost last attempt (failed). The module's docs claimed
   a job never runs twice; they now say at least once.
3. **`web.limit` cleared every count when its table filled with 100,000 current addresses
   (confirmed).** So a blocked client could free itself with fresh addresses. It now keeps the
   clients over the limit and drops the others (test 746).
4. **`s3.presign` signed an empty key**, which is the bucket's own URL (a GET lists every object).
   It now fails on one, and on methods other than GET, PUT, HEAD and DELETE; it `throws`.
5. Smaller ones, also fixed: mail kept a multi-line SMTP reply of any length (now at most 1 MB);
   `migrate` made its table before taking the lock (replicas starting together could collide);
   `auth.session_token` gave up on an `Authorization` header that isn't `Bearer` (Basic auth on a
   staging proxy) instead of reading the cookie. The SPEC now says to act on each Stripe event id
   once.

Not changed: a 600,000-iteration dummy hash for unknown emails is slower or faster than a stored
hash with another count (Django's newer defaults), which could tell an attacker which emails have
accounts. But the sign-up form says so outright anyway. The starters default `PROXIES` to 0 outside
their Dockerfile, which sets 1.

**A stale-poison bug in sanitizer builds with tasks.** CI on macOS failed `run_ai.sh`'s streaming
test under AddressSanitizer with "stack-use-after-scope", on its second request. It reproduced on
Linux with `CC=clang` and `--san`: finished tasks' stacks go back to a pool, and clang marks a
block's locals poisoned when the block is left, so the next task on that stack started with
another task's poison and tripped over it. gcc's ASan doesn't poison scopes the same way, which is
why the gate didn't see it. A reused stack is now unpoisoned before a task starts on it. 35 targeted
tests with tasks, built with clang and the sanitizers, print what they should with no reports.

## Round 29: the Postgres library

**Typed rows.** `pg.query` gives text, and every app had a `pg.text(rows, i, "col") else ""` per
field and `int(...)` per number, or a hand-written `json_agg`. `pg.query_as` and `pg.one_as` read
rows into structs, the type coming from where the result goes (`let users: [User] = ...`). The server
makes the JSON: the statement becomes a CTE, so `RETURNING` works, and the SQL is still a `const`
(the library joins it to its own constant text). `run_pg.sh` puts 300 rows through it: int, bigint
near 2^62, numeric, double precision (`i / 7` exactly), boolean, text with quotes, backslashes, tabs,
newlines and emoji, text[], jsonb into a nested struct, a nullable column, date and timestamptz.
Every field of every row came back equal. It also checks no rows, `one_as` with none (nil), INSERT
and UPDATE ... RETURNING, a field of the wrong type and a missing column (`from_json`'s messages, with
the field), and a server error (`describe`'s message). Writing the test turned up one surprise:
timestamps come in the session's time zone (the test sets UTC), now said in the docs.

**How fast it is.** `bench/pg/run.sh` runs the same three workloads in Vu's `pg`, Python's asyncpg
0.32 and psycopg 3.3.6, and Node's pg 8.23 against one PostgreSQL 16 on this machine (2 cores, fsync
off, best of 3):

| client | 20,000 point selects | one 200,000-row select | 10,000 inserts |
|---|---|---|---|
| Vu pg | 2.89 s | 0.14 s | 1.18 s |
| asyncpg | 2.92 s | 0.36 s | 1.59 s |
| psycopg 3 | 2.85 s | 0.44 s | 1.41 s |
| node pg | 4.06 s | 0.71 s | 1.65 s |

Point selects are a round trip each, and the server's time sets the pace: the three fastest are
within noise of each other. So the prepared-statement cache I'd planned isn't worth it (asyncpg has
one, and it isn't faster here). Reading many rows is where a client's own code shows, and there Vu is
2.6 times faster than asyncpg and 5 times faster than node-postgres. Go's pgx wasn't measured: its
module proxy can't be reached from this machine.

**Later** (round 31): that was wrong. Go's pgx, measured once its module proxy could be reached, did
the point selects in 1.17 s: the server's parse and plan were most of each query, and pgx keeps a
prepared statement per SQL text. `pg` now does too.

**COPY and LISTEN/NOTIFY.** `pg.copy_in` loads rows with `COPY ... FROM STDIN`, escaping each value
for the text format, and `pg.copy_out` returns `COPY ... TO STDOUT`'s output. `run_pg.sh` loads
100,000 rows whose names hold tabs, newlines, carriage returns, backslashes, `\N`, `\.`, quotes,
commas, Unicode and NULLs, and reads every one back unchanged with `query_as`: 0.20 s, where 10,000
single inserts took 1.18 s in the benchmark. A value with a zero byte is refused before anything is
sent; a duplicate key gets the server's error, loads nothing, and leaves the connection usable.
`pg.listen`, `pg.notify` and `pg.wait_note` carry notifications between connections. The test
checks Unicode payloads, a timeout with nothing, notifications that arrive while the listening
connection runs a query (kept and given in order), one sent in a transaction that rolls back
(never delivered) and one that commits (delivered after the commit, not before), `unlisten`, 1,000
in a row in order, and a channel name with SQL in it (refused). LISTEN/NOTIFY passed on its first
run; COPY's first run gave the server's "COPY from stdin failed" for the zero byte instead of a clear
message, so values are now checked before the COPY starts.

## Round 30: releases you can install

Each `v*` tag now builds a GitHub release (`.github/workflows/release.yml`): the compiler with the
standard library, and the six MCP servers, for Linux x86-64, Linux ARM64 and macOS on Apple silicon,
with their SHA-256 sums. `packaging/release.sh` compiles the shipped `vuc` from the tag's
`vuc_seed.c` with `-O3` for a baseline CPU (x86-64-v2, armv8-a), not the build machine's
(`-march=native` would give "Illegal instruction" on an older CPU), and builds Linux in an Ubuntu
22.04 container. Run here, the binaries it made needed glibc 2.34 at most (`objdump -T`); the
compiler links only libc. A tag's release fails if `vu version` doesn't say the tag's version. A
tag pushed before the workflow existed is released from Actions with Run workflow and the tag.

`install.sh` (for `curl -fsSL https://vulang.org/install | sh`) picks the platform, finds the latest
release from GitHub's redirect (or takes `VU_VERSION`), checks the archive against SHA256SUMS,
checks that the compiler runs, and only then replaces `~/.vu`, writing a `vu` script in
`~/.local/bin`. Tested here with curl and with wget only, against a local server: a fresh install,
an update, a corrupted archive (refused, nothing installed) and a version that doesn't exist. The
release job writes the Homebrew formula (`packaging/homebrew/formula.sh`, Linux and macOS) to
`Formula/vu.rb` on main, so this repository is the tap, and a last job runs the installer on all
three platforms and `brew install` and `brew test` on macOS against the published release. That
job and the macOS and ARM builds haven't run yet; vulang.org/install needs the site to serve
`install.sh` (the site is in another repository).

## Round 31: prepared statements, and Go's pgx

Go's module proxy became reachable, so `bench/pg` gained Go's pgx 5.7.6 (`bench/pg/go`). It did the
20,000 point selects in 1.17 s against Vu's 2.90 s. With `PGX_MODE=exec` (pgx without its statement
cache) it took 3.24 s, slower than Vu: the whole lead was the cache, the server parsing and planning
each query once per connection instead of every time.

**`pg` keeps a prepared statement per SQL text** on each connection, named `vu_N`, and the columns of
its result, so a query run again sends only Bind, Execute and Sync. A statement is remembered only
once the server confirms its Parse, and names aren't reused, so a refused Parse can't collide with a
later one. A kept statement the server can't use any more (a table it reads changed shape, 0A000;
or gone, 26000, after DISCARD ALL or a pooler moving the session) is forgotten, and outside a
transaction the query is run again, parsed anew. `db.prepare = false` turns it off, for PgBouncer in
transaction mode. `tests/pg/prepared.vu` checks each of those, and that the server then holds exactly
the statements `pg` remembers. Its first run caught a test mistake (an expected sum worked out by
hand: 2001, where Python gives 1999) and showed that after DISCARD ALL `pg` remembers statements the
server dropped; each is parsed anew on its next use, which the test now checks for all of them.

`bench/pg/run.sh`, five clients against one PostgreSQL 16 on this machine (2 cores, fsync off, best
of 3):

| client | 20,000 point selects | one 200,000-row select | 10,000 inserts |
|---|---|---|---|
| Vu pg | 1.66 s | 0.11 s | 0.86 s |
| Go pgx 5.7.6 | 1.27 s | 0.11 s | 1.01 s |
| asyncpg 0.32 | 2.44 s | 0.33 s | 1.32 s |
| psycopg 3.3.6 | 2.58 s | 0.39 s | 1.46 s |
| node pg 8.23 | 3.82 s | 0.69 s | 1.56 s |

Vu's point selects went from 2.90 s to 1.66 s and its inserts from 1.33 s to 0.86 s. Go is still
1.3 times faster on point selects; the runs vary by up to 0.3 s, so the bulk and insert columns are
a tie. strace shows where Go's lead comes from: per query both make one write and about one and a
half reads, but where Vu sleeps in `epoll_wait` until the answer comes, Go's runtime keeps threads
spinning (17,856 `nanosleep` and 4,473 `futex` calls for the run), so it notices the answer sooner,
at the cost of 15 s of system time against Vu's 1 s. Not copied, for now.


**Under concurrency.** One query at a time measures how soon a client notices each answer, which is
what Go's spinning threads buy. A server runs many at once, so `bench/pg/concurrent.sh` has WORKERS
tasks (Vu) or goroutines (Go, with pgxpool) share a pool of CONNS connections and run 100,000 point
selects between them, taking a connection for each query as a web handler does. It reports queries a
second and the client's CPU time per 1,000 queries (best of 3; both clients' checksums agree; the
client shares this machine's 2 cores with PostgreSQL, so the CPU it uses the server doesn't get):

| workers, connections | Vu pg | Go pgx 5.7.6 (pgxpool) |
|---|---|---|
| 10, 10 | 35,469 /s, 16.1 ms CPU | 34,734 /s, 19.8 ms CPU |
| 50, 10 | 30,697 /s, 18.1 ms CPU | 24,347 /s, 27.0 ms CPU |
| 200, 20 | 30,308 /s, 17.2 ms CPU | 27,483 /s, 24.5 ms CPU |

Vu ties Go with a connection per worker and is 1.1 to 1.26 times faster when workers wait for
connections, using 18 to 33% less CPU per query in every case. Measured on one 2-core machine only.

## Round 32: vu speedup

**The aim:** something that makes people want Vu without first learning it. Python is the largest
audience, slow Python is a daily pain, and Vu looks like Python, so: `vu speedup FILE.py:FUNC` takes a
slow function with type hints, gets a Vu version of it, checks that version against the original on
thousands of inputs, measures both, and swaps the Vu one in only if it's faster. The helper is
Python (it has to call the original), carried inside `vuc` (`compiler/rt/speedup.py`); the port comes
from `--port` (written by you or a coding agent; `--prompt` prints what to give one) or from a model
(`ANTHROPIC_API_KEY` or `OPENAI_API_KEY`) in a loop that feeds back compile errors and every answer
that differs. Inputs are generated from the hints (edge cases, Unicode, ints past 64 bits,
infinities, NaN, values near each parameter's default, lists of the same length for functions taking
several) and can be recorded from a script (`--record`). Each answer must equal the original's:
types, values (floats to the last bit), and the exception class where it raises. Anything the Vu
version can't take runs the original: an int over 64 bits, a string Python can't encode, an argument
of another type than the hint, a panic, or a call the port hands back (`fail "vu-speedup: fallback"`).

**Measured** (`examples/speedup/*/bench.py`, realistic data, 2-core x86-64, Python 3.13, best of 3;
every port ported in agent mode by Claude from the prompt, and identical on every generated input):

| | Python | Vu | |
|---|---|---|---|
| `difflib.get_close_matches`, 1,000 words | 1.71 ms | 0.205 ms | 8.4x |
| `difflib.get_close_matches`, 10,000 words | 16.5 ms | 2.07 ms | 8.0x |
| jellyfish `jaro_winkler_similarity`, a pair | 3.72 us | 0.55 us | 6.7x |
| jellyfish `damerau_levenshtein_distance`, a pair | 15.9 us | 1.21 us | 13.2x |
| the closest of 5,000 names (Jaro-Winkler) | 22.6 ms | 2.37 ms | 9.6x |
| a GPS track's length, 100,000 points | 77.4 ms | 12.8 ms | 6.1x |
| the nearest of 5,000 points, 200 queries | 688 ms | 99.2 ms | 6.9x |

jellyfish's own Rust extension takes 0.74 and 1.84 us for the two pair functions on the same machine:
the Vu ports are faster per call. The numeric ports are bound by the C math library both languages
call; the string ports by Vu's own code. Where Python's C code already does the work (`re` and
`Counter`, `min` and `max`), the Vu version is slower (0.1x to 0.3x, the cost of passing arguments),
and it isn't swapped in.

**Built for it, in the language:** `s.codes()` (code points as an `[Int]`); Float methods for the C
math library (`x.sin()`, `y.atan2(x)`, `x.pow(y)` and 20 more); and an exported function that throws
now returns a panic on its thread as its error (`panic: ...`) instead of ending the program that
loaded the library (200,000 overflow panics in a row: the process kept 18 MB).

**What each round found.**
- Building it: the first port, `get_close_matches`, gave the same answers on its first check. 73% of
  the generated inputs only made the original raise (random `n` and `cutoff`): parameters with
  defaults now get values near them. The loader's settings were written as JSON (`false`) into Python.
  The check caught ctypes passing `n = 2**64` as 0 (it wraps ints instead of refusing them): ints are
  range-checked. The port was only 2x faster: `chars()` made a string per character, so `s.codes()`
  went into the language (5.4x), and lists of strings now pass as one buffer instead of JSON (8x).
  ctypes cost 1.5 to 2 us a call, more than jellyfish's functions take: a CPython extension it builds
  now calls the Vu function directly (0.55 us for Jaro-Winkler, from 2.34).
- Numbers: 2 of 3,000 GPS tracks differed from Python in the last bit, in optimized builds only. gcc
  turns `pow(x, 2.0)` into `x * x`, which differs from glibc's `pow` for some x (0.37796883434360806
  squared: ...585 against ...582), and Python calls `pow`. Float methods now call the library through
  pointers the compiler can't see through; then the tracks matched on 10,000 inputs, and
  `run_speedup.sh` compares every method with Python's `math` bit for bit. `hypot` can't match:
  Python's `math.hypot` is its own algorithm; that's documented, and the prompt says so.
- Attacking the tool: a function faster in Python's C code (`Counter`, `min`, `max`) was swapped in
  though slower: now only at 1.2x or more (`--force` overrides). A port raising the module's own
  exception class came back as RuntimeError: the class is looked up in the function's module. A bool
  passed for an int was taken as 1 (`str(True)` isn't `str(1)`): ints must be exactly int. The
  generator had no NaN and no capital sigma (Python's `lower()` makes a final one "ς", Vu's doesn't):
  both added, and ports hand such calls back. My own mistakes, not findings: test copies that carried
  earlier swaps, and a range where `math.sinh` overflows.
- The last round found nothing: every port with five new seeds (150,000 checks), `--record` and
  `--inputs-file`, threads with panics in between, surrogates, NUL and `str` subclasses.

`tests/run_speedup.sh` (17 checks) is in the gate and in CI on all three platforms. Not measured: a
model writing the ports through the API (no key here; the loop is tested against a fake API that
answers with a port that doesn't compile, then a wrong one, then the right one).

## Round 33: the mistakes that get backends hacked don't compile

Most new backend code is written with an AI's help now, and a lot of it ships with the classic holes;
compromised packages that steal tokens (the 2025 npm worms) are the other way in. Vu already refused
SQL built at run time, text sent as HTML, and capabilities a package wasn't granted. This round
closed the gaps in those, and added the two most common remaining ones: a route nobody decided
about, and a request forged to the cloud's metadata address.

- **Packages.** An audit of the wall around them found five ways in: a package not granted `os`
  could still take a callback that returns an `Os`, a struct field holding such a callback, an
  interface function returning one, or write a closure that takes one and have the caller call it;
  and `args()`/`arg()` read the command line, where secrets are sometimes passed. Each is a compile
  error now (function and interface types are walked for capabilities, closures written in a package
  are checked, and the command line needs `os`); `tests/run_pkg.sh` tries all of them. A second
  round (generics over structs holding capabilities, optional and list function types, interface
  bounds) found nothing. `examples/supply-chain` shows the same compromised package in Node (the
  token reaches the attacker's server) and in Vu (the build stops, naming the package), recorded from
  a real run.
- **Routes.** Every `web` route, WebSocket and stream takes a Who before its handler: `web.Anyone`,
  `web.SignedIn(login)` or `web.Only(check)`; without one it doesn't compile, and the error says how to
  write it. `auth.users` is middleware that finds the session's user once. The `vu new app` and
  `vu new api` templates and the SaaS example declare each route's Who; the app template's handlers no
  longer check sign-in themselves (the check that's easy to forget). Testing it found that the
  `?next=` address wasn't fully encoded (an `&` in it would split it): it's percent-encoded now, and
  the app template returns to it after signing in (only on this site).
- **The HTTP client** resolves the host itself, refuses link-local addresses (169.254.169.254 and the
  other metadata addresses, in IPv4, mapped, NAT64 and 6to4 spellings), connects to the address it
  checked and then starts TLS for the name (`net.start_tls` gained `alpn:` for HTTP/2), so DNS can't
  pass one address and connect to another. `get_public`, `send_public` and a `public_only` Client also
  refuse private networks, for URLs from users. The classifier agrees with a Python model built on
  `ipaddress` on 12,000 random addresses. My first version fell back to connecting by name when every
  checked address failed, which would have reopened DNS rebinding; caught in review before it ran.
- `sqlite.prepared` took any text as SQL; it takes `const` SQL now, like `query` and `exec`.

Not done this round: a `Secret` type that can't be printed or logged (secrets in logs are the next
most common leak). Not measured: whether models write Vu backends with fewer holes than in other
languages; that needs the attack lab described in the plan.

## Round 34: field defaults, and finding things without reading them

What prompted it: while bringing vlint to parity on seven more large repositories, most of the work
went into finding things in the tools' own sources (rules.vu alone is 9,400 lines; `key_name` is
defined in three modules) and into editing long positional constructors to add one field.

- **Field defaults.** `limit: Int = 10` in a struct; a named construction can leave the field out,
  and a positional one can leave off fields with defaults at the end, so a field added at the end
  needs no change where the struct is built. A default is a constant (literals, consts, `[]`, `{}`,
  `nil`, lists and maps of those, structs and variants built from them), type-checked where it's
  declared, and each construction evaluates its own copy (a fresh list each time). The compiler's own
  `G` went from 104 positional arguments to 5 named ones, vlint's `L` from 55 to 16 and `Scopes`
  from 39 to none; the C the compiler makes of itself is the same size, and vlint's and vtsc's
  outputs on their regression corpora are unchanged.
- **`vu def NAME FILE.vu`** prints each definition of NAME in the program's modules with its file,
  line and first line; **`vu check --dups FILE.vu`** lists the functions defined under one name in
  several modules (vlint: 122, vgolint: 39; many are deliberate, so it's a report, not a warning).
- **Errors that name the idiom**: `.slice`, `.substring`, `.contains`, `.length`, `.trim`, `.indexOf`
  and others on strings, lists and maps say what to write in Vu. Each suggestion was checked by
  compiling and running it.
- `ts/NOTES.md` and `golint/NOTES.md`: where each rule and helper lives, how the pipelines fit, and
  each tool's parity loop; `ts/oxprobe.sh` runs oxlint and vlint on probe folders and prints only the
  differences (`ts/probes/` keeps eight with oxlint's saved output).

Attack rounds on field defaults:
1. Every kind of default, named and positional constructions, loops, mutation of one construction's
   list (ASan/UBSan clean, same output), and the errors (a call as a default, a wrong type, a gap in a
   positional construction, a generic type). Found: a default of the wrong type that no construction
   used wasn't reported (now type-checked at the declaration); and the "only fields with defaults at
   the end" hint was shown for too many arguments too.
2. Recursive defaults, hoisted named arguments with side effects mixed with defaults, closures,
   tasks, moving a defaulted list out, 1,000 constructions. Found: defaults that build each other
   (`A` builds `B` builds `A`, or `A` builds `A`) overflowed the compiler's stack; now an error naming
   the field and the cycle.
3. Copy-type structs, `to_json`/`from_json`, `vu fmt`, a module's default using its own const from
   a module with a const of the same name. Found nothing. (Converting vlint's `Scopes`, my conversion
   script missed a field whose type has a space, and the error didn't say which field lacked a
   default; it lists them now.)

Not done: defaults on generic types' fields, and `from_json` filling a missing field from its default.

**The profiler and small functions (2026-11-20).** `--profile` reported vgolint spending 10.6% of
its time in `ast.node`, a function of ten list pushes; in the release build it's about 1% (macOS's
`sample`). Every call kept a frame on the shadow stack, between compiler barriers, and on macOS each
access to the thread-local stack pointer is a call (`_tlv_get_addr`), two per Vu call: on a function
that small the frame costs several times the function, and the profile counted it as the function's
time. Now a small leaf function (no loop, no call to another of the program's functions:
`small_leaf` in c5_build.vu) keeps no frame in profiled builds and its time is its caller's, on the
calling line, as with inlining; other frames look the stack pointer up once (`vu_frame.tp`); and
profiled builds use `-O3`, as release builds do (they used `-O2`). Measured on this Mac: a loop
calling a two-push function took 0.43 s of user time profiled against 0.24 s in release, now 0.28 s,
and its time moved from the function (97%) to the calling line; vgolint on 2,981 packages, one
thread, 32.7 s profiled against 27.1 s, now 29.2 s. Quick builds keep every frame (panic
backtraces), and release builds have none, as before. `tests/run_profile.py` checks the leaf case
(tests/profile/leaf.vu). On this Mac, two of its other checks (samples per second, burn's share in
tasks.vu) fail with the old compiler and the new one alike; the gate wasn't run (it needs Linux).

**Memo (2026-11-20).** `Memo[K, V]` (`memo()`), a table that tasks fill once and then share:
`m.get(key, compute)` runs `compute(key)` the first time any task asks for key (one that asks while
it runs waits) and hands every caller the same frozen `Shared[V]`. Tasks still share no mutable
state they can see: a value never changes once it's in, and the table's lock is held only to find,
claim or fill an entry (`compiler/rt/memo.c`, one lock for every Memo so that a cycle across two is
seen too). Waiting holds the waiting task's thread, so a computation can't park its own task: the
scheduler stops the program if one tries (`vu_block` with `vu_memo_depth > 0`), and `vu_task_yield`
doesn't yield there. A computation that needs its own key, directly or through other threads'
computations, stops the program with that message instead of hanging. Kept as `Memo[{K: V}]`, so the
map helpers find its key and value types. Tests: tests/targeted/769 to 780 (computed once across 8
tasks and a par loop with nested gets, checked against Python; a cycle within one task and across
two; a wait inside a computation; Int, Bool and Str keys with the empty Str, values owning lists, a
Memo in a struct and in a Shared value, a computation running a par loop and spawning a task; the
refused types and calls). Attack rounds: the first found only mistakes in my tests (a channel that
already held a value, so nothing waited; a miscounted total; `own` missing for spawn; an error's
wording); the second found nothing. ThreadSanitizer (clang) reported nothing on the task tests; the
par ones can't be built with it on macOS (no OpenMP in Apple's clang) and were run under ASan/UBSan.
Not done: Memo in generic functions, and in `--lib` exports (a panic caught there would leave a key
being computed). vgolint is its first user: each imported package is read, and each of its files
parsed, once for all the workers.

**Sanitizer builds and AVX-512 (2026-11-20).** CI's `mcp (ubuntu-24.04)` job started failing on
the `20261116.376.1` image: mcp/time's sanitizer build stopped at startup with an AddressSanitizer
"SEGV on unknown address ... dereference of a high value address" in `fn_zone` (the first
`time.parse_tzif`). Only some runs failed: the ones on AMD Zen 4 (EPYC 9V45, 9V74). `vu build --san`
compiles with `-march=native`, and there gcc 13.3 spills AVX-512 registers to 64-byte aligned stack
slots (`vmovdqa64 ZMMWORD PTR [rbx-0x340],zmm5`, the faulting instruction); the image's libasan8
(from gcc 14.2) turns on fake stack frames for use-after-return checks by default, and those are
32-byte aligned, so the aligned store faults (a #GP, which the sanitizer can only report as a high
address). Measured on CI (a throwaway branch's runs, 6 runners): Zen 4 code under the sanitizers
crashed 20 of 20 times with the runtime's default, 0 of 20 with `detect_stack_use_after_return=0`,
built with `--param asan-use-after-return=0` or built with `-mno-avx512f`; it crashes the same way on
an Intel Xeon 6975P-C, whose own native code doesn't spill there. Sanitizer builds on x86-64 now
add `-mno-avx512f` (AVX2's 32-byte slots fit the fake frames), which keeps the new use-after-return
checks rather than turning them off.

**par loops in tasks on macOS (2026-11-20).** CI's `core (macos-15)` job failed on
`targeted/779_memo_in_shared.vu` (exit 101, no output): `panic: spawn can't be used inside a par
loop`, though no par loop was running. Not Memo's doing: 8 tasks that each run a par loop and then
spawn (now `targeted/781_par_then_spawn_in_tasks.vu`) failed 40 of 40 runs with 2 or more task
threads, at times as a segmentation fault, and failed the same way with the spawn as the task's
first statement. The check is `omp_in_parallel()`, and libomp (macOS's OpenMP) finds which thread
calls it by default from the stack it runs on (`KMP_GTID_MODE` 0, or 1: 20 of 20 failed, the second
by crashing), while each Vu task runs on a stack of its own; with mode 2, which keeps the thread's
id in thread-local storage, 0 of 20 failed. The runtime now sets `KMP_GTID_MODE=2` on macOS before
OpenMP starts, unless the environment sets it. After: 781 0 of 30 failures at 2, 3 and 10 task
threads, 779 0 of 30 at 2 (it failed 7 of 30), and 118 targeted tests on tasks, channels, par loops
and Memo pass. Linux builds use gcc's libgomp, which keeps the thread in thread-local storage.

**Two more CI failures (2026-11-20).** `core (ubuntu-24.04-arm)` failed now and then on
`targeted/715_net_resolve.vu`: the right output, but LeakSanitizer reported a buffer allocated in
glibc's resolver (`__res_context_send`, under `getaddrinfo`). It didn't come back in 180 runs on
three ARM runners (a plain C `getaddrinfo` of the same name and Vu's test, 90 each), so it depends on
how the runner's DNS server answers; the buffer is the C library's, so sanitizer builds now leave
leaks allocated there out (`__lsan_default_suppressions`). `services (ubuntu-24.04)` failed once on
`run_mail.sh`: the test's SMTP server couldn't bind the port found free for it ("address already in
use"); tests/mail/server.py now starts each server again on a new port when that happens.

**Memo in split builds (2026-11-23).** vgolint crashed in about half of its cold runs on a
2,981-package Go repository on macOS: SIGABRT ("pointer being freed was not allocated") or SIGTRAP
from inside `vu_memo_claim`, now and then a crash in `realloc` elsewhere; vgolint v0.3.0 crashed 4 of
8 times. Never in sanitizer, `--profile` or `--malloc` builds, which aren't split: an optimized build
of a big program is compiled in parts (VU_PART), and memo.c's lock, condition variable and per-thread
identity were `static`, so each of vgolint's 60 parts had its own. Two threads running different
parts' code claimed and grew one Memo's table at once (the old table freed twice), and a waiter could
miss the fill that would wake it. They are `VU_G` now, one copy for all parts, as the node pools'
locks already were. After: 0 crashes in 20 cold runs (12 of 18 before, the same program built from
main), the same output each time. `tests/run_split.sh`'s check that no part has its own copy of the
runtime's state looked only at the compiler, which doesn't use Memo: it now checks a split build of
vgolint too (Memo, tasks, channels), and fails on the old compiler with `vu_memo_cond` and
`vu_memo_lock` defined in more than one part.

**`vu build --profile` over a long run (2026-11-23).** The profiler kept its first 65,536 samples
and dropped the rest, so a run past about a minute of CPU on one core (or 6.5 s across ten) was
profiled only at its start: vlint's 372 s of CPU came out as its first phase alone. Past the first
65,536 ticks, tick i now replaces a random row with probability 65,536/(i+1) (reservoir sampling;
the random number is a hash of i, so the signal handler shares no state), and the rows stay a
uniform sample of the whole run, in the same memory.

**vlint 0.5.0: oxlint 1.94.0 and tsgolint 7.0.2008 (2026-11-23).** vlint follows oxlint 1.94.0
now (`--version`, `--help` and `--rules` print the same bytes), and its type-aware rules, which run
on vtsc's types without tsgolint, follow tsgolint 7.0.2008. `no-deprecated` and
`no-unnecessary-type-assertion` are ported. On a React monorepo with its dependencies installed and
its own configuration, 207,757 of tsgolint's 207,907 type-aware diagnostics come out the same
(99.93%; in the files vtsc types, 64 missing and 51 extra; 81 files vtsc can't fully type hold
the other 174), and the other rules give the same output except 9 diagnostics of
`react/preserve-manual-memoization`, which isn't implemented. Cold, on a 10-core Mac: vlint 33.6 to
37.1 s, oxlint 1.94.0 57.2 to 63.1 s; warm with `--cache`, 2.6 s. The cold run went from 41 s to
about 32 s on the way (plans read each tsconfig once, a tsconfig cache, dense React Compiler state,
lib types shared by the workers; `ts/NOTES.md` has the list and the profile). 813 vtsc cases and
108 probes, each made from a difference found on that repository and reduced, are checked in.

**vgolint: lll, depguard, revive and SA1000 (2026-11-23).** A 2,981-package Go monorepo's config enables
depguard, lll and revive, and staticcheck with all checks, none of which vgolint had (it named them
on stderr as skipped and reported nothing for them), and vgolint ignored staticcheck's
dot-import-whitelist. Ported from what golangci-lint 2.14.0 pins: lll; depguard v2.2.1 (rule lists,
gobwas/glob file patterns, $gostd, the three list modes); revive v1.17.0's 23 default rules with
their arguments, its directives and confidence cutoff, and golangci-lint's line ranges for its
issues (source lines printed, LineRange in JSON); staticcheck's SA1000 (a port of Go 1.27.3's
regexp/syntax checks, the same as regexp.Compile on 23,105 patterns), ST1020, ST1021, ST1022 and
dot-import-whitelist. Folders holding only `package x_test` files were never linted, for any linter;
they are. On its lib/ folder, its own config gives `0 issues.` as golangci-lint does;
a strict variant gives byte-identical output (5,445 issues over five linters); revive's defaults on
lib/ and two large services give byte-identical output (6,886 issues), and hand-written cases for
the rest (11 configs, 1,284 issues) match in text and JSON. revive's rules were ported in three
parallel groups; each group's first comparisons shared golangci-lint's cache, which doesn't notice a
change of revive's settings, so every comparison was rerun with an empty cache. What's still
missing for that config: the gofmt and goimports formatters (not ported: they need go/printer).

**vgolint: the rest of staticcheck and govet (2026-11-24).** That monorepo's config runs staticcheck
with all checks and govet's defaults, and vgolint had 72 of staticcheck v0.8.1's 161 checks, 25 of
them as v0.6.1 had them, and 22 of govet's analyzers. Ported in parallel groups, each check against
its own testdata through golangci-lint 2.14.0: the 87 missing staticcheck checks, the 25 updated to
v0.8.1, and 12 govet analyzers; vgolint now lacks only ST1000, ST1003 (which that config turns off),
govet's inline (also off there) and pre-1.22 loopclosure. 158 of the 173 testdata suites give
identical output; the other 15 are harness limits (testdata importing other testdata), golangci-lint's
unstable sort, darwin files, `//line`, the two unported checks, and constraint-excluded files for
buildtag/directive. Found on the way: `type S[P *C, Q any]` didn't parse; related-information issues
were dropped when `checks` was listed, and ranked ahead of their issue; a local alias of a local type
was invalid in the type checker. golangci-lint itself changes which issues it shows where
max-same-issues or max-issues-per-linter cut, and which of two revive rules on a line it keeps.

**vgolint: a whole monorepo against golangci-lint, ST1000/ST1003, goimports (2026-11-24).** Every
package of that monorepo (105 patterns; golangci-lint 2.14.0 on 4 cores, empty
cache) compared with vgolint:
- with the repo's own config, formatters included: 5 issues, byte-identical;
- with a stricter config (staticcheck's `all` but ST1000/ST1003, govet's defaults, lll, revive's
  defaults, depguard, misspell, gocyclo, no limits): 187,963 of 187,963 issues the same; the output
  differs only by the order of issues at the same position, which golangci-lint's unstable sort
  doesn't fix either;
- ST1000 and ST1003 alone, with an initialisms setting: 8,687 issues, byte-identical (golangci-lint
  98 s, vgolint 17 s).

What the comparison found, all fixed: a panic when two packages' files shared a cache key
(deprecated.vu), generic fields and methods of imported types typed too late (unused, SA4006),
an alias of an embedded field not marked used, exported names starting with a non-ASCII capital, lll
reporting a too-long last line one line late, cached issues losing their extra source lines, SA9007
guessing HOME and the temporary folders instead of reading them. Packages are now matched for the go
command's own build context (`go list`'s GOOS, GOARCH, cgo, tool and release tags) rather than always
linux/amd64, and the standard library lints as the `std` and `cmd` modules (20,463 of golangci-lint's
20,514 issues there; the rest are vendored packages and checks that skip their own package). govet's
buildtag and directive also read the files build constraints leave out. The patterns load as go list
loads them: no package at all, a named folder with no Go file, and a named folder whose files are all
left out give golangci-lint's errors and exit codes (14 cases, cached and not).

New: ST1000 and ST1003 (staticcheck's lintName, `initialisms`, its exceptions), so all 161 staticcheck
checks are in; 162 of the 173 testdata suites now give identical output. goimports, on the printer
port: x/tools' own import sorting and grouping with `local-prefixes`, Go's pdqsort for the ties, and
the renames goimports makes on code that compiles; identical text and JSON on 33 hand-made cases,
that monorepo's library scrambled seven ways (478 to 589 issues each), and scrambled copies of x/tools
v0.50.0 (709) and x/net v0.59.0 (354). Files that import "C" are skipped by both formatters, as
golangci-lint does. `VGOLINT_REQUIRE_ALL=1` makes a config that enables anything vgolint lacks (a
linter, a govet analyzer, a revive rule) an error instead of a warning. `tools/shadow.sh` runs vgolint
beside golangci-lint in CI and reports differences without failing the job.

**vlint: eight type-aware differences from tsgolint 7.0.2008 (2026-11-24).** Found on the React
monorepo's per-package CI runs, each reduced to a probe in `ts/probes/` (it fails on 0.5.0):
`no-unnecessary-type-arguments` read a constructor's parameters only when the class was in the file
being linted (`type-args-ctor-other-file`); `no-unnecessary-type-parameters` reported an overloaded
function's or method's implementation, whose type tsgolint visits is the overloads'
(`type-params-overload-impl`); `no-deprecated` didn't follow a property through a mapped type whose
`as` clause only filters keys (`P extends X ? never : P`, which tsc still links;
`deprecated-filtering-as`); `no-unsafe-enum-assignment` read the keys of an imported receiver,
where tsgolint's symbol is the import's and has no annotation (`enum-access-imported-receiver`).
In vtsc: a rest element of a union of tuples (`...args: [A?, B?] | [B?]`) is spread into a union of
tuples instead of leaving the file untyped (`tuple-rest-union-of-tuples`); an intersection with one
iterable member is iterable (`spread-iterable-intersection`); an array literal's elements in an
`A[] | B[]` context get the union of the element types, not the last member's
(`array-ctx-union-of-arrays`); and inferring from a generic signature keeps a constraint naming the
signature's own type parameters, as getBaseSignature does (`base-signature-own-constraints`; one
package measured 0.9% more instructions). Over the 87 runs other than the largest package, 10
diagnostics that differed from oxlint 1.94.0 now match and none that matched differs. Not fixed: a
file narrowing a deferred conditional type with `in` (`'x' in mock`, vitest's `MaybeMocked<T>`)
stays untyped; narrowing it as tsc does moves the stop to an assertion relating that conditional
type to an intersection, which vtsc doesn't model. vtsc's 813 cases give the same output as
before (byte for byte; 3 of them fail with the lib folder used here, before and after), and the
116 saved probes all match.

**vlint: ten more of oxlint's rules (2026-11-24).** A configuration that turned on
eslint(no-restricted-properties), promise(no-multiple-resolved) or any of eight jsdoc rules
(check-property-names, implements-on-classes, no-defaults, require-property and its -description,
-name and -type, require-yields) got a note on stderr and nothing else; they are ported from oxlint
1.94.0. The jsdoc plugin follows oxc_jsdoc 1.94 now (a tag needs only a line start, so check-tag-names
found 4 more tags on one corpus, as oxlint does), counts only leading `/** */` comments, attaches each
to its node as oxc does, and reports the once-per-file rules in iter_all's hash-map order.
no-multiple-resolved walks oxc's control flow graph, so `rmore11.vu` builds a model of it (blocks
and edges in the order oxc adds them) for files with a `new Promise(fn)`. Checked against oxlint
1.94.0: the rules' own test cases (10 probe folders), 6 more probes (attacks, one generated), 2,400 generated
files of Promise executors (14,711 diagnostics), a 541-file corpus of package sources for the jsdoc rules
(2,276 diagnostics, three settings variants), 9,598 files of a monorepo plus that corpus for
no-restricted-properties (55,654), and 3,000 package files using `new Promise` (173): all identical
in JSON, order included. What the attack rounds found: comments in a template's `${}` were skipped
(rjest.all_comments, used by other rules too); a literal number past 2^53 crashed the property
name's printing; decorators' expressions aren't in vlint's walk; directives aren't attachable; the
1.90 parser's bracket rule; and a type-kind filter that dropped template expressions. Cost: on that
3,000-file corpus (480 MB, every file with a `new Promise`), the rule adds about 3 s of CPU to 14.5;
on the 38,000-file monorepo, under 1 s. The hash-map order is modeled with
aarch64's 8-byte control groups (the oxlint measured is darwin-arm64); large tables are exercised (one file
has 634 JSDoc comments, its order matches). Not checked: TypeScript-only corners of the CFG beyond
the probes, and the order on an x86-64 oxlint (16-byte groups), which can differ in tables of more
than 16 buckets.

**vlint: linting a package at a time costs half the CPU (2026-11-24).** A monorepo's CI job lints
its 88 package invocations two at a time (`--threads=4 --type-aware`, each package's config), and
vlint 0.5.0 was no faster there than oxlint. Reproduced on 10 cores, alternating runs, outputs
identical every time: 0.5.0 took 99.5 and 99.4 s and 840 and 838 cpu-s; now 73.7 and 76.7 s and
453 and 449 cpu-s; oxlint 1.79 74.1 and 73.5 s, 470 and 462 cpu-s. So the wall is oxlint's, not
better: the type-aware check of one mid-sized program is most packages' critical path. A
package's largest process went from 13.3 GB to 2.7 (the largest package; oxlint's 7.4); summed
over the process tree (forked shards counted once each) 12.3-12.7 GB against oxlint's 12.3-12.4.
What changed: a program checked alone no longer runs its workers as threads that each read, parse
and bind it again (they're forked from a worker process after parsing); workers are one per 400
files, at most 8 and the CPUs the process may use (on Linux its affinity and cgroup quota, not
`/proc/cpuinfo`'s count of the whole node); programs take CPU tokens; forked shards start cold
(the warm-up was a serial half); @types/node's `/// <reference lib>` no longer makes every program
be read twice; a single-worker program's files are read ahead by four tasks. Not measured: the CI
machine itself (its core count and quota aren't known here).

**vlint: an unused disable closed by an enable is reported at the disable (2026-11-24).** oxlint 1.94
moved it there; `probes/disable-enable-unused` (with `.args`, which oxprobe.sh now reads per folder).
Against oxlint 1.94 on that CI job, 79 of 88 invocations are now identical (76 on 0.5.0); the rest
are the React Compiler's preserve-manual-memoization (not ported: it needs the reactive-scope
passes) and the rules whose results depend on it, plus two files vtsc can't type yet.

**vlint: a type-aware worker per 200 files (2026-11-24).** On the CI job's pattern, alternated with
oxlint 1.79: vlint 71.2 and 71.2 s (478 and 475 cpu-s), oxlint 74.4 and 74.3 s (473 and 470);
outputs identical. 4% under oxlint's wall, not the 20% aimed at: most packages' critical path is one
program's check of its own files (the files nothing lints take 4-12 ms of 1-4.8 s), after 0.45-0.7 s
of reading and parsing declarations. Measured and not kept: a small warm-up before forking (less
cpu, no faster), 120 files a worker, and read-ahead threads in forking programs (their read+parse
2.0 -> 0.57 s, but the job 73.9 and 76.3 s with 14 s more sys time).

**vlint: dependencies' module records kept between runs (2026-11-24).** no-barrel-file makes the
module graph read and parse every file a package's imports reach in node_modules, about 10,000
files a package, the same ones for every package of a monorepo. A record (before its requests are
resolved) is now kept per package root under `$XDG_CACHE_HOME/vlint/modrec-BUILD` and used while
the file's times, size and inode are unchanged. The CI job's pattern from an empty cache, alternated
with oxlint 1.79: 71.3 and 70.4 s (451 and 455 cpu-s) against 74.8 and 74.8 s (471 and 469); 74.9 s
and 475 cpu-s before; outputs identical, 63 MB of cache. Measured, not changed: vtsc instantiates no
more than tsgo on the same program (554,000 against 791,000) and checks it as fast on one thread.

**Extern calls as cheap as a list read (2026-11-24).** vtsc's flat type and symbol tables are
moving to C, so that several checker threads can share them; each read became an extern call, and
in a split release build that cost far more than the small benchmark it was measured on: a call
into part 0 (the only part that includes the glue), `omp_in_parallel()` on every call for the
par-loop check, and a stack protector for the check's message buffer. Moving one table (`c.tk`,
2,800 read sites) cost +23-35% instructions retired on three programs. Now:
- a glue file named `.h` ("glue header", SPEC.md) has no state of its own: every part includes it,
  and its wrappers are `static inline`, so the calls inline into the Vu code (`tests/ffi/36`, and a
  generated check that a split build of it runs and that an edit to the header builds the parts
  again);
- the par-loop check asks OpenMP only while a par loop runs (`vu_par_live`, counted around each
  loop), and asks once per function at its start rather than per call, since whether a frame runs
  inside a par loop doesn't change while it runs; a call in a par loop's own body is still checked
  each time. The panic is unchanged and still happens only when the call is reached
  (`tests/ffi/37_header_par`, `38_par_unreached`, `39_closure_par`, and `09_par`).
With twelve tables moved: +2.1-4.0% instructions on the three programs (+0.4% with no check at all;
the rest is the check at each function's start). Measured on macOS (arm64, Apple clang); the FFI
suite passes there with leak detection off (LeakSanitizer isn't supported on macOS), 75 targeted
tests matching par, extern or ffi pass, run_split.sh 17 of 17, run_targeted.sh 776 of 776. The full
gate can't pass on this Mac: its other failures are the machine's (no LeakSanitizer, Apple clang
without -fopenmp for CC=clang builds, clang crashing on a 20,000-term expression, Python's Unicode
and HTML versions, Linux tools for the network suites); run_tools, run_profile and run_norm fail the
same way at the previous commit, and the par-loop programs give one output under -O3, --debug and
--malloc (31 of 31). Not yet run on Linux.

**The par-loop check only where a par loop can reach (2026-11-24).** The check at the start of each
function that calls C (whether it runs inside a par loop) was the rest of an extern call's cost: 2-4%
of vtsc's instructions once its tables moved to C, because it makes small leaf functions keep a
frame. Now the compiler looks at which functions each function's C names (`ffi_reach` in
c5_build.vu): a function keeps the check (`VU_FFI_ENTRY`) when a par loop's body reaches it through
calls, or when the program has a par loop and the function is used as a value (closures, named
functions passed around, interface tables, thunks: a value can be called from anywhere). Every other
function gets `VU_FFI_OFF`, a constant false, and the check compiles to nothing. Not counted as
reaching: main's caller and a spawned task's entry (a task runs on a thread of its own, never one of
a par loop's, and a par loop's body can't spawn). The panic is unchanged where it can happen.
Attack rounds: the first version counted a whole function with a par loop as reached, so a function
called outside the loop kept its check (`tests/ffi/43`, imprecise, not unsound); replacing the
marker text everywhere in a function's C also rewrote the compiler's own string literal naming it
(the fixed-point build caught it: now only the marker's own line is replaced); and a string that reads
like the par pragma with no block after it made the compiler index -1 (its own source hit it). New
tests: a closure made where no par loop reaches and called in one (`40`), a named function passed as
a value (`41`), an interface function through an interface value (`42`), a function no par loop
reaches with a par loop, a task and a closure in the program (`43`, output, and the emitted C checked
for `VU_FFI_OFF` there and `VU_FFI_ENTRY` in 40's closure), a method, a generic function and a closure
in a par body (`44`), a closure made inside the body (`45`), braces and quotes in the body's strings
and a string holding the pragma's text (`46`). In vlint all 1,009 functions that call C lose the
check: with vtsc's signatures also moved to C, instructions on the three programs 18.62, 16.90 and
55.19 G (18.48, 16.77, 55.20 before any table moved; 18.85, 17.24, 56.40 with the twelve flat tables
and the check). Measured on macOS (arm64): run_ffi 52 of 52 with leak detection off (LeakSanitizer
isn't supported there; with it, the same 18 fail on that alone as before), run_targeted.sh 776 of
776, run_split.sh 17 of 17; the full gate not run (it can't pass on this Mac); not run on Linux.

**vlint: node processes as the work needs them; no-barrel-file's graph scoped (2026-11-24).** On
the CI job's pattern without type-aware rules, vlint's plain lint cost 240 cpu-s against oxlint's
147: 341 node processes for JS plugins (one per two cores in every invocation, about 0.2 cpu-s each
to start, most for packages of a few dozen files) and a module graph that followed every import of
every dependency for no-barrel-file. Now a process is added only when the requests left are more
than 1.0 s of work for each process in use (at the time the first 16 answers and those after took),
and a dependency is followed whole only when it is reachable from what a linted file re-exports
whole. Measured alternated with oxlint 1.79: the plain-only job 180.9 and 181.7 cpu-s, 33.2 and
34.1 s (from 240.3 and 241.1, 41.0 and 40.0; node 130 -> 96 cpu-s, 341 -> 134 processes; oxlint
146-149), the full cold job 74.8 s twice, 451.5 and 449.0 cpu-s (from 78.4 and 79.1 s, 501 and 497;
oxlint 74.6 and 73.9 s, 473 and 468). All 88 outputs identical, the 133 probes
the same, vtest's 3 failures unchanged. Tried and not kept: kind_of answered from folder listings
(in Vu maps: more instructions; in C, shared by the process: 34,000 of 34,400 answers without a
stat, cpu unchanged) and integer keys for the React Compiler's value cache (-0.4% instructions).

**Lists' and maps' buffers from per-thread free lists (2026-11-25).** On macOS, malloc, free and
realloc were about a quarter of vlint's busy samples in its React Compiler: every list grew from
malloc and was freed to it, and so was every map's entry array and index. Now a buffer of up to
1,024 bytes whose size is a multiple of 8 goes back, when it's freed, on a free list of its thread
for exactly that size (`vu_lalloc`, `vu_lfree` and `vu_lgrow` in rt/runtime.c; list.c and the
map templates, and the lists' drop functions in c5_build.vu, use them). A buffer is freed knowing
only its capacity, which never says more than the buffer holds, so a buffer made anywhere by malloc
can go on the list its capacity names, and one taken from a list can still be freed by free(): the
lists need no header and no agreement with code that still calls malloc and free (the deferred
drops past the drop depth, buffers handed to Str, the runtime's C). A list's first buffer is now at
least 16 bytes (16 Bytes or Bools, not 4). Each list keeps at most 1 MB (256 KB in programs with
tasks or par loops, where a buffer freed on another thread stays on that thread's lists); past that
malloc and free as before. --san and --malloc builds call malloc and free for every buffer;
--san-pool and TSan builds use the lists, with freed buffers poisoned under ASan as the string pool's
are. Measured (instructions retired, macOS arm64, a loaded machine): vlint's plain invocations on the
CI job's pattern 133.6 -> 111.8 G, 20.8 -> 17.7 and 26.3 -> 25.6 G; a serial type-aware invocation
55.0 -> 46.2 G; the compiler checking its own source 2.58 -> 2.22 G (the build's wall is the C
compiler's and didn't change); examples/json.vu on a 30 MB document 3.17 -> 3.09 G (summary) and
7.87 -> 7.78 G (printing it back); binarytrees unchanged (its nodes were already pooled);
tests/memory/list_par.vu 21.4 -> 9.0 G, its peak resident memory 20 -> 29 MB (28 MB after 20 of
its 200 rounds: bounded). Tried and not kept: 2,048-byte buffers (-0.5%), 4 MB or 256 KB a list
(within 0.6%). Attack rounds: the first (a single-thread program with lists of 1-, 8-, 24- and
48-byte elements grown, truncated, popped, reserved, sliced, repeated and nested, maps grown past
their index, `take_str`; bags of lists and maps made by tasks and freed by others on other threads
through two channels; par loops freeing the main thread's lists and the main thread the workers')
found nothing, under ASan with and without the pool and under TSan. The second (a 200,000-deep chain
through lists and maps, whose drop is deferred and frees with free() between pooled buffers;
[Byte] lists of every length to 1,100 through bytes(), push, reserve, take_str and str()) found
nothing; reading the code for it found that a zero-size element type would have divided by zero in
the first buffer's size (guarded; Vu has no such type today). New tests: targeted 782-786 and
tests/memory/list_par.vu (resident memory is read from /proc: on macOS it checks nothing). The full gate
on this Mac (arm64, loaded) printed GATE FAILED, as it does for the build before (run alongside in a
second worktree): the same suites fail the same way in both (networking, JSON, modules, FFI and
others that need Linux; the selfhost chain test's hash), run_targeted.sh 781 of 781 (776 of 776
before), run_memory 4 of 4, run_split 17 of 17, run_differential one more "different" (the new par
test, which Apple's clang can't build with OpenMP, as for every par program there); not run on Linux.

**SharedMap: one table several threads add to (2026-11-25).** Tasks share only frozen values,
channels and Memos, so a type checker's interning tables (a literal's type, an instantiation's id)
couldn't be one table for several checking threads: a Memo hands out each value as a Shared handle,
under one lock. `SharedMap[K, V]` (`shared_map()`, SPEC "SharedMap") keeps Int, Float, Bool or Byte
values under Int, Byte, Bool or Str keys; `m.add(k, v)` adds v unless k has a value and returns the
value k has (the first add wins, so two tasks interning one key get one id), `m.get(k, default)`
reads without a lock. rt/smap.c: 64 shards by hash, each an open-addressed array whose slots are
published by a release store of their hash word, written under the shard's spin lock; a full shard
is copied into one twice the size and published by pointer, the old array kept until the map goes,
so a reader is never left in freed memory. A struct field may default to `shared_map()`. Measured
single-threaded against a Vu map (macOS arm64, 400,000 keys, 10 million reads): Int keys +15%
instructions (0.49 -> 0.57 G), Str keys +2%. Attack round 1 (targeted 787-800: 8 tasks interning
20,000 Str and Int keys at once while every shard grows, 4 readers during 200,000 adds, a par loop
adding, SharedMaps in a Shared value, maps with grown Str keys dropped from tasks, the other key and
value kinds, and the refusals: Str and list values, Float keys, no type, `m[k] = v`, a moved handle,
a wrong value, `get` without a default) found nothing but two mistakes in the tests themselves;
under TSan (`CC=clang vu build --tsan`, three runs of each spawn test) no reports, and a planted bug
(a slot's hash word published before its key, or read relaxed) is reported (1 of 3 and 3 of 3
runs). The par test runs under ASan only here: Archer isn't installed on this Mac.

**A Shared value built in place: `.unique` (2026-11-25).** A value tasks read at once had to be
complete before `share()`, so a program that fills a large structure through one field and then
hands it to worker tasks (a type checker's syntax tree, read by every checking thread, but added to
while binding) needed two fields and two ways to read it. `s.unique` is the value of `s`, writable
(`s.unique.nd.push(n)`, `grow(&s.unique)`), checked where it's used: while `s` has another handle
(`s.share()`, a task's), the program stops ("a Shared value's .unique used while it has other
handles"). The count is read with acquire ordering, so a task's last reads happen before the writes
that follow its handle's drop. `.value` stays read-only. Attack round 1 (targeted 801-806: building
through a field, an index, push and a `var` argument, then 4 tasks reading; a handle kept in a
struct; every task's handle dropped first; a parameter that isn't `var`; a view of `.value` held
across a write; a write reached through an outer `.value`) found only mistakes in the tests (a wrong
expected sum, and a test that raced its own tasks' drops); round 2 (807: a list swapped out of
`.unique`, Shared values in a list written through `.unique`, a map entry replaced; ASan, UBSan and
the C audit clean) found nothing.

**Smaller maps and SharedMaps (2026-11-26).** A type checker of 14,000 files (vlint's, on a large
monorepo) kept some 15 M entries in maps with Int keys and 3.7 M in SharedMaps, about a third of
its memory. A map with Int (or Byte, Bool) keys no longer keeps each entry's hash (an Int key's is
two multiplications, done again when the index is rebuilt): an entry of `{Int: Int}` is 24 bytes,
was 32. Every map's index holds 32-bit entry numbers, was 64 (past 4 G entries a map stops the
program, as out of memory). A SharedMap slot is 24 bytes, was 32 (a Str key is one pointer to its
length and bytes), and a shard grows once three quarters full, was half (each grown shard keeps its
old arrays for readers still probing them, so a SharedMap took 160 bytes or more an entry).
Measured on that checker, one program on one thread, the same output: malloc's bytes in use at the
end 2,157 -> 1,549 MB, peak RSS 3.43 -> 2.81 GB, instructions 88.2 -> 87.8 G; the invocation as CI
runs it (8 threads, its process tree) peaked at 6.5 GB, now 5.3. Attack round 1 (targeted 808: Int
keys at both ends of the range, removals, index rebuilds, Bool and Byte keys; 809: Str keys from 4
tasks at once, empty and 5,000-byte keys and prefixes; ASan, UBSan, the C audit, and ThreadSanitizer
three runs of 809 and one of 788) found nothing. The full gate can't pass on macOS (its sanitizer
leak checks, static linking, /proc and Python's Unicode version are Linux's); there, the suites that
don't need those passed (targeted 802 of 802, the fixed point), and the selfhost case that failed
(a 20,000-term expression) crashes Apple's clang with the old compiler too. Not run on Linux.

**Int32 struct fields (2026-11-26).** A struct field declared `Int32` keeps an Int from
-2147483648 to 2147483647 in 4 bytes (`int32_t` in C) instead of 8. It's for structs kept by the
million: vtsc's syntax tree is one list of a 10-field `Node`, 4.1 M of them on the largest program
vlint checks in CI, 80 bytes each. To the checker the field is an Int: a read is an `int64_t` value
(never a place, so nothing can point at its 4 bytes as an Int's 8), and every store into it is
checked: a construction (and a default), `=`, `+=` and the other compound assignments (computed as an
Int, then checked), `.unique` writes into a Shared value, and `from_json`, which fails with "expected
a number from -2147483648 to 2147483647" instead of truncating. A value that doesn't fit stops the
program ("2147483648 does not fit in Node.pos, an Int32 (-2147483648..2147483647)") in release builds
too: Vu's release builds keep every check (Int overflow, a Byte's range), and a silent truncation
would corrupt an index that's only read much later; the check is one comparison per store, and reads
cost nothing. An out-of-range literal is a compile error. `&n.k` (a `var` parameter, a method whose
receiver is `var`, `swap`) is refused with a message saying to copy it into a variable and store it
back; `Int32` anywhere but a struct field (a variable, parameter, list element, optional, enum
variant, generic type argument) is refused too. `vu check --checks` lists the store's check in a loop,
and `vu check --index` shows the field as `Int32`.
Attack round 1 (targeted 810 to 823: both ends of the range by `=`, `+=` and construction, computed
so only the runtime check sees them; `&` and `swap` refused; out-of-range literals and defaults;
Int32 where it isn't allowed; lists of such structs with sort, `for var`, `copy_within`, moves and
copies; a Shared value written through `.unique` and read by tasks; JSON at both ends and past them;
generic structs; and a module's struct, `tests/modules/49_int32_fields`) found only mistakes in the
tests (expected values worked out by hand, now computed in Python; messages starting with `-` read as
grep options). Round 2 (`?` and `else` on the right of a store, `+%=` and `>>>=`, loop accumulators
into a field, map values, `par` loops, function values and methods with a `var` receiver) found one
thing: `vu check --checks` didn't list the store's range check among a loop's per-pass checks (now
it does). Round 3 (the C each test makes under gcc-14 and clang with the gate's warning flags, and
the struct sizes: `run_cli.sh` checks that ten Int32 fields make a 40-byte struct) found nothing.
ASan and UBSan runs of every test were clean. Not run: the full gate (it needs Linux: leak checks,
static linking, /proc), ThreadSanitizer and the arm64 suite. On macOS: targeted 818 of 818, modules
54 of 54 and json 97 of 97 (both with leak checks off), fmt, tests, debug and cli (but `--static`) passed; selfhost passed
but the 20,000-term expression that crashes Apple's clang with the old compiler too.

**vtsc's syntax tree in Int32 fields (2026-11-26).** All ten of `ts/ast.vu`'s `Node` fields are
`Int32` now (its kind, offsets within a file, node and list indexes, interned names, flags up to
2^21, the file's index): 40 bytes a node, was 80; no field access had to change. On the CI job's
pattern (176 outputs, 2 at a time) the outputs are identical and the job's peak tree RSS went 5.8 ->
5.1 GB. Its largest invocation alone, as the job runs it: peak 5.57 -> 4.51 GB; checked serially in
vlint's process: max RSS 3.78 -> 3.25 GB, instructions 150.75 -> 150.95 G (the stores' checks). The
next largest: 3.66 -> 3.15 GB, 2.77 -> 2.29 GB, 87.50 -> 88.02 G. vtsc's probes and vtests are
unchanged (one measurement each, on a loaded machine).

**Shared costs: thread-locals, printing Floats, find (2026-11-28).** Profiled (macOS `sample`, 1 ms)
release builds of the compiler (`vuc check` of vlint.vu and of itself), vlint (plain lint of a 154 MB
JavaScript tree, one job; a type-aware run on a TypeScript package), vgolint (a 1,060-file Go module,
one worker, no caches), vjq (a select/group_by filter on a 30 MB array) and examples/json.vu (printing
that array back) and binarytrees. What they share, by busy samples: `_tlv_get_addr` (each
thread-local's address is a call on macOS: the free lists, the drop depth) 10.9% of the compiler,
3.7% of vgolint and vjq, 5.4% of json, 1.4% of vlint; printing Floats (`vu_shortest`: up to three
snprintf and strtod calls a number) about half of json's printing and 30% of vjq; libc's `memmem`
(every find, count, replace and `in`) 14.5% of the compiler, 4.3% of vlint, 4.0% of vgolint.
Three changes:
- **One-thread programs keep that state static.** A program without tasks, par loops, exported
  functions, or C glue that mentions threads (`pthread`, `thrd_`, OpenMP, `dispatch_`, `fork`,
  signals) gets `#define VU_ONE_THREAD` (`one_thread` in c5_build.vu), and the runtime's hot
  per-thread state (`VU_TL`: string and list free lists, node pools, the drop depth and its to-do
  list, the shadow stack) is plain statics there: main's own thread only waits for the one that runs
  main. `--profile` builds keep thread-locals (the timer signal can land on either thread), and so does
  the state the stack guard and panics use. On Linux a thread-local in an executable is already a
  register plus an offset, so this is for macOS.
- **Floats printed without printf.** `vu_shortest_fast` (pow10.c, with Eisel-Lemire moved there)
  works out the same text: v times a power of ten from the 128-bit table (each within one unit of
  its last bit, checked in Python against exact powers), rounded to p digits as printf rounds, unless
  the product lies within 2^-54 of a half (then printf, as before); the text reads back as v when its
  decimal value converts to v (Clinger's exact case, else Eisel-Lemire, else the old loop); then
  formatted as `%.{p}g` would. Zero, infinities, NaN and subnormals take the old loop. Compared with
  the old function on 180 million doubles (random bit patterns, random decimals at every scale,
  arithmetic results, powers of two and ten and their neighbours): no difference, 0.17% left to
  printf; 39 ns a number against 397.
- **find without libc's memmem.** `vu_memmem` asks memchr for the places the needle's rarest byte
  could be (a 256-entry ranking of how common each byte is in Vu, C, Go, JavaScript and Markdown
  sources) and compares the needle there; needles over 32 bytes, and text where those places keep
  failing (more than 8 + 1/16 of the bytes scanned), go to memmem, so the comparisons cost at most
  about twice the text. 3 million random cases against memmem agreed. On 1 MB of C-like text a rare
  needle is found 27 times faster; one whose rarest byte is everywhere is up to 40% slower.

Measured (instructions retired, min of 7 alternating runs, macOS arm64, a machine other sessions
load; wall is the min too): the compiler checking vlint.vu 18.61 -> 16.18 G (-13.1%), 1.83 -> 1.60 s;
checking itself 2.22 -> 2.01 G (-9.4%), 0.20 -> 0.18 s; vlint plain 16.20 -> 15.65 G (-3.3%), 1.54 ->
1.47 s; vlint type-aware 1.87 -> 1.82 G (-2.7%); vgolint 8.79 -> 8.50 G (-3.2%), 0.83 -> 0.81 s; vjq
5.90 -> 4.50 G (-23.8%), 0.45 -> 0.34 s; json printing 6.07 -> 4.01 G (-33.9%), 0.45 -> 0.28 s;
binarytrees 18 6.84 -> 4.60 G (-32.7%) but no faster (0.59 -> 0.60 s: its time is memory, and the
thread-local calls it lost were cheap). Every output identical. Attributed separately: one-thread
statics alone gave the compiler -6.6% and json -3%; the rest of the compiler's and all of vlint's and
vgolint's gain is find.

Tried and not kept: hashing a new key once in a Str map's insert (it hashed twice): -0.1%. Measured,
not changed: `-march=armv8-a` against `-mcpu=native` on this M1, no difference; PGO (clang
`-fprofile-instr-generate`/`-use`, trained on checking vlint.vu and building vjq) on the compiler:
-15% instructions checking vlint.vu (a training input), -12% and 0.21 -> 0.20 s checking itself
(not one): a build-system change for the shipped tools, left for later. LTO doesn't apply: a release
build is one C file.

Attack rounds. 1: targeted 824 (83,094 Floats through interpolation and to_json against Python's
`'%.{p}g'` model of the old printer: 15-17 digits, both ends of the normal range, subnormals,
carries to the next power of ten), 825 (find, find with a start, count, replace and `in` on 6,000
random texts over small alphabets against Python, needles to 40 bytes, and the rarest byte
everywhere with the needle nowhere), run_cli.sh's six one-thread checks (a plain program and calm
glue get the define; spawn, par, export fn and glue that includes pthread.h don't): found nothing.
2: targeted 826 (60,000 values read back through float() and from_json, widths): found only my own
mistake (from_json's arguments). ASan/UBSan runs and the C audit (Apple clang and gcc-14, the gate's
warning flags) clean. On this Mac: targeted 818 of 818 before the new tests, run_cli 46 of 47 (`--static`,
as before), split 19, debug 37, tests 34, fmt 1617, text 6000, json 97 and modules 54 and ffi 52 (leak
checks off), selfhost but the 20,000-term expression that crashes Apple's clang, profile 11 of 12
(burn's share in tasks.vu, failing before too). Not run here: the full gate (Linux), the arm64 and wasm
suites; Linux speed not measured.

**vlint: a small invocation's reading, and reading on a slow disk (2026-11-28).** On the CI job's
pattern, a type-aware invocation under a second spends about half its type-aware part reading its
program, and that is its main thread resolving imports: 11,446 stats of 11,116 distinct paths for a
1,835-file program, two `fs.exists` each under the runtime's one Memo lock. Now a stat is made once
for the process and remembered in a C table (as are the lstat and realpath of packages' real paths,
and package.json texts go through the run's file memo), and four tasks resolve each file's imports as
soon as a parse task has them, filling those tables ahead of the main thread (`VTSC_WARM`,
`VTSC_SKIND=0` off; they only cache what the file system says). Measured alone, median of 8
alternated runs: reading 87 -> 64, 182 -> 150, 172 -> 133 ms; the type-aware part 187 -> 155, 310 ->
268, 418 -> 377 ms. The job: 40.4 / 38.0 -> 39.6 / 38.3 s (within the noise), 1-3% more cpu. To
measure a slow disk without one, `ts/iodelay.c` makes every open and stat wait (macOS,
DYLD_INSERT_LIBRARIES; 300 us): the job 172.9 -> 131.0 s. The JS host's 67 ms before `config`
(`node --version` for the snapshot, then the host) is on the critical path only of the smallest
invocations and wasn't cut (ts/NOTES.md says why). The job's 176 outputs and 88 exit codes, --batch's,
the probes, vtest and batch_test as before.

## Round 35 (codegen): arithmetic and loops the compiler can prove

Speed work on the C emitted for loops and arithmetic (compiler/c4_stmt.vu, "range proofs" and
"loop versioning"), measured on an M1 Max shared with other jobs: instructions retired (minimum of
5) and the median of 5 alternated wall runs, one thread (`OMP_NUM_THREADS=1`), against Rust 1.85 (Vu through Apple clang 21)
`-C opt-level=3 -C target-cpu=native -C codegen-units=1` on the same algorithm (bench/*.rs; n-body's
and mandelbrot's Rust written to match the Vu programs, mandelbrot with an inline MD5). Outputs
identical in all three.

| program | before | after | Rust |
|---|---|---|---|
| n-body 5e7 | 17.47G 2.11 s | 15.17G 1.86 s | 15.17G 1.86 s |
| mandelbrot 8000 | 15.20G 3.43 s | 15.16G 3.43 s | 15.06G 3.38 s |
| spectral-norm 5500 | 25.08G 1.97 s | 12.59G 1.24 s | 13.33G 1.21 s |
| nsieve 13 | 4.11G 0.71 s | 3.00G 0.72 s | 3.59G 0.69 s |
| fannkuch-redux 11 | 15.05G 2.09 s | 15.05G 2.08 s | 13.07G 2.18 s |
| matrix multiply, flat lists, 1200 | 27.74G 1.45 s | 3.56G 0.31 s | 3.74G 0.30 s |
| edit distance 10000 | 8.64G 0.60 s | 8.34G 0.59 s | 6.64G 0.55 s |
| sums over an Int list | 2.82G 0.20 s | 2.05G 0.14 s | 1.03G 0.10 s |

(the last two rows and the matrix multiply are new small programs, not in bench/; Collatz/trial
division and byte transforms didn't change: 0.53 vs Rust 0.46 s, 0.46 vs 0.46 s.)

- **Range proofs.** In a range loop, Int arithmetic whose operands' ranges are known is a plain C
  operation (in 64 bits: an Int literal operand is cast first). Ranges come from literals, consts,
  Byte reads, masks, the counter, Int variables the loop doesn't change and lengths of lists it
  doesn't resize; a leaf whose range isn't fixed is boxed in [0, 2^k) or [-2^k, 2^k), checked once
  before the loop (the hoisted copy; the box that proves the most, k from 56 down to 20). Ranges
  flow through lets, if-branches (`if x < e` narrows x where the branch doesn't assign it), and into
  functions with a tried copy, which get a copy for their arguments' ranges (fn_<name>__nc<n>).
  Variables the loop assigns are supposed to stay in their box (checked on entry when declared
  before the loop); a value outside it gives the variable up. spectral-norm's a(i, j) went from
  25G to 12.6G instructions.
- **Indexes.** xs[e] with e linear in the counter (i * n + j) is checked at its first and last
  values, in 128 bits, inner parts first; xs[e] with e in [0, hi < 4096] or e = x % m (m steady)
  is checked once against the length.
- **Tried sums.** An Int changed only by += / -= in an innermost loop no longer stops the loop from
  being tried: the tried copy adds without checks and keeps the largest |term|; |start| + terms *
  largest past INT64_MAX reruns the loop checked, so an overflowing partial sum still stops at its
  line. The C compiler vectorizes the sum.
- **for x in xs** over a list of numbers that the body doesn't name runs as an index loop, so all
  of the above apply.
- **Steps.** `for i in a..b by s` counts its passes instead of testing an overflow on each step
  (nsieve 3.09G -> 3.00G).
- **Length specialization.** When every function returning [T] returns literals of one length L,
  a function looping over a [T] parameter it doesn't resize starts with `if (p.len == L)` and calls a
  copy where the length is the constant L, which the C compiler unrolls (n-body: what Rust gets
  from seeing the Vec's length).

Tried and dropped: an OR of the terms' sizes instead of a max in tried sums (one instruction less a
term; the loop around it vectorized worse, 2.05G -> 2.63G); restrict-qualified data pointers in
fannkuch's copy loop (no change); a function-level `__builtin_unreachable` length hint for n-body
(clang merged the copies: no change; a real copy with the constant was needed).

Where Rust and Vu now meet the machine: spectral-norm is bound by its divisions (both do one
`fdiv` per element; Vu retires fewer instructions), mandelbrot by its multiply-add chain, nsieve by
memory (80 MB of flags; a C sieve with one bit per flag ran 1.5 times as fast, which would take a
bit-packed [Bool], a layout change). Vu still loses where list elements' ranges are unknown (edit
distance's `prev[j] + 1`, sums: Rust's wrapping adds need no bound) and in while loops (Collatz).

Attack rounds. 1: targeted 950-956 (boxes failing, negative and truncating / and %, shifts to 64,
zero divisors, changed variables, nested counters near the Int limit); run_loops seeds 300-599 found
**a real bug**: proven operations on two Int literals were done in C int (7 >> 35, 100000 * 100000;
seed 426, now test 960). 2: targeted 957-968 (affine indexes past the end on the last pass, an
overflowing product whose sum wraps back into range, carried PRNG and MD5 state, small and mod
indexes on short lists): found an index proof whose imprecise top (g in [0, 63] where the branch
only gives [0, 15]) made the hoisted copy never run (fixed by narrowing; small-range index proofs
capped at 4096). 3: tests 969-973 (partial sums that overflow and wrap back, terms too large for
the bound, for-in loops with break and continue, a specialized function on lists of other lengths):
found the specialized copy adding a frame with line 0 to backtraces (the dispatch now comes before
the function's frame). 4: 1,000 random range-proof programs (scratch generator: carried variables in
masks and mods, affine indexes, literals near the limits; versioned vs `VU_NO_VERSIONING=1`) and
run_loops seeds 0-1299: found nothing. All targeted tests (845), the profile (12) and debug (37)
suites pass on this Mac; CI on the branch. The compiler's front end on itself: 241 -> 248 ms.

## Round 36 (codegen): what a function's lists hold

Same machine, measurements and Rust as round 35.

- **Element ranges.** Within a function, a list declared once as `[c, ...] * n` or a literal of Int
  literals, whose every later write (`xs[i] = e`, `xs.push(e)`) has a range known without boxes,
  holds only values in the hull of those ranges (passing it with `&`, reassigning it, `for var`,
  compound writes or other changing methods give that up). Reads of it then have that range: a sum
  over it is checked once before the loop (vaccum, which now also follows lets and products by a
  literal), and arithmetic on its elements gets range proofs. `x % m` with m known nonzero is in
  (-|m|, |m|) whatever x is. Int-list sums: 2.05G -> 1.03G instructions, 0.14 s -> 0.11 s (Rust
  1.03G, 0.11 s).
- **Length specialization from variables.** A struct-list literal given to a variable
  (`var qs = [Q(...), ...]`) counts as a length of its type, as returned literals did.

Looked at and not done: range proofs for while loops (flow-sensitive joins, narrowing by the loop's
condition). The measured while loops don't need them: Collatz's `3 * x + 1` is unbounded, trial
division's `d * d <= p` isn't a comparison the narrowing reads, and fannkuch's `lo += 1` / `hi -= 1`
checks are already removed by clang (removing them by hand changed nothing). Edit distance's
`prev[j] + 1`: the rows are written with values that grow by one a row, which needs an induction
across loops, not a range of what is written.

Attack rounds. 1: targeted 974 (sums and products over lists with known element ranges; lists
written through &, with unknown pushes, or for var keeping their checks), 975 (elements known to be
below 2^62 whose sum still overflows): found nothing. 2: 976 (a length-specialized function on
longer, shorter and emptied lists): found nothing. All targeted tests (847 before 976), run_loops
seeds 1300-1599 and 200 random range-proof programs pass.

## Round 37 (codegen): what integration found (branch speed-all)

speed-all merges main, speed-codegen, speed-memory, speed-runtime, speed-build and speed-design.
Combining them turned up interactions that none of the branches showed on its own. Fixed in this
round:

- **Loop copies against inlining.** A loop copied for one proven addition doubled k-nucleotide's map
  lookup, and clang stopped inlining it (17.4G -> 19.5G instructions). A loop that does heavier work
  is now copied only when it's versioned for another reason.
- **A false sanitizer report.** Under gcc's AddressSanitizer, a whole-unrolled loop (speed-build's
  pragma) that inlines runtime's map lookup reported a stack-use-after-scope that isn't one:
  targeted 148 failed in CI on Linux x86-64 only, which a bisection in CI, one job per merge, pinned
  on the two together. The pragma is now `VU_UNROLL16`, off under AddressSanitizer.
  `spec_clean` used to reject the pragma, which threw away every tried copy holding an unrolled
  loop; with that fixed, mandelbrot 8000 went from 15.12G to 12.96G instructions (Rust 15.05G).
- **Struct-of-arrays lost.** The `for x in xs` rewrite didn't record the list's type for design's
  struct-of-arrays pass, which then didn't split the list: soa2 2.88G -> 1.80G.
- **Compile time.** The range proofs' box search on every loop made vtsc's check 52% slower
  (7.49G -> 11.37G instructions). The search now runs only when the narrowest box proves more than
  the widest, and the rewritten for-in loops aren't copied for their own index: 7.72G.
  `tests/run_cli.sh` checks that a 300-function program of loops takes at most 3 times its
  unversioned front-end time (1.9x now; the slow version was 5.1x).
- **Closure calls.** Loops that call function values are now versioned, and `for p in ps` over
  plain structs became an index loop. With design's closure copies: hof 0.24 s -> 0.09 s (Rust
  0.09 s), hof2 0.50 s -> 0.43 s (Rust 0.32 s).
- **Struct arguments of closures.** A closure taking a small plain struct (at most 8 fields) copies
  it into a const local at entry instead of reading its fields through a pointer:
  hof2 0.42 s -> 0.32 s (Rust 0.30 s).
- **Push fusion.** `for i in a..b: xs.push(e)` (after at most three lets) reserves once and stores
  in place: revcomp 0.843G -> 0.623G instructions (Rust 0.65G).

Left open:
- spectral-norm on Linux ARM64. On aarch64, gcc doesn't vectorize the proven loop: NEON has no
  64-bit integer multiply, and clang works around that with scalar multiplies. Measured on the M1
  with Homebrew gcc 14: the same C takes 15.76G instructions with gcc and 12.59G with clang.
- design's own soa regression (2.04G on speed-design against 1.07G on main).
- hof2's sum over a closure that returns a product, which needs a tried copy of a known closure.
- par loops need nothing more: the counter of design's chunk function is the counter of a
  versioned loop, so the range proofs reach the inner loop. On the M1 with clang, spectral-norm
  takes 12.59G par and 12.58G sequential; the gap measured on Linux is gcc's vectorization.

## Round 38 (codegen): Int arithmetic in double, and what the bisections found (branch speed-all)

- **float() of proven Int arithmetic in double.** When the range proofs show that every part of an
  Int expression stays within ±2^53 (so double arithmetic is exact), and any division is of a
  nonnegative value by a power of two (a truncated exact quotient), `float(e)` computes `e` in double.
  spectral-norm's `1.0 / float((i + j) * (i + j + 1) / 2 + i + 1)` then vectorizes where 64-bit
  integer multiplies don't (NEON, and x86 before AVX-512). spectral-norm 5500 on the M1, same output:
  clang 12.59G -> 9.11G instructions (Rust 13.33G), Homebrew gcc 14 15.76G -> 10.92G. Targeted 982
  checks the boundary cases: a product just past 2^53 and a division by 3 stay in Int, and so does
  a dividend that may be negative.
- **grid: `x % m` through a let, and indexes whose proof needs a box.** `let l = (j + n - 1) % n`
  then `row[l]` is now proven like `row[(j + n - 1) % n]` (x >= 0 and m steady: l is in [0, m - 1],
  checked once as `m >= 1 && m <= row.len`). Index proofs that relied on a box (here n >= 1) used to
  be dropped; the box's check now joins the guard. grid (2000 x 2000, 40 steps): 6.09G -> 5.29G
  instructions (Rust 7.25G); every index check in the step function is gone.
- **Fused pushes are tried.** A push the loop made room for stores into that room and the length
  grows after the loop, so a failed try can rerun checked and store the same elements again. An
  elementwise `c.push(a[i] + b[i] * 3 + r)` over unknown values: 118.7M -> 103.6M instructions.
  It isn't tried when the body divides by a variable (no vectorizing then, and unvectorized the
  deferred checks cost more: grid's blur 5.29G -> 6.42G if tried).
- **argmax indexes.** `xs[b]` where the loop only ever sets `b = i` (best_by's
  `if better(xs[i], xs[b]): b = i`) is read unchecked when b's value before the loop and the
  counter's range are both in range. hof2: 2.03G -> 1.87G instructions (Rust 1.46G).
- Attack tests 983-986: the let form with a list longer and shorter than m, a negative x (not
  proven), a fused push that overflows partway (the rerun stops at the first overflow), argmax with
  a start past the end, b also set otherwise (not proven), a stepped loop and `..=`.
- **Bisections.** design's soa going from 1.07G to 2.04G comes from runtime's `always_inline` on
  `vu_push_L_Float` meeting design's struct-of-arrays lists: the C of `vu_main` is identical on
  speed-design and speed-all, and with only `always_inline` removed from the speed-all C, clang
  vectorizes the steps loop again (2.04G -> 0.785G). fasta's rise from 1.93G to 2.40G has two steps:
  the first (1.915G -> 2.240G) is runtime's e517f110 (see below), and the second
  (+0.16G) with this branch's 3606dff7, which only changed the copies of one small loop. That second
  step is a clang code-layout effect, and wall time is the same or better.
- **rows needs no codegen work.** In the machine code (clang, arm64), the build loop's `byte()`, `%`
  and shift checks are folded away. In the scan loop, `p % 8` is a single `and`, and the Int32 check
  on `hits += 1` costs three instructions on a path taken one pass in 16.
- **The double path truncates.** A division on the double path is `__builtin_trunc(x * (1.0 / 2^k))`
  of x >= 0, so it gives the Int quotient (floor, since x >= 0), not the exact fraction: `(a + b) / 2`
  with an odd sum gives 3.0, not 3.5. Targeted 982 now checks odd sums halved and quartered in a
  function that takes the double path (when the proof's box is wide enough, at least 2^24; a
  narrower box keeps the Int arithmetic, unchecked).
- **fasta, runtime's regression.** fasta rose from 1.91G to 2.24G at runtime's e517f110 (the push's
  grow left to the C compiler, for bench/mem recs). Rather than undo that, push fusion now takes a
  push anywhere in the loop's body, with any statements around it, as long as it's the only thing
  naming the list, runs once a pass (not inside an `if`), and nothing in the body can skip it or
  leave (no `break`, `continue`, `return`, `?` or `fail`). fasta's two inner loops (random's
  `while` then `out.push(syms[i])`, repeat's push then `k += 1`) are now fused: 2.28G -> 1.68G
  (efe388f4 measured 1.96G in the same run), identical output.
- **design's soa, runtime's regression.** With the pushes forced inline, clang no longer
  vectorized soa's steps loop, which kept a check on every `ps.x[i]`: loop versioning only knew
  lists held in variables. It now also takes a list field of a variable (`s.xs[i]`, which is what
  the struct-of-arrays rewrite makes) when the loop names the variable only that way.
  soa 2.04G -> 0.637G (design alone 0.785G), keeping always_inline: without it, soa is 0.78G,
  revcomp 0.64G -> 0.79G and memo 3% worse; soa2 and soa3 are also better with it (1.80G against
  1.94G).
- Attack tests 989 (pushes in the middle of the body; continue, break, an `if`, `?` and two pushes
  are not fused) and 990 (field lists of different lengths, a field pushed to and the struct
  replaced inside the loop, a field shorter than the loop).

## Round 35: memory, ownership and layout (branch speed-memory)

Measured on a shared 10-core M1 Mac (four agents at work, so wall times are medians of 5 to 9
alternated runs and instructions retired, from `/usr/bin/time -l`, are the steadier number; max RSS
from the same). `bench/mem/run.sh` runs each Vu program against a Rust twin (std only: Box,
Option<Box>, Vec, Box<dyn Trait>), checks the outputs match, and prints all three.

| benchmark | Vu before | Vu after | Rust |
|---|---|---|---|
| bt (binary-trees 18) | 0.61 s, 4.61G, 17.5 MB | 0.26 s, 3.12G, 17.5 MB | 1.79 s, 30.3G, 17.7 MB (arena: 0.23 s, 2.90G) |
| bt at 20 (compare.sh's size) | 2.85 s, 20.6G, 65.6 MB | 1.17 s, 14.0G, 65.7 MB | 7.89 s, 136G (arena: 1.05 s, 13.0G, 53.7 MB) |
| btp (the same, depths in a par loop) | 0.26 s, 9.47G | 0.08-0.09 s, 4.06G, 29 MB | 0.51-0.52 s, 30.3G (thread per depth) |
| bst (200,000 keys, 5 rounds) | 0.42G, 7.0 MB | 0.41G, 5.6 MB | 0.78G, 7.1 MB (wall equal: memory latency) |
| rows (2,000,000 mixed-field records) | 0.496G, 79.0 MB | 0.441G, 48.8 MB | 0.392G, 48.9 MB (wall equal) |
| memo (3,000,000-slot [Int?]) | 0.07 s, 0.386G, 70.4 MB | 0.05 s, 0.314G, 49.3 MB | 0.04-0.05 s, 0.281G, 49.4 MB |
| rays (nearest hit as Hit?) | 0.31 s, 5.24G | 0.28 s, 4.51G | 0.28-0.29 s, 4.84G |
| shapes ([Shape] interface values) | 0.12 s, 1.91G | 0.04-0.06 s, 0.555G | 0.12-0.13 s, 1.92G |
| clos (own fn closures in a list) | 0.11 s, 1.88G | 0.09 s, 1.54G | 0.10 s, 1.87G |
| expr (enum trees built, folded, evaluated) | 0.32 s, 1.52G | 0.21 s, 1.19G | 0.59 s, 6.70G |
| llist, recs | 0.43G, 2.97G | 0.43G, 2.98G | 1.76G, 7.06G |
| grid ([[Int]] rebuilt) | 7.26G | 7.27G | 7.24G (wall equal within noise) |
| points (plain structs, sort by key) | 0.20 s, 1.25G, 94.6 MB | the same | 0.10 s, 0.92G, 71.9 MB |

At the hardware's limit for both, by the evidence here: bst (Vu retires half Rust's instructions and
takes the same time: random tree lookups wait on memory), rows, memo and rays (the same wall time
with 10-15% more or fewer instructions: a scan of 48-49 MB, or float arithmetic, either way), grid
(the same instructions and time: the loop's arithmetic, agent 1's area, not memory).

Kept, each its own commit:
- **Regions** (the largest win). A call that can reach no node made before it (it can't fail, its
  var and own parameters take plain values, what it borrows has nowhere to keep a node, and it can't
  start a par loop or a task) and whose result is a tree of one node type is run with a region on for
  that type when its result is only lent (`check(make(d))`) or bound by a `let` the rest of the block
  only reads: its nodes are carved in order from 64 KB chunks of their own, and the drop gives the
  chunks back at once instead of visiting every node. Sound because every node such a call makes is in
  its result or freed before it returns (onto the region's own list), and the value isn't changed
  until its drop; a path that moves the let anyway drops it node by node as before. Per thread; not
  in programs with tasks (a task waiting inside the call would let another allocate into the region).
  bt 0.42 -> 0.31 s, btp 0.13 -> 0.08 s, expr 0.32 -> 0.21 s.
- **Drops nest by the stack pointer.** Freeing a node, a list of owned values or an interface value
  counted its nesting in a thread-local, a store and a reload on every level; now the outermost drop
  notes how far the stack may go (64 KB) and nested ones compare the stack pointer (asm on x86-64
  and ARM64; WebAssembly and other CPUs keep the counter). bt 0.61 -> 0.42 s.
- **Nodes carved at 8-byte alignment**, not 16: a 24-byte node takes 24 (bst's RSS 7.0 -> 5.5 MB).
- **Struct and variant fields laid out by alignment** (8, 4, 1), as Rust does; read, built, printed
  and decoded by name as before (from_json's decoders built structs by position: now by name).
- **Optionals of plain values kept in place** (`{v, has}`): Int, Float, Bool, Byte first, then plain
  structs and enums (defined first in the C, each followed by its optional). `if var` binds a pointer
  into the optional itself.
- **Interface values' and owning closures' contents from the free lists by size** (vu_lalloc), freed
  by their drop, instead of malloc and free.
- **Par workers keep the nodes they made and freed.** A thread gave its free list to the shared pool
  every 4,096 frees, so a worker dropping its own tree gave it away and took it back 1,024 nodes at a
  time under a mutex; now it gives only what it holds beyond what it owns (counted on slow paths).
  And all free lists and the drop floor are one thread-local (one `_tlv_get_addr` per level on macOS).

- **Boxing copies.** A function whose result is boxed where it's called (`Tree(make(d - 1), ...)`)
  gets a copy that takes its node first and stores its result into it, and those calls go to it, as
  Rust's return slot: a tree is then laid out parent before children, the order it's read in. bt 20
  1.42 -> 1.17 s.

- **The tree-sum rule.** A sum of small constants and a function's own results over a borrowed
  tree's distinct links can't overflow: the tree is owned, so each node is counted once, and fewer
  than 2^60 nodes fit in memory, so with constants of at most 7 the sum stays under 2^63. Such adds
  (binary-trees' `n += check(l)`) aren't checked; a sum of the nodes' values, a child summed twice, a
  constant of 8, a loop, or recursion into a node built in the call keeps the check (targeted 843
  panics with an overflow as before; 844 checks the counts; 845: a node can't be in two places). The
  proof is `tree_sum_unchecked` in c5_build.vu, called once per function; it marks the adds in
  plain_idx, which s_assign already reads. bt 20: 1.17 -> 1.06 s, 13.96G -> 12.74G (Rust arena 1.04 s,
  12.95G: 2% apart, at sizes up to 16 the same time); bt 18 0.26 -> 0.25 s (2.85G), btp 0.08 -> 0.07 s (3.79G).

What was left of bt 20's gap to the Rust arena (1.17 against 1.04 s), measured by editing the C: the
overflow check on `n += check(l)` (twice a node) is all of it (without it 1.06 s, 12.7G); the check on
`d - 1` costs nothing measurable (13.95G -> 13.80G, the same time); the region tests in each allocation
(is a region on, has it a freed node) are 1.8G instructions and no time (1.06 -> 1.05 s), so they stay.
Why the compiler can't drop the sum's check: `check` returns a sum of constants and its own results,
and nothing bounds an Int result. It could be proved: a tree is owned and acyclic, so a recursion over
its children visits each node once, the calls are at most the nodes alive (under 2^60), and the sum is
at most that times the largest constant. That's the codegen side's to decide.

Measured and not built, on this M1 (prototypes in C, outputs identical): a bit per [Bool] made
nsieve 13 slower (Vu's C 0.72 -> 0.84 s; plain C 0.81 -> 0.89 s; RSS 138 -> 14 MB): clearing a bit is
a load, mask and store, and for small primes those chain on one word, while 82 MB of bytes streams
fast here. Columns per field for rows (structure of arrays): 0.19 -> 0.18 s, as rows reads 1 GB in
all, 15 ms of this machine's bandwidth. 32-bit index nodes for binary-trees: the same time and
instructions as 16-byte pointer nodes (0.96 s, 8.46G each).

Tried and not kept: freeing trees lazily (a drop pushes the root on a stack, and each allocation pops a
dead node and pushes its children): bt 0.42 -> 0.35 s, but regions do better where they apply and it
would hold a dead tree's other contents (strings, lists) until its nodes are reused; freeing a tree by rotation instead of recursion (-16% instructions, +25% wall);
threading the free-list head through the drop's recursion (-8% instructions, wall the same); a free
stack (an array of pointers) instead of a linked free list (+18% instructions, slower); carving every
node fresh (page faults: slower). Counting own nodes including the ones taken from the pool made RSS
creep in tests/memory/node_par (4.8 -> 5.3 MB over 6,000 rounds); counting net (taken less given)
doesn't (4.82 MB, as before).

Not mine to change, found while measuring: `sort(key:)` on a list of structs (a bottom-up merge sort
moving elements with memcpy and comparing through a function pointer) is most of points' gap to
Rust; and on macOS the clos benchmark's max RSS is 100 MB against Rust's 12 (not the closures: a
malloc counter shows nothing outstanding; at 150,000 closures it doesn't happen; cause not found).

Attack round 4 (regions): 837 (nested regions, a builder that frees and lends its own trees, a
borrower building the same type meanwhile, optional and enum results, a 300,000-long chain), 838
(own, var, closure, generic and failing builders get none), 839 (let regions left by return, break,
continue; lets moved on some path, returned, captured), 840 (regions on par workers at once, builders
with a par loop inside or a function value get none): nothing found, under ASan with the pool
allocator (released chunks poisoned) and plain builds; TSan runs in CI. My own mistake, found by CI: 837
first had a 3,000,000-long chain, whose recursive count overflowed the stack under ASan on Linux.

Attack rounds. 1: targeted 827-830 (a 2,000,000-node chain freed on a task's 8 MB stack, a chain
freed 200,000 calls deep, a list of long chains, a left-leaning tree), 831 (mixed-field layout through
every way a struct is built and read): found nothing; my mistakes were in expected values (computed
again with the main branch's compiler). 2: 832 and 834 (in-place optionals through if var on fields,
elements, map values and var parameters; else; moves; swap; JSON; generics; channels; Shared; par):
nothing. 3: 833 (interface payloads of 8 to 88 bytes across tasks), 835 (par workers keeping their
trees while main frees others), 836 (closures): nothing. tests/memory's programs, made to print max
RSS on macOS (they read /proc), stayed flat. Each round ran the matching targeted tests (under ASan,
UBSan and the pool allocator) and CI on the branch; the full gate wasn't run (Linux only, shared
machine). Linux speed not measured.

### `vu build --pgo`: profile-guided builds

`vu build FILE.vu --pgo "ARGS"` (repeatable) builds the program with counters
(`-fprofile-generate`, `-fprofile-update=atomic` for threads), runs it once per `--pgo` with those
arguments (through `sh` in the current folder, standard output discarded, so the arguments may hold
their own redirections), and builds it again with the profile: clang's merged by `llvm-profdata`
(the one clang names, Xcode's, `llvm-profdata-NN` or `llvm-profdata`), gcc's with
`-fprofile-partial-training` (code the runs didn't reach stays optimized as usual). The C is the
same, so the program behaves the same. A training run killed by a signal, or not found (status 126
and up), stops the build; any other status is fine (a linter's 1). Not with `--debug`, `--profile`,
the sanitizers, `--wasm` or `--lib`; the build is one C file (not split) and isn't kept in VU_CACHE.

Measured (macOS arm64, Apple clang 21, instructions retired by `/usr/bin/time -l`, median of 5-7
alternated runs on a machine other sessions loaded; wall is the median too), on inputs that weren't
trained on: the compiler built with `--pgo "check ts/vlint.vu" --pgo "check knip/vknip.vu"`,
checking itself 2.048 -> 1.665 G (-18.7%), 0.220 -> 0.191 s; checking golint/main.vu 4.556 -> 3.718 G
(-18.4%), 0.511 -> 0.458 s; emitting vtsc's C 7.49 -> 6.26 G (-16.4%), 0.84 -> 0.75 s; binary 3.41 ->
2.79 MB. vlint trained on ts/vtests, on ts/probes with one thread: 0.810 -> 0.718 G (-11.4%), 0.089 ->
0.085 s; 14.2 -> 11.9 MB. Every output identical. Building takes longer: the compiler 83 s against
37 s for one C file (two compiles and the runs), vlint 215 s against 167 s. On the six benchmark
programs PGO doesn't pay: trained on smaller inputs, binary-trees +8.2% instructions, nsieve +18%,
spectral-norm -8.7%, mandelbrot -4.1%, the rest within 1% (and the same when trained on the measured
inputs), so it stays a choice, not the default. Also measured, not changed: `-fno-stack-protector`,
`-fomit-frame-pointer`, `-fno-asynchronous-unwind-tables`, `-funroll-loops` and `-O2` change the
benchmarks by under 1% (instructions) on this Mac, except -O2 fannkuch +1.6% and
`-fomit-frame-pointer` binary-trees -4.5% instructions at the same time; gcc-14 instead of clang:
binary-trees -39% (it inlines the recursion), spectral-norm +69%, nsieve +21%, fannkuch +10%, the
compiler +14%.

The releases use it: `packaging/release.sh` builds the compiler again with `--pgo` (checking vlint,
vknip and vgolint's sources), keeps it only if its C is the seed's, and checks it runs a program;
`packaging/tools/build.sh` builds vlint trained on ts/vtests. A macOS run of release.sh (armv8-a):
the released compiler checking itself 2.041 -> 1.654 G (-18.9%), 0.202 -> 0.176 s, checking vtsc
7.44 -> 6.22 G (-16.3%); the script took 162 s. Linux not run here (CI's release job runs it).
`VU_PGO=1 compiler/build.sh` installs a profile-guided compiler (trained on checking vuc.vu alone:
golint/main.vu checked with 17.9% fewer instructions, vtsc 15.5%); it isn't the default because the
build took 102 s against 59 s (one run each, loaded machine).
vjq is released profile-guided too, trained on jq's jq.test: man.test 7.44 -> 5.48 G (-26.4%), 0.54 ->
0.41 s; `.` on 22 MB of generated JSON 4.47 -> 3.59 G (-19.7%), 0.35 -> 0.30 s; a select and join over
it -13.8%; the five suites' results the same, and the packaged binary passes smoke.sh. Its build
takes 17 s against 6 s.
vsc too, trained on checking tests/*.sh (macOS: Homebrew's gcc-14, as its release build uses): the
other scripts in the repository 0.264 -> 0.231 G (-12.5%), same output; smoke.sh passes. Its build
takes 92 s against 9 s for the split one.
And vgolint, trained on linting golint/tools: on a copy of Go 1.x's encoding packages 3.08 -> 2.62 G
(-15.0%), 0.219 -> 0.187 s; with one job 2.64 -> 2.27 G (-13.8%); smoke.sh passes; 86 s to build
against 11 s split. (On this Mac the packaging check that macOS binaries link only libSystem fails
for vlint and vgolint before and after: Homebrew's libomp is installed here, so par loops link it.)

### List literals: one reservation, the length set last

A list literal `[a, b, c]` was a push per element; it's now room for all of them at once
(`vu_litres`: the capacity the pushes would have reached, 4 elements at first and doubled, so the
same buffer sizes come from the free lists), the elements stored in order, and the length set at the
end. The C compiler then knows
the list's length: in n-body, clang (macOS) didn't inline the five pushes (cost 340 against a
threshold of 325), so it never learned there were five bodies; now it unrolls advance's loops over
them. n-body 50M: 17.47 -> 15.17 G instructions (-13.2%), 2.09 -> 1.84 s; the other five benchmarks
within 0.1%. gcc-14 on the same C: -4.1%. (Raising clang's inline threshold to 400 did the same for
n-body, but only by accident, and made the compiler's binary 8% bigger.) Test 827 (Str, nested lists,
structs owning Strs, Bools, optionals, calls that build lists inside a literal, pushes past the exact
capacity, a literal in a loop): passes, ASan/UBSan/LSan clean, C audit clean.

Found by measuring the compiler: the first version reserved exactly the literal's length, and the
compiler then checked itself with 13% more instructions (a one-Bool list is a 1-byte buffer, which
the free lists don't keep, so malloc and free each time; `[i, 2]` then pushed reallocated at once):
a loop making `[i, 2]` (then a push), `["a", "b"]` and `[true]` took 1.23 G before, 2.03 G with
that, and 0.53 G now (-57%); the compiler checking itself 2.049 -> 1.985 G (-3.1%).

### Release builds without stack canaries; C compiler flags measured on Linux

`bench/cflags.py` (run on CI's Linux runners by bench-cflags.yml: Ubuntu 24.04, gcc 13.3, clang 18.1,
4 vCPUs, `perf stat -e instructions:u`, median of 5 alternated runs) built the six benchmarks' C and
the compiler's own with each flag alone. On ARM64 (Neoverse-N2), against the current flags:
`-fno-stack-protector` (Ubuntu's gcc defaults to `-fstack-protector-strong`): the compiler checking
itself 2.171 -> 2.061 G (-5.1%), 0.418 -> 0.402 s; checking vlint.vu -4.4%, -2.9% time; the six
benchmarks within 1% (instructions unchanged). `-fno-stack-clash-protection` alone: nothing;
`-U_FORTIFY_SOURCE`: -2.2% but a 7% bigger binary; `-fno-plt`, `-no-pie`: -1 to -1.5% (PIE kept:
Rust's binaries are PIE too). So release builds pass `-fno-stack-protector` (Vu checks every index;
Rust's release builds have no canaries either) and keep the stack-clash probes (Rust has those).
`-fno-wrapv`: nsieve -22 to -29% instructions with gcc (its `for j in a..m by i` loop: with wrapping
defined, gcc keeps the overflow check of every step), the rest unchanged; not taken (the same can be
had in the loop's C, and dropping -fwrapv would make any signed overflow in the runtime undefined).

clang against gcc on Linux, the same C: the compiler checking itself -14.6% time (ARM) and -10.6%
(x86), n-body -24% / -8%, spectral-norm -14% (ARM) but +91% (x86), binary-trees +45% / +48% (gcc
inlines the recursion), fannkuch +9% (ARM). No default changes. Profile-guided, the compiler: gcc
-10.5% time, clang -23.1% (ARM); vlint on ts/probes (one thread): gcc -11.5%, clang +1.4%; vjq
man.test: gcc -19.6%, clang -19.0%. The shipped tools stay on gcc.
The released compiler on Linux is built profile-guided with clang (the release workflow installs
clang and llvm in its Ubuntu 22.04 container and sets VU_PGO_CC=clang; release.sh falls back to gcc
if that fails). Checked here only on macOS (with Homebrew's clang 19 as VU_PGO_CC: built, C equal
to the seed, runs a program); the Linux job runs at the next release.

Like with like, PGO on both (macOS, trained on the same smaller inputs; Rust with -C lto=fat,
codegen-units=1, target-cpu=native; instructions): Vu plain / Vu PGO / Rust plain / Rust PGO,
binary-trees 20.6 / 22.3 / 130.9 / 130.9 G, n-body 15.2 / 17.5 / 8.3 / 18.1 G, spectral-norm 53.1 /
48.6 / 28.2 / 46.2 G, nsieve 4.12 / 4.88 / 3.59 / 4.01 G, fannkuch 15.1 / 14.9 / 13.3 / 12.5 G,
mandelbrot 15.2 / 14.6 / 14.6 / 15.0 G. PGO hurts both languages' n-body (it undoes the unrolling)
and Vu's nsieve and binary-trees; the benchmarks are compared without it.



Split builds on macOS with the default cc (which is clang) now use the precompiled header, as they
did only when the compiler's name said clang: an optimized build of vtsc 62.3 -> 57.6 s of CPU time
(-7.6%, two runs each, fresh part caches; wall 11.9-12.1 -> 12.3-12.5 s on a loaded machine).

`--pgo` training runs now have a time limit (VU_PGO_TIMEOUT seconds, default 600): past it the run
and everything it started (its own process group, `set -m`) are killed and the build stops with a
message (run_cli.sh: a `5; sleep 31` run with a 2 s limit stops in about 2 s, leaving no sleep
behind). vknip is released profile-guided too, trained on a generated 20-package monorepo
(knip/test/genmono.py): on a 60-package one 7.19 -> 6.58 G (-8.5%), 0.478 -> 0.467 s, and the
packaged binary passes smoke.sh. (That change went in with the list-literal commit by mistake, before
a training run of it had once hung under packaging/tools/build.sh, which I couldn't reproduce: two
packaging runs since, and runs of the instrumented binary by hand, all finished in seconds; the time
limit is the guard.)

### Drop twins: one level of a tree's drop recursion written out for clang

gcc beats clang by 39% on binary-trees (macOS, instructions) because it inlines recursion a few
levels deep: its drop of a tree node inlines four levels (`drop_O_S_Tree.isra`), and its `make`
two. clang never inlines along a cycle, and no attribute changes that (`flatten` on make, check
and the drops: no change). Measured by hand on Vu's C with clang: a second copy of the drop pair
(drop_O_S_Tree calls drop_S_Tree__r, whose fields go through drop_O_S_Tree__r, which calls
drop_S_Tree) 20.63 -> 17.63 G (-14.5%); twins of make and check as well, -22.1% and 2.76 -> 1.92 s;
gcc with the same twins +7.8% against gcc without them.

Kept: the drop twins, emitted for every type whose struct drop and optional-box drop call each
other (twin_drops in c5_build.vu), for clang only (`#if defined(__clang__)`): with gcc-14 they made
binary-trees 7.2% slower (12.64 -> 13.55 G), so gcc gets the plain pair (12.63 G, unchanged). On
Linux ARM64 with clang 18 the twins changed nothing (binary-trees 20.73 -> 20.66 G; gcc 13 there
13.33 -> 14.31 G before the gating): the gain is Apple clang 21's, where the default builds use it. binary-trees 20: 20.63 -> 17.63 G, 2.76 -> 2.25 s; the compiler's
own C has no such pair (unchanged). Not kept: twins of a program's own functions that call
themselves twice or more (make, check): binary-trees -7.6% more, but the compiler checking itself
+1.2% (two of its functions got twins: node_desc and str_const_expr), even with the twins limited
to bodies of 60 lines. Test 830 (a 200,000-long chain past the drop depth limit, trees of nodes
holding a Str, a tree rebuilt in a loop, a box swapped out of its owner): passes, sanitizers clean,
C audit clean; tests/run_quick.sh over drop, tree, box, linked, recursion and optional tests: 73 of 73.

### gcc or clang on Linux: every benchmark set

`bench/cflags_sets.py` (run by bench-sets.yml) builds every program of examples/ (the six),
bench/mem (speed-memory's 13) and bench/design (speed-design's 16) with vu build's release flags
and gcc 13.3 or clang 18.1, and times them alternated (median of 5, outputs checked equal). Before the
drop twins: on ARM64 (Neoverse-N2, perf) the geometric mean of clang's time over gcc's is 1.003 across
35 programs; clang wins n-body (-25%), points (-32%), hof2 (-36%), spectral-norm (-17%), rays (-17%), and
loses binary-trees and bt (+43-44%: the recursion), llist (+58%), fannkuch (+13%), slice_cmp (+14%),
and soa_par +129% (1,081 G instructions against 15.8 G: LLVM's OpenMP runtime spins on the 4 vCPUs).
On x86-64 (AMD EPYC, no counters) the mean is 0.972 over 34, with soa_par +683%. So no default
changes: gcc stays the C compiler for optimized builds on Linux, and clang only builds the released
compiler (which has no par loops).

### n-body against Rust with LTO: what the gap is (measured, nothing changed)

Rust's n-body with `-C lto=fat` takes 8.27 G instructions (macOS) against Vu's 15.17 G; without LTO
it takes 15.18 G, the same as Vu. Its hot loop is one fully unrolled step of 165 instructions with no
load or store: all five bodies live in registers, and pairs of them are computed two at a time
(fmla.2d, fsub.2d). Vu's C, hand-edited, on Apple clang 21: the elements through a restrict pointer
and the length in a local, or a restrict data parameter: no change (15.17 G); the length made the
constant 5: no change; no drop at the end (so nothing captures the list): no change; the allocator
marked malloc and alloc_size, or inlined to malloc and free: no change. The real difference is the
unrolling: clang leaves advance's four inner loops rolled (25 instructions each); with
`#pragma clang loop unroll(full)` on them, or `-mllvm -unroll-threshold=450`, 13.02 G and 1.84 ->
1.48 s, the bodies then in registers too (the 56 memory operations left are spills); with
`-mllvm -slp-threshold=-6` as well, 11.97 G. The same program written as plain C (an array of
structs on the heap or the stack, the same fma calls) takes 15.17-15.37 G with Apple clang and with
LLVM 19's clang (rustc 1.85's LLVM), so Vu's C is as fast as C written by hand here; what rustc
gives LLVM after LTO unrolls and vectorizes further. Not taken: the unroll threshold for everything
(the compiler 2.5% slower); a per-loop pragma needs a loop count known only once the C is inlined.


## Round 35: arithmetic and loops the compiler can prove

Speed work on the C emitted for loops and arithmetic (compiler/c4_stmt.vu, "range proofs" and
"loop versioning"), measured on an M1 Max shared with other jobs: instructions retired (minimum of
5) and the median of 5 alternated wall runs, one thread (`OMP_NUM_THREADS=1`), against Rust 1.85 (Vu through Apple clang 21)
`-C opt-level=3 -C target-cpu=native -C codegen-units=1` on the same algorithm (bench/*.rs; n-body's
and mandelbrot's Rust written to match the Vu programs, mandelbrot with an inline MD5). Outputs
identical in all three.

| program | before | after | Rust |
|---|---|---|---|
| n-body 5e7 | 17.47G 2.11 s | 15.17G 1.86 s | 15.17G 1.86 s |
| mandelbrot 8000 | 15.20G 3.43 s | 15.16G 3.43 s | 15.06G 3.38 s |
| spectral-norm 5500 | 25.08G 1.97 s | 12.59G 1.24 s | 13.33G 1.21 s |
| nsieve 13 | 4.11G 0.71 s | 3.00G 0.72 s | 3.59G 0.69 s |
| fannkuch-redux 11 | 15.05G 2.09 s | 15.05G 2.08 s | 13.07G 2.18 s |
| matrix multiply, flat lists, 1200 | 27.74G 1.45 s | 3.56G 0.31 s | 3.74G 0.30 s |
| edit distance 10000 | 8.64G 0.60 s | 8.34G 0.59 s | 6.64G 0.55 s |
| sums over an Int list | 2.82G 0.20 s | 2.05G 0.14 s | 1.03G 0.10 s |

(the last two rows and the matrix multiply are new small programs, not in bench/; Collatz/trial
division and byte transforms didn't change: 0.53 vs Rust 0.46 s, 0.46 vs 0.46 s.)

- **Range proofs.** In a range loop, Int arithmetic whose operands' ranges are known is a plain C
  operation (in 64 bits: an Int literal operand is cast first). Ranges come from literals, consts,
  Byte reads, masks, the counter, Int variables the loop doesn't change and lengths of lists it
  doesn't resize; a leaf whose range isn't fixed is boxed in [0, 2^k) or [-2^k, 2^k), checked once
  before the loop (the hoisted copy; the box that proves the most, k from 56 down to 20). Ranges
  flow through lets, if-branches (`if x < e` narrows x where the branch doesn't assign it), and into
  functions with a tried copy, which get a copy for their arguments' ranges (fn_<name>__nc<n>).
  Variables the loop assigns are supposed to stay in their box (checked on entry when declared
  before the loop); a value outside it gives the variable up. spectral-norm's a(i, j) went from
  25G to 12.6G instructions.
- **Indexes.** xs[e] with e linear in the counter (i * n + j) is checked at its first and last
  values, in 128 bits, inner parts first; xs[e] with e in [0, hi < 4096] or e = x % m (m steady)
  is checked once against the length.
- **Tried sums.** An Int changed only by += / -= in an innermost loop no longer stops the loop from
  being tried: the tried copy adds without checks and keeps the largest |term|; |start| + terms *
  largest past INT64_MAX reruns the loop checked, so an overflowing partial sum still stops at its
  line. The C compiler vectorizes the sum.
- **for x in xs** over a list of numbers that the body doesn't name runs as an index loop, so all
  of the above apply.
- **Steps.** `for i in a..b by s` counts its passes instead of testing an overflow on each step
  (nsieve 3.09G -> 3.00G).
- **Length specialization.** When every function returning [T] returns literals of one length L,
  a function looping over a [T] parameter it doesn't resize starts with `if (p.len == L)` and calls a
  copy where the length is the constant L, which the C compiler unrolls (n-body: what Rust gets
  from seeing the Vec's length).

Tried and dropped: an OR of the terms' sizes instead of a max in tried sums (one instruction less a
term; the loop around it vectorized worse, 2.05G -> 2.63G); restrict-qualified data pointers in
fannkuch's copy loop (no change); a function-level `__builtin_unreachable` length hint for n-body
(clang merged the copies: no change; a real copy with the constant was needed).

Where Rust and Vu now meet the machine: spectral-norm is bound by its divisions (both do one
`fdiv` per element; Vu retires fewer instructions), mandelbrot by its multiply-add chain, nsieve by
memory (80 MB of flags; a C sieve with one bit per flag ran 1.5 times as fast, which would take a
bit-packed [Bool], a layout change). Vu still loses where list elements' ranges are unknown (edit
distance's `prev[j] + 1`, sums: Rust's wrapping adds need no bound) and in while loops (Collatz).

Attack rounds. 1: targeted 950-956 (boxes failing, negative and truncating / and %, shifts to 64,
zero divisors, changed variables, nested counters near the Int limit); run_loops seeds 300-599 found
**a real bug**: proven operations on two Int literals were done in C int (7 >> 35, 100000 * 100000;
seed 426, now test 960). 2: targeted 957-968 (affine indexes past the end on the last pass, an
overflowing product whose sum wraps back into range, carried PRNG and MD5 state, small and mod
indexes on short lists): found an index proof whose imprecise top (g in [0, 63] where the branch
only gives [0, 15]) made the hoisted copy never run (fixed by narrowing; small-range index proofs
capped at 4096). 3: tests 969-973 (partial sums that overflow and wrap back, terms too large for
the bound, for-in loops with break and continue, a specialized function on lists of other lengths):
found the specialized copy adding a frame with line 0 to backtraces (the dispatch now comes before
the function's frame). 4: 1,000 random range-proof programs (scratch generator: carried variables in
masks and mods, affine indexes, literals near the limits; versioned vs `VU_NO_VERSIONING=1`) and
run_loops seeds 0-1299: found nothing. All targeted tests (845), the profile (12) and debug (37)
suites pass on this Mac; CI on the branch. The compiler's front end on itself: 241 -> 248 ms.

## Round 36: what a function's lists hold

Same machine, measurements and Rust as round 35.

- **Element ranges.** Within a function, a list declared once as `[c, ...] * n` or a literal of Int
  literals, whose every later write (`xs[i] = e`, `xs.push(e)`) has a range known without boxes,
  holds only values in the hull of those ranges (passing it with `&`, reassigning it, `for var`,
  compound writes or other changing methods give that up). Reads of it then have that range: a sum
  over it is checked once before the loop (vaccum, which now also follows lets and products by a
  literal), and arithmetic on its elements gets range proofs. `x % m` with m known nonzero is in
  (-|m|, |m|) whatever x is. Int-list sums: 2.05G -> 1.03G instructions, 0.14 s -> 0.11 s (Rust
  1.03G, 0.11 s).
- **Length specialization from variables.** A struct-list literal given to a variable
  (`var qs = [Q(...), ...]`) counts as a length of its type, as returned literals did.

Looked at and not done: range proofs for while loops (flow-sensitive joins, narrowing by the loop's
condition). The measured while loops don't need them: Collatz's `3 * x + 1` is unbounded, trial
division's `d * d <= p` isn't a comparison the narrowing reads, and fannkuch's `lo += 1` / `hi -= 1`
checks are already removed by clang (removing them by hand changed nothing). Edit distance's
`prev[j] + 1`: the rows are written with values that grow by one a row, which needs an induction
across loops, not a range of what is written.

Attack rounds. 1: targeted 974 (sums and products over lists with known element ranges; lists
written through &, with unknown pushes, or for var keeping their checks), 975 (elements known to be
below 2^62 whose sum still overflows): found nothing. 2: 976 (a length-specialized function on
longer, shorter and emptied lists): found nothing. All targeted tests (847 before 976), run_loops
seeds 1300-1599 and 200 random range-proof programs pass.

### Length copies' loops unrolled whole (clang)

After speed-codegen's length specialization (a copy of advance where the list's length is the
constant 5), its loops get `VU_UNROLL_LEN(5)`: `#pragma clang loop unroll_count(5)` with clang,
nothing with gcc. Inside such a copy (g.const_len set), every non-par range loop with a body of at
most 200 nodes gets it; a loop over the list has at most L passes, so clang unrolls it whole once the
constant is propagated. n-body 50M (macOS, Apple clang 21, instructions, median of 3): 15.17 ->
8.62 G (-43.2%), 1.85 -> 1.24 s; Rust with LTO 8.27 G, 1.24 s: the same time. The other five
unchanged. `-mllvm -slp-threshold=-6` on top: no further change (8.61 G), so there was nothing left
to get per function. gcc-14 with `#pragma GCC unroll 5` or 8 on the same loops: -2.1% instructions but
27% slower (2.01 -> 2.55 s), with `-fvect-cost-model=unlimited` too, so gcc gets no pragma
(VU_UNROLL_LEN can be predefined to try another). Test 973 and 976 (length copies) and the loop tests:
44 of 44.

(Measured after the merge, not caused by this: mandelbrot is 13.93 G against 13.10 G on speed-build
before the merge; speed-codegen alone gives 15.12 G; the difference is in the md5 part's loops, whose
versioning the merge changed.)
On Linux (CI, n-body 20M, median of 3; perf on ARM64 only) the pragma helps less: clang 18 unrolls
the copy's loops whole (its remarks say so) but doesn't keep the bodies in registers. ARM64
(Neoverse-N2): gcc 13 1.50 s (6.52 G), clang 1.13 s (6.58 G), clang with `unroll(full)` 1.13 s
(6.10 G), clang with `-mllvm -unroll-threshold=1000` 1.03 s (5.80 G); Rust's twin there (no LTO,
earlier run) 1.09 s (6.00 G). x86-64: gcc 1.45 s, clang 1.21 s, clang with the threshold 0.94 s.
Optimized builds on Linux stay on gcc (bench-sets: no overall gain from clang), so Linux n-body is
gcc's 1.45-1.50 s; making clang the compiler for programs with length copies only is the next thing
to try.

### clang on x86-64: ordered reductions (spectral-norm)

Why clang lost spectral-norm to gcc on x86-64 by 70-111%: it didn't vectorize the inner loop at all
(scalar vcvtsi2sd and vdivsd; `-fno-vectorize` gave the same time). Its remark: "cannot prove it is
safe to reorder floating-point operations": the loop adds into one Float, which Vu never lets the C
compiler reorder. On ARM64 clang vectorizes such a loop anyway, computing the terms in vectors and
adding them in order (an ordered reduction, which AArch64 enables); x86 doesn't enable it. gcc does it
on x86 with AVX-512 (vcvtqq2pd and vdivpd on zmm): with `-march=x86-64-v3` (no AVX-512) gcc was as
slow as clang (0.338 s against 0.200 s). `-mllvm -force-ordered-reductions` asks clang for the same:
on CI's Xeon 6975P, spectral-norm 4000 0.346 -> 0.210 s (gcc 0.201 s), the same output; n-body,
mandelbrot, nsieve, fannkuch and binary-trees unchanged (within 1%). vu build passes it to clang on
x86-64 hosts (`-mprefer-vector-width=256`, `-mno-avx512f` and `-march=x86-64-v3` for clang: no change).

n-body's `-mllvm -unroll-threshold=1000` on ARM64 clang 18 (1.10 -> 1.01 s): against the length copy's
pragmas it unrolls one more five-pass loop (remark at nbody.vu:58:12); unrolling the time loop in
main by 2 instead (a pragma) gave nothing (1.10 s). clang has no per-function unroll threshold, so
scoping it would mean compiling the length copies as their own C file with that flag: not done.


## Round 35: language semantics that let the compiler do less work

What Vu's semantics allow that Rust's make hard, tried one at a time against Rust twins in
`bench/design/` (`bench/design/run.sh NAME`: Rust with `-C opt-level=3 -C target-cpu=native -C
codegen-units=1`, outputs checked equal, median of alternated runs, instructions retired from
`/usr/bin/time -l`; on an Apple M1 Max shared with other jobs, so the instruction counts are the steadier number;
not measured on Linux).

**Closures called directly (closure specialization).** Rust makes a copy of a generic function for
each closure type passed to it, so the closure's body is inlined into the loop that calls it. Vu
passed a closure as a (function, env) pair and called through the pointer, so a higher-order function
the C compiler didn't inline as a whole called every closure indirectly. Now a call that passes a
known function (a closure written in the call, a named function, a `let` bound to one, or a
parameter of the copy being generated that is itself known) to a read-only function parameter calls
`f__K<n>`, a copy of `f` in which calls through that parameter name the known C function (its env
still comes from the value, so nothing else changes). Copies aren't made from inside a copy of the
same function (a closure written in its body is new in each copy, so they'd never end), and there
are at most 400. A generic merge sort given three orders (`msort`): 3.76 G instructions, 0.39 s ->
3.06 G, 0.35 s; Rust 2.39 G, 0.29 s (the rest is the bounds and overflow checks in its inner loops).
On small programs it changes nothing measurable (`hof`, `hof2`: 2.32 G before and after): clang
already inlines a small higher-order function into each caller and then knows the closure. The
compiler's own C grew by 750 lines. Attack rounds: (1) recursion passing the closure down, a closure
wrapped in a new one at every level, two functions passing new closures to each other (targeted
1001), every kind of known function, own closures, closures that fail, method syntax, the same
function with unknown values too (1002), across modules with module types and generics (modules
60): found a pass-through the copy missed (`vu_fn _t5 = v_less;` in a call's temporaries: the copy
called the original), fixed; (2) par loops calling the parameter, closures and nested functions
capturing it inside the copy, passing it to a generic function (1003): found nothing.

**Lists of plain structs kept as a list per field (struct-of-arrays, chosen by the compiler).**
Vu has no pointers into a list, so how `[P]` is laid out is the compiler's choice; C, C++ and Rust
programs can take an element's address (`&ps[i]`, slices of `P`), so their compilers can't change
it, and a programmer who wants it rewrites the program with a `Vec` per field. Now a list of a struct
with only Int, Float, Bool and Byte fields, declared `var ps: [P] = []` or as a parameter, becomes
one list per field when every use of its name is one the rewrite knows (field reads and writes,
whole elements read and stored, len, push/pop/reserve/truncate, for loops, passing it to the main
file's functions), and when no loop reads more than three quarters of the fields of each element (a
loop that touches them all is faster with one stream of memory than with one per field: `soa_all`,
8 of 8 fields, 0.37 s as one list, 0.44 s split, so it isn't split). It is a rewrite of the syntax tree
(`compiler/c4b_soa.vu`) made after the program as written has passed every check, and the rewritten
program is checked and generated again, so a program rejected as written stays rejected (pushing to
a list while a for loop borrows it would be allowed in the index loop it becomes), and the rewritten
one gets every runtime check. Measured (1M elements, median of 5 alternated runs):

| | Vu before | Vu now | Rust, `Vec<P>` | Rust, a `Vec` per field by hand |
|---|---|---|---|---|
| `soa` (2 of 8 fields, 500 steps) | 0.74 s, 5.07 G instr | **0.37 s**, 2.79 G | 0.72 s, 3.08 G | 0.35 s, 2.16 G |
| `soa2` (particles: 6, 3 and 1 of 10 fields, 100 steps) | 0.53 s, 2.88 G | **0.25 s**, 1.93 G | 0.49 s, 2.39 G | 0.25 s, 1.61 G |

So 1.9-2.0 times idiomatic Rust, tied with Rust written by hand in the other layout, every check on.
Memory is higher (121 MB against 79 for `soa2`): each field's list grows by doubling on its own, as
the hand-written Rust's `Vec`s do. `VU_SOA=off` builds without it; quick builds (`vu run`, `--debug`) never split, since the program
is checked and generated twice when a struct's lists are split: the compiler's own optimized build
(one small struct, `LspPos`, split) spends 480 ms in the front end instead of 205 ms, against 40 s
in the C compiler. `vu check --checks` names the structs whose lists are split
(run_cli.sh checks one that is and one that isn't). Lists kept in struct fields (`World(ps: [P])`, the common case in
larger programs) are split too when the field's name is no other field's (so `w.ps` means that
field wherever it's written), the struct isn't converted to JSON (its fields are seen by name), and
`w` is written without calls: `soa3`, `soa2` with the particles in a World passed by `var`: 0.52 s,
2.88 G -> **0.26 s**, 1.94 G; Rust, a `Vec<Particle>` in a struct, 0.51 s, 2.40 G. Not yet: lists
returned by functions, and programs whose modules call the main file's functions with such a list. Attack rounds: (1) every
rewritten use with every field type (targeted 1004), a gathered element read past the end (1005: the
same message and line), a push while a for loop borrows the list (1006: still rejected), slices,
sort, returned lists, struct fields, literals and function values keeping their structs as they are
next to a split one (1007): found nothing; (2) par loops writing elements, closures and nested
functions reading the list, two split parameters, own parameters (1008): only my own test mistakes;
(3) a list indexed by its own field, stores between elements, pushing its own element, named
arguments with defaults, early returns of elements (1009): the outputs were right, but the
profitability rule counted a `return p` inside a loop as reading every field on every pass and
didn't split; returns are no longer counted; (4) struct fields: built by position, by name and by
default, through a var parameter and a list of the structs, passed on to a split parameter, stored
whole, a JSON struct beside them (1013), through a Shared value, a local of the same name, a struct
returned by a function, own parameters and swap (1014): found that a struct's own field declarations
were counted as uses (nothing was split), fixed; and that one struct in JSON keeps every list of its
element struct as it is (a struct is split everywhere or nowhere), kept so.

**Splitting without the list (fusion), and without copies.** `for line in text.split("\n")` used
to make a list of copies of every line before the loop started (Rust's `split` is a lazy iterator of
borrowed `&str`s). Now such a loop takes the pieces one at a time, each a view into the text (a Str
whose bytes it doesn't own), when nothing in the body names the text's variable or the separator's,
so neither can change while a piece points into them; and `let f = line.split(",")` makes the list
of views, not copies, when the rest of the block doesn't name `line` and uses `f` only as `f[i]`,
`f.len` or `for x in f` (nothing can take the list out of the block, and an element read into a
variable, a list or a map is copied, as any element is). `bench/design/csv` (1M lines of 4 fields,
two parsed; per pass, from 1 and 11 passes, median of 5, on a quiet machine): Vu 1.11 G
instructions, 80 ms -> 0.65 G, 48 ms; Rust collecting each line's fields into a `Vec<&str>` 1.37 G,
91 ms; Rust taking them from the iterator (no `Vec`) 0.78 G, 54 ms. Peak memory 161 MB -> 53 MB (the lines are no longer copied).
Attack rounds: (1) Python's pieces on the edge cases, empty text, separators at the ends, runs,
overlapping separators, whitespace, and `float()` of a view that is followed by more digits
(targeted 1010): found nothing; (2) pieces pushed to lists, used as map keys and captured by own
closures that outlive their text, a body that changes the text (split as it was), a list kept while
its text is reassigned, a piece returned from inside the loop (1011), and pieces kept in variables
declared outside the block whose text is freed (1012): found nothing (ASan clean); (3) CI's MCP
servers, whose `vu.pkg` the compiler reads with `let words = line.split()` and `words[1] + ""`:
garbage package names. The pieces had cap 0, which the runtime reads as static text that lives
forever, and `s + ""` of static text shares it instead of copying, so the "copy" pointed into a line
freed at the end of the loop's pass. Pieces now have cap -1 (bytes another string owns: never freed
by the piece, never assumed immortal); targeted 1015 does what the reader did; (4) a temporary text freed when the loop ends, with a
piece returned from inside, break and continue leaving owned values, nested fused loops (1016):
found nothing.

**The directions weighed and not built this round**, with why:

- *Reuse in place (Perceus, Lean 4's reset/reuse)*: what it buys, a node freed at its last use
  recycled for the next allocation of its size, Vu already has from ownership: freed nodes go to a
  per-type free list (binary-trees 2.7 times C's malloc and Rust's Box, README). The remaining case
  is a list or string updated functionally (`xs = f(xs)`), which `own` parameters already make
  in place, and Rust's `into_iter().map().collect()` also reuses the buffer. Nothing left to gain.
- *Fusion of list pipelines in general*: Vu has no `map`/`filter` (loops are the idiom), and Rust's
  iterator chains are already fused, so a comprehension syntax would bring parity, not a win; the
  split loops above are the case where Vu materialized and Rust didn't.
- *Ranges proving away overflow and bounds checks, narrower storage*: the loop checks are already
  hoisted (round 11), and what remains (sums in closures, `hof2`: Vu 0.52 s against Rust 0.32 s) is
  overflow checks Rust's release builds simply don't make. That is the loop/arithmetic work on
  another branch; storing a `[Int]` as 32 bits would need every store to it proven in range, which
  a list that is pushed to from anywhere rarely allows.
- *Implicit parallelism*: `par for` is already safe by construction (rule 6); making it automatic
  wins nothing against Rust with the same number of threads (the comparison's rule), and single-
  threaded it changes nothing.
- *Compile-time evaluation of pure functions*: Vu functions without capabilities are pure (no
  global state), so calls on constants could be folded, but the benchmarks and most programs read
  their inputs; Rust's `const fn` covers the table-building case. Not measured.

## Round 35: the library against Rust (speed-runtime)

A benchmark set beyond bench/'s six, for the runtime: `bench/lib/NAME.vu` with an idiomatic Rust
twin `NAME.rs` (std only), run by `bench/lib/bench.py`, which checks that the outputs are the same
bytes, then alternates runs and prints the median wall time and instructions retired (macOS
`/usr/bin/time -l`). Every Rust program with a HashMap is also built with FxHash written inline
(`fxhash.rs.in`, the `fx` column), since that's what a performance-minded Rust program uses.
Inputs come from `gen.py` (60 MB of words, a 2M-line CSV, 25M bases of FASTA). Measured on an
Apple-silicon Mac shared with three other agents' builds: instructions are the steady number, wall
times are medians of 3 to 5 alternated runs and moved by 10-20% with the load. Instruction counts
also moved by up to 13% between builds of the same source for wordfreq (code layout, and the
per-run hash key); the numbers below are single builds.

| benchmark | Vu before | Vu after | Rust (SipHash) | Rust FxHash | after/Rust | wall after/Rust |
|---|---|---|---|---|---|---|
| wordfreq | 11.23G | 3.55G | 7.96G | 7.01G | 0.45 | 0.58 |
| knucleotide | 49.52G | 16.27G | 20.87G | 16.66G | 0.78 | 0.73 |
| revcomp | 1.29G | 0.83G | 0.65G | | 1.28 | 1.65 |
| lines | 3.40G | 2.38G | 7.05G | 6.84G | 0.34 | 0.42 |
| sort | 5.41G | 2.77G | 5.50G | | 0.50 | 0.66 |
| strings | 2.08G | 1.43G | 2.80G | | 0.51 | 0.62 |
| numfmt | 12.59G | 5.33G | 15.38G | | 0.35 | 0.33 |
| json | 4.54G | 2.61G | 5.12G | | 0.51 | 0.52 |
| fasta | 2.87G | 2.26G | 2.37G | | 0.95 | 1.03 |
| intmap | 0.53G | 0.51G | 0.92G | 0.35G | 0.55 | 0.84 |
| textops | 5.70G | 4.12G | 10.17G | 9.93G | 0.41 | 0.56 |

(intmap and textops were added later; their "before" is the first measurement, after the map
change.) Against FxHash Rust, Vu still loses intmap (1.46x the instructions, about 2x the wall
time: an insertion-ordered map reads an index slot and then an entry, hashbrown one group and
one bucket) and ties knucleotide; revcomp's and fasta's remaining gap is the loops' bounds and
overflow checks (another round's area).

What changed, each measured alone (commit messages have the details):
- Maps: index slots carry part of the hash, so a probe reads an entry only when it matches; one
  hash per insert; `m[k] = m.get(k, d) + x` is one lookup (`vu_mslot`); Str keys hash with a keyed
  multiply-mix (`vu_fhash`) and a map switches to SipHash for good when an insert probes past 96
  slots (flooding still can't slow a map; SPEC says so); slots are 4 bytes (the entry number in
  log2(slots) bits); maps hash from 9 entries (scanned up to 16 before). knucleotide 49.5G ->
  16.6G.
- Sorting: radix sorts for Int, Float, Byte, Bool and Str lists and for `sort(key:)` (the key
  computed once per element), all stable; `sort(by:)` written out per element type so the
  comparison inlines, with insertion runs, cache-sized blocks and a branchless merge. Each sort of
  1M, timed alone: Ints 6.3 ms (Rust sort_unstable 12.3), Strs 23 ms (Rust 145), key 20 ms (Rust
  29), by about 255 ms (Rust 200-250).
- Strings without copies: `for w in s.split()`, `s.chars()` and `s.codes()` loops take one piece
  at a time, each a view of s; `let x = s[a..b]`, `let x = s.strip()` and `let parts = s.split(sep)`
  are views of s, copied only if s changes or (the list) is moved, through the soft views `let x =
  s` already had. A view has cap -1 (cap 0 is static text, which `s + ""` returns as it is).
  `x.strip()` of a temporary strips in its own buffer. wordfreq 414 MB -> 69 MB resident.
- Text: upper()/lower() 8 ASCII bytes at a time, count() of one byte, join, char_count, short
  strings compared with overlapping loads, short slices copied without memcpy calls, SipHash's
  tail without a byte loop.
- Output: every interpolation is written by the runtime's own writers (`{x:.N}` exactly as printf
  rounds, from the 128-bit powers of ten, printf for the cases too close to call); print builds its
  line on the stack and stdout goes through a 64 KB buffer of Vu's own (macOS's fwrite is about 420
  instructions a call). 4M `print("{i}")`: 3.38G -> 0.84G instructions (Rust's BufWriter 1.26G).
- JSON: field names read as views, pieces appended inline, Ints without snprintf, and up to 18
  digits read without a check per digit.
- Lists: push always inlined (revcomp 1.30G -> 0.83G, fasta 2.88G -> 2.26G; with the growth forced
  out of line fasta was 1.93G, but bench/mem recs, many short lists, 13% slower, so it is left to clang).
- min/max of Ints and Bytes and `x in xs` of Ints and Floats as loops the C compiler vectorizes
  (2M Ints: min and max 8.7 -> 2 ms, Rust 3.0; 200 lookups 32.7 -> 13.5 ms, Rust 11.2).
- `s = s + a` (+ b ...) appends in place: a loop of it was quadratic (200,000 appends 1.15 s ->
  0.5 ms).
- Str-key map entries lost their live flag (a removed key has len -1): 48 -> 40 bytes for
  {Str: Int}.

Tried and not kept: vu_str_cat_bytes inlined everywhere (wordfreq +6%, lines +12%, textops +6%,
the compiler's own C compile much slower); a map remembering its last lookup's entry (intmap +30%
instructions, textops +8%); reserving an interpolation's estimated size up front (numfmt +2%);
a map design with values in the index slots (a C model was 25-40% slower: bigger slots); a 0.5 load factor
(7% faster in the C model, at twice the index memory); `vu_grow` marked cold (nsieve 7% slower:
clang stopped inlining the function that builds `[true] * n`); `s += "...{x}..."` and `s += a + b`
appending each piece to s directly (no measured gain, and the compiler's own C grew from 161,000 to
217,000 lines); heap.pop inlined where called (18% fewer instructions on a 1M-job heap, still 1.25x
Rust's BinaryHeap: the comparison is a call through a function value, which is the compiler's job).

Attack rounds. 1: targeted 827-829 (the counting idiom against two lookups, its overflow, index
tags with removes and re-adds): nothing. 2: 830 (radix sorts against Python's sorted: extreme Ints,
-0.0 against 0.0 and NaNs both ways, zero bytes, prefixes past 8, 16 and 256 bytes, all-equal
keys): nothing. 3: 831, 835 (lazy split/chars/codes: break, continue, return, loops that change
their string, bad UTF-8): nothing then; 836 (slice views) found the real bug: views were cap 0, and
`s + ""` returns static text as it is, so the compiler, built by itself with slice views, lost
generic instances (`n + ""` keys); the chars() views and JSON field names had the same hole. Views
are cap -1 since, and 835, 836 and 838 keep a view past its source under ASan. 4: 833 (formatting
against printf and Python: ties, values a hair from a half, every precision to 17, 20,000 random
values, widths, zero padding), 834 (every short slice at every offset), 837 (split lists moved,
returned, sorted, s changed), 838 (strip views), 839 (SWAR case mapping at every offset), 840 (Int
digits), 841 (map churn across every regrowth), 842 (vectorized min/max/in), 843 (`s = s + a`),
844 (views escaping through closures, tasks, structs and maps), all against Python: nothing. 5: CI (Linux x86-64)
found LeakSanitizer reporting `[v]` leaked when `[v] * n` panicked, once push was inlined; it's
freed before the panic now. The forced-SipHash path was checked by building the map tests' C with
VU_MPROBE 0, 1 and 3 under ASan and UBSan. On this Mac: targeted 835 of 835, run_text 6000,
run_json 97 (leak checks off), run_mcp 3 x 986 answers, run_mt 37 of 44 (the 7 need OpenMP in
clang, which Apple's lacks), run_cli 46 of 47 (`--static`), run_tools 30 of 31 (vu-* dirs left in
a TMPDIR other builds share). bench/'s six against main's compiler: the same output, instructions
within 1.5%, nsieve 3% fewer. Not run here: the full gate.

**Later in the round (after merging speed-design's closure copies).** Measured the same way
(macOS, a shared machine, bench.py -n 5):

| benchmark | Vu then | Vu now | Rust (SipHash) | Rust FxHash | now/Rust | now/FxHash | wall now/FxHash |
|---|---|---|---|---|---|---|---|
| wordfreq | 3.55G | 4.14G | 7.96G | 7.01G | 0.52 | 0.59 | 0.73 |
| knucleotide | 16.27G | 13.09G | 20.87G | 16.65G | 0.63 | 0.79 | 0.65 |
| intmap | 0.51G | 0.45G | 0.92G | 0.35G | 0.49 | 1.29 | 1.01 |
| textops | 4.12G | 3.84G | 10.18G | 9.94G | 0.38 | 0.39 | 0.55 |
| json | 2.61G | 2.55G | 5.12G | | 0.50 | | |

(wordfreq's instructions move by up to 13% between builds, as said above; its wall time didn't
change.) The rest are as before. What changed:
- Int-key maps are a SwissTable: a control byte a bucket (7 bits of the hash), read 8 at a time,
  the key and value in the bucket, and an order list for insertion order (a removed bucket isn't
  reused until the table is rebuilt, so the order list never names a reused bucket). An insert
  takes the empty bucket its failed lookup stopped at. Int keys hash with one keyed
  multiplication, the bucket from the product's top bits (Fibonacci hashing: runs of keys with
  any stride spread evenly), and a map whose insert probes past 32 groups switches to the
  two-multiplication keyed mix for good (random keys at the 7/8 load were seen to probe 17 to 23
  groups, never 32 in 8M-key runs; a limit of 16 made intmap switch). intmap 0.141 s -> 0.093 s
  (FxHash Rust 0.092). Every key pattern tried (dense, strides 8, 64 and 1024, random, i << 32,
  negative; 1M keys) is faster than with the mix. FxHash's way (the low bits of the product) was
  faster still on intmap (0.079 s) but made i << 32 keys quadratic, and the product's bytes
  reversed made intmap's inserts probe past 16 groups.
- Str-key maps keep their keys' bytes in chunks of their own (compacted when most are dead), so
  a new key is one copy into a chunk, not a malloc. knucleotide 16.39G -> 13.09G.
- `if k in m: ... m[k] ...` finds the entry once when the block names `m` only as `m[k]` and `k`
  can't change.
- heap moves a hole, as Rust's BinaryHeap does: new list methods `xs.sift_up(i, by: f)` and
  `xs.sift_down(i, by: f)`, written out per call in C (VU_SIFT_UP, VU_SIFT_DOWN, like `sort(by:)`,
  so the comparison inlines), hold the element aside, move the elements it passes into its place
  (one copy a level, not a swap) and write it once at the end; sift_down goes to the bottom along
  the children that go first (one comparison a level), then back up. heap.push, pop and heapify are
  each one call. A 1M-job heap: 0.137 s, 746M instructions -> 0.096 s, 402M; Rust's BinaryHeap
  0.096 s, 496M (the same median of 15 alternated runs). The comparison closure still branches on
  data (it reads its struct arguments through pointers; that's the codegen round's).
- chars(), codes() and char_count() decode 2- and 3-byte characters inline.

Tried and not kept: a SwissTable for Str keys too (knucleotide 20% slower: the entries in
insertion order are what the loops read); a one-multiply-and-fold Int hash, twice (no gain while
collisions were random either way). Attack rounds: targeted 845 (every UTF-8 lead byte with
second and third bytes on both sides of each boundary), 846 (heap pops against heapq, many equal
keys), 847 (a sliding window filling the Int table with removed buckets, Byte and Bool keys),
848 (Str keys kept past the map, churn through the key chunks, long and empty keys), 849 (`in`
then index with += and =, adds and removes in the block, elif/else, a var key, list values) 851-853 (sift_up/sift_down
against heapq with Int, Str and owned struct elements under ASan, a capturing closure, a named
function, one element, an index past the end, a comparison that reads the list: rejected) and 850
(Int keys that collide at first, removes and re-adds across the hash switch, owned values moved by the rehash, Byte keys,
extreme keys), against Python; the switch forced (VU_IPROBE 0, 1 and 3) under ASan and UBSan on
841, 849 and 850: nothing found. 873 targeted tests pass. Not run here: the full gate.

**Weighed, not built (design round 3):**

- *Overflow checks in closure-folded reductions.* On speed-all (the codegen branch's index loops
  and accumulator ranges with this branch's closure copies), `count_if`'s `n += 1` already has no
  check on each pass (`vu check --checks bench/design/hof2.vu`: "no checks"), since `n` changes by 1
  at most once a pass. What's left is `s += f(x)` with `f` a closure: its result's range is the
  closure body's (`it.price * it.qty`), which is a product of two struct fields with no known range,
  so no proof exists; the way to drop that check on each pass is the tried copy (run the loop with
  failures recorded, again checked only if one failed), which needs a tried copy of the known
  closure's body. That is the loop-versioning code's (c4_stmt.vu, the codegen branch), so it's
  proposed there rather than built here. hof2 on speed-all: 2.16 G instructions, 0.44 s; Rust 1.46 G,
  0.32 s.
- *A layout chosen per machine (`[Bool]` as bits where bits win).* Sound (the layout never changes
  what a program does), but not reproducible enough to build on the evidence: a calibration run in
  `vu build --release` would pick differently on a busy machine than on a quiet one (the timing this
  round was taken next to four other agents' builds), and a fixed table by target needs measurements
  on more than the two CPUs here (on the M1 bytes win, 0.67 s against C++ `vector<bool>`'s 0.80 s; on
  the Xeon VM C++'s bits were ahead, but that comparison is also C++ against C, not bits against
  bytes alone). Worth doing as a table once nsieve is measured with Vu's own bits on three CPU
  families.

`--pgo` training runs now have a time limit (VU_PGO_TIMEOUT seconds, default 600): past it the run
and everything it started (its own process group, `set -m`) are killed and the build stops with a
message (run_cli.sh: a `5; sleep 31` run with a 2 s limit stops in about 2 s, leaving no sleep
behind). vknip is released profile-guided too, trained on a generated 20-package monorepo
(knip/test/genmono.py): on a 60-package one 7.19 -> 6.58 G (-8.5%), 0.478 -> 0.467 s, and the
packaged binary passes smoke.sh. (That change went in with the list-literal commit by mistake, before
a training run of it had once hung under packaging/tools/build.sh, which I couldn't reproduce: two
packaging runs since, and runs of the instrumented binary by hand, all finished in seconds; the time
limit is the guard.)

### Drop twins: one level of a tree's drop recursion written out for clang

gcc beats clang by 39% on binary-trees (macOS, instructions) because it inlines recursion a few
levels deep: its drop of a tree node inlines four levels (`drop_O_S_Tree.isra`), and its `make`
two. clang never inlines along a cycle, and no attribute changes that (`flatten` on make, check
and the drops: no change). Measured by hand on Vu's C with clang: a second copy of the drop pair
(drop_O_S_Tree calls drop_S_Tree__r, whose fields go through drop_O_S_Tree__r, which calls
drop_S_Tree) 20.63 -> 17.63 G (-14.5%); twins of make and check as well, -22.1% and 2.76 -> 1.92 s;
gcc with the same twins +7.8% against gcc without them.

Kept: the drop twins, emitted for every type whose struct drop and optional-box drop call each
other (twin_drops in c5_build.vu), for clang only (`#if defined(__clang__)`): with gcc-14 they made
binary-trees 7.2% slower (12.64 -> 13.55 G), so gcc gets the plain pair (12.63 G, unchanged). On
Linux ARM64 with clang 18 the twins changed nothing (binary-trees 20.73 -> 20.66 G; gcc 13 there
13.33 -> 14.31 G before the gating): the gain is Apple clang 21's, where the default builds use it. binary-trees 20: 20.63 -> 17.63 G, 2.76 -> 2.25 s; the compiler's
own C has no such pair (unchanged). Not kept: twins of a program's own functions that call
themselves twice or more (make, check): binary-trees -7.6% more, but the compiler checking itself
+1.2% (two of its functions got twins: node_desc and str_const_expr), even with the twins limited
to bodies of 60 lines. Test 830 (a 200,000-long chain past the drop depth limit, trees of nodes
holding a Str, a tree rebuilt in a loop, a box swapped out of its owner): passes, sanitizers clean,
C audit clean; tests/run_quick.sh over drop, tree, box, linked, recursion and optional tests: 73 of 73.

### gcc or clang on Linux: every benchmark set

`bench/cflags_sets.py` (run by bench-sets.yml) builds every program of examples/ (the six),
bench/mem (speed-memory's 13) and bench/design (speed-design's 16) with vu build's release flags
and gcc 13.3 or clang 18.1, and times them alternated (median of 5, outputs checked equal). Before the
drop twins: on ARM64 (Neoverse-N2, perf) the geometric mean of clang's time over gcc's is 1.003 across
35 programs; clang wins n-body (-25%), points (-32%), hof2 (-36%), spectral-norm (-17%), rays (-17%), and
loses binary-trees and bt (+43-44%: the recursion), llist (+58%), fannkuch (+13%), slice_cmp (+14%),
and soa_par +129% (1,081 G instructions against 15.8 G: LLVM's OpenMP runtime spins on the 4 vCPUs).
On x86-64 (AMD EPYC, no counters) the mean is 0.972 over 34, with soa_par +683%. So no default
changes: gcc stays the C compiler for optimized builds on Linux, and clang only builds the released
compiler (which has no par loops).

### n-body against Rust with LTO: what the gap is (measured, nothing changed)

Rust's n-body with `-C lto=fat` takes 8.27 G instructions (macOS) against Vu's 15.17 G; without LTO
it takes 15.18 G, the same as Vu. Its hot loop is one fully unrolled step of 165 instructions with no
load or store: all five bodies live in registers, and pairs of them are computed two at a time
(fmla.2d, fsub.2d). Vu's C, hand-edited, on Apple clang 21: the elements through a restrict pointer
and the length in a local, or a restrict data parameter: no change (15.17 G); the length made the
constant 5: no change; no drop at the end (so nothing captures the list): no change; the allocator
marked malloc and alloc_size, or inlined to malloc and free: no change. The real difference is the
unrolling: clang leaves advance's four inner loops rolled (25 instructions each); with
`#pragma clang loop unroll(full)` on them, or `-mllvm -unroll-threshold=450`, 13.02 G and 1.84 ->
1.48 s, the bodies then in registers too (the 56 memory operations left are spills); with
`-mllvm -slp-threshold=-6` as well, 11.97 G. The same program written as plain C (an array of
structs on the heap or the stack, the same fma calls) takes 15.17-15.37 G with Apple clang and with
LLVM 19's clang (rustc 1.85's LLVM), so Vu's C is as fast as C written by hand here; what rustc
gives LLVM after LTO unrolls and vectorizes further. Not taken: the unroll threshold for everything
(the compiler 2.5% slower); a per-loop pragma needs a loop count known only once the C is inlined.


**Par loops: chunks, and owned elements checked once.** Every par loop was `schedule(dynamic)`, which
hands out one pass at a time: each thread fetches the next index from one shared counter, so a loop
with a light body spent its time on that counter's cache line. `bench/design/soa_par` (4M particles,
50 steps) took 0.43 s on one thread, 1.30 s on two and 0.70 s on four. Two changes, both in the par
loop's own code (the `n.is_par` branch of s_range in c4_stmt.vu, and par_elem in c3_expr.vu; the
ordinary loops' code is untouched):

- *Chunks:* a thread takes `cnt / (threads * 16)` passes at a time (at least one), still dynamic, so
  uneven passes stay balanced (about 16 chunks a thread) and a fine-grained loop no longer contends.
  (`--tsan` builds turn it into `schedule(static, chunk)`, as they turned dynamic into static.)
- *Owned elements:* `xs[i]` with `i` the counter was checked on every access. Now the loop checks once,
  before its threads start, whether every index it will give lies in each such list (whose length
  can't change in the loop: only `xs[i]` may be touched there); when it does, the accesses read the
  element directly, and when not (a body that only touches `xs[i]` under `if i < xs.len`), each
  access checks as before. So nothing a program does changes, nor its message when it goes past the end.

Thread counts by `OMP_NUM_THREADS`, which the Rust twins read too (`std::thread::scope`, chunks
written by hand, no crates); median of 3, `bench/design/threads.sh`:

| | 1 thread | 2 | 4 | 8 |
|---|---|---|---|---|
| `soa_par`: Vu before | 0.43 s | 1.30 s | 0.70 s | 0.42 s |
| `soa_par`: Vu now | **0.40 s** | **0.24 s** | **0.24 s** | **0.21 s** |
| `soa_par`: Rust | 0.34 s | 0.32 s | 0.30 s | 0.22 s |
| mandelbrot 8000: Vu before / now / Rust | 3.36 / 3.33 / 3.25 s | 1.71 / 1.71 / 1.68 | 0.87 / 0.90 / 0.86 | 0.55 / 0.54 / 0.56 |
| spectral-norm 4000: Vu before / now / Rust | 1.02 / 1.02 / 0.64 s | 0.51 / 0.51 / 0.32 | 0.26 / 0.26 / 0.17 | 0.16 / 0.17 / 0.13 |

Mandelbrot and spectral-norm (heavy rows, uneven in mandelbrot) are unchanged within noise; the light
loop is 5.4x faster on two threads and now ahead of Rust's at 2 to 8 (Rust spawns its threads on every
step). Spectral-norm's single-thread gap to Rust is its inner loop's, not the par loop's. On the
shared M1 Max; Linux numbers come from the bench CI. Attack round (targeted 1026): a loop over more
indexes than the list holds touching `xs[i]` only in range, a step and an inclusive range, a negative
start guarded by `if`, a 100,000-pass loop in chunks, and one that really goes past the end: found
nothing (the same output and message as before).

**Par bodies as functions over chunks, with loop versioning.** A par loop's body is now a function
of its own (`fn_vu_par<n>`, not inlined) that runs one chunk of passes as an ordinary range loop, and
the region's threads call it a chunk at a time (`schedule(dynamic, 1)` over the chunks, sized as
before). The chunk loop goes through `versioned()`, the codegen branch's loop versioning, called as
is: indexes of the lists the body only reads at the counter (`a[i]`) are checked once a chunk
instead of on every pass, and so on. (A par body always writes an owned element, so it is never a
tried copy: those only compute numbers.) The body reads the enclosing function's variables as
parameters: copies of their values (a list is its pointer, length and capacity), which is safe since
nothing outside the body may change in it but owned elements, written through the list's buffer.
`bench/design/par_map` (`out[i] = a[i] * b[i] + c[i] * 0.5`, 4M, 50 times): 1 thread 0.29 s, 6.3 G
instructions before this round -> 0.13 s, 0.84 G; 4 threads 0.64 s -> **0.08 s**; Rust with scoped
threads 0.11 s and 0.08 s. `soa_par` 4.28 G -> 3.78 G instructions.

**Why threaded spectral-norm is 1.6x behind Rust at one thread (1.02 s against 0.64 s).** Two parts:
(1) 0.80 s of it is the same program written without `par` (10.3 G instructions; Rust 7.1 G): its
inner loop is the tried copy of `a(i, j) * v[j]`, vectorized two lanes wide, and what's left over Rust
is the deferred overflow checks of `(i + j) * (i + j + 1) / 2 + i + 1` (flags computed in the vector
loop), which is the codegen branch's arithmetic; (2) the par version adds 0.2 s and 3 G instructions
that only the OpenMP pragmas cause: the same C with `#pragma omp` lines deleted runs as the sequential
one (10.4 G, 0.81 s), while giving the region local restrict copies of its pointers, `firstprivate`,
and moving the body into a function of its own (above) each change nothing (13.2-13.3 G). The vector
loop clang makes inside the region is 171 instructions a pass against 126 outside it; the cause in
clang's OpenMP lowering isn't found yet. Not fixed.

Touches, in c4_stmt.vu, only the `n.is_par` branch of s_range (the worker function, the chunk loop,
the call of versioned()); in c2_types.vu, the counter `npar`. Attack round (targeted 1027): a body
reading outer locals of every kind, an inner loop, `continue`, a closure capturing a local, a start
that isn't 0, a par loop inside a for loop: found only my own test mistake (the list read at other
indexes was also indexed by the counter, which the language refuses).

**Par loops on Vu's own pool of threads.** OpenMP was the par loops' runtime: on Linux the build
branch found clang's (libomp) spinning to 1,081 G instructions on `soa_par` against 15.8 G, the region
itself cost spectral-norm 3 G instructions here, and macOS needs Homebrew's libomp (Apple's clang has
none). Now a par loop hands `vu_par_run` (runtime.c) the body's chunk function (through a trampoline
that takes the body's arguments from an array of their addresses), the pass count and the chunk
size; every thread, the caller's included, takes the next chunk from one atomic counter until none
are left, and the pool's threads, started at the first par loop, park on a condition variable between
loops instead of spinning. The thread count is `OMP_NUM_THREADS` (as before), else `VU_THREADS`, else
the cores online; the chunk rule is unchanged. One par loop uses the pool at a time: one started
meanwhile (from a task on another thread) runs on its own thread, chunk by chunk, which is one of the
orders a par loop may run in (**Later**: loops started at the same time share the pool, "Par loops at
the same time share the pool"). `VU_PAR_OMP=1` builds with OpenMP as before (the fallback, until the
pool is measured everywhere). On this Mac (median of 3; pool / OpenMP / Rust with scoped threads):

| | 1 thread | 2 | 4 | 8 |
|---|---|---|---|---|
| par_map | 0.12 / 0.12 / 0.13 s | 0.11 / 0.12 / 0.11 | 0.08 / 0.08 / 0.08 | 0.08 / 0.08 / 0.08 |
| soa_par | 0.42 / 0.40 / 0.39 | 0.30 / 0.32 / 0.35 | 0.24 / 0.26 / 0.28 | 0.22 / 0.24 / 0.25 |
| mandelbrot 8000 | 3.38 / 3.39 / 3.34 | 1.67 / 1.70 / 1.65 | 0.88 / 0.90 / 0.86 | 0.49 / 0.50 / 0.49 |
| spectral-norm 4000 | 1.00 / 1.00 / 0.62 | 0.51 / 0.51 / 0.32 | 0.26 / 0.26 / 0.16 | 0.14 / 0.15 / 0.12 |

So on macOS (libomp, already chunked) the pool matches OpenMP or is slightly ahead; the spinning the
build branch measured is Linux's, and its numbers come from the Linux bench CI. Spectral-norm keeps
its 3 G instructions over the same loop written without par with the pool too, so they weren't the
OpenMP region's: they come with the body being a function over a chunk (a noinline worker or not,
restrict or not, the same); not found yet. Tests: the 36 targeted tests with par loops that expect
output, built with `--tsan` (CC=clang) and run 3 times each on 4 threads: all clean; tests/run_mt.sh
under TSan found a race in the pool (the thread count, read plainly while another thread set it
atomically), fixed: 779 and 781 then ran clean 8 times each (754_http_ssrf doesn't build with CC=clang
on this Mac, which then gets no OpenSSL flags: not the pool's). In rt/runtime.c: `vu_par_threads` for
the pool, `vu_par_n`, `vu_par_inside`, `VU_PAR_TOPP`, and the pool (`vu_par_run`, `vu_par_chunks`,
`vu_par_worker`, `vu_par_start`) just before `vu_guard_init`; in rt/tasks.c and rt/ffi.c, `vu_in_par()`
reads `vu_par_inside` for the pool. In c4_stmt.vu only the par branch of s_range; in c5_build.vu the
OpenMP flags only for `VU_PAR_OMP=1` (else `-pthread`).

**Spectral-norm's chunk function, read in LLVM IR.** `-Rpass=loop-vectorize` and its missed and
analysis remarks say the same for the sequential loop and the chunk function: the inner tried loop is
vectorized (width 2, interleaved 4) in both, so countability and runtime alias checks aren't it (the
lists already arrive as separate restrict parameters, not through the array: only the trampoline
reads the array). The vector loop's IR differs in its overflow flags: 107 instructions a pass against
138 (+16 `xor`, +8 `or`, +8 `and`). In the sequential loop `j + i` is `add nuw nsw`, since `i` runs to
a bound LLVM knows is a list's length (`vu_len`: at most 2^56); in the chunk function `i` runs to a
parameter, so `j + i` is checked for signed overflow on every pass. Saying the chunk's range again in
the chunk function (a start that is a literal >= 0 up to a length: `__builtin_unreachable` on the
bounds) takes 13.1 G to 12.7 G instructions; `__builtin_assume`, `vu_len()` on the bounds or on the
loop condition reach no further (LLVM doesn't carry the bound from the parameter to the inner loop's
`i`). The rest (12.7 G against 10.3 G) stays until LLVM sees that range, e.g. if the chunk function
were specialized for the loop's known bounds, or Vu's own range proofs dropped the check on `i + j`
before C. Kept: the bound restated (bench/design/snt, 1 thread: 1.00 s -> 0.94 s; Rust 0.60 s).

**Par loops meeting on the pool (targeted 1028):** a par body calling a function with its own par loop
(it runs on the calling thread, chunk by chunk, as SPEC allows: a par loop's iterations may run in any
order and on any of its threads), four tasks running par loops at once (one gets the pool, the others
run on their own threads), and 2,000 short par loops in a row: the same results as with OpenMP, clean
under TSan five times on 4 threads. The promises in SPEC about tasks and par loops (task operations
refused inside a par loop, 353; par loops inside tasks, 363 and 781; a Memo's computation running par
loops, 769 and 779) pass on the pool, under TSan too.

**Par chunks bounded by the list's length.** For `par for i in 0..xs.len` (a literal start, the end a
list variable's length), the chunk function now clamps its end to `vu_len(xs.len)`, read there: a
value LLVM knows is under 2^56, as the sequential loop's bound was (the clamp itself changes nothing,
since `xs`'s length can't change in a par loop). Spectral-norm's vector loop: 138 -> 127 IR
instructions a pass (sequential: 107), and `bench/design/snt` 4000 (median of 3; before / now / Rust
with scoped threads): 1 thread 1.00 / **0.83** / 0.60 s, 2 threads 0.51 / **0.43** / 0.31, 4 threads
0.26 / **0.22** / 0.16, 8 threads 0.14 / **0.11** / 0.08; 13.1 G -> 11.8 G instructions (sequential
Vu 10.3 G, Rust 7.1 G). What's left of the chunk function's extra checks (the other lanes' `j + i`
still have their signed-overflow flags) and the gap to Rust are the overflow checks on `a(i, j)`'s
arithmetic, for range proofs at the Vu level. par_map and soa_par unchanged. Touches only the par
branch of s_range in c4_stmt.vu.

**The next multiplier, weighed (design round 4).** Four candidates, measured where it was cheap:

- *Compile-time evaluation of pure functions on constant arguments.* Vu functions without
  capabilities, prints or panics are pure, so `let table = crc_table()` could be computed at compile
  time. But the benchmarks and most programs read their inputs, a table built once at startup costs
  microseconds, and Rust's `const fn` covers the table case. Small; not built.
- *Fusing list building with its consumer.* Vu has no comprehensions, and Rust's iterator chains
  already fuse, so this is parity at best (the split loops were the case where Vu materialized and
  Rust didn't, and they're done).
- *Memoizing a pure recursive function the programmer marks.* It changes the algorithm, not the
  constant factor, so it doesn't compare fairly with Rust; and a hand-written HashMap memo in Rust is a
  few lines. Vu's `Memo` already covers the shared case.
- *Escape analysis: short-lived lists on the stack.* Measured first (`bench/design/tmplist`: a list
  of 8 made, filled and read on every pass of a loop): Vu 2.43 G instructions, 0.11 s; Rust with
  `vec![0; 8]` 0.54 G, 0.04 s, the same as Rust with a stack array (0.53 G): LLVM sees through Rust's
  allocator and keeps the vector in registers, but not through Vu's (its free lists). Hoisting the
  list out of the loop by hand gives 0.67 G, so the allocation, the copy-in and the free cost 180
  instructions a pass. Built:

**Lists on the stack.** `var w = [v] * N` or `let w = [a, b, ...]` (N a literal up to 512, elements
literals of Int, Float, Byte or Bool) whose name the rest of its block uses only as `w[i]` (read,
written, `&w[i]`), `w.len`, `for x in w`, `w.sort()`/`w.swap()`/`w.copy_within()`, an argument to a
read-only parameter of a named function, or inside a borrowing closure: nothing can change its length,
move it, keep it or outlive the block, so its elements are a C array on the stack (the list's header
points at them) and it is never freed. Anything else (a push, `&w`, a move into a list or a field, a
return, an own closure, a slice, an assignment of the whole list) keeps the list on the heap as
before. tmplist: 2.43 G, 0.11 s -> **0.49 G, 0.03 s**; Rust `vec!` 0.54 G, 0.04 s; Rust array 0.53 G.
Attack rounds (targeted 1029, 1030): stack lists read and written, `&w[i]`, loops, sort and swap, a
read-only argument, a borrowing closure, a recursion, a list per loop pass, beside each use that
keeps a list on the heap; and a read past the end (the same message): found only my own test's
mistakes. Touches s_let and the block loop in stmts (c4_stmt.vu, not loop code) and the three drop
emitters (`emit_drops_from`, `emit_drops_scope`, run_block), which skip stack lists.

**Stack lists, widened, with a frame budget.** A recursive function with a 512-Int stack list would
have used 4 KB more stack per frame, so a recursion that fit before could overflow, on main's stack or
a task's 8 MB. Now each stack list is at most 1 KB, a function's stack lists together at most 1 KB,
and 256 bytes in a function that calls itself; past that a list stays on the heap. Within that: the
elements may be any plain values (`[n, n, n]`, `[x] * N`, calls, struct constructions; evaluated one
by one in order, not in a C initializer, whose order C leaves open), lists of plain structs
(`[Pt(1, 2)] * 3`, then `ps[i].x = ...`), and N may be an Int const (`const W = 6`). `bench/design/
tmpstruct` (a list of 8 plain structs per pass): 3.29 G instructions, 0.18 s -> **0.67 G, 0.04 s**;
Rust `vec![P {..}; 8]` 0.71 G, 0.04 s. Attack round (targeted 1031): plain values, calls whose order
matters, a const length, struct lists by field and whole, a recursive function whose list is past its
budget (heap) and one within it run 20,000 deep inside a task, a list past 1 KB (heap), a [Str] list
(heap): found only my own arithmetic in the expected line. In c5_build.vu: gen_fn_node sets the
budget, gen_consts records Int consts' values.

**Known closures computed in place, and field ranges.** The codegen agent's inlining of known closures
in tried loops (`lam_inline`: an expression body that captures nothing and can't fail) is now kept,
with two additions. A closure is recorded only when every name in its body is top-level where it's
written: a closure parameter known there (kspec) is no capture, but names something else in another
function (targeted 1036). And the tried sums' term bound (`vrange`) sees through the inlined body,
with `x % lit` bounded by the divisor: `bench/design/hof3` (`sum_by(xs, fn(x) => x % 1000)` and
`x & 255`): 2.83 G instructions, 0.19 s -> **1.73 G, 0.10 s**; Rust 1.73 G, 0.12 s.

Field ranges (`field_ranges`, c5_build.vu): the values an Int field of a struct can hold, from every
`T(...)` in the program, when each argument has a range the source shows (a literal, `x % lit`,
`x & lit`, `x >>> lit`, `x >> lit` of a value >= 0, sums and products of small ranges, lets declared
once). A field gets none when anything else could write it: an assignment, a `&` reference or a
method call through a field of that name in any struct, the constructor used as a value, a generic
struct, `from_json` or extern C code anywhere in the program; every range includes 0. A tried sum
uses them as its term bound (`vstatic`), and the operations of a term whose range is known become
plain C (`vmark`, through a known closure only when the loop calls it once). `bench/design/hof2`'s
`sum_by(items, fn(it) => it.price * it.qty)` now adds `price * qty` with no check at all: 1.867 G ->
**1.482 G** instructions (Rust 1.456 G); wall 0.32 s against Rust's 0.31 s (the other closures,
count_if and best_by, are unchanged). Attack rounds (targeted 1032-1043): closure bodies with swapped
parameters, a parameter used twice, a function hidden by the copy's local, a const; an overflow in an
inlined body (stops, at the closure's line); a remainder of negative and huge dividends, an
accumulator starting near the top (the bound fails; the checked loop runs, and stops when it
overflows); a field written by a method through `var self`, by `xs[i].f +=`, through `&xs[i].f`, and
by `from_json`, each of which must still stop on overflow (a control without the write makes the
multiply plain); named arguments out of order, two types sharing a field name. Found: my first
version of the inlining pasted a closure that named a known parameter of the function it was written
in (`vu_env1` undeclared in 1001 and 1003), now ruled out at record time; and an unbounded argument
for one type's field killed the same-named field of every type (too cautious, fixed: per type). A
panic inside an inlined closure now names the function the loop is in, not "closure". Touches, in
the codegen agent's loop code (c4_stmt.vu): `vaccum` (calls `vmark`) and `vrange` (closures, `%`,
static ranges); call_value inlines where `vmark` marked the call ("@" in plain_idx).
### gcc or clang on Linux, with speed-design's thread pool

Rerun of bench/cflags_sets.py after merging speed-design (par loops on Vu's own pool, no OpenMP), par
programs built as vu build builds them (-pthread) and run at 1, 2 and 4 threads, clang on x86 with
ordered reductions; gcc 13.3 and clang 18.1, median of 5, outputs equal, perf on both runners
(Neoverse-N2 and Xeon 6975P). The geometric mean of clang's time over gcc's: 0.974 on ARM64 over 36
programs, 0.970 on x86-64 over 34. The pool removed clang's par-loop collapse: soa_par at 4 threads
-3.2% (ARM) and -4.7% (x86) against +129% and +683% with OpenMP; spectral-norm and par_map within 3%
either way. clang still loses every recursive allocation program by 40-58% (binary-trees, bt, btp,
llist: its 18.1 doesn't inline the recursion, and the drop twins don't help it) and mandelbrot on x86 at
one thread (+33%); it wins n-body (-25% / -13%), csv (-18% / -22%), hof2 (-36% / -23%), soa2 and soa3
(-35% / -17%), strbuild2 (-29% / -35%), grid (-18% / -49%), rays (-17%). A 3% mean with 40-50%
losses on the allocation benchmarks: gcc stays the default on Linux, on both machines.

### gcc and n-body's length copy (measured, nothing changed)

gcc-14 (macOS ARM64, Vu's n-body C, 50M steps, instructions): 16.57 G, 1.94-1.99 s. Full peeling made
bigger (`--param=max-completely-peeled-insns=2000 --param=max-completely-peel-times=16`, with or
without `-funroll-loops`): 15.72 G but 2.47 s, the same as `#pragma GCC unroll` (-2.1%, 27% slower).
`-fopt-info-loop-all`: gcc peels the j loops whose pass count it knows (3 and 4) but not the i loop
around them ("inner-loop count not invariant"), and SLP vectorizes only pieces ("unsupported grouped
load", "more than one data ref"); main's time loop is "multiple nested loops". The bodies stay in memory
between steps: with the copy called directly (no length test in the loop) the same 16.57 G. Plain C
written by hand (an array of structs on the heap or the stack) does no better with gcc-14: 15.31-15.56 G,
1.70-1.77 s, against clang's 15.16 G before unrolling. So an optimize attribute can't get gcc there:
no setting made it keep the five bodies in registers.

The other way, by hand: the program built by gcc, but the length copy (fn_advance__len) in its own C
file built by clang, linked together: 1.94 -> 1.55 s, 16.57 -> 13.57 G (clang for everything: 1.18 s,
8.61 G; the copy is then called once a step instead of being inlined into main's loop, so the bodies
are loaded and stored once a step). It works, but it needs both compilers and a split build that picks
the C compiler per part; not built.


## Dense {Int: V} maps (branch dense-intmap)

A map with Int, Byte or Bool keys now has two layouts behind the same template API
(`compiler/rt/map_ic.c`, and `map_io.c` for owned values, made from it): the SwissTable it had, and
a dense one where key k's entry is bucket `k - dbase`, so a lookup is a subtraction, a bounds check
and a bit test. It follows `bench/design/repr/NOTES.md` (branch idea-repr-collections), whose
hand-edited C took intmap from 0.451G to 0.145G instructions; that prototype iterated in key order
and kept values only, and this one keeps everything the map promises, so it lands between the two.
No codegen changes: the generated C still calls `vu_mfind`, `vu_mslot`, `vu_ment` and reads
`ents[e].val`; the Int-key map struct gained six fields.

- **When.** A hashed map becomes dense once it holds at least 8 keys and their range is less than
  4 times their count. The check costs a sparse map nothing per insert: a rebuild of the table reads
  every key anyway, 16 of them spread over the order list bound the range from below, and from that
  the insert countdown that already exists (`grow`) stops at the count where density first becomes
  possible; only there are all the keys read (and again no sooner than a quarter more keys later).
- **Leaving.** A dense map grows its range by half again for a key outside it (downward by a multiple
  of 64 buckets, so the bits move by whole words; not below 0 for keys that are all >= 0). The first
  key that would make its range 4 times the most keys it has held turns it back into a hashed map,
  for good: memory stays near what the table would need (16-byte buckets plus 2 bits each, against
  the table's 17 bytes a bucket at 2-4 buckets a key).
- **Order.** `ord` lists buckets in insertion order as before. A removed key leaves its entry there
  and clears its bucket's bit; a key put back gets a new entry, and from the first time that happens
  an index (`idx`, 4 bytes a bucket) says which entry is the live one. The order list is compacted
  in place when half of it is removed entries. Iteration, `to_json` and drops go through `vu_ment`,
  which handles both layouts.
- The dense hit and the common insert (in range, a bucket never used, room in the order list) are
  inline; everything else is one out-of-line call.

Measured on the shared Apple-silicon Mac (median of 7 alternated runs, instructions from
`/usr/bin/time -l`, outputs identical; Rust binaries from bench.py's cache):

| | Vu before | Vu after | Rust FxHash | Rust std (SipHash) |
|---|---|---|---|---|
| intmap 2000000, instructions | 0.450G | 0.299G | 0.348G | 0.922G |
| wall | 104.2 ms | 66.9 ms | 101.1 ms | 245.2 ms |
| max RSS | 55.2 MB | 44.4 MB | 69.8 MB | 69.9 MB |

So intmap goes from 1.29x FxHash's instructions to 0.86x, and from about FxHash's wall time to 0.66x
of it. With the threshold at 8 instead of 4 (`VU_CDEFS=VU_DSPARSE=8`) intmap converts sooner:
0.262G, 53 ms, 33 MB; not taken, because keys spread 1 in 8 could then use about twice the
memory of the table. Every other bench/lib program (wordfreq, knucleotide, revcomp, lines, sort,
strings, numfmt, json, fasta, textops) and all of bench/mem are unchanged (none has an Int-key map;
wordfreq's C is identical, and one run showed 3.60G against 4.13G, which a rerun of the same two
binaries put back at 4.13G for both). Two microbenchmarks: 2M sequential inserts 0.437G, 90 ms,
149 MB -> 0.193G, 16 ms, 35 MB; 1M random 40-bit keys (never dense) plus 2M lookups 0.339G ->
0.335G. In instructions retired, page faults count: on this machine about 1 instruction a byte of
memory first touched, which is part of why the dense layout's smaller footprint shows there.

The rounds, honestly:
- Measurement 1: the first version (every dense operation through the out-of-line hash functions)
  made intmap 0.389G, 72 MB: the dense lookups paid a call each, and growth put half its range of
  slack below key 0 for random keys starting at 1. Inlining the dense fast paths and anchoring the
  range at 0 for keys near it: 0.29G, 41 MB.
- Measurement 2: tracking each hashed insert's min and max cost a sparse map 24% (the random-key
  microbenchmark, 0.339G -> 0.420G), then 3% after the obvious trims; folding the check into
  the `grow` countdown and sampling the range at rebuilds made it 0.335G.
- Attacks (`tests/targeted/1044`-`1050`, expected values from Python dict models, all under
  `tests/try.sh`'s sanitizers, the tasks one also under ThreadSanitizer): negative keys and
  downward growth past 0; 1 << 62 after the map went dense; i << 32 keys (the flood check); dense
  ranges at the largest and smallest Int and spanning both; remove everything then reinsert in
  reverse, one key out and back in 5000 times; owned values replaced, removed, changed in place and
  carried through the switch back; dense maps changed in another task; Byte and Bool keys; the order
  index in place while the range grows both ways; and a fuzzer over six key shapes, 72 runs against
  the model plus 450 more built with other thresholds (`VU_DSPARSE` 2, 4, 64, `VU_DMIN` 1, 2).
  Found nothing wrong. `tests/memory/int_map_sparse.vu` checks a sliding window of keys, a dense
  map given far keys, and keys 64 apart stay near a hash table's memory (it reads /proc, so it
  means something only on Linux; on the Mac the whole program peaks at 32 MB).
- Not done: values-only buckets (8 bytes instead of 16) would need codegen to stop reading
  `ents[e].val` and `&e->key`; value ranges (the field-range work) could start a map dense and drop
  the bounds checks where every key is proven in range; and a loop over a map that isn't resized in
  it could test "is dense" once. Wall times move 10-20% with the machine's load; the instruction
  counts are the steady numbers.

## std/re: the inner literal (branch re-inner-literal)

The probe on `idea-stage-regex` (`attic/idea-stage-regex/NOTES.md` there) found `\w+@\w+\.com` costing
std/re about 67 instructions a byte: no text its matches start with, and a first character (`\w`)
that is most of the text, so the forward DFA read nearly every byte. Hand-written C that looks for the
`@` first was about 100 times cheaper above the process floor. Now `re.compile` does that for any
pattern, at runtime (no compiler change), as Rust's regex does ("reverse inner"):

- **The literal**: the pattern's top-level sequence (groups opened up) is searched for runs of
  literal characters after something, whose first byte is ASCII and accepted by nothing before it
  (`@` after `\w+`, ` ms` after `[0-9]+`, `\n` after `[a-z]+`). Of those, the one whose rarest byte
  (by the runtime's `vu_byte_rank`, which its memmem searches by) is rarest, then the longest.
  Literals inside `|` or a repeat, patterns that already start with a literal (they use `lead` and
  memmem as before), and patterns the VM runs (empty loops, too-big DFAs) don't use it. std/re has
  no case-insensitive flags, so there's nothing to handle there.
- **The search**: memmem finds the literal at q; the reversed DFA of the part before it runs
  backwards from q (never before where the search began) to the leftmost place it can start; the
  forward DFA runs from there, and stops where nothing is in progress any more past q, the search
  then going on from that place. Because the part before can't contain the literal's first byte, a
  match starting at or before q has its literal at q, so no match is missed or found early (the
  argument is in `std/re.vu`). A match contains the literal, so it's never empty, and Python's
  empty-match rules can't come up. When the literal keeps turning up within 16 bytes of where the
  last try stopped (three times running: a space in ordinary text), the forward DFA goes on alone,
  so a common literal costs no more than before.

Measured on the probe's 4 MB of log text (`gen.py`, seed 7), macOS arm64, a loaded machine (other
sessions running): instructions retired (`/usr/bin/time -l`, one run; the Vu floor, reading the file
and printing its length, is 18.2-21.3M across runs, the C floor 14.0-14.4M), and wall time (best of
10, whole process). All three engines give the same count and total length on every pattern. Python
3.12 `re.ASCII`, wall in-process (finditer only, best of 5) to leave out its 20 ms start-up.

| pattern | matches | before | after | wall before / after | hand-written C | Python finditer |
|---|---|---|---|---|---|---|
| `\w+@\w+\.com` | 3620 | 283.0M | 31.1M | 23.5 / 4.6 ms | 16.3M, 3.8 ms | 95 ms |
| `ERROR [a-z]+` (leads with a literal) | 3620 | 28.2M | 28.1M | 4.6 / 4.8 ms | 38.1M, 6.2 ms | 2.3 ms |
| `[0-9]+ ms` | 18416 | 93.6M | 55.8M | 8.8 / 8.8 ms | 57.9M, 11.0 ms | 45 ms |
| `(\w+)@(\w+)\.com` | 3620 | 306.7M | 55.3M | 24.8 / 6.5 ms | | |
| `[a-z]+ failed` | 3620 | 257.4M | 32.1M | 19.3 / 5.3 ms | | |
| `\b[a-z]+\d+@` | 3620 | 285.8M | 27.7M | 23.5 / 4.7 ms | | |
| `[a-z]+\n` | 73645 | 311.1M | 127.4M | 25.8 / 12.2 ms | | |
| `\d+ ms$` (no match) | 0 | 82.4M | 46.0M | 8.1 / 8.5 ms | | |
| no literal: `[a-z]+[0-9]+` | 3620 | 264.0M | 252.5M | 22.3 / 22.6 ms | | 157 ms |
| `\w+` | 673962 | 688.9M | 676.0M | 47.3 / 48.1 ms | | |
| `[0-9]{3,}` | 38681 | 100.6M | 100.0M | 9.4 / 9.3 ms | | |
| `\b\w{10}\b` | 0 | 278.8M | 266.7M | 23.3 / 24.2 ms | | |
| `[a-z]+y\b` (y is in `[a-z]`) | 0 | 261.1M | 250.2M | 22.7 / 21.9 ms | | |
| a space as the literal: `[a-z]+ [a-z]+[0-9]` | 3620 | 256.5M | 247.5M | 19.5 / 20.0 ms | | |
| `[a-z]+ [0-9]` | 18416 | 265.9M | 265.9M | 20.1 / 21.1 ms | | |
| `\w+ \w+ \w+ \w+ \w+ \w+X` | 0 | 269.6M | 257.5M | 20.6 / 20.7 ms | | |

- `\w+@\w+\.com`: 265M above the Vu floor before, 13M after (the C: 2.2M above its floor). What's
  left is per candidate: the three DFA runs over each address and the Match. `[0-9]+ ms` gains less:
  finding ` ms` is itself 12M (memmem looks for its rarest byte, `m`, which is in many words, and
  then hands over to the C library's memmem), and 18416 matches cost about 1,400 instructions each.
- Before the fallback for common literals, the space patterns were 8-11% worse (`[a-z]+ [0-9]`
  266M -> 295M): each candidate's part was read twice, and skipping to the next space skips nothing.
- The patterns with no literal are 1-4% fewer instructions after; nothing on their path changed but
  one test a loop (`stop`), so that is probably noise or layout, not a gain. Their wall times are
  within the noise. Compiling a pattern costs one more small DFA: `re.compile` on an empty text,
  14.2M -> 14.3M for `(\w+)@(\w+)\.com`.

Tests: `tests/run_re_inner.py` (in `run_re_inner.sh`, added to the gate) generates patterns as a
part before the literal (mostly of pieces that can't match its first character), the literal (one
character, several, overlapping ones like `aa` and `@a@`, a non-ASCII one, `\n`) and a part after it
(sometimes the literal again, `$`, `\Z`, `\b`), with `^`, `\A`, `\b`, groups, `|` and repeats around
it, and texts full of the literal's characters with it inserted at the very start and end; and six
long texts with thousands of candidates. It compares search, match, fullmatch, every finditer span,
findall, sub and split with Python, checks that the literal is in every match Python finds, and
fails if fewer than half the patterns used it (about 53% do). `run_re.sh` passes unchanged (3102 of
3102). Targeted: 1044 (overlapping candidates, the literal repeated and at the text's ends),
1045 (anchors), 1046 (patterns that must not use it), 1047 (text that isn't UTF-8, against the
same pattern written with `@{1}`, which doesn't use it), 1048 (common literals and the fallback).

The attack rounds:

1. The generator at 3006 cases, then six seeds at 6006: all agreed with Python. To see that the test
   can fail, three mutations: accepting a literal whose first byte the part before it can match
   (3 failures, `\W@@` on `@@@`), going on from q + the literal's length instead of q + 1 (7, `\w*?é*?\b m`),
   and stopping at q instead of past it (hangs: with a part that can match nothing, the search would
   stay at q). Found nothing in the code itself.
2. Common literals: the space patterns above were slower (the finding; fixed by the fallback). The
   targeted tests found nothing in the code; two of my own expectations were wrong (`\w+\b@` may use
   the literal: `\b` is part of what comes before it; and `{1}` in a Vu string is interpolation).
3. After the fallback: `run_re.sh`, `run_re_inner.sh` (optimized and under the sanitizers) and three
   more seeds at 5006, `tests/try.sh` on the benchmark (sanitizers clean, no C warnings), the
   targeted tests (sanitizers clean): nothing.

Not done: the inner literal for patterns the VM runs, for literals inside `|` (every branch would
need the same structure around it) or for a part before it that can contain its first byte (`.*@x`:
Rust has a quadratic guard for that; here it's simply not used). Not measured on Linux.
## Round 39 (prototype): adaptive memoization (branch adaptive-memo)

`vu build FILE --memo-train "ARGS"` (repeatable; `--memo-use`/`--memo-save PROFILE`, `--memo-force f,g`
for tests): pure functions whose calls repeat, cached, decided at build time. Requirement: a
function that isn't cached costs nothing, so it has exactly the C it had.

How: a training build (`--memo-instrument`, made by the compiler running itself) wraps every
candidate with counters: calls, the hits a 16,384-entry 4-way CLOCK cache would have had, the
inclusive time of the calls that would have hit (less the instrumentation inside them and the
clock's own cost), the time hashing the key took, the key's bytes, and a 1-in-16 sample of distinct
keys. The runs append a line per function to a profile. A function is cached when the would-be hits'
time beats twice the cost (every call's lookup + 2 ns for the lost inlining, every miss's store) and
the net is over 1 ms. A cached `fn_f` becomes `fn_f__mb` (the same text) behind a frameless wrapper
`fn_f` (off, a key too big, or deep in the stack: a tail call to the body) and `vu_amw_f` (the
cache): per thread (`VU_TL`, a static on one thread), keys compared in full, Str and list keys
copied, entries 64-16,384 (twice the distinct keys seen), and an off switch: a window of lookups
(at least 4,096) under the break-even hit rate turns it off for every thread and frees this one's.
Candidates (`memo_why`): pure by `vu check --pure` (taking pure-but-may-abort: a panic never
returns), followed through the C (each call's resolved callee: `fn_`, `fnb_`, `__vf`, `__len`,
`__ncN` copies), no lambdas, function values, vtables, par loops or effectful runtime calls in the C;
`Int`/`Float`/`Bool`/`Byte`/`Str`/`[Int]`/`[Float]`/`[Byte]` parameters (not `var`/`own`), a scalar or
`Str` result, no `throws`. Split builds are off for memo builds.

Measured (macOS ARM64, shared machine, median of 5, instructions from `/usr/bin/time -l`):

| bench/memo/run.sh | Vu | Vu --memo-train | Rust | Rust, hand HashMap memo |
|---|---|---|---|---|
| 1: edit distance, 4,000 word pairs, `ed(a, b, i, j)` | 0.71 s, 13.27 G | 0.04 s, 0.51 G | 0.69 s, 13.30 G | 0.02 s, 0.17 G |
| 2: word-break parser, 26 | 1.07 s, 17.02 G | 0.00 s, 0.013 G | 0.97 s, 9.75 G | 0.00 s, 0.014 G |
| 3: partitions p(90, 90) | 1.66 s, 20.31 G | 0.00 s, 0.014 G | 1.82 s, 21.83 G | 0.00 s, 0.018 G |
| 4: a cheap leaf that never repeats | 0.84 s, 4.025 G | 0.83 s, 4.024 G (not cached) | 0.83 s, 9.03 G | 0.83 s |

Trained on smaller inputs (1 300, 2 18, 3 50, 4 5). The hand memo keys on (i, j) and clears per pair;
the automatic one keys on (a, b, i, j), hashing and comparing both words, hence 3x its instructions
on kernel 1. Kernels 2 and 3 are exponential without a memo, so the win is asymptotic, not a
constant factor.

- **vtsc** (`ts/vtsc.vu`): 354 of 2,606 functions are pure; 1,842 take `types__C` (it holds a
  `Shared`), which is where the checker's hot code is. 174 candidates were instrumented; trained on
  the 815 vtests (815 ok with the training build), 85 were called; none was cached. The best,
  `ast.name_hash`, would have saved about 21 ms net over all 815 runs (a hit saves 57 ns, a lookup
  costs 28), under the 2x margin. On a larger program (every vtests case's .ts files, 584 folders,
  checked as one program) the candidates' inclusive time totals about 30 ms (`bind.scope_kind` 7.8
  ms); nothing cached. So the memo build of vtsc is byte-identical C to the plain one; caching
  anything that matters there needs the checker's state out of `var c` and `Shared`, which is out of
  scope.
- **The compiler checking itself** (`vuc check vuc.vu`): the first cost model cached
  `is_name_char` (a Byte -> Bool leaf), measured as saving 31 ns a hit; the memo build then ran
  3.03-3.06 G instructions against 3.01 G (+0.5-1.4%, a loss): the training's clock reads were
  counted as the leaf's cost, and the lost inlining wasn't counted. With the clock's own cost
  subtracted and 2 ns a call for the wrapper, it isn't cached (net 4.9 ms, under the margin), and
  nothing else is: the memo build's C is the plain one's, which is main's.
- **Zero overhead**: the C of 30 programs (examples/, bench/design/, bench/memo/), of vtsc.vu and of
  vuc.vu is byte-identical between main's compiler and this branch's (without the options, and with
  an empty profile). With functions cached, `tests/memo_ccheck.py` checks that every other function's
  C is unchanged (bench/memo: only ed, wb and part differ; mixer is identical, 4.024 G vs 4.025 G).
- **Stack**: a cached function's frame keeps its key over the call (64 bytes against 16 for
  `depth(n) = 1 + depth(n - 1)`), which first halved the depth that fit (10M against 16.76M on main's
  256 MB). Now past the first 64th of the stack the frameless wrapper tail-calls the body: 16.5M
  fits, 16.7M doesn't (plain: 16.76M), the 1/64 bound.

Tests (`tests/run_memo.sh`, `tests/memo/*.vu`, in CI's core job and the gate): each program is built
plain, with the options, with them under ASan/UBSan (LeakSanitizer on Linux), and (`# tsan: yes`)
under TSan; stdout, stderr and exit status must be the plain build's, the cached set must be the
expected one, and the C must pass memo_ccheck. 20 tests: recursion, 3 MB and 300 KB Str keys
differing in the last byte, eviction in a 16-entry cache with Str keys and results, the off switch,
Str results and views, 8 tasks and par loops on one cached function (TSan), Float keys by bits
(0.0/-0.0/NaN), list keys changed between calls, impure functions asked for (print, var, Fs, function
values, lists, throws: nothing cached, the C identical), panics, the cost model choosing, a user
`fn push` called as a method, 8 mixed arguments and zero, interface calls, deep recursion on main
and in a task, mutual recursion and sort keys, a 2 MB Str result, training under tasks, eprint/write.

Attack rounds: (1) `vu check --pure` skipped a free function called with method syntax when its
name was a built-in method's (`l.push(x)` with a printing `fn push`): fixed by counting it, which then
made `xs.push(x)` look impure; the memo's purity now follows calls through the C (exact callees)
and keeps the name-matching only for interface functions. (2) The training build hashed a 2 MB Str
key on every call of vtsc's scanner (`scan.blanks_end(src, i)`): a vtest ran for minutes; keys over
64 KB aren't hashed in training (counted as misses at 4 bytes/ns). (3) Interface functions called
as `say(x, n)` (not `x.say(n)`) weren't followed at all, by either analysis: a function calling a
printing implementation through an interface value was cached and the print lost (15_iface);
fixed, and vtable calls in the C (`->vt)`, `&vt_`) are refused too. (4) The depth halving above.
(5) The cost model's leaf mistake above. (6) A last round (eprint on a returning path in a "may
abort" function; stderr now compared) found nothing.

Not done / caveats: generic instances and interface impls aren't candidates; the training's cost of
tiny functions is still inflated (29 ns measured for a ~1 ns leaf), only the margin keeps them out;
training numbers are wall time on a shared machine; a forked child's profile would count the parent's
calls before the fork too (exit, not _exit); a recursion within 1/64 of the stack limit can overflow
where it didn't; `--memo-train` doesn't combine with `--lib` or `--wasm`; Linux and TSan results are
from CI, not run here.

**Later** (merging with main): `tests/memo/19_train_threads` was flaky (part cached in some
training runs and not in others, the same program: "a hit saves" 270 ns or 10-25 ns). Three causes,
each found by repeating the training build 6-10 times: (a) the simulated cache was shared by the
training's threads, so what hit depended on how the tasks interleaved; it's now one per thread, as
the real caches are; (b) the clock's cost was the mean of one batch of reads, inflated when the
thread was descheduled; now the least of 50 batches; (c) the main one: each call's own inclusive
time, a few ns for `part`, less an estimate of the instrumentation inside it, was clamped at 0, and
the estimate's error (about the clock's cost, which differs between the efficiency and performance
cores the calibration may run on) is the size of the call. Now a would-be hit's saving is the calls
it made (counted exactly) times the function's average cost per call (its calls' summed inclusive
time over the calls they made, unclamped). That still varied for `part` itself (a hit saves 0 to 240
ns in ten trainings): calls this small can't be timed this way, and the cost model doesn't catch it.
The two training tests (11, 19) now give `part` about 100 ns of work a call; trained 8 times each,
it was cached every time (a hit saves 1,610-3,433 ns). bench/memo's decisions are unchanged (ed,
wb, part cached; mixer not).


## Str-key maps: the flood check no longer fires on random keys (branch repr-str-maps)

The plan was to choose a Str-key map's form from its use (cached hashes, a small-map form, frozen
maps, interned keys). Profiling first said those wouldn't pay where they were aimed, and found
something else.

- **Profile.** Built with every Str-key map function and the hashes out of line (a CC wrapper adding
  `noinline`, so the shares are a little high) and sampled with Instruments' Time Profiler. Share
  of the samples in Str-key map code (hashing, probing and key compares, inserts and growth):
  vlint `--threads 1` on the 7,794-file corpus 0.4% (open() is 35%); vgolint `run --no-cache`
  0.6% (x/text) and 1.3% (x/tools); vtsc over the 25 largest ts/vtests cases 0.4% (its symbol
  tables are its own hash tables, not Vu maps); wordfreq 25%; knucleotide 79%, of which 22% was
  `vu_siphash`. The tools look identifiers up in their own structures, so cached hashes, interning
  or frozen forms of `{Str: V}` couldn't win them more than about 1%. (The small-map form exists:
  maps of up to 8 keys are scanned without hashing.)
- **The SipHash in knucleotide.** A Str-key map switches to SipHash for good when an insert probes
  past `VU_MPROBE` (96) slots, a defence against keys chosen to collide under the fast keyed mix.
  The comment said random keys essentially never get there; they do, because linear probing's
  longest probe grows with the load (up to 3/4 here) and with the map. A C model of the index
  (scratch `probe.c`: the same hash and growth rule) put the longest probe for random 12-byte keys at
  84 to 151 slots in 44,000-key maps (3 of 5 seeds past 96) and 161 to 274 in 1M- to 16M-key maps,
  random ACGT k-mers the same; but at most half full the longest was 41 to 57 in every run of 3M to
  16M keys. So every big map paid SipHash on every later lookup, and whether it did was decided by
  the per-run key: wordfreq (43,367 words) switched in 10 of 15 runs measured (3.60G or 4.13G
  instructions by run: the bimodal wordfreq noted under the dense Int-key maps above), and both of
  knucleotide's big maps switched every time.
- **The rule now.** An insert switches the map to SipHash when it probes past `VU_MPROBE` (96) slots
  while the index is at most half full (counting removed entries, which keep their slots), or past
  `VU_MPROBE_FULL` (1024) at any load. Keys that collide still trip it: a run of them longer than
  96 is caught by the first insert after the index next grows (which leaves it at most half full),
  and until then a probe is at most 1024 slots of 4 bytes. Nothing else changed: same layout, same
  hash, same order.

Measured on the shared Apple-silicon Mac (median of alternated runs, instructions from
`/usr/bin/time -l`, outputs identical):

| | before | after | Rust std | Rust FxHash |
|---|---|---|---|---|
| knucleotide, instructions (9 runs) | 13.18G | 11.72G (-11.1%) | 20.91G | 16.67G |
| wall | 3060 ms | 2296 ms (-25%) | 3445 ms | 4211 ms |
| wordfreq, instructions by run (15 runs) | 3.60G or 4.13G | 3.60G every run | 7.95G | 7.00G |
| wall (11 runs) | 380 ms | 348 ms (-8.5%) | 690 ms | 588 ms |
| 1M identifier keys, 2M lookups (scratch bigmap.vu) | 1.80G, 229 ms | 1.57G, 190 ms | | |

lines, textops and json (the other bench/lib programs with Str-key maps), vlint, vgolint (x/text,
x/tools) and vtsc: within 0.3% in instructions, outputs identical; `ts/vtest.sh` 815 of 815.
knucleotide's peak memory is the same (1.26 to 1.28 GB; SipHash or not, the table is the same).

The rounds, honestly:
- Attacks (`tests/targeted/1056`, `1057`, expected values from Python dict models): 150,000 inserts
  and updates over 90,000 keys, removes, re-adds at the end of the order, churn that leaves the
  index mostly removed entries, keys of 0, 1, 16, 17, 256 and 257 bytes and with NUL bytes, owned
  list values through every regrowth; big maps built and changed in a task and sent back, a 100,000-key
  map read by a par loop on every thread, 30,000 keys to JSON and back in order, and a map read
  200,000 times and then changed again. Both under `tests/try.sh`'s sanitizers, then rebuilt under
  ASan and UBSan with the switch forced (`VU_CDEFS`: `VU_MPROBE=0`; `VU_MPROBE=0 VU_MPROBE_FULL=0`;
  `VU_MPROBE=1 VU_MPROBE_FULL=3`) and never taken, with 104, 117, 127, 162-164, 80 and 841's map
  churn: the same output every way. All 969 targeted tests pass (`run_quick.sh ""`). Found nothing.
- Not done: keys of up to 16 or 24 bytes kept in the entry would save knucleotide's third cache miss
  a lookup (index, entry, key bytes); vu_str getting inline small strings (branch repr-small-str)
  would do that by itself, so it was left. Shared maps (`rt/smap.c`) still hash Str keys with SipHash
  always. Not measured on Linux; the full gate wasn't run here (CI was).


## Dense maps: values only while keys come in order (branch repr-dense-values)

A dense `{Int: V}` map (the section above) whose keys have all been added in increasing order now
keeps only its values: key order is then insertion order, so the keys (bucket number + `dbase`)
and the order list can go. That is the common case of ids handed out in order and
`for i in 0..n: m[i] = ...`. It's a third layout in `compiler/rt/map_ic.c` and `map_io.c` (dmode 3):

- **When.** The hashed map turns dense as before (`vu_mtodense`); if the live keys along its order
  list increase and the key being added comes after them, it becomes values-only instead: `ents`
  holds just the values, `ord` is freed, only the first bit word of each pair is kept. `nents` is one
  past the last bucket that may hold a key; a new key at or past it keeps the order (inline, as the
  dense layout's fresh insert is).
- **Leaving.** A key before one the map holds (found by looking at the buckets between it and
  `nents`, at most 1024 of them; further counts as "holds one"), or below `dbase`, rebuilds the keys
  and the order list from the buckets in order (`vu_mvtoord`) and the map is the ordinary dense one
  from then on. Removing the largest key lowers `nents`, so a stack (pop the top, push again) and a
  queue (retire the oldest, append) stay values-only. Too sparse still means hashed for good.
- **Lazy bookkeeping.** An in-order insert doesn't update the most-keys-held and largest-key fields
  the sparsity rule reads; `vu_mvsync` recomputes them from `live` and `nents` before anything that
  needs them or could lose them (growth, a remove, leaving the layout).
- **Both dense layouts on one path.** The first version tested `dmode == 1` and then `dmode == 3`
  on every lookup and insert, and intmap (which stays in the keyed dense layout: random keys) went
  from 0.296G to 0.317G instructions. Now both keep the place of bucket 0's value and the bucket
  stride (`dval`, `dstep`, two new struct fields), so a lookup is one `dmode & 1` test and the same
  arithmetic in either; intmap back to 0.291G.
- **Codegen.** Three small changes so generated C no longer reads `ents[e].val` or `&e->key` itself:
  `if k in m:` with `m[k]` inside, and `.get(k, "")` for Str values, use `vu_mfindv` (the value's
  place or NULL; every map template has it); a `for` loop over an Int, Byte or Bool keyed map calls
  `vu_mentkv`, which copies the key out (computed from the bucket in the values-only layout) and
  returns the value's place. Str-keyed loops are unchanged.

Measured on the shared Apple-silicon Mac, median of 9 alternated runs, instructions from
`/usr/bin/time -l`, outputs identical; `bench/lib/idmap` (new, with a Rust twin: 2M ids added in
order, 2M random lookups, 1M updates, the oldest 0.5M retired, 1M more appended, a total):

| | Vu before | Vu after | Rust FxHash | Rust std |
|---|---|---|---|---|
| idmap 2000000, instructions | 0.442G | 0.356G | 0.567G | 1.180G |
| wall | 42.8 ms | 31.3 ms | 86.8 ms | 221.9 ms |
| max RSS | 71.0 MB | 26.7 MB | 137.9 MB | 137.9 MB |
| intmap 2000000, instructions | 0.293G | 0.291G | 0.342G | 0.913G |
| wall | 61.0 ms | 61.4 ms | 94.2 ms | 224.5 ms |

By phase (programs cut after each, instructions): the 2M in-order inserts 0.155G -> 0.097G (77 ->
48 a key), the updates 0.039G -> 0.032G; lookups and the final loop are unchanged (the loop does a
bit test a bucket either way). The prototype's 0.145G on intmap isn't reachable this way: intmap's
keys are random, so it stays in the keyed layout. The rest of bench/lib and all of bench/mem: C
identical except wordfreq, knucleotide, lines and textops (Str-keyed `if k in m` now through
`vu_mfindv`), whose instructions are unchanged within 0.3% (wordfreq's median is bimodal, 3.60G or
4.13G, for both binaries alike, as noted above).

The rounds, honestly:
- Measurement 1: the two-test dispatch cost intmap 7% (above); fixed by the shared value pointer.
- Measurement 2: the in-order insert was 57 instructions with all of the dense layout's bookkeeping;
  moving the largest-key and most-held updates out of it (`vu_mvsync`) made it 48.
- Attacks (`tests/targeted/1056`-`1061`, expected values from Python models, all under `tests/try.sh`'s
  sanitizers and in `run_quick.sh`'s pool mode; the tasks one also under ThreadSanitizer): an
  out-of-order key at each of the first 300 inserts in eight ways (between keys, under the lowest,
  below 0, just under the largest, far away, just after the largest, the largest removed and put
  back, a middle one removed and put back); a stack, a queue, the top k removed upward and the lowest
  put back with k across the 1024-bucket look-ahead, everything removed and refilled both ways; a
  fuzzer over six id shapes; records from `from_json` keyed by id and written back with `to_json` in
  map order; Str, list and struct values replaced, removed, changed in place and carried through
  both switches, and Byte, Bool, Float and small-struct values; maps changed in another task and
  built in `par` iterations. Counting the layout's events in instrumented builds showed each attack
  reaching the paths it was written for (made, grown, left for keys, left for a table, a look-ahead
  that kept and one that ended the layout, the top removed). Every dense-map test (1044-1050 and the
  new ones) also passed built with `VU_DSPARSE` 1, 2, 64 and `VU_DMIN` 1, 2. Found nothing wrong.
  `tests/memory/int_map_values.vu` checks 1M in-order ids stay near 8 MB resident (it reads /proc,
  so it means something only on Linux: not run there by me).
- Not done: a map could start values-only from its first key instead of at 8; a loop over a
  values-only map still tests `dmode` and a bit for each bucket rather than skipping empty words.
  Not measured on Linux.

## Round 39b: `vu check --pure` and read-only `Shared` values (branch pure-readonly-shared)

The rule: a `Shared[T]` is a read-only, deterministic handle when T holds no handle of its own. Its
`.value` can't be changed (assignments, `push`, `&`, `var` bindings and moves out of it are compile
errors), and `.unique`, the only way to write it, stops the program while another handle exists, so a
reader holding a handle sees the same value throughout. So `vu check --pure` no longer counts `Shared`
as a handle by itself (`pure_bad_type` looks inside it), and judges the rest:

- `.unique` anywhere in a function makes it impure ("writes a Shared value"), also through a `var`
  parameter or an own handle: whether it stops the program depends on which handles other tasks still
  hold, which is timing. (Matched by the field's name: a struct's own field called `unique` counts too,
  which is conservative.) A non-`var` parameter's `.unique` is already a compile error.
- A `Shared` of something holding a handle stays impure: `Shared[SharedMap[..]]` (added to through
  `.value`, and its reads race the adds), `Shared[Chan[..]]`, `Shared[Memo[..]]`, a shared closure
  (called through `.value`), and the same a struct level down (`Shared[Leaf]`, Leaf holding a
  SharedMap).
- `var` parameters are unchanged: a function writing the state through `var c` is "deterministic but
  writes a var parameter", not pure, and isn't a memo candidate.
- Found on the way: a function value inside a list, map or optional (`fs: [fn(Int) -> Int]`, called as
  `m.fs[0](x)`) wasn't seen as a function value at all, so the function calling it was pure. Now any
  type text with a function type inside counts as a handle.
- The memo's C check also refuses `VU_SHUNIQ` (the C of `.unique`).

Counts (`vu check --pure`, functions outside std):

| program | pure before | pure after | var before | var after |
|---|---|---|---|---|
| ts/vlint.vu | 2,312 of 6,219 | 2,396 | 1,456 | 1,697 |
| ts/vtsc.vu | 354 of 2,606 | 354 | 269 | 269 |
| compiler/vuc.vu | 416 of 866 | 417 of 867 (pure_close, new) | 379 | 379 |

The 1,842 functions taking `types__C` (vlint and vtsc) are all still impure: the checker state holds
`ffi: Ffi`, `SharedMap`s and C tables (`Tab`, `Lst`, ... from ctab.h), and `pure_why` reported only the
first thing it held, the `Shared`. Its report now says "takes types__C (holds Ffi)". A probe build
that also ignored Ffi and SharedMap (not committed) made 557 of vtsc's functions pure, not 1,842+354:
252 call C directly (172 of them `types.ct*`: `sty` is `ct4_acq` on a column other workers publish
into, so the same call can give -1 now and a type later), and 1,283 call those, or `bind.touch` (`var
c`, which `chk.check_expr` and `rel.assignable` reach), or `types.name_id`, which interns names into
the tree through `c.t.unique`. vlint's gains are `rc_env__Env`, `rc_imae__St` and `rc_shapes`
functions (they hold `Shared[Base]` and `Shared[[Int]]`); most of them take `var` state.

What the memo caches: unchanged, by construction. Candidates take only plain values, so a function
taking a `Shared` (or `types__C`) is never one, and a candidate can reach a `Shared` only by making
one (`share()`, a field default), which isn't pure. Measured: the instrumented builds have the same
candidates as before (vtsc 173, vlint 635, the same names). vtsc trained on the 815 vtests (815 ok with
the training build): 85 called, none cached (`ast.name_hash` the best at a net 22.7 ms over all 815
runs, under the 2x margin), the memo build's C byte-identical to the plain one, 815/815 vtests. vlint
trained on stage_vlint/corp (7,794 files, `--threads 1`, a fresh XDG_CACHE_HOME): 92 called, one cached,
`lout.compact` (52,314 calls, 98.7% would hit, net 2.6 ms predicted), which was a candidate before
this change too. Its effect (macOS ARM64, `/usr/bin/time -l`, 10 runs each, alternating, fresh
cache each run): plain 5.218-5.235 G instructions, median 5.226 G; with the cache 5.196-5.211 G (one
run 5.103 G), median 5.203 G: -0.45%; 0.43 s wall either way; output identical every run.

Tests: `tests/run_pure.sh` (new; in CI's core job with run_memo.sh, and the gate): `tests/pure/*.vu`
mark functions `# pure:`, `# var:` or `# impure:`; 01_shared (a read-only Shared in a struct, as a
parameter, an own handle, a list of them; `.unique` through var and own; a caller of a writer; a
reader taking var; SharedMap, Chan and closure inside a Shared; a list of function values), 02 (a
Shared in a Shared, in a map and an optional, a handle a struct level down, Ffi next to a Shared, a
Memo in a Shared, `.unique` on a local). Both fail on the compiler before this change.
run_memo.sh 20/20; all 955 targeted tests (`run_quick.sh ""`) passed but 327_net_send_order, whose
pool-mode run once got "Invalid argument" from connect under load and passed alone.

Not done: `share()` is still impure (deterministic, but a candidate making one would show `vu_sh*` in
its C anyway); making vtsc's checker state cacheable needs its reads to stop going through tables that
are written while checking, which this doesn't attempt.

## Round 39c (prototype): unordered sums (branch idea-unordered)

`unordered for i in a..b: s += e` lets a loop's Float (and Int) sums be split: 8 partial sums, pass t
into partial t mod 8, combined in a fixed tree, the last n mod 8 passes added in order. The passes
still run in order, so everything but the sums is as in a `for` loop, and the order is part of the
language (not the target's vector width), so the result is the same on every run and machine; it may
differ from the plain loop's in the last bits, within gamma(n/8 + 11) * sum |x|. Rust can't do this
without changing the program: `iter().sum()` keeps the order and stable Rust has no fast-math. The
rule is in SPEC.md ("Unordered sums"); why it's shaped this way, and what's designed but not built
(`*=`/`min`/`max`, `for x in xs`, threads), in docs/unordered.md.

The parser rewrites the loop into ordinary Vu (`unordered_loop`, c1_front.vu): partials, a `by 8` loop
whose body is 8 scoped copies of the body (counter `t + k`, sums renamed), the tree, the tail loop. One
change below it: in the lane copies, range proofs no longer compute exact Int expressions as doubles
(`g.unord_lanes`): clang runs the 8 lanes as scalars side by side, where the double form's extra Float
operations cost more than 64-bit integer multiplies (spectral-norm 0.80 -> 0.53 s).

Measured (Apple M1 Max, `bench/design/unordered/run.sh`: median of 5, instructions retired from
`/usr/bin/time -l`, machine load 4-6 from other sessions; C is clang -O3 -mcpu=native -ffp-contract=off,
Rust -C opt-level=3 -C target-cpu=native -C codegen-units=1). The first table times the kernels only:

| | Rust | C, in order | C, 8 accumulators | Vu `for` | Vu `unordered for` | vs Rust |
|---|---|---|---|---|---|---|
| sum, 100K Floats x 2000 | 0.197 s | 0.197 | 0.025 | 0.197 | 0.025 | 7.9x |
| dot, 100K x 2000 | 0.198 | 0.196 | 0.040 | 0.197 | 0.040 | 5.0x |
| sum of squares, 100K x 2000 | 0.197 | 0.195 | 0.024 | 0.198 | 0.024 | 8.2x |
| sum, 10M x 20 (memory) | 0.202 | 0.200 | 0.038 | 0.194 | 0.036 | 5.6x |
| dot, 10M x 20 | 0.199 | 0.200 | 0.069 | 0.195 | 0.062 | 3.2x |
| sum of squares, 10M x 20 | 0.199 | 0.201 | 0.036 | 0.198 | 0.034 | 5.9x |

| whole programs | Rust | Vu `for` | Vu `unordered for` | vs Rust |
|---|---|---|---|---|
| matrix-vector, 2000 x 2000 x 300 (`mv`) | 1.12 s, 3.39 G instr | 1.11 s, 3.38 G | 0.22 s, 2.24 G | 5.1x |
| spectral-norm 5500, 1 thread | 1.22 s, 13.3 G | 1.19 s, 9.10 G | 0.53 s, 10.4 G | 2.3x |
| spectral-norm 8000, 2 threads (`par for` + unordered) | 1.28 s, 28.2 G | 1.29 s, 19.2 G | 0.58 s, 21.5 G | 2.2x |
| spectral-norm 8000, 4 threads | 0.65 s | 0.65 s | 0.29 s | 2.2x |

Hand-written C with 8 accumulators gives spectral-norm 0.53 s too, and clang `-ffast-math` 0.83 s (its
reassociation picks a worse shape here). Spectral-norm prints the same 9 decimals (1.274224153 at 8000).
n-body has no long sum (5 bodies), so it isn't affected. examples/spectralnorm.vu itself is unchanged;
the unordered versions are bench/design/unordered/sn.vu and snt.vu. Not measured: x86 (AVX2 has 4
doubles a vector, so 8 partials are 2 vector chains, and the gain may be smaller there).

Code outside unordered loops is unchanged: the C main's compiler (69735424) and this one emit is
byte-identical for the 7 examples and the 596 targeted tests that build (CC=true, comparing the
`--emit-c` output).

Attack rounds:

1. Lengths and order (1064: 0 to 1001 passes, starts of 0 and 1e10, ranges not from 0, empty and
   backwards ranges), special values (1065: signed zeros with += and -=, inf in a lane and in the
   tail, inf and -inf, NaN, subnormals, overflow in one order and not the other), cancellation against
   math.fsum within the bound (1066), a body with lets, branches, an inner loop, calls, pushes, writes
   and three sums including an Int counter (1067), rejects (1068 a read of the sum, 1069 break, 1070 a
   loop over elements, 1071 no sum, 1072 a Str sum), the documented Int overflow (1073) and a panic on
   pass 13 (1074). Every Float result's bits equal a Python model of the order. Found: an Int counter
   beside a Float sum (1067) was refused, since the first version split only Floats (Int sums are now
   split too, made -0 by `stmt`, which knows the type); and a design point rather than a bug, that
   split sums aren't always closer (1066 at 4099 terms). (Before the rounds, the first program run
   found a compiler panic of the rewrite's own: its call to `max` lacked the `arg` nodes a call has.)
2. Places (1075: the sum a `var` parameter, a counter `_`, a variable named `unordered`, nested
   unordered loops, unordered sums inside `par for` at 1, 3 and 8 threads), `vu fmt` (unchanged) and
   `vu check --checks`: **0** bugs. The checks report lists an unordered loop twice (main loop and
   tail).

All 12 new tests pass `tests/run_quick.sh unordered`, and `tests/try.sh` on the output tests: ASan/UBSan
clean with the same output, no warnings in the C audit.

## Intent operations: `std/data` (branch idea-intent-ops, a prototype)

Operations that say what result is wanted and choose the algorithm per call from the rows: `data.sum_by`,
`count_by`, `count_distinct`, `top_k`/`bottom_k`, and `_str` forms for Str keys. Int keys: one pass
for min and max; a range of at most 2n rows is summed into an array indexed by key (a bitmap of at
most 8n bits for count_distinct); otherwise 1,024 sampled keys and Chao's estimate pick one hash table
(<= 32,768 groups) or a radix partition by the top bits of key - min into parts of ~4,096 rows, each
summed in an open-addressing table a quarter full that stays in cache. Groups come back as two lists
in key order (`data.Groups`: building a hashed map of 2M scattered keys costs 104 ms, more than the
grouping). top_k: a heap with the worst on top while k <= n/1000, else a sampled threshold and a
stable radix sort of what passes it. Written in Vu; closure specialization inlines the key functions.

Measured (`bench/intent/run.py`: 10M rows, the rows' own cost subtracted, instructions; macOS M1 Max
under a load average of 4-6), against idiomatic Rust (std HashMap, SipHash) and FxHash Rust:
group-sum 1,000 keys 0.20 G (Rust 0.84, Fx 0.25); 2M ids 0.28 G, 0.057 s (Rust 1.35 G, 0.47 s; Fx 0.52 G,
0.16 s); 2M scattered keys 1.29 G, 0.126 s (Rust 1.32 G, 0.47 s; Fx 0.54 G, 0.18 s). count distinct:
0.16 / 0.17 / 0.63 G (Rust 0.82 / 1.23 / 1.24, Fx 0.27 / 0.49 / 0.50). top-100: 0.08 G (Rust sort
2.37 G, BinaryHeap 0.07 G). So 2x or more over SipHash Rust everywhere but scattered group-sum
instructions (wall 3.7x), and against FxHash 2x or more only on ids (wall); behind it on scattered keys
in instructions. Hand-written C with the best algorithm (`bench/intent/*_best.c`) shows the same shape:
2-12x over SipHash Rust, but 0.65x-1.7x FxHash on scattered keys, and nothing over a BinaryHeap
top-k. A `data.join` (index pairs) and `data.lookup` were built and measured slower than the fused map
loop (materializing the pairs costs what the probe saved; Vu can't prefetch), and left out.
`docs/intent-ops.md` has the full tables and the design.

Attack rounds. 1: targeted 1064 (sum_by/count_by down every path, including Int max with Int min,
keys at Int max, skew, growth within parts), 1065 (count_distinct paths, Str keys with empty, NUL,
UTF-8 and prefix keys), 1066 (top_k/bottom_k: heap, sampled threshold, full sort, the fallback when
the sample guesses too high, ties, k = 0, k > n), 1067 (overflow on the partitioned path panics), 1068
(negative k), every path confirmed by an instrumented copy of the module: found nothing. 2: 1069
(full 64-bit random keys, keys 0 and Int max only, the dense limit exactly and one past, [Int] rows,
rows with Str and list fields, a capturing closure, a named function): found nothing. All six pass
tests/try.sh (ASan/UBSan clean, C audit clean) and run_quick.sh. Not run here: the full gate.

## Map lookups fetched ahead (branch idea-interleave, prototype)

A loop over a list of Ints that looks each element up in a big Int-key map waits on one lookup's
cache misses at a time. Hand-written C first (bench/interleave/NOTES.md, M1 Max, medians of 5 runs,
loaded machine, identical output): in a 10M-node random BST, 2M lookups, AMAC interleaving with 16
searches in flight took 0.387 s against 1.816 s for the plain loop (4.7x) and 1.732 s for a Rust
twin (4.5x); in a 16M-key `{Int: Int}` map, 48M random lookups, prefetching the probe 16 keys ahead
took 0.484 s against 0.753 s (1.56x; 1.78x in a quieter run), and 1.48x over Rust's std HashMap
with a one-multiply hasher (0.718 s). The map gains less because its lookups are one or two misses
the core already overlaps a little; a tree search is 46 dependent ones.

The compiler now does the map half (each_prefetch in c4_stmt.vu, vu_mpf in rt/map_ic.c and
map_io.c): `for k in xs:` whose body looks k up (`m[k]`, `k in m`, `m.get(k, d)`) in an Int-key
map variable it names nowhere else gets two copies, chosen before the loop by whether m's table
takes at least 8 MB; the big-map copy starts the lookup of xs[i + 16] after reading xs[i]. The loop
runs in the same order with the same lookups (a prefetch never faults), so breaks and other effects
are unaffected. `vu check --checks` notes it. bench/interleave/mp.vu: 0.482 s, the hand version's
time. Cost where it can't help (bench/interleave/small.vu, cache-resident maps of 20,000 and
100,000 keys, 2 ns a lookup): 9-10% slower and 7 more instructions a lookup, from clang's register
allocation around the second copy (the prefetch doesn't run there); from 300,000 keys (8 MB) it is
1.25x faster, at 1M keys 1.8x. Whole programs (bench/design/pf_map.vu, 8 x 16M lookups, against
pf_map.rs): Vu 2.95 s, Rust 2.66 s: the lookups are faster, the 16M inserts that build the map are
about twice Rust's time (not looked at). Not measured on Linux.

Attack rounds. Round 1 (1082-1086, `tests/run_cli.sh`'s --checks check): order of pushed results,
continue and break partway, lists shorter than and around the distance ahead, empty lists, dense
and values-only maps, a Str-valued map (the owned-value template), maps as parameters, `var`
parameters and generic `{Int: V}`, two maps in one body, nested loops, a closure reading the map, a
task's own map, an accumulator that overflows (the same panic), a missing key with m[k] (the same
panic), and maps changed in the loop (=, +=, remove, growth, `&m` to a function, replaced): those
aren't transformed and see each change. Found: nothing wrong in the output, but the tests' maps (up
to 100,000 keys) were below the size rule once it moved to 8 MB, so they no longer exercised the
prefetching copy; round 2 made them 300,000 keys and checked, with a counter added to the emitted
C, that the prefetch runs (280K-7M calls per test). Round 2 found nothing else. All five pass
`tests/try.sh` (ASan/UBSan, same output, no C warnings) and 105 map/loop/dense/each/version
targeted tests pass with the change.

Not done: the tree half (designed in the notes: a slot state machine for a user's pointer-following
search, as a tried copy with the plain loop as fallback, so overflow and panics stay in order), keys
computed from the element, struct lists, Str keys, range loops.

## Interleaving, round 2: no cost to small maps, tree searches 16 at a time, faster map building (branch idea-interleave)

Measured on the M1 Max, loaded by other sessions (load 2.5-3.7), medians of 5 alternating runs,
identical output (details and every table: bench/interleave/NOTES.md).

**Prefetching map lookups without slowing small maps.** Round 1's two copies made cache-resident
maps' tightest loops 9-10% slower, with the prefetch not even running. The assembly showed three
causes: clang read the map's fields once for both copies, so they were live through the plain one;
with two callers it stopped inlining `vu_mfindv`; and inside an outer loop both copies' values stay
live whatever is done. Now the prefetching copy reaches the map through a pointer laundered by an
empty asm, calls twins of the lookups (`vu_mfindvp_` and the rest), and `vu_mpf` reads every field
unconditionally so that copy still reads them once; a loop inside another loop of its function isn't
transformed. bench/interleave/flat.vu (20M lookups from a list of the map's keys): 20,000 keys
0.045 s against origin/main's 0.045-0.046 s (1.052 G instructions against 1.011 G: a constant the
plain copy now rebuilds in the loop), 100,000 keys 0.062 s either way; 1M keys 0.164 s to 0.100 s.
small.vu (a loop inside a loop) compiles to the same C as before. bench/lib intmap and idmap: the
same time and instructions (intmap +2% instructions after the rebuild change below, the same time).
mp.vu (16M keys, 48M lookups): 0.426 s against 0.665 s (1.57x) and Rust's 0.645 s.

**Tree searches 16 at a time (tree_loop in c4_stmt.vu).** `for k in keys: acc += f(root, k)` or
`if f(root, k): acc += c`, where f is a pure recursive descent (`if n = t:` over a chain of returns
of values or of `f(n.child, the same arguments)`), runs as 16 searches in flight, each advanced one
hop per turn with its next node prefetched (AMAC). It is a tried copy: a failing check sets a flag
and the plain loop reruns from the start, so a panic comes from the same pass with the same message.
The first 64 searches count their hops; a tree crossed in fewer than 23 a search (about 250,000
nodes for a random BST) is left to the plain loop, since interleaving made a 1,000-node tree's loop
1.8 times slower. bench/interleave/bst.vu, 10M nodes, 2M lookups: 0.388 s against origin/main's
1.241 s (3.2x) and 1.394 s for the Rust twin (bst_tree_rs.rs, the same tree in Box nodes: 3.6x);
whole runs 0.67 s, 1.51 s and 1.90 s. 1,000 to 300,000 nodes: the same times as origin/main (300,000
is interleaved at no gain); 1M nodes 0.831 to 0.498 s. Hand-written AMAC got 4.7x on bst.c's tree.

**Building big Int-key maps (vu_mrehash).** ins.vu, 16M random inserts: 1.159 s against Rust's 0.509
s; 0.49 s of it was rebuilding the table as it grew, in insertion order, so both tables were read at
random. Now the old table is read in bucket order and, since a bucket is the hash product's top
bits, written nearly in order to the new one; each moved entry keeps its new bucket in its first 4
bytes for the order list's rebuild. No memory added (max RSS 1.255 GB, was 1.257). Inserts 0.675 s
(1.72x; Rust 0.509 s). Prefetching in insertion order (tried first) gave only 0.80 s, at any distance.
pf_map (whole program): Vu 1.87-1.96 s, Rust 2.31 s, origin/main 3.19 s.

Attack rounds. Round 1 (1087-1091): sums and counts over a 500-node chain (all interleaved) and a
3,000-node random tree (sample then plain), an empty tree, a one-node tree, root hits, misses, lists
of 0 to 1000 keys around the 16 slots and the 64-search sample, a search whose tree parameter isn't
first with variable and literal arguments, an if-let with an else; two failing passes in different
orders (division by zero far down at pass 3 against an overflow at the root at pass 5: the program
stops with pass 3's; and an accumulator that overflows at pass 2 before a division by zero); loops
that must stay plain (inserting while searching, a search that calls a function, a descent that
changes the key, `1 + f(...)`, a sum into a field, two statements); eight tasks (and TSan). Found: my
first draft read the descent and the root with value(), which moves a Node? out of a field: a
compile error on the first real search, fixed with place(); my own test mistakes aside, nothing else.
Round 2 (1092): rebuilt maps keep insertion order with removes between growths, re-added keys, a
Str-valued map, and Byte keys with Bool values (2-byte entries: rebuilt the old way): found nothing.
The prefetch tests were renumbered 1082-1086 (main took 1064-1081); one of them now checks that a
nested loop isn't fetched ahead. All 1003 targeted tests passed (`run_quick.sh ""`) after the tree
change; 121 map/dense/prefetch/tree/json tests after the rebuild change; try.sh (ASan/UBSan, C
audit) on every new test. Not measured on Linux.

## Interleaving, round 3: chase_loop, any independent pure chase (branch idea-interleave3)

tree_loop is now a special case of chase_loop (c4_stmt.vu). A function qualifies when it is a
pure state machine Vu can see: recursive (if / if-let chains whose branches return a value or
f(new arguments)) or iterative (`var` locals, one `while` that only assigns them, a return), over
links, list elements, fields and numbers, returning a number, Bool, Str or struct. A range loop
(for-in over a list becomes one) whose body calls it once, unconditionally, with arguments of the
counter, earlier lets and variables the body doesn't change, runs many calls at a time; the body
itself runs as written, in pass order, reading each pass's result from a ring. So round 2's limits
went: results pushed in order, computed arguments (`k * 7`, `keys[i] + off`), Str and struct
results, several statements. Failures: each slot has its own flag; the passes before a failed one
finish, then the plain loop goes on from it, so the panic and the body's effects before it are the
plain loop's. Guards: lists under 8 MB and trees under 23 links a call stay plain. Slots: 32 for
links, 64 for lists (gsweep.sh: 8, 16, 32, 64 measured). Each slot's first read is prefetched as it
starts (the list walk 0.237 to 0.136 s).

Measured on the M1 Max under heavy load from other sessions (load 7-12: absolute times inflated;
the runs alternate, so the ratios hold), medians of 5, identical output. bench/interleave/bst.vu
(10M nodes, 2M lookups counted, then 2M results pushed with a second statement): 0.768 s for both
loops, against 3.885 s before interleaving, 2.483 s with round 2 (which did only the count) and
4.252 s for the Rust twin (5.5x); instructions 5.13 G, 3.50 G, 4.24 G, 6.52 G. chain.vu (16M-slot
lists, 2M walks of 8 links and 2M union-find finds): 0.151 s against 0.853 s before and 0.842 s for
Rust (5.6x); 2.25 G instructions against 1.22 G and 1.29 G. Small inputs: trees of 1,000 to 100,000
nodes and lists of 1,000 to 1M slots run as before (0.281 against 0.286 s, 0.034 against 0.034 s,
instructions within 1%); 300,000 nodes 1.225 to 1.071 s, 2M slots 0.214 to 0.099 s.

Attack rounds. Round 1 (1100-1105, and 1087-1091 again): pushes in order, Str and struct results,
computed arguments in for-in and range loops, several statements; iterative walks, union-find, a
chase with two lists, an if in its while and a counting local, a while that never runs, small
lists; two failing passes in different orders (pass 3 reads past the end after 5 links, pass 7 after
3: stops at pass 3 with its index); a body that indexes past the end at pass 2 while pass 6's chase
fails; loops that must stay plain (an argument reading a variable the body changes, the body changing
the list, two calls, a call under if or `and`, break, continue); results used only as temporaries
(compared, a field read, interpolated) under LeakSanitizer; tried code failing where the plain
doesn't (a multiplication past 2^31), with later results to free. Found nothing wrong in the output
(tests 1087 now interleave two more loops, as its arguments `k * 7` are accepted). Round 2
(1106-1108): a failure in an earlier let used by the argument (pass 3) against a first read past the
end (pass 6), a first read past the end against a later walk's, Float and Bool state, empty and
one-pass ranges, ranges not from 0, the result read twice, a chase loop inside another loop, walks of
0 to 9 links: found nothing. All 1010 targeted tests passed after round 1; try.sh on every new test;
1104 under TSan. Not measured on Linux.

Not handled: a call under a condition or and/or, two calls in a body, break/continue/return/? in the
body, arguments that call functions, results that are lists, straight-line chains with no loop
(`t3[t2[t1[k]]]`), lists in a struct the body changes, par loops.

## Gathers fetched ahead (branch idea-gather)

A loop that reads a list at an index it read from another list (`s += xs[idx[i]]`,
`items[ids[i]].price`, `for w in adj[frontier[i]]:`) waits on a miss whose address the core learns
only from the index's load. The compiler now prefetches each pass what the pass D ahead will read
(gpf_plan in c4_stmt.vu; VU_GPF and `vu_gpf_l3` in rt/runtime.c): the index list's element D ahead
(read only when it lies in the list), the element's address made as an integer, a prefetch, which
never faults. In a list of lists three stages: the inner list's header 3D ahead, its first elements
2D ahead, and what an inner loop over them reads at each (`seen[w]`) D ahead. The forms: xs and ys
variables or struct fields of one, the index `ys[i]`, `ys[i].f` or a top-level let of one
(each_as_range's `let x = xs[$x]`), the struct-of-arrays rewrite's `items.price[k]` too; the body
names those lists only to read or write elements and lengths. The loop's checks, panics and their
order are unchanged (the prefetches read only an index's element or an inner list's header, checked,
as they are on that pass). A flag before the loop turns the prefetch on only for a list of 4 MB or
more (a list of lists: 256 KB, counting a line an inner list). The distance: 64 passes for a small
body, down to 32 for a big one; 8 apart for the stages of a breadth-first search. `vu check --checks`
notes "reads of xs[...] fetched 64 passes ahead". Rust doesn't do this.

Measured on the M1 Max (loaded, load 6-11), medians of 5 alternating runs, identical output, against
origin/main and idiomatic Rust twins (bench/gather/NOTES.md has every table):

| program | origin/main | this branch | Rust |
|---|---|---|---|
| g3: BFS, 4M vertices, 8 edges, 3 searches | 1.067 s, 3.86 G | 0.370 s (2.88x), 4.11 G | 1.134 s, 7.45 G |
| g3: 16M vertices, 4 edges | 0.991 s | 0.411 s (2.41x) | |
| g1h: xs[idx[i]] with 12 instructions of work, 16M | 0.145 s, 0.70 G | 0.067 s (2.16x), 0.79 G | 0.155 s |
| g2: items[ids[i]].price / .stock, split struct, 8M | 0.167 s | 0.130 s (1.28x) | 0.230 s |
| g2a: the same, structs kept whole (56 B), 4M | 0.113 s | 0.096 s (1.18x) | 0.109 s |
| g1: s +%= xs[idx[i]], 16M | 0.070 s, 0.58 G | 0.068 s (1.03x), 0.68 G | 0.075 s |

The plain sum (g1) gains nothing here: the M1's window already holds dozens of its passes' misses.
With a body of any size, or an inner loop, it doesn't, and those gain 2-3x. Small lists (in cache,
the flag off): g1, g1h, g2a at 50,000-100,000 elements the same instructions as origin/main (g2 6%
fewer) and the same time; g3 at 1,000 vertices 0.082 s against 0.084 s; from 10,000 vertices on it
prefetches, 1.23x, and 2.34x at 100,000. Written inline, the third stage's loop made the 1,000-vertex
search 18% slower with the prefetch off (clang's layout of the outer loop); as a noinline function it
costs nothing. Not measured on Linux or x86.

Attack rounds. Round 1 (1120-1128, a run_cli.sh --checks check): sums, pushes in order, continue
and a break partway, an index list whose last indices are out of range of xs but never reached (the
prefetch read them), lists shorter than and around the distance, a list too small for the flag; an
index out of range at pass 300,000 (the same panic); an overflow at pass 250,000 in a tried copy
before an out-of-range index (the overflow's panic); struct fields kept whole and split, two fields of
one element, whole elements, `for e in edges: ws[e.dst]` both ways; BFS over a graph with empty inner
lists, seen as bits (VU_BITS=1) and bytes, a 600,000-vertex graph whose third stage runs; a vertex
past the end of dist in the widest level (the same panic); lists changed in the loop (a scatter,
idx's elements rewritten, xs replaced, pushed, idx popped, inner lists replaced and pushed, the lists'
struct handed to a function: the last four not fetched ahead, every result right); four tasks and a par
loop's inner range loop; generic [T], [Int?], [Float], [Byte], a list of lists in a var parameter's
field with `for var w`, lists of lists of Strs and of split structs, a nested field (not a form). A
counter on __builtin_prefetch confirmed the prefetches run (1.2M to 5.4M a test). Found: gcc warns
"inline function given attribute noinline" on `vu_gpf_l3` (in every program, so the gate's C audit
would have failed on Linux; Apple clang doesn't warn): now `static __attribute__((noinline, unused))`;
my own test mistakes aside (a Python model that missed `for var w`'s writes), nothing else. Round 2
(1129: an unordered sum, a push stored in place, an unrolled 0..10 loop, slice views as both lists,
an inner loop reading the outer index, a while loop, a continue first; and every new test built with
gcc 14 and VU_BITS=1): found nothing. All ten pass tests/try.sh (ASan/UBSan, same output, no C
warnings); the 1005 targeted tests before them passed (`run_quick.sh ""`), and 102 gather, prefetch,
tree, loop, range, soa, versioning and dense tests after the last change. Not run here: the full gate.

## Str-key map lookups fetched ahead in three stages (branch idea-strmap-pf)

Measured on the M1 Max, shared with other sessions (load 5-8), medians of 5 alternating runs,
identical output, instructions of the whole run (details and every table: bench/strmap/NOTES.md).

**each_str_pf (c4_stmt.vu, vu_spf in rt/map_sc.c and map_so.c).** A Str-key lookup misses three
times in a row (the index slot, the entry, the stored key's bytes), so prefetching its first miss,
as Int keys do, gets little (1.0-1.45x, measured by hand). `for k in ks:` over a [Str] variable whose
body uses a Str-key map only as `m[k]`, `k in m`, `m.get(k, d)` or `m[k] = ...` / `m[k] op= ...` now
runs, once the map's index and entries take 8 MB, three stages ahead: the hash and slot of the key
24 ahead, the entry of the key 16 ahead, the key bytes of the key 8 ahead; the lookups take the
hash already computed when it is their key's under the map's current function (so the switch to
SipHash on a long probe is unchanged). A word count's map starts empty: its plain copy runs 4,096
passes at a time and hands over once the map is big. Against origin/main: dictionary lookups
(8M, half hits) 1.81x at 1M keys, 2.29x at 4M, 2.51x at 10M (0.354 s; Rust with FNV 0.694 s, with
SipHash 1.055 s); a hash join 1.57x / 1.77x / 2.10x (Rust FNV 1.26-1.42x slower than Vu); a word count
of 2D words over D distinct 1.38x / 1.65x / 1.90x (Rust FNV 1.7-2.5x slower). Small maps: dict with
1,000 to 150,000 keys and word counts of 1,000 and 50,000 words the same time and instructions
(4.464/4.451 G, 4.341/4.348 G...). Three causes of a cost there were found in the assembly and fixed
before measuring: clang worked out the other copy's st + 8, st + 16, st + 24 in every plain pass (the
start laundered now), a size test on every pass (now between chunks), and the twins of the lookups
making clang stop inlining `vu_mfindh` and `vu_madd` (their bodies now always_inline under other names).

**std/data.** `sum_by_str`, `count_by_str` and `count_distinct_str` take rows in blocks of 4,096 once
the table has 131,072 keys (keys and values into lists, then a loop of its own function over the
keys, which is fetched ahead); `to_map_str` loops over the keys. count_by_str plus
count_distinct_str: 2.10x at 1M distinct keys, 2.67x at 4M, 3.04x at 10M (8.92 s to 2.93 s). Small
tables: the same time (1,000 keys 0.177/0.172 s), 2.7% more instructions (4.03/4.14 G), from the row
path being a function over a slice; with blocks for every size, it had been 25% slower. In a block,
the values are computed before the rows are added, so two failures in one block can stop in the
other order.

**A crash on origin/main, fixed.** A `return` (or a failing `?`) inside an Int-key loop that fetches
ahead, over a big map that is a local of the function, dropped `&pointer` as if it were the map
(the copy reaches the map through a laundered pointer): `drop_M3_IntInt(&_t6)`, an abort (UBSan:
"insufficient space for an object of type M3_IntInt"). clang only warns, and Vu's builds pass -w;
gcc 14 refuses it (incompatible pointer types), which is how the C audit of test 1202 found it in
the new Str copy. local_drop now drops through var_lv. Test 1210 crashes on origin/main's compiler.

Attack rounds. Round 1 (1200-1210): lookups of every form over 250,000-key {Str: Int} and {Str: Str}
maps with the empty key and 1-, 17- and 300-byte keys, lists of 0 to 25 keys around the 24 ahead;
word counts whose map grows big mid-loop (checked by instrumenting the C: the hand-over came at pass
319,488 and 184,320), lists of 4,096 and 4,097; return, break and continue in both copies and at a
chunk's last and first pass; a missing key and an overflow at given passes (the first in pass order
stops the program); two maps of one type and of two, a same-type map looked up with another key
(the twin must hash its own key), a lookup inside another's default; removed entries and a reindex
mid-loop (stale entry numbers in the ring); shapes that must stay plain; data at a block's end;
four tasks (TSan clean). Found: **the drop through a laundered pointer** above (in origin/main's
Int-key loops too), and before that, by measuring, the three costs to small maps' loops. Every test
also ran built with `VU_PF_BYTES=0` (the fetching copy at every size, empty maps included), with
`VU_MPROBE=1 VU_MPROBE_FULL=1` (SipHash switches mid-loop), both, and `VU_SPF_D=1`, under ASan/UBSan:
the same output; with `VU_SPF_D=100` (ring too short) 1200 fails, so the harness sees a wrong hash.
Round 2 (1211-1213): Float, Byte, Bool, struct and list values, a Str value grown in the loop (old
values dropped), generic functions with two value types, 300,000 words all new (reindexes under the
stages), keys differing in their last byte, a sum_by_str overflow in a block: found nothing.
try.sh (ASan/UBSan, C audit) and gcc 14's audit on every new test. Not measured on Linux.

## Inserts fetched ahead (branch idea-batch-insert)

Measured on the M1 Max, loaded by other sessions (load 6-8), medians of 5 alternating runs, identical
output (details and every table: bench/interleave/NOTES.md).

**Inserts (ins_prefetch in c4_stmt.vu, vu_mpfw in rt/map_ic.c and map_io.c).** A range loop, or a
loop over a list of numbers, that inserts into or updates a big Int-key map (`m[k] = v`, `m[k] += x`,
`m[k] = m.get(k, d) + x`, also inside an if) with a key computed from its counter, a list's elements
or Int variables its top level steps by arithmetic runs a copy of the key's computation 16 passes
ahead and fetches where that insert will write. The inserts are the plain loop's, in its order, so
rebuilds mid-loop, duplicate keys and insertion order are as before by construction; the copy can't
fail (unsigned arithmetic, masked shifts, / and % by 0 or -1 give a value, list reads bounded, no
calls). Two copies, chosen before the loop by whether the passes could make the table big; each pass
first tests the table's size. To keep small maps' loops as they were: the fetching copy calls twins of
the inserts (with a second caller, clang had stopped inlining vu_mset: 15-23% on a cache-resident
map), stepped variables' copies start only when the table is found big, and a list loop whose sampled
keys repeat (a few groups) or will be dense takes the plain copy (vu_pf_smp). Dense layouts aren't
fetched for (1.25x from a list, 1.2x slower from a stepped variable).

**Rebuilding a big Int-key map (vu_mrehash).** The new buckets kept for the order list go in a compact
array over the start of the old table (its random reads 0.135 s to 0.06 at 16M keys; fetched 64 ahead,
0.05), the order list is rewritten in place (no second one: max RSS 1255 MB to 1142, Rust's 1147),
and the mirror control byte is stored only for the first 8 buckets. A new key in a table with room
takes a short path in vu_mputx (20 fewer instructions an insert, the same time).

bench/interleave/ins.vu (16M random inserts): origin/main 0.661 s, this branch 0.500 s, Rust 0.520 s
(was 1.27 times Rust's time, now 0.96); whole run 0.52 s, 4.03 G instructions (origin/main 0.69 s,
3.95 G; Rust 0.56 s, 2.80 G). bench/design/pf_map: 1.86 s to 1.71 (Rust 2.21). mp.vu: 0.86 to 0.68 s.
Small maps (ins_small.vu, 10M passes into 1,000 / 100,000 / 1M groups): 0.012 / 0.017 / 0.053 s
against 0.012 / 0.018 / 0.056, about 4 more instructions a pass (0.70 to 0.79 G at 1,000 groups);
flat.vu, bench/lib intmap, idmap, wordfreq and knucleotide the same times (idmap +1.4% instructions).

**Str keys (each_str_prefetch, vu_mpfs in rt/map_sc.c and map_so.c).** `for w in words:` whose body
looks w up in or inserts it into a Str-key map fetches the index slot of the key 32 on, once the map
takes 8 MB. bench/interleave/ins_str.vu (4M counts, 2M keys): 0.183 s to 0.144 (Rust with FxHash 0.299
s); whole run 0.42 to 0.33 s.

std/data: sum_by and count_by with Int keys never build a big map (dense array, one small table, or
cache-sized parts), so nothing changed there. A chunked sum_by_str feeding a fetched loop measured the
same as origin/main with 13% more instructions (group_str.vu: the time is in copying names and
sorting), so it was dropped. Not done: keys from calls, Str keys in range loops or computed, struct
fields as keys, loops inside loops, more than one map's inserts in a loop. Not measured on Linux.

Attack rounds. Round 1 (1140-1146): maps built from a stepped LCG with keys repeated within 16 passes
and many rebuilds mid-loop, a second loop overwriting and adding; counting and m[k] += on lists, a list
shorter than the distance, an empty list; keys that fail only past the loop's end, where the copy runs
(division by zero, a negative shift, a list read past its end, % by 0 and -1); an overflow in the key
partway (the same panic at the same line) and a missing key with m[k] += 1; every layout (Str values
and the owned-value twins, values-only, dense out of order then pushed back to hashed, removes in the
body, continue and break); loops that must stay plain (a call, a variable changed in an if or passed
with &, nested, a step) next to an inclusive range and a list the body changes. Found: nothing wrong;
the plain-copy costs above were found by benchmarks, not by the tests. Round 2 (1147-1151): Str-key
counting, w in m, m.get, m[w], a Str-valued map, the map replaced by {} partway, continue and break,
a small map; rebuilds with the order list in place (removes between growths, same-size rebuilds,
keys put back, Byte keys with Bool values on the insertion-order path); the sample's choice (keys
that repeat then don't, dense, negative), a map replaced inside the loop, a var-parameter map, two
stepped variables, a map that starts big; tasks building their own maps (and TSan); sum_by_str and
count_by_str. Found nothing. tests/run_cli.sh's prefetch check now counts lookup notes only, and a new
check counts the insert notes. All targeted tests pass (`run_quick.sh ""`: 1011, then 161 map, data,
Str and prefetch tests after the last change); try.sh (ASan/UBSan, C audit) clean on every new test.
run_cli.sh's `build --static` and run_selfhost.sh's r22_13 (clang crashes on a 20,000-term chain) fail
on this Mac with origin/main's compiler too. Not run here: the full gate.

## List literals read once, without the list (branch idea-fusion)

The idea was deforestation: a list built only to be read once shouldn't exist. The survey first
(grep over ts/, golint/, examples/, std/ and bench/, 9,613 `for` loops):
- `xs.filter(f).map(g).sum()`: Vu has no such methods (loops are the idiom), so there is nothing to fuse.
- `for x in s.split(...)`/`chars()`/`codes()`: fused already (split views, round 38).
- `for x in f(...)` over a helper's list: 2,605 loops (`ast.items` 598, `kids` 109, ...). Fusing them
  means inlining the helper into the loop, and when the helper can fail (an index check) after the
  body has printed, the order changes; and profiles of vtsc, vlint and vgolint showed no time in those
  copies (the tools' profiles are flat: ts/NOTES.md). Not built.
- `for x in sorted(...)` 7 loops, `let ys = [..]` then one `for y in ys` 8: too rare to matter.
- `for x in [a, b, c]`: 238 loops, and `x in [c1, c2, ...]` on 44 more lines (grep). Each made a list (an
  allocation), read it once and freed it; Rust's arrays and Go's escape analysis put these on the
  stack. These are what was built.

**Looped over in place (lit_fusable, lit_array in c4_stmt.vu).** `for x in [e1, e2, ...]` with plain
elements (Int, Float, Byte, Bool, plain structs and enums) stores them into a C array on the stack
and loops over a list header pointing at it; nothing is allocated or freed. Str elements are each
held by a hidden local of the loop's scope, dropped where the list was (so return, break, `?` and
closures that copy an element behave as before); `for var s in [Str...]` keeps the list. The
elements are evaluated in order before the first pass, as the list's were, so panics and effects
keep their order. Up to 256 elements.

**Scanned in place (in_lit in c3_expr.vu).** `x in [c1, c2, ...]` where every element is a literal or
a const (Int, Float, Byte, Bool or Str) scans a stack array (`vu_has_i64`/`vu_has_f64` for numbers).
The elements can't fail or do anything, so whether they are made before or after x changes nothing.
Anything else (a variable among the elements, a local shadowing a const) makes the list as before.
`vu check --checks` notes both forms in a loop's report.

Measured on the M1 Max loaded by other sessions (load 28-50), medians of 5 alternating runs, outputs
identical (bench/round4/fusion; Rust 1.85 `-O` with iterator chains, Go 1.22 with slice literals):

| program | origin/main | this branch | Rust | Go |
|---|---|---|---|---|
| grid (neighbor offsets), instructions | 4.10G | 2.19G (-46%) | 1.84G | 3.67G |
| wall | 570 ms | 364 ms | 329 ms | 503 ms |
| walk (four child slots), instructions | 2.11G | 1.01G (-52%) | 1.52G | 1.12G |
| wall | 127 ms | 80 ms | 108 ms | 112 ms |
| kw (Str keywords loop), instructions | 2.84G | 1.97G (-31%) | 2.48G | 1.67G |
| wall | 278 ms | 192 ms | 229 ms | 142 ms |
| inset (`in` consts and Str), instructions | 3.57G | 2.05G (-43%) | 2.65G | 5.12G |
| wall | 1032 ms | 456 ms | 585 ms | 579 ms |

Max RSS unchanged (grid 9 MB, walk 66, kw 194, inset 232). Small inputs (grid 4x4, a 10-node walk,
10 words, 20 kinds: startup only) lose nothing: 12.6-12.9M instructions both ways (Rust 14.2-14.4M,
Go 17.2-17.4M).

The tools (5 alternating runs, outputs identical): vtsc over the 25 largest ts/vtests cases
(`--jobs 1`) 2.280G -> 2.274G instructions (-0.3%); vlint `--threads 1` on the 10,118-file corpus
16.91G -> 16.67G (-1.4%, inside the runs' spread of 16.40-17.41G); vgolint `run --no-cache` on
x/text 14.30G -> 14.28G (-0.1%). The rewrite applies at 185 loops in vlint, 78 in vtsc and 53 in
vgolint, but none is where those tools spend their time: a measured nothing for the tools.

Attack rounds (each new test run with try.sh: ASan/UBSan/LSan the same output, C audit clean, and
compared with origin/main's compiler, the same output):
1. 1420-1424: elements that print, evaluated in order before the first pass; for var, break,
   continue, nested literal loops, a literal loop in a function called many times; owned Str
   elements returned, pushed, used as map keys and captured by an own closure, the source variables
   changed in the body; a panic in the third element (nothing written before it); Float, Bool, Byte,
   plain structs (for var changes the copies only) and enums, Int elements after a Float first, a
   300-element literal (past the limit), optionals and lists of lists (made as before); mixed types,
   `[nil]`, `[]` and a map-style loop rejected with the same messages. Found nothing.
2. 1425-1427: leaving a Str literal loop by return and `?` (in the body and in an element; a `?` after
   an owned element is rejected by the language), generic functions over Int and Str, a literal loop
   in par for; `in` on Int, negative numbers, NaN and -0.0, Byte, Bool, Str literals and consts, a
   local shadowing a const, a left side that prints or panics, in a while condition, after a
   short-circuit, in elif, a closure, par for and nested; type errors the same. Found nothing.
3. 1428: literal loops meeting the other rewrites (a fused push in the body, Str-key counting into a
   map big enough to be fetched ahead, proven indexes with offsets from the literal, an offset off
   the end). Found nothing.

Not handled: loops over a helper's list (inlining, with the failure-order question above), `sorted()`
and `let ys = [..]` feeding one loop, Str elements under `for var`, and `in` over a literal with
non-const elements. All 1,058 targeted tests pass (`run_quick.sh _`); run_cli.sh 57 of 58, with a new check of the notes (its `build --static` fails on this Mac with origin/main too). Not run here: the full gate.

## Trees laid out for their searches (branch idea-tree-layout)

A loop that searches a big tree one search at a time waits on a cache miss, and often a TLB miss,
at every level: a tree built by inserts is in insertion order. Before a range or for-in loop whose
body passes a local `T?` tree to a recursive function, when nothing in the body changes the variable,
no binding or view of it is alive (Vu's values never alias, so the variable owns the only pointer to
the root), the body has no break or return, and chase_loop doesn't interleave the loop, the compiler
now calls `vu_relayout_T` (tree_layout in c4_stmt.vu, rt/relayout.c). At run time, with 16,384 passes
or more, a tree of 8 MB or more (counted, at most 2 nodes a pass) not already laid out (its first
block in place) is copied into consecutive memory: blocks of 21 nodes breadth-first, each block's
subtrees depth-first after it, the old nodes to the free list, the copy stopping after 8 nodes a pass
(the tree is whole at every step). Invisible: the same values, shape, output and panics. `vu check
--checks` notes it; `VU_CDEFS=VU_RL_DEBUG` reports each copy or why not.

Measured (bench/round4/tree_layout/NOTES.md; M1 Max, load 10-15 from other sessions, medians of 5
alternating runs, identical output). By hand first: relayout doesn't help interleaved searches (10M
nodes: 0.735 against 0.728 s; with 32 searches in flight the loop waits on its branch, not memory),
so interleaved loops are left alone and this round's baseline, bench/interleave/bst.vu at 10M nodes,
is unchanged: 0.703 s main, 0.719 s branch (5.14 / 5.13 G instructions), Rust 3.690 s, Go 3.554 s.
For the plain loop, blocks of 21 beat BFS (worse than none), blocks of 5 and 10, and a two-level page
layout (better searches by a little, copy 3.6 times as long): 1.45x on bst.vu's post-order tree,
2.9x on an insert-built one. tl.vu (4M random inserts; 2M searches each keyed by the result before
and 2M under `and`): both loops 4.144 s on origin/main, **1.943 s** here (2.13x, the copy included),
Rust 4.755 s, Go 4.083 s; whole run 7.84 / 5.44 / 8.57 / 7.81 s; instructions 1.99 / 2.22 / 2.70 /
6.72 G. The cost: max RSS 130 to 226 MB (the old nodes stay on the free list until reused). Small
trees are untouched: 1,000 to 100,000 nodes the same time and instructions (0.37, 0.53, 0.60 G); at
300,000 (7 MB) the count costs 1% more instructions; 1M nodes 3.06 to 2.03 s (load 40: noisy).

Attack rounds. Round 1 (1360-1366): values that own Strs, lists, a nested struct and an optional of
another type, more inserts after (into the freed nodes) and a full walk; a panic deep in a search
after the copy (same message, same line, same exit as main's build); two trees of a type in one loop,
a second loop over a laid-out tree, a loop in a loop whose outer passes insert; a generic tree, a
three-link node with a link to another node type, a walk that is not a search; a loop inside `if n =
root:`, closures borrowing the tree, a loop that inserts into its tree, var parameters, struct fields;
trees laid out in four tasks and sent to main; a function building a let's tree in a region. Found:
the size estimate (Knuth's random walks) said 53,000 nodes for a 400,000-node tree, so most big trees
weren't copied: replaced by a bounded count. My own mistakes: a test that borrowed and changed the
tree (the checker refused it), a region test whose let was in main (regions are for other functions),
loops too short for the thresholds. Round 2 (1367-1369): for-in over Strs and over a map, a 400,000-
node chain searched near its top, a tree moved into a list, replaced (the old one dropped 400,000
deep) and given to an own parameter after its loop; an empty and a one-node tree, a loop of no passes
and a backwards range, a range of nearly 2^64 passes left by break, generic and mutually recursive
searches. Found: a loop that breaks early copied the whole tree for a few passes; loops with break or
return are now left alone. Round 3 (the same tests, --san-pool with LSAN_OPTIONS=use_poisoned=1 on
1360/1362/1364/1365/1368, and run_quick over 45 layout, chase, tree, region and pool tests): found
nothing. try.sh (ASan/UBSan/LSan, C audit) clean on every new test; 1365 clean under TSan; all 1059
targeted tests pass (`run_quick.sh ""`). Not run here: the full gate.

Not handled: trees in parameters, fields, list elements or globals; nodes in a list linked by index
(their indices are visible); while loops; generic and mutually recursive searches; the memory of the
old nodes. Not measured on Linux.
## Thresholds for every machine (branch idea-self-tune)

The memory-latency transformations (each_prefetch, ins_prefetch, each_str_prefetch, the gather
prefetch, chase_loop) had size thresholds measured on the M1 Max only. This branch measured them on
CI's Linux runners (Intel Xeon 6975P-C, AMD EPYC 7763, Neoverse-N2) with `bench/tune/sweep.py` (each
benchmark built with its threshold forced on, forced off, M1's and the new default, over sizes from
cache-resident to 256 MB) and made the program pick them for the machine it runs on. Details, every
table, and the reasoning: bench/tune/NOTES.md.

**vu_tune (rt/runtime.c).** The first loop that asks reads the caches, once per process: sysctlbyname
on macOS (the performance cores' L2), the cpu0 cache files in /sys on Linux. One thread reads; others
that ask meanwhile wait for it; until then the values are M1's. Programs with no such loop read
nothing. The model, from the measurements:
- Apple's cores: M1's thresholds scaled by L2 / 12 MB (exactly origin/main's constants on an M1 Max:
  checked value by value).
- Elsewhere (x86-64, and ARM on Linux): Int-key map lookups are never fetched ahead on x86 (they never
  paid on any of the four x86 CPUs, to 256 MB: 0.81-1.02x), and inserts get one copy, the fetching one
  (with any threshold but a compile-time one, gcc kept both copies, and the one-copy loop was 4-16%
  faster at every size; inside it, tables under 256 KB and few-group counting still aren't fetched
  for: fetching every insert made counting into 1,000 groups 28% slower on Intel); both are decided
  where the C is compiled, so the unused copy is left out of the binary; Str-key lookups from 4 MB on x86 (crossover 3.4-6.7 MB on both CPUs, whose
  L2s differ fourfold) and from 2/3 of the L2 on ARM (N2: 0.67 MB, crossover 0.4-0.8 MB); tree
  searches interleaved from 21 links a search (about 100,000 nodes; M1: 23); chases through lists from
  8 MB x sqrt(L2 / 12 MB) (Intel 3.3 MB, AMD 1.6 MB, N2 2.3 MB: each at its crossover); gathers from M1's
  4 MB and lists of lists from M1's 256 KB (gathers are a wash off M1; BFS gains everywhere from 256 KB).
- The distances (16 ahead, 32-64 for gathers, D=8 for Str stages) were the best or tied on every
  machine, so they stay constants. VU_CDEFS can still fix every threshold and distance, to measure
  (VU_PF_BYTES, VU_IPF_BYTES, VU_SPF_BYTES, VU_GPF_BYTES, VU_CHASE_BYTES, VU_CHASE_HOPS, VU_PF_AHEAD,
  VU_IPF_AHEAD, VU_SPF_AHEAD; VU_TUNE_L2 and VU_TUNE_LLC fix the caches).

The insert loops' per-pass size test reads a local set before the loop (read from the global on every
pass, it cost ins_small.vu 1.4% more instructions; now 1% fewer than origin/main, the same time).

Measured (medians of 5 alternated runs, identical output; bench/tune/compare.py, loop seconds):
on the M1 Max (load 12-21), origin/main and this branch are the same within noise on every case,
with the same or fewer instructions (map 16M 5.28 G to 5.17 G, insert 16M 3.93 G both, ins_small 0.79 G
both; Rust and Go columns in NOTES.md). On Linux the branch's gains are where the thresholds moved:
on the AMD EPYC 7763, map 16M lookups 0.687 s to 0.557 (no fetching), on Zen 5 (EPYC 9V45) insert 16M
1.142 to 1.004 s, on Neoverse-N2 strmap 100K 0.486 to 0.205 s and tree searches of 128,000-256,000 nodes
1.35-1.7x (sweep.py); the cost: Zen 5 wants M1's 23 links for trees, and 21 loses 9-25% there at
64,000-128,000 nodes. NOTES.md has every machine's table.

Attack rounds. Round 1 (1480-1487: Int-map, gather, Str-map, insert, tree and list-chase loops over
sizes that machines split on, and panics in the middle of a gather and of a map loop; tests/run_tune.sh
runs every prefetch, chase, gather, insert, Str-map and tune test as built, with every threshold forced
on, and with the smallest and the largest caches vu_tune takes): forcing the thresholds to 0 crashed 12
tests (UBSan: ctz(0) on an empty map), a harness mistake, not a finding: vu_tune never gives 0 (its
smallest real threshold is 128 KB, and 1 is the floor), and with 1 all passed. Two of my tests weren't
transformed at first (a key from a call, which ins_prefetch doesn't take; fixed). Round 2 (1488: eight
tasks whose first loops ask for thresholds at once; ThreadSanitizer, forced on and default; split
builds; the x86 code path run under Rosetta): found nothing. Round 3 (1489: a search that overflows
mid-loop in a tree machines split on; 1490: a BFS that panics on its third level; run_tune.sh over the
66 tests and over 94 map, data and counting tests): found nothing. Round 4, CI's split job: vu_tune's
state was static in the header every part includes, so each part of a split build had its own copy
(each would read the caches again); now VU_G, as the runtime's other state. Benchmarks found the rest:
the first model's x86 losses, the per-pass global read, and the two-copy cost of inserts on gcc.
Not done: a measuring `vu tune` command or per-program tuning (option b/c): the per-class model already
picks the faster copy at most sizes on the six CPUs measured; Zen 5's tree crossover (about 250,000
nodes, like M1) differs from Zen 3's and Intel's (about 100,000) with nothing in the cache sizes to tell
them apart, so only a measurement would get both. vu_mrehash's and the dense maps' constants, and
--memo-train (which measures on the machine already), are unchanged. `vu check --checks` still notes
"fetched 16 keys ahead" for Int-map lookups on x86, where that copy is compiled out.
## Searches through an index (branch idea-index-search)

**lix_loop (c4_stmt.vu; vu_lix_* in rt/runtime.c).** A loop that searches a list it doesn't change
scanned it on every search: n searches of an m-element list cost n*m. Values never alias, so only
the list's own name can change it; when the loop's body names it only to search it, read its
elements and length, or loop over it, the loop gets an index of it, built lazily: the searches scan
as before and count the elements they looked at, and once that passes 24 times the list's length (6
for Strs), the positions go into a hash table (open addressing; a slot holds the first position of
its value, plus one: 4 bytes, at least 2 slots an element), and the loop's later searches look there.
A loop that searches too few times never builds it. The table is freed when the loop ends (a C cleanup, so also on break, return,
`?` and fail); an inner loop of a loop that has one shares it. The searches: `x in xs`; `for j in
0..xs.len: if xs[j] == x: ...` ending in break or return (x on either side, no other break or
continue in it), which then runs over the one position the index finds; `for v in xs: if v == x:
...` the same way; and calls of search functions (lix_prepare: a list and a value parameter, a body
that is such a loop returning the position or a literal, then a literal), which look in the index
instead of calling. The value looked for has no calls and is computed once, as on the search's first
pass (not at all for an empty list), so a failure is the same. Int, Float and Str lists. Equality is
the scan's: a NaN is never found, -0.0 finds 0.0 (both hashed as +0.0), Strs byte for byte, and the
first position wins. The hash is keyed by the per-run key, and a table whose building probes past 8
slots an element on average (keys chosen to collide) is dropped: the searches scan again. Lists
shorter than 48 Ints or Floats (12 Strs) get no index, and the loop comes in two copies chosen when
it starts, so theirs is the loop as before. `vu check --checks` notes "searches of xs look in an index
once they pay", "a search of xs: through its index once that pays" and "calls of index_of on names
look in its index once that pays". The compiler's own source has 6 such loops (the fixed point holds).

Measured on the M1 Max, shared with other sessions (load 10-23), medians of 5 alternating runs,
identical output, instructions of the whole run (bench/round4/index_search/NOTES.md has every table;
the Rust and Go twins are written as a Rust or Go programmer would: `contains`, `position`, `any`,
`slices.Contains`, `slices.Index`, a range loop):

| program | origin/main | this branch | Rust | Go |
|---|---|---|---|---|
| in_int: `k in xs`, 100,000 Ints, 100,000 searches | 0.982 s, 14.54 G | 0.002 s, 0.024 G | 0.828 s, 14.79 G | 3.929 s, 47.31 G |
| find_str: a first-position search loop, 50,000 Strs x 50,000 | 3.270 s, 28.19 G | 0.004 s, 0.060 G | 5.424 s | 4.804 s |
| fn_str: the same in `fn index_of` | 2.524 s, 28.18 G | 0.004 s, 0.059 G | 4.943 s | 4.767 s |
| any_float: `for v in xs: if v == key`, 100,000 Floats x 100,000 | 3.140 s, 39.40 G | 0.004 s, 0.027 G | 2.599 s | 2.651 s |
| in_int, 64 Ints x 10M (indexed) | 0.167 s, 1.296 G | 0.088 s, 0.372 G | 0.132 s | 0.244 s |
| find_str, 40 Strs x 2M (indexed) | 0.080 s, 1.233 G | 0.055 s, 0.585 G | 0.274 s | 0.247 s |

Small inputs: lists too short for an index (in_int 20 x 20M, any_float 30 x 10M, fn_str 8 x 5M) the
same instructions as origin/main (2.372/2.372 G, 1.305/1.305 G, 1.256/1.251 G) and the same time;
find_str 8 x 5M 1.263 to 1.296 G (+2.6%), the same time (0.118/0.115 s). Big lists searched too few
times (1M Ints x 10, 1M Strs x 4) the same instructions (0.039/0.039 G, 0.504/0.507 G). A table built
just before the loop ends (100,000 Ints x 40) 0.020 G both. Memory: the table is about the size of
an [Int] (1M Ints searched 200 times: maximum resident set 17.9 MB against 9.5 MB). Not measured on
Linux.

Attack rounds. Round 1 (1300-1306): x in xs, the hand-written search with x on both sides and for v
in xs with the found value used, over Ints (duplicates, the first position, the extremes, negative
values, a run of consecutive values, lists of 0, 1, 47, 48 and 5,000), Floats (NaN in the list and
searched for, -0.0 and 0.0 each finding the other, infinities, a subnormal, 0.1 + 0.2), Strs (empty,
1 to 300 bytes, differing in the last byte, a prefix, keys made each pass, lists of 11, 12 and
3,000); leaving the loop by return (also from inside the search), fail, a break out of an outer loop,
a while loop whose condition searches, an inner loop entered again after the outer one pushed; loops
that change the list (a dedupe that pushes, an element written, replaced, sorted, swapped, passed with
&, for var, named in a closure) and searches the index can't stand for (a call in the value, an
else, a continue, a statement after the if); the value looked for failing at pass 900 (the same
panic) and one never computed for an empty list; search functions over the three types, the list
first or second, other miss values, and look-alikes that aren't searches (three parameters, a var
parameter, a second statement, i + 1 returned, a generic one). Found: by measuring, small lists cost
more than before (find_str with 8 Strs 14% more instructions and 5-17% slower, any_float with 30 Floats
+4%): first a flag so a short list's searches run the old code, and then, since the copy with the
index beside it still cost clang 34 instructions a search (measured by editing the C), two copies of
the loop; and an interpolated Str key ("n{q}") kept a search function's call from the index (its text
parts weren't counted as simple). Round 2 (1307, 1308): a var parameter, rows of a list of lists, a
view of a field, generic instances, recursion, a search inside a search's found branch (only the
inner one indexed: the outer one's branch has a break), a found Str returned, NUL and high bytes, a
while true loop, a par loop beside it; Ints differing only in their high bits (multiples of 2^32,
2^40 and 2^58), all one value, powers of two, Floats a unit in the last place apart, 300-byte Strs
differing in the first or last byte: found nothing (and no table dropped). Round 3 (1309), after the
two copies: a function ending in a while true loop that searches, a long and a short list searched by
one loop (the short one scanning in the indexed copy), inner loops searching the same lists, a Str
built and moved in the body: found nothing. Every test also ran under ASan/UBSan built with the index
forced on from the first search at every size (VU_LIX_MIN=0, VU_LIX_K=0), and with every table dropped
(VU_LIX_PROBES=-1), counting the tables built and dropped (VU_LIX_TRACE): the same output. try.sh
(ASan/UBSan/LSan, C audit) and gcc 14's audit on every new test; all 1059 targeted tests pass
(`run_quick.sh ""`). Not run here: the full gate.

Not handled: a list that's a struct field (`s.items`) or reached through a call; searches by a field
of struct elements (`for p in people: if p.id == id`); lists the loop changes (a dedupe that pushes
what it didn't find keeps scanning); Byte and Bool lists; generic search
functions and methods; a search whose value has a call; a list passed to any other function inside
the loop (even a read-only parameter).
## Pure calls computed once (branch idea-pure-hoist)

A call in a loop of a pure function whose arguments the loop never changes gives the same value on
every pass, and the same call written twice in one pass gives the same value twice. A C compiler can
use neither fact for a function it doesn't inline or that reads memory: it can't tell that a function
is pure, or that a list passed in stays the same while the loop writes other memory. Vu knows both:
`vu check --pure`'s analysis (pure_why) says which functions are pure, and values never alias, so a
variable changes only where its name is written.

**What it does (ph_enter, ph_gen in c4_stmt.vu).** Before a loop's code, its calls of qualifying
functions get a slot: a flag and the value, declared in a block around the loop. The call stays where
it's written, behind the flag: the first time it runs it computes the value, later ones read it. So it
runs exactly when the loop would first have run it: not at all when the loop has no passes or never
reaches it, and a call that panics panics on the same pass with the same message. Skipped calls can't
be observed: the function is deterministic and writes nothing.

- For the loop: arguments read only variables declared before the loop that its body never writes
  (assigned, passed with `&`, a method called on, `for var`, `if var`, `match var`, bound again),
  literals (a Str without interpolation too), consts, fields, elements, arithmetic and such calls.
  A while loop's condition counts.
- For a pass (range and for-in loops): the same call written twice or more, whose arguments also read
  the loop's own variables or a `let` of the body's top level that's bound once; the flag is cleared at
  the top of each pass. Not when every pair of the calls sits in different branches of one if or
  match (no pass could reuse the value: the flag would only cost).
- Functions: pure by pure_why (or pure but may abort, unless something under them may `eprint` and
  return: see round 3), not `throws`, no `var` or `own` parameters, no function-typed parameters,
  returning a plain value (Int, Float, Bool, Byte, or a struct or enum of them), and not short: a
  function with no loop, no call of the program's functions and fewer than 60 nodes is left alone
  (the C compiler inlines those and keeps their values itself where it can; vlint's accessors like
  `k(l, n)` got flags that only cost).
- Not in par loops (passes run on several threads at once), nor in closures, nested functions, tasks
  or selects inside a loop (their code is another C function). In a tried copy (checks deferred), the
  flag is set only when the tried code has recorded no failure, so the plain copy that redoes a failed
  pass never reads a value computed on a failed path. chase_loop leaves a call kept this way alone.
- `vu check --checks` lists each kept call under its loop: `line 26: mean(...) is pure: computed
  once before the loop`, `... computed once in each pass (2 calls)`.

**Measured** (bench/round4/pure_hoist, NOTES.md has the tables; M1 Max at load 8-9 from other
sessions, medians of 5 alternating runs, identical output). The twins call the function in the loop
as the Vu programs do.

| program | origin/main | branch | Rust | Go |
|---|---|---|---|---|
| outlier (`abs(xs[i] - mean(xs)) > 2.0 * stdev(xs)`, 20,000 readings) | 1.183 s, 2,818 M instr | 0.006 s, 13.7 M | 1.191 s, 4,819 M | 1.319 s, 6,425 M |
| rows (`steps(r)`, a Collatz count, in a 3000 x 2000 grid's inner loop) | 1.125 s, 19,178 M | 0.043 s, 195 M | 0.863 s, 5,912 M | 0.778 s, 6,109 M |
| heavy (`if weight(w) > 300: total += weight(w)`, 2M words) | 0.151 s, 1,891 M | 0.143 s, 1,732 M | 0.147 s, 2,193 M | 0.249 s, 4,043 M |
| worst (weight in two ifs that never both run) | 0.149 s, 1,733.3 M | 0.151 s, 1,742.5 M | 0.140 s, 2,042 M | 0.249 s, 3,876 M |

Neither rustc nor Go moved the calls (outlier's loop pushes to a Vec; steps may not terminate, so
running it early or once isn't provable to them). heavy: 8.4% fewer instructions, most of the run
being the words' construction. worst is the cost case: about 4.6 instructions a pass (+0.5%) for a
flag no pass reuses. Small inputs (N=50, a 3 x 3 grid; 9 runs): 5.4-5.8 ms and 12.6-12.8 M
instructions either way, which is the process's start; the loops' own work is under 0.01 M.

**Realistic code: applies rarely, and changes nothing measurable.** Calls kept: vlint 17 (10 for the
loop, 7 for a pass), vgolint 14 (10 / 4), vtsc 5, the compiler 5. Most loops in these programs change
what their calls read (a parser's position, a context passed with `&`), or call short accessors that
are left alone. vgolint over Go's go/..., strings and bytes packages (one worker, no cache, 3 runs
each): 4.096-4.103 G instructions on origin/main, 4.083-4.096 G on this branch; vlint over npm's lib
and pnpm's dist (563 files, one job): 2.77-2.84 G against 2.74-2.79 G; the compiler (built by each
compiler) generating vlint's C: 22.49-22.50 G against 22.50-22.56 G. Outputs identical. The cost to
compile: generating vlint's C takes 18.17 G instructions on origin/main and 18.47 G here (+1.6%, most of
it pure_why over 6,200 functions); the C itself grew 0.03%.

Attack rounds. Round 1 (1320-1327): kept calls over lists while the loop pushes elsewhere, in a while
condition, over an outer counter in an inner loop, under an if, nested; loops that never reach a call
that would panic (zero passes, a false while, an unmet condition); a call that panics on the pass that
first reaches it after passes that printed; every way to change an argument (push, element assigned,
`&`, a field, a variable, `for var`, sort, a write only inside an inner loop); calls shared in a pass
over the counter, an element, a map's key and value, a top-level let, with continue around them, and a
let bound in two branches; tried loops that finish and that fail late on an overflow; an index panic on
an earlier pass than the kept call's; struct, Float and Bool results, closures, par loops, both
branches of an if, recursion, consts and fields as arguments. Found nothing wrong in the output (my own
test mistakes aside); found by measuring: wrapping every loop in a block made vlint's C 5% larger
(now only loops with a slot), and slots on short accessors (now left alone). Round 2 (1328, and
reading what writes a variable): **an argument changed by `match var` was kept from the first pass**
(an enum's field grown in its arm: 48 instead of 162). Fixed; chase_written (chase_loop's list of what a body
changes) had the same gap and now counts `match var` too (not shown to matter there: no test of it).
Round 3 (reading pure_why): **a function that `eprint`s a warning on one path and exits on another
counts as "pure but may abort"**, so its warning was printed once instead of every pass (tests/
run_cli.sh's new check). Fixed: such a function counts only when nothing under it may eprint
(ph_eprint). Round 4 (1329-1331, tests/modules/62): method-call syntax reaching the program's own
functions that take `var` (s.grow() on a Str, a user get and contains), slots that must start fresh
(inner loops per outer pass, a function returning from its loop called again, recursion, a loop left
by break and run again), tasks running kept loops and a par loop's inner loops. **A Str receiver's
method call that reaches a module's function taking var (`s.grow()` with grow in another file) counted
as a read** (the check looked the bare name up among the functions; module functions are keyed by
their module): 24 instead of 52. Fixed with the name the call resolved to. Round 5 (1332, the module
test again): a read-only Shared argument, an enum result matched twice in a pass, a kept call nested
in one that changes every pass, a Str literal argument. Found nothing.

Tests: the 13 targeted tests (1320-1332) and the module test pass under try.sh (ASan/UBSan, C audit
clean); all 1,062 targeted tests pass (run_targeted.sh; then the 121 chase, pure, memo, hoist, tried, prefetch, loop-shape and new ones again after chase_written's change); the module suite 57/57 (run with detect_leaks=0: LeakSanitizer isn't on
macOS); tests/run_cli.sh passes but for `build --static`, which fails on this Mac with origin/main's
compiler too. Not run here: the full gate. Not done: method calls (`x.f()`), generic functions, Str
or list results (a kept Str would have to be copied out for each use), calls in par loops (a slot
per thread would do), and calls whose arguments a loop changes only after its last use of them.
## Str keys hashed once across maps; `x in [literals]` builds no list (branch idea-intern-str)

The idea was interning repeated Strs. Measured first (bench/round4/intern_str/NOTES.md): a Str-key
lookup already hashes with a few multiplications and compares bytes only on a tag-and-hash match, so
an intern table would cost a hash and a lookup to save a hash, and a hash in the Str header would
grow every Str by a third; neither was built. Literal-keyed maps turned into arrays: no such map in
the tools. What pays is sharing the hash, which Vu can do and Rust and Go can't: every Str-key map
hashes with the same per-run key (Rust keys each HashMap on its own, Go seeds each map).

**The hash cache (hc_decl in c4_stmt.vu, mfn in c3_expr.vu, vu_mhashc and the `c` twins in
rt/map_sc.c and map_so.c).** A Str that can't change (a let, a loop variable, a read-only parameter)
and is the key of two or more lookups in its function gets a vu_hc: the first lookup in a map with an
index hashes it, the later ones in any map reuse it. Maps on SipHash hash as before (the flood check is
untouched), small maps scan as before, `m[k] = m.get(k, d) + x` alone doesn't count as two, and a
par loop's body doesn't use an outer variable's cache. **`x in [literal Strs or Ints]`** compares in
place (in_literals) instead of building, scanning and freeing the list each time.

Measured on the M1 Max shared with other sessions (load 9-10), medians of 5 alternating runs,
identical output, instructions of the whole run; origin/main, branch, Rust (std HashMap), Go 1.22:
groupby (3M rows, three maps keyed by the row's key) 0.411 / 0.349 / 0.673 / 0.643 s, 2274 / 1822 /
4200 / 3749 M; vocab (6M words, three maps) 0.843 / 0.619 / 1.658 / 0.990 s, 3082 / 2296 / 7813 /
5204 M; keywords (6M words against 16 keywords in a list literal) 0.182 / 0.118 / 0.127 / 0.164 s,
2041 / 730 / 1177 / 1546 M; the control, a one-lookup word count, 1133 / 1133 M. Small inputs (2,000
rows, 3,000 words, 200,000 rows over 6 keys whose maps never get an index) lose nothing (116.7 to
108.8 M at 6 keys, the rest equal or 2-5% fewer). The tools: vgolint over 10 Go std packages
1608.8 / 1603.5 M, vlint over ts/probes and ts/vtests 2793 / 2792 M, type-aware and serial 42039 /
41981 M: within noise (293 caches in vlint, 124 in vgolint, none on their hot paths). The compiler's
own code runs the same (3468.6 / 3468.3 M checking itself when built by either compiler), but the
analysis costs `vuc check` of the compiler 0.6% more instructions.

Attack rounds. Round 1 (1400-1407): three maps per row growing from scanned to indexed mid-loop, the
empty key and 1- to 40-byte keys; the name k bound in sibling blocks, loops, closures and parameters;
owned values ({Str: [Int]}, {Str: Str}) with replace, remove and re-add, 0- to 300-byte and multibyte
keys; a view key whose source changes between lookups; a missing key's panic and line; a let key inside
a loop that fetches ahead in stages (both copies); recursion, a generic function, a struct field's map,
a par loop's let and spawned tasks (TSan clean); every test also built with `VU_MPROBE=1
VU_MPROBE_FULL=1` (SipHash at the first collision), `VU_PF_BYTES=0` and both, under ASan/UBSan: the
same output. Found: **an outer let's cache named inside a par loop's body**, which is a C function of
its own (a C compile error, and with OpenMP it would have been a cache shared by threads): mfn now
gives no twin in a par body (1408). Round 2: closures and nested functions using an outer cached key
(1409: they get captures of their own, fine), error messages of `in` and of keys of the wrong type
against origin/main's (the same, 9 programs), every targeted test (1059 passed), selfhost; gcc 14's
audit found **-Warray-bounds in a twin inlined with a key let from a literal** ("abc" followed into
vu_str_eq's 8-byte loads on a path its length rules out; the gate fails on any warning): the twins
launder the key pointer. Round 3: try.sh and the three builds again on all tests, and branches where
the hash is computed in one arm only, a map replaced by {} and one emptied then regrown (1410): found
nothing. Also found by measuring: the control word count gained 3% instructions after the launder
(one fused lookup was getting a cache); such a statement now counts once. run_modules.sh and
run_json.sh fail their sanitizer variants on this Mac (detect_leaks is not supported on macOS), and
selfhost's r22_13 as before; not run here: the full gate.

Not handled: a `var` Str or a Str field (`p.name`) used as a key twice gets no cache (only lets, loop
variables and read-only parameters); `for k, v in m:` doesn't seed k's cache from the entry's stored
hash (tried by hand: no gain on groupby); a cache isn't shared across function calls (a Str passed down
is hashed again); `if k in m: ... else: m[k] = v` still probes m twice (only the hash is shared); `x in
[...]` with a non-literal element, negative Int literals or more than 64 elements builds the list as
before. Not measured on Linux.
## Buffers reused across a loop's passes (branch idea-buf-reuse)

A list or Str made fresh on each pass of a loop and dropped at the pass's end was allocated, grown and
freed on every pass. Ownership says exactly where it dies, so now the loop keeps its buffer between
passes. Before a loop (not a par loop) the compiler declares a hidden variable, the spare, for each
`let`/`var` of the body (and of the if branches in it) that is `var xs: [T] = []`, `var s = ""`, or a
Str built by an interpolation or a `+` chain with a string literal in it (`let key = "{a}:{b}"`,
`let row = name + "," + "{n}"`). That value starts from the spare's buffer (empty, with its capacity:
`vu_spare_take_*`, or the string builder's first buffer, `str_seed`), and its drop at the end of the
pass, or at `continue`, gives the buffer back instead of freeing it (`vu_spare_put_*`, which drops a
list's elements first). The spare is an ordinary local of the enclosing block, so `return`, `fail`
and `break` free it like any other; with one thread per stack nothing is shared, and a par loop's
body gets its own spares per pass. `vu check --checks` notes each one: `('xs' (line 7) reuses the
buffer of the pass before)`. Code: spare_prep, spare_collect, spare_uses, spare_let in c4_stmt.vu,
local_drop in c2_types.vu, str_seed_take in c3_expr.vu, the list pairs in c5_build.vu, the Str pair
and VU_SPARE_MAX in rt/runtime.c.

Memory stays bounded two ways. A buffer past VU_SPARE_MAX (256 KB) is kept only if the pass used at
least a quarter of it, so one huge pass's buffer serves at most the next pass, which frees it
(tests/memory/spare_shrink.vu: a 64 MB pass, then 199 small ones; on macOS a program that then
builds another 64 MB list peaks at 62.5 MB, the same as before). And a value that might be kept past
its pass never takes the spare, so nothing kept holds a capacity an earlier pass sized: the rest of
the block may use the name only where it's lent (methods of lists, Str and maps, indexing, slices,
operators, interpolation, `for x in xs`, `&xs`, an argument to a function of the program whose
parameter isn't `own`, `print`, the target of `=`/`+=`); anything else (pushed, stored, returned,
given to an own parameter, captured, a map key written, an unknown callee) keeps the old code.

Measured (bench/round4/buf_reuse, medians of 5 alternated runs, instructions retired from
`/usr/bin/time -l`, M1 Max shared with about ten other sessions: load 52 to 60, so wall times are
rough; identical output from all four):

| program | origin/main | branch | Rust 1.85 (Vec/String per pass) | Go 1.22 (slice/Builder per pass) |
|---|---|---|---|---|
| tl: [Int] per pass, filtered pushes (k=300) | 1.667 G, 0.154 s | **1.150 G**, 0.095 s | 2.539 G, 0.334 s | 3.893 G, 1.670 s |
| tl, 2 elements a pass (3M passes) | 0.526 G | **0.292 G** | 1.747 G | 1.976 G |
| tl, 8 elements a pass (2M passes) | 0.804 G | **0.448 G** | 3.195 G | 3.278 G |
| ts: Str per line, += (20 pieces) | 0.841 G, 0.094 s | **0.697 G**, 0.062 s | 3.357 G, 0.265 s | 3.264 G, 0.357 s |
| tk: key by interpolation, map lookup | 0.920 G, 0.198 s | **0.851 G**, 0.122 s | 2.493 G, 0.218 s | 3.375 G, 0.468 s |
| tw: [Str] of a line's words | 0.452 G | **0.382 G** | 2.029 G | 1.582 G |
| tm: scratch {Int: Int} per pass | 0.656 G | 0.656 G (not handled) | 1.324 G | 2.235 G |
| ts / tk, one pass | 0.013 / 0.014 G | 0.013 / 0.014 G | 0.014 / 0.016 G | 0.017 / 0.019 G |

Max RSS is unchanged (1.4 to 1.7 MB) in all of them. The real programs gain nothing measurable: the
compiler checking itself (built by origin/main's compiler and by this one from the same source) 3.525
to 3.550 G against 3.522 to 3.551 G over five runs each (119 sites in its source); vgolint on copies of
Go's `encoding` and `go` packages 6.092 -> 6.091 G (136 sites); vlint (`--threads=1` on ts/probes and
ts/vtests) 2.453 -> 2.455 G (191 sites); examples/ and the benchmarks have no site. Their temporaries
are mostly a few elements, which the free lists (vu_lalloc) already serve in a few instructions, and
their hot loops spend the time elsewhere. A first vlint run had shown -8%; repeated alongside a
second build it was noise (instruction counts of vlint moved by 2-8% from run to run on this loaded
machine, presumably its read-ahead threads spinning). So: a clear win where a loop builds a growing
list or string per pass (and it never loses on small ones), nothing for the tools.

Attack rounds:
1. Targeted 1460-1463: [Int], [Str], [[Int]], lists of structs owning strings, of optionals and of
   enums with payloads; continue, break, return and fail out of a pass; while, for over lists and
   maps, nested loops, if/else branches, a generic [T], a local function, a loop in a task, a
   sequential loop in a par loop's body; truncate then push, a Str given a new value mid-pass,
   sibling branches declaring the same name, `else continue` inside an interpolation, recursion
   making a list per frame, a captured value. Found nothing wrong (same output as origin/main's
   compiler, checked against Python; ASan/UBSan, --san-pool and TSan clean). It found two places the
   first version declined needlessly (a name read inside `return`/`fail`/`match`, and slices).
2. Targeted 1464 (a spare-taken list read before its first push: the same panic as a fresh list's)
   and 1465: **a value given to an own parameter by method syntax (`xs.keep()`) still took the spare**,
   so a kept value could hold a buffer an earlier, bigger pass had sized (correct output, but memory not
   bounded by what the kept values hold). Receivers now count as lent only for built-in methods and
   functions of the program whose first parameter isn't own; tests/run_cli.sh checks the notes on 1465.
3. CI's LeakSanitizer (Linux; macOS has none) **found a leak that origin/main's compiler has too**:
   `"v{pick(i) else continue}"` continues from inside the string builder after its first piece, so
   the partial string is never freed (the same C with origin/main's compiler; the spare is taken only
   after that point). Not fixed here; 1463 now continues before building the string.
4. Re-reading spare_uses for other ways to keep a value (channels' send, struct and variant
   constructors, `orelse`, map writes, `&` arguments, spawn, select, closures) and the take/put paths
   (a builder probed and thrown away, `probe_type`, which now hides the seed; a seed consumed by a
   nested builder, which only loses the reuse): found nothing.

Not handled: maps (`{}` per pass: clearing in place would need a reset per layout in the four map
templates, and tm shows Vu already at half Rust's instructions), structs with list fields made per pass
(31 such constructions in ts/, golint/ and the compiler, most of them kept), lists from calls
(`let parts = f(x)`) and spares hoisted past an outer loop (an inner loop's spare is freed on each
outer pass). Not run here: the full gate (CI runs it); run_json.sh's sanitizer cases fail on macOS
(LeakSanitizer is unsupported here) with either compiler.
## Loop nests reordered and tiled (branch idea-tiling)

A nest of two or three range loops around one assignment to an element of a `[[Float]]`, `[[Int]]`,
`[Float]` or `[Int]` (`c[i][j] += a[i][k] * b[k][j]`, `t[j][i] = a[i][j]`, `b[i * n + j] = ...`) is
generated twice (tile_loop in the new `compiler/c4c_tile.vu`): a copy with no checks on any pass, after
one test before the nest, and the nest as written for when the test fails. The test: every row the
nest reads or writes exists and is long enough for every pass (a flat list's largest index under its
length), every counter and every name in an index is within +-2^58 (so no index sum can overflow, and
the index arithmetic is plain C in the copy), and the body can't fail (Float arithmetic, `min`, `max`,
`abs`, `sqrt` of Floats, Int `+% -% *% & | ^`, copies). The copy walks memory along rows:
- reordered when that's legal and some access crosses rows on every pass of the inner loop: the inner
  loop becomes the counter with the fewest accesses across rows and the most along them (matmul's
  i, j, k runs as i, k, j; a blur written column by column runs row by row);
- tiled 32 x 32 when a two-deep nest has no such order (a transpose: one side crosses rows whatever
  the order), with the assigned element's row walked by the inner loop;
- in its own order otherwise (already right, or not legal to reorder): only the checks go.
- A matmul with the sum in a variable (`var s = 0.0; for k: s += a[i][k] * b[k][j]; c[i][j] = s`)
  keeps a row of sums (one for each j: on the stack up to 256, else malloc), and runs k outside j.

Legal: the nest changes only the element assigned, since two Vu list variables never share elements
and the rows of a list of lists are distinct lists. When every other mention of the assigned list is
that same element and its index names two different counters (row and column), passes that name
different elements are independent and the passes that name one element (the third counter, matmul's
k) keep their order under any order of the loops and under tiling, so each element's operations are
the same operations in the same order: Floats are bit-identical (no reassociation; `unordered` isn't
needed). A flat list's element `r * n + c` is distinct for each (r, c) when c stays in 0..n, which the
test checks for the assigned list. Floyd-Warshall (reads d[i][k], d[k][j]), in-place `a[i][j] =
a[j][i] + 1.0` and wavefronts read other elements of the list they change: their copy keeps their
order. Panics: when the test passes nothing in the copy can fail; when it fails the nest runs as
written and stops at the same check with the same message. Bounds are evaluated as the loops written
would (the outer loop's first, then the next one's only if the outer has a pass). Nests of fewer than
32 passes, and rows of fewer than 8 sums, run as written (their test cost more than the checks it
saves). Tile size from cache sizes: 32 x 32 Floats are 8 KB a list, 16 KB for a transpose's two, within
every L1 the compiler targets (M1: 128 KB on performance cores, 64 KB on efficiency cores; x86: 32-48
KB); in a C prototype's transposes, in the order the compiler uses, 32 was the fastest at 2000 x 2000
and 4096 x 4096 and within 1.4x of the fastest at 300 and 1000 (where 8 or 16 did better; 64 was slower
from 1000 up), and tiling a matmul's k and j after the
interchange no faster on the M1 (its L2 holds the rows), so three-deep nests are only reordered. `vu
check --checks` notes each nest: "run in the order i, k, j", "tiled 32 x 32, in the order j, i", "in
its own order", or "each s kept in a row of them, one for each j". VU_NO_VERSIONING=1 turns it off with
the other loop copies.

Measured on the M1 Max (shared, load 8-15), medians of 5 alternating runs, the same output from main,
the branch and Rust (Go's last digits differ: it fuses multiply-adds on ARM64), against origin/main
(ab424acb) and idiomatic Rust (`Vec<Vec<f64>>`, rustc 1.85) and Go (`[][]float64`, Go 1.22) twins
written as the same naive loops (bench/round4/tiling/NOTES.md has every table and the tile-size data):

| program | origin/main | this branch | Rust | Go | instructions main / branch / Rust |
|---|---|---|---|---|---|
| mm: c[i][j] += a[i][k] * b[k][j], 1024 | 4.841 s | 0.191 s (25.3x) | 4.845 s | 4.239 s | 22.6 / 2.25 / 25.9 G |
| mms: the sum in a variable, 1024 | 2.679 s | 0.210 s (12.8x) | 3.367 s | 1.732 s | 16.2 / 2.24 / 19.5 G |
| tr: t[j][i] = a[i][j], 2000, 10 times | 0.262 s | 0.054 s (4.85x) | 0.265 s | 0.180 s | 0.73 / 0.42 / 0.94 G |
| addt: a[i][j] += b[j][i], 2000, 10 times | 0.192 s | 0.062 s (3.10x) | 0.198 s | 0.150 s | 0.84 / 0.50 / 1.06 G |
| stc: 5-point blur by columns, 2000, 20 sweeps | 1.004 s | 0.054 s (18.6x) | 1.028 s | 1.040 s | 2.85 / 0.58 / 3.66 G |
| str: the same blur by rows (in order) | 0.151 s | 0.052 s (2.90x) | 0.149 s | 0.198 s | 3.08 / 0.57 / 3.25 G |
| fw: Floyd-Warshall, 500 (its own order) | 0.108 s | 0.061 s (1.77x) | 0.089 s | 0.152 s | 2.15 / 1.07 / 1.91 G |

Small inputs (in cache, the kernel called up to 20M times): 1.05-1.6x at 8 x 8 (3.5x for a 4 x 4 matmul),
1.4-26x at 16 to 127;
below the thresholds (a 2 x 2 transpose, a 2 x 2 x 2 matmul, a 3 x 3 stencil's one pass, a 4 x 4
matmul with its sum in a variable) the same time as origin/main and 0.4-7% more instructions (24% for
the 1-pass stencil: the bounds evaluated for the test and again by the loops as written). Before the
thresholds those four were 2.0x, 1.0x, 1.43x and 2.8x slower. Not measured on Linux or x86.

Attack rounds. Round 1 (1440-1448, tests/run_tile.sh with tile_gen.py: random nests built with and
without VU_NO_VERSIONING, the same output and the same stop required): matmuls of every shape around the
tile edge with += -= *= /, transposes square and not, offsets, [[Int]] copies and wrapping arithmetic,
flat lists (`(i - 1) * n + j`, `n * i + j - 1`), dependences that must keep their order (in-place swap,
wavefront, Floyd-Warshall with negative cycles, a flat list whose rows overlap), panic order (two short
rows where the order written and the reordered order would fail at different elements), an index whose
own arithmetic overflows before it is out of range, inner bounds that would stop the program only when
evaluated, checked Int += left as written; 190 random programs. Found nothing wrong in the results;
found three costs: the copy's index arithmetic still checked (vu_sub/vu_add on every pass: now plain,
with the +-2^58 test), a size threshold that sent small transposes to the checked loops, and
`vu check --checks` listing the inner bound's overflow check as one made on every pass. Round 2
(1449-1451, run_tile.sh with sums in variables: 120 programs): the sum forms (s = s + E, s -= E, a first
value from a variable, += into the list, flat lists, the dot-product form left alone, a sum reading the
assigned list left alone), nests inside time-step loops whose own checks are hoisted, bounds from
`w[0].len`, NaN and infinities through min/max/abs/sqrt, a local named min. Found: the marks a loop
around the nest set on its nodes (its hoisted checks) were removed after the nest instead of restored,
so the copy as written lost them (checked again, slower, never wrong). Round 3 (1452: generic functions,
own parameters, const bounds and indexes, a flat row length of 0): found that a generic function's copy
was never reordered (its nodes have negative ids, and a negative row id was taken for a flat list: the
read's type came out [Float]); fixed. Round 4, after the thresholds (80 more random programs, the 13
tile tests, 137 loop, range, versioning, tried, unordered and par tests): found nothing. Every new test
passes tests/try.sh (ASan/UBSan, same output, no C warnings); run_cli.sh checks the --checks notes. Not
run here: the full gate (run_tile.sh is in it, next to run_loops.sh).

Not handled: nests with more than one statement (other than the sum form), a sum carried in a variable
from pass to pass, triangular nests (`for j in i..n`), lists reached through struct fields
(`m.rows[i][j]`), [[Byte]] and [[Bool]], Int arithmetic that can overflow (it must stop at the first
overflow in the order written), calls in the body, four-deep nests, and tiling three-deep nests (no gain
measured on the M1; a machine with a smaller L2 might want it). Floyd-Warshall gets only the checks
dropped: its blocked form compares different intermediate sums (k's passes interleaved), which can
change Float results and does change them with a negative cycle (reasoned, not measured).
## Parallel unordered loops (branch idea-auto-par)

An `unordered for` whose body can't conflict with anything now runs on Vu's thread pool by itself,
without `par`, with a result that doesn't depend on the threads. Rust needs rayon and an explicit
`par_iter()` for this, and rayon's sum isn't the same from one run to the next.

**The rule (SPEC.md, "Unordered sums").** The passes are cut into chunks of 4096 (fixed by the
language, not by the thread count). Each chunk is summed by the 8-partial rule (partial 0 of chunk 0
starts at the sum's value, every other partial at -0.0), and the chunks' results are added in a tree
of adjacent pairs, level by level, an odd one out moving up a level as it is. A loop of at most 4096
passes is one chunk, so its result is exactly what it was; a longer one's last bits change (the
error bound becomes gamma(min(n, 4096)/8 + 11 + ceil(log2(chunks))) * sum |x|), and the result is
then the same for 1 thread or 10, and the same when the body has effects and the chunks run in order.
targeted/1066's 100,003-term sum changed (-289.57831323767795 to -289.57831621791), its expected
value recomputed with the Python model of the new rule.

**How.** The parser's rewrite (`unordered_loop`, c1_front.vu) now emits both shapes: the 8 partials
for one chunk, and for more a `par for` over chunk indexes whose body is the 8 partials over one
chunk, writing the chunk's result into a list, then the tree (a loop in the runtime). The checker (`autopar` in c4_stmt.vu)
keeps that `par for` only when the body writes nothing it doesn't declare (and its sums), passes `&`
only to its own variables, calls only effect-free built-ins and functions `autopar_info` (c5_build.vu,
from `vu check --pure`) finds pure, pure but may panic, or writing a var parameter, never one that
can reach `exit` or `eprint`, and names no handle; otherwise it becomes a plain `for` over the same
chunks. The `par for` checks (rule 6) still judge what stays parallel, so a mistake in autopar would
be a compile error, not a race. Inside a `par for` (the pool is busy with it), in an OpenMP build,
in an exported function (a panic must go back to the caller), in a task while another loop has the
pool, the chunks run in order. `vu check --checks` says which loops can run on threads and why the
others can't ("runs in order on one thread: it calls print()", "it writes last", "it passes &cnt").

**Only when it pays.** The first chunk runs on the caller's thread, timed (clock_gettime_nsec_np on
macOS, CLOCK_MONOTONIC elsewhere); the pool is woken only if the other chunks would take more than
0.2 ms at that rate (VU_AP_WAKE, in ns, VU_CDEFS to change it). A first version decided at compile
time from the size of the body (a pass of N nodes, a call counting 8) and mispredicted by 10x either
way: a call with an 8-step loop inside counted as cheap, a vectorized one-term sum as dear. Measured
on the loaded M1 Max (load 9-12, median of 5, the pool always on against never, bench threshold
kernels th.vu, not kept): waking 9 threads and waiting for them cost about 40 us a loop; a one-term
sum broke even near 1M passes (130 us of work), a 13-operation body near 250K (180 us), a call with
a small loop near 32K (80 us). With the timed first chunk the default build followed the better of
the two everywhere measured, within noise (one-term sums of 262K to 4M passes, 13 operations at 32K
to 524K, the call at 8K to 131K), the worst miss 0.69 s against 0.62 s at 131K passes of 13 operations.

**Panics.** A chunk on the pool runs under a sigsetjmp (`vu_ap_jmp`, which `vu_report` checks first);
a panic notes the chunk as failed if it's the first so far. The caller waits only for the chunks
before the first failed one (later ones are skipped, and one still running isn't waited for: a pass
that would run for hours after a failing one doesn't hold the program up) and then runs the failed
chunk again on its own thread, uncaught: the body is pure, so the program stops with the panic,
message and backtrace the loop in order gives. A worker whose stack overflows is parked forever (it
can't jump out of the signal handler safely: the fault may be inside malloc) and its chunk is run
again the same way; pool threads now get main's 256 MB of stack (they had 64 MB), so a pass that fits
in order fits there. Should the run again pass (a pool thread's own stack), the rest of the chunks run
in order on the caller and the pool is retired (`vu_par_broken`: later par loops run in order).

**Found on the way, fixed (they were in main):**

- `par for` inside a nested function that reads a captured variable didn't compile: the loop's C
  function was declared with a parameter named `env->c0`. It now takes the closure's env pointer
  (targeted/1187).
- `vu check --pure` let a var parameter hide everything else a function did: `fn f(var c: Int):
  c += 1; print("x")` was "deterministic, but writes a var parameter" (and autopar would have called
  it on threads). The body's own reason now counts (tests/pure/03_var_and_effects.vu).
- `vu check --checks` printed the last of several loops on one line once for each of them (an
  unordered loop showed its tail loop's checks twice). Each line's loop is now listed once, the first
  one finished (for an unordered loop, its 8 partials' loop, named "unordered for").

**Costs found by measuring, and fixed.** With the sum itself as partial 0, clang's SLP vectorizer
paired a dot product's lanes badly in a bigger function (4096-pass dot 0.0289 s, 529M instructions,
against main's 0.0240 s, 425M): partial 0 is now a local of its own like the others (0.0240 s, 375M).
The chunks' function read the lists through pointers and clang kept only 6 of the 8 partials in
vector registers (100K-pass dot 0.057 s, 823M instructions, against 0.039 s): it now reads a local copy
of each list's header (0.040 s, 449M). The `par for` inside every unordered loop made the loop around it
lose its hoisted copy (vscan refused any par loop: matrix-vector 2.56G instructions against 2.24G);
an unordered loop's chunk loop is now allowed (2.25G).

**Measured** (Apple M1 Max, 10 cores: 8 performance and 2 efficiency; machine load 1.3 to 2.5 during
these runs, from other sessions; median of 5 alternated runs; kernels timed by the programs
themselves, instructions retired for the whole run from /usr/bin/time -l; Vu clang -O3 -mcpu=native,
Rust -C opt-level=3 -C target-cpu=native -C codegen-units=1; rayon 1.5.3 built from the local cargo
cache, nothing downloaded; bench/design/autopar/run.sh). "main" is origin/main's compiler (the same
`unordered for`, on one thread); Vu's outputs are the same bits with 10 threads and with
VU_THREADS=1, every run; rayon's last digits changed between runs in every row (VARIES):

| kernel | main | auto-par | auto-par, 1 thread | Rust in order | rayon | vs main | vs Rust | vs rayon |
|---|---|---|---|---|---|---|---|---|
| sum, 10M x 20 | 0.0261 s | 0.0165 | 0.0263 | 0.1875 | 0.0248 | 1.58x | 11.4x | 1.50x |
| dot, 10M x 20 | 0.0519 | 0.0295 | 0.0516 | 0.1884 | 0.0299 | 1.76x | 6.4x | 1.01x |
| sum of squares, 10M x 20 | 0.0262 | 0.0166 | 0.0265 | 0.1877 | 0.0247 | 1.58x | 11.3x | 1.49x |
| sqrt and divide, 10M x 20 | 0.1169 | 0.0340 | 0.1175 | 0.1951 | 0.0335 | 3.44x | 5.7x | 0.99x |
| sum, 1M x 200 | 0.0251 | 0.0235 | 0.0238 | 0.1874 | 0.0405 | 1.07x | 8.0x | 1.72x |
| dot, 1M x 200 | 0.0493 | 0.0320 | 0.0490 | 0.1865 | 0.0401 | 1.54x | 5.8x | 1.25x |
| sum of squares, 1M x 200 | 0.0240 | 0.0241 | 0.0239 | 0.1864 | 0.0385 | 1.00x | 7.7x | 1.60x |
| sqrt and divide, 1M x 200 | 0.1158 | 0.0342 | 0.1160 | 0.1909 | 0.0420 | 3.39x | 5.6x | 1.23x |
| sum, 100K x 2000 | 0.0234 | 0.0225 | 0.0224 | 0.1862 | 0.1772 | 1.04x | 8.3x | 7.9x |
| dot, 100K x 2000 | 0.0375 | 0.0382 | 0.0382 | 0.1864 | 0.1829 | 0.98x | 4.9x | 4.8x |
| sqrt and divide, 100K x 2000 | 0.1122 | 0.1131 | 0.1130 | 0.1891 | 0.1881 | 0.99x | 1.7x | 1.7x |

Instructions retired (whole runs, G): sum 10M 0.461 main, 0.485 auto-par, 0.649 Rust, 0.698 rayon;
dot 10M 0.660, 0.711, 0.802, 0.865; sqrt and divide 10M 1.674, 1.704, 1.291, 1.362; sum 100K x 2000
0.215, 0.223, 0.417, 3.142 (rayon's splitting of a 100K sum costs it 7x the instructions). A 1M-pass
sum (0.13 ms) and sum of squares stay on one thread by the 0.2 ms rule; at 100K passes every kernel
does, and costs what main's did (0.98x to 1.04x). The memory-bound sums gain 1.6x: 10 threads share
the memory bandwidth one thread nearly uses; sqrt-and-divide, bound by the arithmetic, gains 3.4x
(short of 10x; 2 of the 10 cores are efficiency cores; not broken down further).

| whole programs | main | auto-par | Rust |
|---|---|---|---|
| spectral-norm 5500, one thread (unordered rows of 5500: 2 chunks, in order) | 0.524 s, 10.40 G | 0.576 s, 12.50 G | 1.154 s, 13.33 G |
| spectral-norm 8000, par for rows (each row in order) | 0.146 s, 21.48 G | 0.160 s, 25.48 G | 0.403 s (10 threads), 28.23 G |
| matrix-vector 2000 x 2000 x 300 (rows of 2000: one chunk) | 0.194 s, 2.24 G | 0.196 s, 2.25 G | 1.070 s, 3.39 G |

**Spectral-norm was 10% slower (20% more instructions) than with main; round 5 below brought it to
3% (sn) and 5% (snt).** What follows is what the first round found, at 4096 passes a
row too (6.57 G against 5.77 G: one chunk, so the chunks' code never runs). The C of its 8 partials'
loop is main's; what differs is clang's code for it: main's divides `(i + j) * (i + j + 1) / 2` as an
unsigned shift, knowing it isn't negative, and this one's as a signed one (74 instructions per 8
passes against 66). Bisected on the emitted C: replacing the chunks' branch by nothing in both copies
of the row loop (its hoisted copy, which runs, and its checked one, which doesn't) gives main's 5.77 G
back; in the hoisted copy alone, nothing. So it is the size of the cold copy that changes what clang
does with the hot one. Not enough to fix it: the chunks' tree moved out of line (`unordered__tree`,
vu_ap_tree_f/_i in the runtime, instead of a while loop copied with each copy), the pool's counter
atomics removed, the chunks called directly instead of through vu_par_run_auto, the arguments' addresses
taken from copies: each left 6.56-6.57 G. (The tables were measured before the tree moved out of
line; after it, sn 4096 is 6.567 G and red's kernels the same instructions.)

Attack rounds:

1. Lengths and boundaries (1180: 0, 1, 4095, 4096, 4097, 8192, 8193, 40961 from -3000, 100003, 250001
   passes, two Float sums and an Int counter), panics (1181: four failing passes in different chunks,
   the first in order wins; 1182: a pass that would run for hours after the failing one; 1183: a
   stack overflow in a later chunk), bodies with effects (1184: print, a printing callee, `last = i`,
   a push, `&cnt`, a var receiver, eprint, a function value: all in order, output exact), nesting
   (1185: inside par for rows, a par for in a callee, unordered in unordered, a task beside main),
   six tasks at once (1186), closures (1187), the chunks' tree overflowing an Int sum where the running
   sum wouldn't (1188), division by zero before an overflow and an index out of bounds (1189). Every
   Float result's bits equal a Python model of the chunk rule. Found: **a hang** (1183, in a debug
   build): when the caller's own chunk overflowed its stack, `vu_report` jumped out of the signal
   handler to the chunk's catch, leaving SIGSEGV blocked, and the next overflow spun forever; the
   handler now never jumps (a worker parks, the caller reports). **par for in a nested function**
   (1187's first draft: the compile error above, in main too). And the --pure masking above, while
   designing which functions may run on threads.
2. Speed (red.vu, sn.vu, mv.vu against main): the three costs above (lane 0, list headers, the lost
   hoisted copy), fixed; the spectral-norm one remains.
3. Bodies that read outside values every way the checker must allow (1190: an own parameter given an
   outside Str, a struct function on an outside element, a borrowed optional, a match on an outside
   enum, an interface value's method, Float methods, map lookups with keys built in the body, a local
   struct changed through var functions, sorted() of an outside list). Found: Float methods
   (`x.floor()`) kept a loop on one thread ("it calls the method floor"), too cautious; now allowed.
4. Many chunks (1191: 489, 301 and 1025 chunks, an odd one out on many levels, a start of 1e16), an
   exported function in a --lib build whose loop panics (caught, returned as its error, and the next
   call works), `--memo-force term` on 1180, an OpenMP build (VU_PAR_OMP=1: in order, the same
   output): found nothing.

All 12 new tests pass run_targeted (ASan/UBSan with malloc and with Vu's pools) and tests/try.sh (ASan,
same output, no C warnings); all of them and the changed unordered tests (1064-1067, 1073-1075) pass
under ThreadSanitizer (`CC=clang vu build --tsan`) with all threads and with 2, exit codes checked,
except 1183, which TSan kills on macOS as it does the existing stack-overflow tests (348). run_mt.sh
and run_targeted.sh now include unordered loops in their TSan runs. The C main's compiler and this
one emit for the 620 targeted tests and examples without an unordered loop differs only in the
runtime's text (one identical diff for all). Not measured on Linux or x86; wasm builds not tried
(no zig here). Memory: a loop of n passes keeps n/4096 partial results a sum (and n/4096 bytes on the
pool): 2 GB for a loop of 2^40 passes.

### Round 5: the spectral-norm cost (branch idea-auto-par)

Asked to remove it. Bisected on the emitted C (each step measured with instructions retired, sn.vu
at 4096 and 5500 on one thread, snt.vu at 8000 with par rows; main: 5.77 G, 10.40 G, 21.48 G):

- **The cause at 4096 (one chunk, so the chunks' code never runs): the chunks' calls shared the
  one-chunk loop's copies of `a()`.** The range proofs make a copy of a function a loop calls for
  the facts proved at the call (`fn_a__nc9`); the chunks' copy of the body asked for the same facts
  and got the same copies. With callers in both the row loop and the chunks' function, clang no
  longer knew, seeing every call, that `i + j` can't be negative there, and divided `(i + j) *
  (i + j + 1) / 2` with a signed division (74 instructions per 8 passes against 66). Proof: in the
  emitted C, giving the chunks' functions renamed duplicates of the copies took 6.39 G to 5.69 G.
  Now the chunks' code gets copies of its own (`g.chunk_keys`, the key prefixed in rp_plan).
- **The chunks' code also had to leave the function.** With separate copies but the chunks' code in
  place (in the row loop's hoisted and checked copies), still 6.44-6.57 G. The else branch is now a
  function of its own (`cold_else`, c4_stmt.vu), handed the variables it names in a per-thread block
  (`vu_cold_box`) and handing the sums back: any address of the caller's (even of a copy on its stack,
  even a struct argument the ABI passes by address) reaching the call put 6.39 G back. Two dead ends on
  the way: `__attribute__((cold))` on it compiled a sequential chunk loop inside it for size (snt 3.5x
  slower), and malloc for the block was suspected and replaced, though the slow run it was blamed for
  turned out to be a first run's noise.
- **Chunk 0 now runs in place.** The rest was the chunk function itself, whose 8 partials run from the
  chunk's start (a variable) and where clang again lost `i + j >= 0` (sn 5500 still 12.1 G). The loop
  now runs chunk 0 (`LO .. LO + min(HI - LO, 4096)`) with the one-chunk code, in the caller, always,
  and only the chunks after it in the chunks' code; a loop of one chunk is that code alone, as before.
  Same result (chunk 0 started at the sum's value either way). sn 5500: 12.1 -> 10.87 G.
- **What else was tried.** A box from 0 for the range proofs' guard in the 8 partials when it proves
  as much as a signed one (kept: it tells clang the values aren't negative); `if (t < lo)
  __builtin_unreachable()` on the partials' counter (kept only for bodies that divide or call one of
  the program's functions: said always, it stopped clang vectorizing a plain sum's chunks, 1.8 times
  the instructions); counting the chunk's passes from 0 (worse, reverted); the sequential chunks of a
  loop that can't use the pool in place instead of in their function (kept: snt 23.99 -> 23.58 G).

Measured again (same machine and method as above, load 2.3-3.0, medians of 5):

| | main | before round 5 | now | Rust |
|---|---|---|---|---|
| spectral-norm 4096, one thread | 5.77 G | 6.57 G | 5.73 G | |
| spectral-norm 5500, one thread | 0.514 s, 10.40 G | 0.576 s, 12.50 G | 0.531 s, 10.87 G | 1.153 s, 13.33 G |
| spectral-norm 8000, par rows | 0.146 s, 21.48 G | 0.160 s, 25.48 G | 0.153 s, 23.58 G | 0.400 s (10 threads), 28.23 G |
| matrix-vector 2000 x 2000 x 300 | 0.194 s, 2.24 G | 0.196 s, 2.25 G | 0.193 s, 2.26 G | 1.069 s, 3.39 G |

So spectral-norm is now 3% slower than main at 5500 (4.5% more instructions) and 5% at 8000 with par
rows (10% more instructions): not within noise. What's left is the chunks after the first, whose 8
partials (in the chunks' function, or in place for a loop that can't use the pool) still divide with
a sign: 1404 of 5500 passes a row, 3904 of 8000. Not fixed. The kernels kept their gains (kernel
time, main / auto-par / Rust / rayon): sum 10M x 20 0.0263 / 0.0165 / 0.1872 / 0.0242 s, dot 0.0514 /
0.0297 / 0.1893 / 0.0287, sum of squares 0.0263 / 0.0167 / 0.1874 / 0.0245, sqrt and divide 0.1138 /
0.0338 / 0.1915 / 0.0296; dot 1M x 200 0.0490 / 0.0327, sqrt and divide 1M 0.1158 / 0.0347; at 100K
passes every kernel within 2% of main (sum 0.215 / 0.223 G instructions). The C for the 620 targeted
tests and examples without an unordered loop still differs from main's only in the runtime's text.
Tests: the 109 unordered, autopar and par targeted tests pass run_targeted, the new ones try.sh, and
the autopar and unordered ones TSan (all threads and 2; 1183 excepted as before). Every result's bits
are unchanged (the tests' Python models).

## Parallel maps and filters (branch idea-par-map)

A plain `for` loop that builds lists now runs on Vu's thread pool by itself when nothing could tell,
with the same lists in the same order: `for x in xs: out.push(f(x))`, `for i in 0..n: out.push(g(i))`,
a filter (`if p(x): out.push(x)`), a partition onto several lists. There is no keyword: Vu knows that
a pass can't touch anything another pass sees (values never alias, and `vu check --pure` proves the
calls pure), which a Rust or Go compiler can't assume of an ordinary loop (Rust needs rayon's
`par_iter`, Go goroutines written by hand). Vu has no list comprehension or `.map` (std/data's
helpers take closures, which the rule leaves out), so the loop is the form.

**The rule (SPEC.md, "Parallel maps and filters").** The parser (`parmap_wrap`, c1_front.vu) keeps
a loop as written and, beside it, its parallel form, when the loop is `for i in a..b` (`a` and `b`
names, numbers, fields and `+ - *` of them, so evaluating them again costs nothing) or `for x in xs`
(`xs` a variable or fields of one), its outputs are lists from outside that it pushes onto in
statements and names nowhere else, it has no `break`, `continue`, `return`, `?`, `fail`, closure or
`par`, and a pass does some work (`pm_work`: a call other than a few built-ins, a loop, a string
built). The checker (`s_parmap`, c4_stmt.vu) compiles the parallel form only when the outputs are
lists and the body passes autopar's rules (`ap_walk`: it writes only its own variables, calls only
pure functions and effect-free built-ins, names no handle), outside a `par` loop and an OpenMP
build; otherwise it compiles the loop as written, the same node, so what is keyed by its id
(prefetches, `each_as_range`) applies as before. Only one of the two is ever compiled. `vu check
--checks` notes each such loop: "its chunks go to the pool when chunk 0 shows the rest would take
over 0.2 ms", or "kept in order on one thread: it calls print()", "it uses d other than to push onto
it", "its passes do too little to be worth threads", ... (run_cli.sh checks 1347's and 1341's).

**The parallel form.** Chunks of 4096 passes, as an unordered loop's. A loop of at most 4096 passes
runs as written (`vu_pm_nch`: one test). A longer one runs chunk 0 in place onto the outputs, timed
(in a function of its own, `cold_else`, as autopar's chunks are, so the loop as written stays small
enough to inline); if at least two chunks are left and at chunk 0's rate they would take more than
0.2 ms (`vu_pm_go`: more than one thread, not in a par loop's chunk, not in an exported function),
they run as a `par for` over chunk indexes through autopar's `vu_par_run_auto` (the first of them
timed again on the loop's thread, a panic caught on the pool, the first failing chunk run again on
the loop's thread), each onto lists of its own (`parmap__empty`), which `parmap__join` then moves onto
the outputs in chunk order (one reserve, a memcpy a chunk, the chunks' buffers freed); otherwise the
rest runs in order onto the outputs. Each output gets the same elements in the same order either way.
Over a list of plain elements, the chunks off the pool are index loops (`pm_as_index`, as
`each_as_range`: the element a copy, the index unchecked), so a push of many elements at once still
applies; over other elements they loop over a view, `xs[lo..hi]`, which binds `x` as `for x in xs`.

**Benchmarks** (bench/round4/par_map/run.sh: pm.vu's kernels, a map of a range calling a Collatz
step count, a filter of a range by trial division, a map over a list making a Str each, and a map of
two operations a pass; Rust in order and with rayon's `par_iter` (1.5.3, built offline from the
local registry), Go 1.22 in order and with goroutines (one part per CPU, a preallocated slice for a
map, a slice per goroutine joined in order for the filter). Median of 5 alternated runs, wall
seconds and instructions retired; the same output from every program. M1 Max, 10 cores, load average
10-11 during the run, about ten agents sharing the machine, so the parallel times are noisy:

| kernel, n x reps | origin/main | branch | branch, 1 thread | Rust | rayon | Go | goroutines |
|---|---|---|---|---|---|---|---|
| collatz 2M | 0.42 s 2.94G | **0.07 s** 2.41G | 0.45 s 2.86G | 0.30 s 2.01G | 0.05 s 2.03G | 0.43 s 2.35G | 0.09 s 2.12G |
| primes 3M | 0.15 s 2.28G | **0.03 s** 2.28G | 0.15 s 2.12G | 0.16 s 1.32G | 0.03 s 1.34G | 0.14 s 1.48G | 0.04 s 1.49G |
| strs 3M | 0.11 s 1.52G | **0.05 s** 1.60G | 0.12 s 1.76G | 0.25 s 4.54G | 0.08 s 4.55G | 0.29 s 5.96G | 0.09 s 4.61G |
| cheap 10M | 0.06 s 0.37G | 0.06 s 0.37G | 0.06 s 0.38G | 0.06 s 0.25G | 0.06 s 0.30G | 0.12 s 1.25G | 0.09 s 0.89G |
| collatz 1000 x 3000 | 0.71 s 4.86G | 0.68 s 4.84G | 0.69 s 4.85G | 0.20 s 1.33G | 0.28 s 4.09G | 0.23 s 1.44G | 0.16 s 1.65G |
| primes 1000 x 20000 | 0.06 s 0.89G | 0.06 s 0.89G | 0.06 s 0.90G | 0.06 s 0.74G | 1.49 s 19.25G | 0.07 s 0.78G | 0.22 s 2.12G |
| strs 1000 x 3000 | 0.06 s 0.76G | 0.06 s 0.79G | 0.06 s 0.80G | 0.17 s 3.05G | 0.34 s 5.83G | 0.20 s 3.24G | 0.18 s 3.47G |
| cheap 1000 x 20000 | 0.09 s 0.46G | 0.09 s 0.47G | 0.10 s 0.48G | 0.09 s 0.32G | 1.12 s 15.21G | 0.16 s 1.09G | 0.20 s 1.51G |
| collatz 20000 x 150 | 1.06 s 6.77G | **0.37 s** 3.16G | 1.05 s 6.73G | 0.30 s 2.00G | 0.09 s 2.53G | 0.43 s 2.12G | 0.10 s 2.10G |
| primes 20000 x 1000 | 0.19 s 2.21G | 0.17 s 2.02G | 0.18 s 2.03G | 0.18 s 1.39G | 0.21 s 4.36G | 0.18 s 1.45G | 0.10 s 1.78G |
| strs 20000 x 150 | 0.06 s 0.79G | 0.07 s 0.88G | 0.07 s 1.03G | 0.23 s 4.25G | 0.12 s 4.91G | 0.23 s 3.88G | 0.07 s 3.60G |
| cheap 20000 x 1000 | 0.09 s 0.45G | 0.09 s 0.45G | 0.10 s 0.46G | 0.09 s 0.31G | 0.23 s 3.17G | 0.15 s 1.14G | 0.12 s 0.79G |

Big inputs: 2.2 to 6 times as fast as origin/main, about as fast as rayon and the goroutines (Vu's
maps keep their order with no code for it). Loops of 1000 passes never leave their thread and cost
what they did (within 4% of the instructions); `cheap` is never parallel (too little work a pass), so
it is the same everywhere. Rayon pays thousands of times over for its small loops (1.49 s for 20M
tiny passes): Vu's timed first chunk is what keeps the pool asleep there. Two costs are left, both
measured:

- A program with a parallel map runs its Vu code on several threads, so the runtime's per-thread
  state (free lists, drop depth) is `__thread`, not the plain statics of `VU_ONE_THREAD`, and on
  macOS each access is a call (`_tlv_get_addr`). pm.vu's Str kernel at 1000 passes, which never uses
  the pool: 0.79G instructions against 0.76G (+4%); the branch's C compiled with `VU_ONE_THREAD`
  defined is within 0.4% of the loop as written (`VU_PARMAP=off`) at 4096 passes. Linux's thread-locals are cheap; not measured there. `pm_work`
  keeps a program whose maps are all a few operations a pass (`cheap`) on one thread, as before.
- When the timing says no (or with one thread), the chunks run in order in the function moved out of
  line, and there the Str kernel took 20% more instructions than the loop as written inlined into
  `main` (strs 20000 x 150 with `VU_THREADS=1`: 0.95G against 0.79G, with the runtime's statics in
  both; the loop's C is the same, clang compiles it differently out of line). Keeping that code in
  place instead (no `cold_else`) cost the loop of one chunk 28% (1.03G against 0.80G at 4096
  passes), and no `__builtin_expect` 26%: both left out. Not solved.

Other programs: bench/design's struct-of-arrays programs build to the same split lists as before
(soa.vu, soa2.vu, soa3.vu, soa_hc.vu: 15, 25, 20 and 16 lines naming `_soa`, as on main);
mandelbrot 8000 (its pixel loop is a map) is within noise of main's instructions (12.96-13.03G both);
of the other examples none has such a loop. vlint (ts/) gets the parallel form on 256 of its loops
(1,788 stay as written: an effect, a `continue`, a map, a call through a value, too little work...); its
speed on the corpus wasn't measured (the corpus is a checkout this round can't touch). The
compiler's own loops: none.

**Found on the way, fixed (it was in idea-auto-par too):** a panic in a chunk that ran again on the
loop's thread (or in chunk 0, moved out of line) had a backtrace naming the loop's line in its
function instead of the line in the loop, since par chunks and moved code don't write the frame
(targeted/1181 named line 14, its loop, not 15). Such code now writes the line in the function's
frame through `vu_top` (`VU_AT_TOP`, and `VU_AT_PAR` only while no chunk is on the pool, whose threads
share that frame), so 1181, 1342 and 1355 name the push's or the sum's line (run_cli.sh).

**Attack rounds.**
- Round 1 (1340-1351: lengths 0 to 100003 and negative ranges against a Python model, the forms,
  panics in chunk 0, chunk 1 and on the pool, a later pass that hangs, a stack overflow, effects that
  keep the order, nesting with par and unordered loops, six tasks at once, nested functions, generics,
  a var parameter, a type with a `push` of its own, reads of everything outside). Found: (1) wrapping
  a loop hid a `?` in its header from `hoist_tries`, and the compiler couldn't build itself: only loops
  that pass the parser's rules are wrapped now; (2) the struct-of-arrays rewrite was turned off for any
  program with such a loop (soa.vu, soa2.vu and soa_hc.vu lost their split lists), since the uncompiled
  form's names had no types: the rewrite now judges the loop as written and keeps the parallel form
  only where it leaves that loop alone (1353); (3) mandelbrot took 0.2-0.9% more instructions: chunks
  looping over views lost `each_as_range`'s push of many elements at once, and a loop of two chunks
  built per-chunk lists with no pool to run them (`pm_as_index`; the pool only for two chunks or
  more); (4) a program whose maps were all a few operations a pass lost `VU_ONE_THREAD` and took 13%
  more instructions on one thread (`pm_work`). My own test mistakes: a Python model with Python's `%`
  on negatives, an `or` that short-circuited the failing index, and tests printing several lines.
- Round 2 (1352-1355: plain structs and Floats as index loops, a body naming its list, ranges from
  expressions, an output's length as the range's end, outputs of optionals, enums, maps and lists,
  struct-of-arrays, trees built and dropped on the pool, backtraces; and 14 programs with errors in
  such loops, whose messages are byte for byte origin/main's). Found: (5) the backtrace above; (6)
  run_cli.sh's autopar count of "its chunks run on threads" counted my notes too: reworded.
- Round 3 (every parallel-map test built optimized and run with 1, 2, 3 and all threads, with
  `--malloc`, with `VU_PARMAP=off`, and in an OpenMP build (`VU_PAR_OMP=1`, where they run as
  written); `for _ in ...` over plain and Str lists): found nothing.

Tests: targeted 1340-1355 pass with the rest (`run_quick.sh ""`); try.sh's ASan/UBSan and C audit are
clean on each; each ran under ThreadSanitizer with all threads (no races, the right output or panic)
except 1346, a stack overflow, which TSan on macOS kills with SIGKILL, as it does autopar's 1183.
run_targeted.sh now runs the parmap tests under TSan in CI too. `VU_PARMAP=off` (at build time)
compiles every such loop as written, for measuring. Not handled: outputs that are fields
(`s.items.push(x)`), `for i in a..=b` and `by`, a range end with a call or an index, a pass that
overflows the loop's own thread's stack while the pool runs (the message is right, the backtrace's
line may be the loop's), what a failed chunk allocated (the program is stopping), and the two costs
above. Spectral-norm's cost against main (idea-auto-par's open problem) is untouched by this branch:
sn.vu 5500, 3 runs, 10.40G instructions on origin/main, 10.87G on idea-auto-par merged with main,
10.86G here (its C differs from idea-auto-par's only by `VU_AT_PAR` lines, empty in optimized builds).
## Narrow Int lists (branch idea-narrow-lists)

An `[Int]` whose values all fit in 1, 2 or 4 bytes is kept that narrow, chosen as the program runs and
widened in place by the first value that doesn't fit. Rust and Go can't: their `Vec<i64>` and `[]int`
may be seen through a slice or a pointer anywhere, while a Vu list's buffer is its owner's alone
(values never alias), so its layout is the compiler's business, as `[Bool]` kept as bits and the
struct-of-arrays rewrite already are. bench/round4/narrow_lists/NOTES.md has the design and every
table.

- **Which lists** (nl_ok, nl_uses in c4_stmt.vu): `var xs: [Int] = []` or `var xs = [v] * n` whose
  name the rest of its block uses only as `xs[i]` (read, stored, `op=`), `xs.len`, `push`, `pop`,
  `truncate`, `reserve`, `sort` and `for x in xs`, or passes to a borrowed `[Int]` parameter of a
  function that does the same (nl_prepare in c5_build.vu, the largest such set; the call goes to a copy
  of the function made for it, `name__N<k>`, taking the list and its width). Anything else keeps it a
  list.
- **The layout** (vu_nl in rt/runtime.c): the buffer, its length and capacity, and the width in a C
  local of its own that every operation that can change it returns, so the C compiler sees where it
  changes. A list is looked at once, at 2^20 elements (after a loop that pushed it there, in its own
  buffer; or in the push that gets there); `[v] * n` that big starts narrow. A value that doesn't fit
  widens it (every element copied; at most three times).
- **Loops** (nl_versions): a loop naming such lists is made in copies chosen before it runs by their
  widths, for the most used lists (at most 16 copies a loop nest, plus one with every list at 8 bytes
  when some get none). A list the loop only reads is read at a fixed width in each copy (the sums
  vectorize); one it changes gets an 8-byte copy, the loop as it always was, and copies that guess a
  narrower width, each access testing the guess still holds. Small lists never narrow and run the
  8-byte copy. Sorts sort at the width; gathers, lookups and inserts fetched ahead read a narrow index
  list at its width. `vu check --checks` notes "xs is kept narrow" on the loops that read one;
  `VU_NL=0` builds without it.

Measured on the M1 Max at load 2-5, medians of 5 alternating runs, identical output, twins written as
a Rust or Go programmer would (`Vec<i64>`, `[]int`):

| program | origin/main | this branch | Rust | Go | vs main | instructions main / branch / Rust / Go | RSS main / branch |
|---|---|---|---|---|---|---|---|
| sum: 16M values < 1,000, 20 scans | 0.084 s | 0.068 s | 0.084 s | 0.229 s | **1.24** | 1.01 / 1.29 / 1.08 / 4.78 G | 124 / 124 MB |
| hist: 16M values 0..255 into 256 counts | 0.060 s | 0.057 s | 0.059 s | 0.064 s | 1.05 | 1.44 / 1.56 / 1.67 / 2.82 G | 124 / 124 MB |
| gather: xs[idx[i]], 16M, in a function | 0.152 s | 0.154 s | 0.173 s | 0.163 s | 0.99 | 1.07 / 1.33 / 0.89 / 2.02 G | 248 / 248 MB |
| sort: 8M values < 2^31, 3 times | 0.163 s | 0.104 s | 0.324 s | 1.776 s | **1.57** | 2.44 / 2.09 / 4.63 / 10.54 G | 124 / 93 MB |
| graph: BFS over flat lists, 4M vertices, 32M edges | 2.588 s | 1.639 s | 2.078 s | 1.993 s | **1.58** | 3.31 / 4.93 / 2.28 / 3.89 G | 339 / 301 MB |

Under load (10-14, the other sessions taking memory bandwidth) sum gained 1.76x. The gather and the
histogram gain nothing: the first waits on xs's random reads (already fetched ahead), the second on its
counts' read-modify-write. Small inputs (below the threshold): sum, hist, gather and sort at 10,000
elements run the same instructions and time as main; graph.vu at 10,000 vertices is 4% slower
(0.219 s against 0.210; clang spills four lists' fields in the inner loop of a function made of 13,000
lines of C by the copies) and 5% at 500,000 (its targets narrow, its distances don't yet). The
threshold: with 32,768 a 100,000-element sum narrowed and lost 15%; at 2^20 (8 MB) 1M is even, 2M 1.14x,
4M 1.21x. Costs: more instructions wherever a list narrows (narrow loads are widened; the look after a
pushing loop is a pass; a loop that changes a narrow list tests its width), and code size (graph.vu's
C 4,700 lines to 13,300, clang 0.24 s to 0.76 s on it). Not measured on Linux or x86.

Not handled: lists of lists (`[[Int]]`), `[Int]` fields and map values, lists returned, moved, sliced,
captured, given to `par`, tasks, JSON, FFI or builtins, initializers other than `[]` and
`[literal] * n`, functions chase_loop interleaves or that take a function value (their lists stay
lists), and unsigned widths (0..255 takes 2 bytes).

Attack rounds. Round 1 (1380-1394): every width's ends and one past them, pushed and stored, up to
Int's ends; sorts at each width, reversed, after a widening; reads and stores one past the end (the
store's value would have widened it), `op=` overflow, a shift past 63, `[0] * n` too large (the same
messages); two read lists and a changed one in nested loops, a store in an inner loop widening a list the
outer loop reads; a tried loop failing on its last pass; break, continue and a return inside pushing
loops; the wrapping and bitwise `op=`; a push narrowing mid-loop then widening twice; lists used as
lists (passed, sliced, moved, assigned, captured, `par`, `&xs[i]`); gathers big enough for the prefetch
with a widening mid-gather; a breadth-first search small and big. Found nothing (my own test mistakes
aside). Round 2, after function copies, guessed widths, pop/truncate/reserve and the prefetch paths
(1396-1399, and a differential run against origin/main's output of every program in tests/, examples/
and bench/ that keeps a list narrow, servers left out): found two. The owned-value Int-key map
template (map_io.c) lacked the narrow-key prefetch (vu_mpfn; ts/vtsc and vlint didn't build, nor 1084);
chase_loop inlined a call taking a narrow list and read its buffer as 8-byte Ints (1101 crashed, 1108
printed wrong sums: clang only warns about the pointer type, and Vu builds with -w), so those functions
now take lists as lists. Found reading the code in that round: a list narrowed in its own buffer kept
room for 8 times its elements, which a widening to 8 bytes then allocated in full (now half as many
again as it holds; tests/memory/narrow_list.vu checks it on Linux). Also found by the benchmarks, not the tests: the
first version turned off each_prefetch, ins_prefetch and fused pushes for narrow lists (pf_map.vu 0.165
to 0.298 s); they now read a narrow list at its width. Round 3 (1395: an outer loop guessing a width
while its inner loop widens the list, a loop sorting what it reads, a copy of a function called inside
a loop copy, `?` and a struct built from narrow reads, pops and a truncate): found nothing. Since round
2, every program that keeps a list narrow is also compiled with clang's incompatible-pointer-types
warning as an error; none fails. The last differential run: 136 programs (of the 141 that keep a list
narrow; the rest are servers), the same output, exit code and messages as origin/main. try.sh (ASan/UBSan, C audit) clean on every new test; the narrow
programs among the targeted tests pass in run_targeted.sh's sanitizer and pool modes; a run_cli.sh
check for the --checks note. Not run here: the full gate.

## Round 4 integrated (branch integrate-round4)

Eight round-4 branches merged onto origin/main (which had bench-go, idea-fusion and idea-tree-layout),
one at a time, each merge built to a fixed point and passing every targeted test and run_cli.sh (but
`build --static`, which can't work on macOS) before the next: idea-self-tune, idea-index-search,
idea-pure-hoist, idea-intern-str, idea-buf-reuse, idea-tiling, idea-par-map (with idea-auto-par),
idea-narrow-lists. None was skipped.

**Where two transformations meet a loop** (stmt in c4_stmt.vu), in this order: the spares of
buffers reused across passes (spare_prep) are made first, before narrow-lists' copies of the loop
(nl_versions) and index-search's two copies (lix_loop), which share them; then each copy gets its
own pure-call slots (ph_enter). In s_range: lix_range, chase_loop, ins_prefetch, then tile_loop.
`x in [...]`: one path per case, measured (below).

**Interaction bugs found and fixed** (each with its test):
- index-search on an [Int] kept narrow: lix_loop indexed the vu_nl buffer as int64_t, and a
  hand-written search returned a wrong position (22994980 instead of 994980). A narrow list gets no
  index. Test 1524.
- buf-reuse with index-search's or narrow-lists' copies of a loop: each copy made the spares in its
  own C block, dropped after the copies (undeclared identifier in the C). Spares come first and are
  shared. Tests 1522, 1524.
- buf-reuse vs narrow-lists: a `var xs: [Int] = []` made on each pass took the spare and was never
  narrowed (narrow's sort.vu lost its 1.57x). A narrow list now takes the spare's buffer itself and
  gives it back when its bytes are whole 8-byte elements (vu_nl_spare_put). Test 1528.
- par-map and auto-par vs pure-hoist: a par chunk's copy of a call has the call's node, so the chunk
  function referenced a slot out of scope (pure_hoist/rows.vu didn't compile) or recomputed on every
  pass what the loop in order computes once (outlier.vu: 2.24G instructions instead of 14M). Slots are
  never used in a par function, and a map or unordered loop with a pure call computed once for the
  loop (or once a pass, called in a nested loop) stays in order. Test 1527.
- tests/run_mt.sh compared stdout and stderr in its optimized run, so 1184 (which writes to stderr on
  purpose) failed there; it compares stdout only, as its TSan run does.
Checked and needing nothing: narrow lists in tiled nests (tile_loop reads them through nl_place,
with a store that widens a list in the middle of a tiled transpose: test 1525), next to parallel
maps and unordered loops (a list a map or a chunked loop names is never narrowed) and a tree laid
out for a loop over a narrow list (1526); a parallel map's body with a spare, a pure call, a literal
set and a hash-cached key (1523); an index and a pure call on one loop (1520). Narrow lists' prefetch
helpers use self-tune's values (VU_PF_AHEAD, VU_GPF_BYTES through VU_GPF_BIGN). Left fixed: tree
layout's RL_BYTES (8 MB, on main before self-tune) and narrow's VU_NL_MIN (2^20 elements), which
aren't prefetch thresholds.

**`x in [literals]`.** fusion's in_lit (a stack array scanned) and intern-str's in_literals (a chain
of `==`) both took Str literals; instructions on the M1 Max (identical output): keywords.vu (16 words)
chain 730M, scan 539M; with 8 words 485M / 491M; fusion's inset.vu Str part (8 words) 1938M / 2405M,
with 16 words 2101M / 2755M. Neither won everywhere, so Str literals (up to 64) are now a switch on
x's length with a memcmp per literal of that length: 523M, 497M, 1938M, 1950M (the fewest or within
2.5%). Numbers and consts stay with in_lit (Int: 1874M both ways; Int literals 1894M chain, 1875M
scan), as do Str lists past 64. Test 1521.

**Speed check** (M1 Max, other sessions running; each built by origin/main's compiler and by this
branch's, 2 alternating runs, median instructions retired and best wall, `/usr/bin/time -l`):

| benchmark | origin/main | integrated | wall main / integrated |
|---|---|---|---|
| index_search in_int | 14.54 G | 0.024 G | 0.93 / 0.00 s |
| index_search find_str | 28.19 G | 0.057 G | 2.46 / 0.00 s |
| pure_hoist rows | 19.19 G | 0.202 G | 1.11 / 0.04 s |
| pure_hoist outlier | 2.82 G | 0.014 G | 1.14 / 0.00 s |
| intern_str groupby | 2.29 G | 1.82 G | 0.35 / 0.29 s |
| intern_str keywords | 0.555 G | 0.523 G | 0.11 / 0.11 s |
| buf_reuse tl | 1.67 G | 1.32 G | 0.09 / 0.06 s |
| tiling mm (1024) | 22.64 G | 2.24 G | 4.19 / 0.18 s |
| tiling tr | 0.724 G | 0.414 G | 0.26 / 0.06 s |
| auto-par red dot 10M x 20 | 0.650 G | 0.701 G | 0.10 / 0.08 s |
| par_map collatz 2M | 2.94 G | 2.41 G | 0.39 / 0.06 s |
| narrow sort | 2.44 G | 2.09 G | 0.21 / 0.16 s |
| narrow graph | 3.34 G | 5.00 G | 2.64 / 1.76 s |
| narrow sum | 1.01 G | 1.29 G | 0.11 / 0.10 s |
| self-tune gath (M1: same thresholds) | 0.618 G | 0.802 G | 0.11 / 0.11 s |
| fusion grid, tree_layout tl | 2.19 G, 2.20 G | 2.19 G, 2.19 G | 0.26 / 0.26, 3.27 / 3.25 s |
| round 3: interleave bst | 5.13 G | 5.03 G | 1.00 / 0.98 s |
| round 3: interleave chain | 2.45 G | 2.63 G | 0.31 / 0.31 s |
| round 3: gather g3 | 4.14 G | 4.18 G | 0.49 / 0.51 s |
| round 3: strmap wc | 1.53 G | 1.53 G | 0.13 / 0.13 s |
| round 3: interleave ins | 4.14 G | 3.96 G | 0.52 / 0.52 s |
| examples/spectralnorm 5500 (par for) | 9.11 G | 9.11 G | 0.14 / 0.14 s |

Every output is the same but red's (auto-par's chunked sum changes a long unordered sum's last bits,
as its section says). Each branch's gain is there. keywords gains little over main because main's
in_lit already took most of it. tl keeps 0.06 s where its branch had 1.15 G instructions: as a narrow
list it runs the width tests (1.32 G), at the same wall time; without that, sort lost narrow's gain.
The instructions that grew (graph, sum, gath, chain: 1.08-1.50x) are narrow lists' copies and width
tests, with VU_NL=0 giving main's counts back (gath 622M, chain 2.47G) and no wall time lost, as the
narrow-lists section measured. Not re-measured here: auto-par's spectral-norm cost with `unordered`
rows (3-5% slower than main, its section), left as it is.

**CI's red runs, fixed.** Four failures (three also failing on their own branches' CI):
- 1081_data_shapes timed out compiling on x86 Linux: narrow lists' loop copies made std/data.vu's
  functions several times bigger (the test's C 23K lines on origin/main, 81K here; gcc 14 -O3 with the
  sanitizers 11.8 s for main's C, 31.6 s for this one, on this Mac). Narrow lists' copies are now
  budgeted: at most NL_FN_COPIES (32) in a function and NL_PROG_COPIES (64) in a program, after which a
  loop uses the general narrow accessors with no copies. 1081: 29.7K lines, gcc 15.9 s, clang 9.3 s.
  graph.vu keeps its gain (5.00 G instructions, 1.68 s), sort.vu and sum.vu are unchanged; caps of 16
  or 8 a function instead cost graph 17% more instructions and 2.1-2.4 s.
- 1309_lix_copies: clang -O3 with the sanitizers took 30 s on its fn_nested (31 s with origin/main's
  compiler, which makes no index copies, so the copies weren't the cause): vu_has_i64, the scan of
  `x in xs`, inlined with its checks into loops of 4 and 10 passes that clang then unrolled whole. In
  sanitizer builds the scan is no longer inlined (VU_HAS_ATTR): 3.1 s. Release builds inline it as before.
- 1342/1345 (parallel maps' panics) exited 1 instead of 101 under LeakSanitizer: what a chunk on the
  pool had allocated when a panic jumped out of it is lost. Once that has happened (vu_ap_lost), the
  panic that stops the program exits with _exit after flushing, without the leak check (vu_exit101).
- 1208_strpf_data_blocks timed out in its --san-pool run on ARM Linux. Measured there (a temporary CI
  step): 55 s alone with or without the parallel map (VU_PARMAP=off) and with 1 thread or 4, 47 s with
  VU_NL=0, and 55 s in the malloc run too, which passed: not a hang, just AddressSanitizer on those
  runners, but the pool run's timeout was a fixed 60 s, where CI gives the other run 120 on ARM
  (VU_TARGETED_TIMEOUT) for that reason. The pool run now takes the longer of the two.

Tests: all 1189 targeted tests (9 new here: 1520-1528), run_cli.sh (but `build --static`),
tests/run_tile.sh (100), tests/run_tune.sh over the prefetch, chase, gather, insert, tune, narrow and
new tests with every threshold forced and with the smallest and largest caches, tests/run_mt.sh over
the par, autopar and parmap tests and 1523/1526/1527 (2 rounds, TSan and optimized), try.sh on ten of the
branches' tests and every new one. Duplicate test numbers: only the old 827-847 ones and main's 1122
(a stray binary and C file committed beside 1122_gather_overflow.vu). Not run here: the full gate.

## Thread-locals without _tlv_get_addr on macOS (branch idea-tls-hoist)

On macOS a `__thread` variable's address is a call through its descriptor to `_tlv_get_addr` (12
instructions with two indirect branches) in every function that uses it. Profiling
bench/http/server.vu (VU_THREADS=1, wrk -t1 -c50) with `sample` put `_tlv_get_addr` at 140 of about
3,950 worker-thread samples for the JSON request (3.5%) and 56 for hello (1.4%), called from
`vu_sfree_`, `vu_str_reserve` (the string free lists), `vu_block`, `vu_wait_fd`, `vu_drain` and
`vu_wake` (the scheduler). Programs whose Vu code runs on one thread already keep that state in plain
statics (VU_ONE_THREAD), and on Linux an executable's thread-locals are one instruction away, so this
is for macOS arm64 programs with tasks, par loops or exported functions.

The hot thread-locals are now VU_FTL variables (rt/runtime.c): the string and list free lists
(`vu_sp`, `vu_lp`), the bump allocator (`vu_bm`), the stack bounds (`vu_th`), the scheduler state
(`vu_sch`, tasks.c: the current task, the timer heap, the stack pool...), and the generated node free
lists and drop floor (`vu_tl`, c5_build.vu). Each is still a `__thread` variable; a constructor also
makes a pthread key for it, checks that the slot written by `pthread_setspecific` is the one read
inline (TPIDRRO_EL0's table, what `pthread_getspecific` reads), and stores the variable's address
there for the main thread; the threads the runtime starts (task loops, the par pool, main's thread,
signals, DNS) fill their slots first thing (`vu_ftl_fill`). `name_p()` is one asm statement: load the
key, read the slot (six instructions, no call), and only if the key or the slot is empty (a thread C
code started, a thread whose key destructors have run, a failed check) fall back to the
`_tlv_get_addr` call clang itself would write. The asm has no inputs and no memory operands, so the C
compiler treats it as it treats a thread-local's address: computed once per function and hoisted out
of loops.

Why it's safe with tasks: the value may stay in a register across calls, exactly as the address of
a `__thread` variable already does with clang and gcc. That was already the rule the runtime depends
on: a task that has started never moves to another thread (`vu_steal` takes only tasks that haven't
run), and a par loop's body is a function of its own on each pool thread (OpenMP's threads are
foreign threads and take the fallback). So nothing new can be cached across a switch.

Two first versions measured worse and were dropped: a volatile slot read at every use (no CSE: a drop
read it four times where one `_tlv_get_addr` call had served the function), and a non-volatile read
with a C null check and slow path (strtasks +8.5% instructions: the check at each of 26 inlined
allocation sites could not be folded, where the `_tlv_get_addr` call had been hoisted out of the
loop).

Measured on the shared M1 Max (medians of 5 alternated runs, instructions retired and times from
`/usr/bin/time -l`; old = main's compiler c5ec5ffa, new = this branch; same output):

| program | old | new |
|---|---|---|
| strtasks (4 tasks building and dropping strings and lists, VU_THREADS=1) | 22.45 G, 1.27 s | **21.74 G** (-3.2%), 1.22 s |
| pingpong (17 tasks in a ring of channels, VU_THREADS=1) | 5.84 G, 0.58 s | **5.38 G** (-7.9%), 0.48 s |
| pingpong, every thread | 28.43 G, 4.82 s | **26.12 G** (-8.1%), 4.41 s |
| bench/mem/btp.vu 20 (binary-trees, depths in a par loop) | 16.28 G, 1.30 s CPU | **15.03 G** (-7.7%), 1.20 s CPU |
| bench/http hello: user CPU per request | 785 ns | **730 ns** (-7%) |
| bench/http json: user CPU per request | 9,461 ns | **9,080 ns** (-4%) |
| examples binarytrees 18, nbody, fannkuch 10 (one thread) | 2.849 / 0.873 / 1.346 G | the same (±0.02%) |
| the compiler checking itself | 4.906 G | 4.911 G (noise) |

The HTTP server's instructions per request are mostly the kernel's (`sendto`, `read`, `kevent`):
-0.7% (hello) and -0.9% (json) of the total; its requests per second moved within the noise of a
machine whose load halved them between two runs (hello 97.6k -> 98.5k, json 57.3k -> 57.7k). Not
measured on Linux: nothing changes there (`name_p()` is the variable's address, the same code as
before), which CI checks.

Attack rounds:
1. Targeted 1529-1532: 48 tasks on every thread allocating, sleeping and waiting on channels between
   allocations and frees; par loops inside six tasks and in main (pool threads' slots); a task that
   panics after a wait while eight others churn; own closures sent to task threads that build and
   drop 100,000-node chains (the drop floor and to-do list) and recurse 2,000 deep. Found nothing
   (try.sh: ASan/UBSan clean; run_mt.sh: TSan and optimized, 3 rounds each, clean).
2. Every thread on the fallback (the constructor's key creation skipped, then the fill skipped, in the
   emitted C, under ASan, on 1529/1530/1532/483/484): **a link error**: when the C code never took the
   variable's address, clang dropped the static `__thread` variable the asm still named. The variable
   (and the key, which only the asm reads) is now `used`. Also: the fallback call now runs 128 bytes
   below the stack pointer, in case a compiler keeps a red zone in a function it thinks makes no calls
   (clang and gcc don't on arm64; cheap insurance on a path taken once per foreign thread).
3. Split builds (run_split.sh, every targeted test in 2 to 40 parts), --lib from 1 and 8 C threads with
   ASan (run_lib.sh: the fallback on foreign threads, slots cleared as they end), --profile with tasks
   (run_profile.sh), memo builds (run_memo.sh: per-thread caches dropped by a key destructor) and debug
   builds (run_debug.sh): found nothing new.

Tests: run_quick.sh '' (1189 targeted, before 1529-1532 were added) passed; run_mt.sh 75 of 76 (754_http_ssrf
doesn't build with Apple clang here, no OpenSSL headers: the same with main's compiler); run_cli.sh all
but `build --static` (known on macOS); run_profile.sh's three hot.vu checks fail on this loaded machine
with main's compiler too (4 samples); run_net.sh needs Linux's /proc. Not run here: the full gate.

## from_json reads what the program reads (branch idea-used-fields)

Demand-driven decoding: the compiler knows which fields of each decoded struct the whole program can
read, and `from_json` fills only those. The rest are checked as before (same errors, same bytes,
same paths) but nothing is built for them, and when the text provably outlives everything decoded
from it, strings without escapes are views of the text instead of copies. Observable behavior is
unchanged: SPEC.md says unknown fields are skipped and every field is checked, and both still hold.

- **Which fields are read** (`g.fread`, recorded in `place` and `g_field` in c3_expr.vu, the only two
  places the compiler emits a struct field read): every `x.f` the program's generated functions
  contain (only reachable functions are generated, generic instances with their concrete types,
  closures, interface methods and tasks included), any place through a field (`o.n += 1` is a read:
  it can overflow), and every field of every type `to_json` writes (`json_full`). Enum payloads are
  always read in full. Nothing else in Vu sees a struct's fields: there is no struct `==`, printing,
  hashing or FFI of structs, and drops and moves don't care what a field holds, so an unread field is
  left zero. pg's `query_as` goes through `from_json` in a generic function and gets the same; there
  is no other generated decoder (CSV, forms and query strings are hand-written in std).
- **Checking without building** (rt/json.c, `vu_jchk_T` generated in c3b_calls.vu): `vu_jchk_Str`
  checks escapes, surrogates, control characters and UTF-8 as `vu_jdec_Str` does with no buffer;
  lists, maps, optionals and structs have generated checkers (a struct checker still reports missing
  fields; a map checker names an empty key `[0]`, as the decoder always has); an enum is read and
  dropped. Skipping an unknown field (`vu_jskip`) now goes through the same checkers: it used to
  decode and free every string and key it skipped.
- **Key dispatch** (`jfind`): each struct gets `vu_jf_T(key, len, nx)`: first the field after the last
  one matched (objects mostly list fields in order), then a switch on the key's length with a
  constant-size `memcmp` per name of that length. It replaces a chain of compares over every field.
- **Strings as views** (`jview_scan`, run per function before it's generated; `vu_jp.views`): for
  `let o = from_json(text, T)?` (or `else`) where `text` is a borrowed `Str` parameter or a `let` made
  by a call, and every use of `o` and of names bound from it (`for it in o.items`, `if c = o.coupon`,
  `let x = o.f`) is one that can't keep a string past the function: operands, conditions,
  interpolation, `+=` onto a string, borrowed arguments of user functions, `print`/`to_json`, Str
  methods that only look (`find`, `startswith`, ...), indexes, and anything whose type holds no Str.
  Returning, storing (`=`, `push`, a map key, a constructor, a list literal), `own`/`var` arguments,
  `&`, closures, `spawn`, other methods, `match` payloads and anything unknown count as escapes; the
  names must be declared once in the function, and the text a `let` that nothing moves or stores.
  Then a string with no escapes (UTF-8 included) is `{text bytes, len, cap -1}`: the runtime's
  existing view form, never freed and copied by anything that keeps it. Escaped strings and empty
  strings are decoded as before. The HTTP benchmark's `order()` qualifies; the compiler's own and
  std's uses don't (they return or store decoded strings), and get copies as before.

Measured on the M1 Max (shared, load 2.5-5.5), old = main at c5ec5ffa, medians of 5 alternating runs,
instructions retired from `/usr/bin/time -l`, identical output:

| program | instructions old -> new | wall old -> new |
|---|---|---|
| bench/http's order() (5.8 KB pretty JSON, all its fields read, 20,000 times) | 2,562M -> 2,287M (1.12x) | 0.14 -> 0.12 s |
| 50,000 records of 10 fields, 2 read (16 MB, indented), 5 times | 1,766M -> 1,372M (1.29x) | 0.12 -> 0.09 s |
| the same, every field read | 1,755M -> 1,658M (1.06x) | 0.12 -> 0.12 s |
| 50,000 records compact, 2 fields read | 1,606M -> 1,207M (1.33x) | 0.11 -> 0.08 s |
| 50,000 records compact, every field read | 1,594M -> 1,492M (1.07x) | 0.11 -> 0.10 s |
| examples/json.vu (its own parser, no from_json) on 2.4 MB | 204M -> 204M | same C |

Of the order() gain, views are 3% (2,357M without them): the rest is skipping without building
(the order has email, address, currency, item names and tags the program never asks for) and the key
dispatch. bench/http server.vu, POST /order, VU_THREADS=1, wrk -t1 -c50 -d10s on the same Mac, 5
alternating rounds: 69,703 -> 76,744 requests/s median (1.10x), the server at one full core in every
round. Programs without from_json/to_json compile to the same C (checked: nbody, binarytrees, json).
What's left in order(): sampled (before the views) with the decoders kept out of line, 54% is the
byte scans (whitespace 28%, string runs 26%, now one function each, `vu_jws` and `vu_jplain`), which
this branch leaves to the vectorization work; key matching was 4%, string copies 7%.

Not done: views for `match from_json(...)` and for a text that's a field or a slice (the text must be
a parameter or a `let` made by a call); names declared twice in a function stop the views when one
of them is bound from the decoded value (taint is by name); an unread field of a struct inside an enum
payload's own fields is still read (payloads are read in full).

Attack rounds. Round 1 (typed_part.vu and typed_part2.vu in tests/json, which read complementary
halves of typed.vu's Order: every error must be typed.vu's byte for byte, every value its fields, on
the model's mutated and ill-typed documents, 3,000-20,000 per seed, plain and pool+ASan builds; tests
1661-1665, module test 63): **found** that the map checker named an empty key `m` where the decoder
names it `m[0]` (the decoder's empty key has no bytes, so `vu_jpath` takes it for an index; the view
the checker had was a pointer). Fixed by naming it as the decoder does; 77 of 20,000 lines differed
before. Round 2 (strings as views, 1666-1668, under try.sh's ASan/UBSan/LSan with the text a temporary
freed and its memory reused before the results are read): returned, pushed, stored in a struct,
assigned out, moved to `own`, a map key (**found**: `m[d.id] = 1` was taken as a read of `d.id`; an
assignment's index into another value is now a store), sliced and returned, the `else` default, an
enum payload, a popped element, borrowing callees that return slices, strips and splits of the view
or store it; texts moved, stored, sliced or `var`. Round 3 (1669; typed_part2's output path moved
into a function so it decodes with views, run against typed.vu on all 8 seeds, plain and pool+ASan):
fields read only through an interface (dynamic and bound), a function value, a `Shared` value in a
task, a struct in an enum payload; a borrowing callee building a struct from a view: nothing found.

Tests: tests/run_quick.sh '' (1197 targeted, all pass), tests/run_json.sh (109, with
`detect_leaks=0`: macOS's ASan has no leak checker, so the script as written aborts every sanitizer
run here), tests/run_modules.py (58, the same change), tests/run_cli.sh (65 of 66: `build --static`
can't link on macOS, as before). Not run: the full gate.

## Scans 16 bytes a step; counters that only step checked once (branch idea-early-exit-vec)

Loops that walk a string one byte at a time until something happens (parsers, tokenizers, searches,
validators) now test 16 positions at once where the language can show that is exact, and while loops
whose counter only steps have their reads and sums checked once before the loop. Both are general
transformations of a loop's shape, not idioms: c4d_scan.vu.

- **Scans** (scan_while, scan_range): a while loop bounded by `i + c < B` (or `<=`, either way round,
  several bounds allowed: `i < a.len and i < b.len`) or a range loop `for i in a..b` gets, at the top
  of each pass, a skip over every position whose pass would only have stepped the counter. Which
  passes those are is worked out from the body itself, statement by statement for all positions at once
  (three masks: running and not yet stepped, stepped once, done): `i += 1` steps, `if`/`elif`/`else`
  split by their conditions, `continue` ends a stepped pass, `let c = s[i + k]` names a read, and any
  other statement (a call, an assignment, return, break, an inner loop) makes the positions that reach
  it unskippable. The conditions may be `and`/`or`/`not` and Byte comparisons whose sides are reads
  `s[i + k]` of a Str or `[Byte]` variable or Bytes that are the same on every pass (literals, Byte
  variables, consts). So `while i < n and s[i] != c`, `for i in a..b: if s[i] == c: return i`, a
  search for one of several bytes, a mismatch between two strings, a skip over whitespace or identifier
  bytes, a count that only does something at some bytes (`if s[i] == 'a': n += 1`, skipping the
  others), and bench/http's `head_end` (`if buf[i + 3] != '\n': i += 1 elif ...`) are all handled by
  the same code. Not handled: loops whose test calls a function (never changed: each call happens
  once a position, in order), reads at an index that isn't the counter plus a literal, struct fields,
  `[Int]` lists (narrow or not), Int comparisons in the test, a `var` binding the read.
- **The skip** (scan_code, vu_b16 in rt/runtime.c): GCC/clang vector types, so one C source serves
  SSE2 (x86-64), NEON (ARM64) and plain 64-bit words elsewhere (the same code, in two words); only
  "do all 16 hold" and "how many from the first" use intrinsics, under #ifdef with a portable fallback.
  The blocks run only when every position in them satisfies the loop's bounds and every read is inside
  its string, so no skipped pass could have failed or overflowed; the pass at the stop runs as written,
  and so does any pass whose reads might leave the string: an index or overflow failure happens at
  the same pass with the same message. The skip is tried only when the pass at the counter itself
  would only step (one byte's test first: a one-byte whitespace run then costs a byte, not a block),
  and the next block's address never waits for this block's test (the first version did, a chain of
  about 15 cycles a block: findbyte.vu got slower, 0.84 to 1.12 s, with 8 times fewer instructions).
  The last block start is computed once before the loop when the loop can't change what it depends
  on. `vu check --checks` notes "passes that only add 1 to i skipped 16 at a time, testing s in
  blocks" (for a range loop "passes that do nothing ..."); `VU_SCAN=0` builds without scans or the
  hoisting below.
- **Counters that only step** (step_hoist): a while loop bounded by `i + c < B` whose body changes i
  only by `i += 1`, at most once on any path through a pass and never in an inner loop, keeps i within
  [i0, B - c]. With B steady and checked against the lists' lengths once before the loop, reads
  `xs[i + k]` are unchecked in the hoisted copy (k <= c - 1, or k <= c where no step can come before
  the read in the pass; one less for `<=`; reads in conjuncts before the bound stay checked), and so
  are `i + k`, `i - k` and `i += 1` (i0 >= -2^60, B <= 2^60). The condition is generated again inside
  the hoisted copy so its sums are unchecked too. Not applied to loops that already skip: their passes
  as written are few each time the loop starts, and the test before the loop cost more than it saved
  (bench/scan/tokens.vu 7% more instructions with both).
- `vu_str_at` was already inlined in release builds (no call in the optimized code of server.vu, with
  or without `--profile`'s flags); its cost was the two comparisons each read made, which the above
  removes or skips.

Measured on the M1 Max (load 6-7: other sessions running), medians of 5 alternating runs, the same
output, origin/main's compiler (c5ec5ffa) against this branch's (bench/scan/*.vu are new):

| program | main | branch | time | instructions main / branch |
|---|---|---|---|---|
| bench/scan/findbyte.vu (find a byte, a for that returns, a mismatch; 64 KB) | 0.85 s | 0.06 s | **14.2x** | 15.75 / 1.49 G |
| bench/scan/header.vu (head_end and content_length on a 40- and a 600-byte head) | 1.69 s | 1.02 s | **1.66x** | 23.99 / 15.08 G |
| bench/scan/skipws.vu (word count over runs of 1-32 spaces) | 0.36 s | 0.32 s | 1.12x | 3.52 / 1.27 G |
| bench/scan/tokens.vu (a tokenizer: tokens of 1-13 bytes, strings, comments) | 0.61 s | 0.61 s | 1.00x | 7.37 / 5.33 G |
| ts/toks.vu (vlint's lexer alone on the repo's 2,115 .ts/.js files, 3 times) | 0.56 s | 0.55 s | 1.02x | 7.40 / 7.42 G |
| examples/json.vu on a 26 MB pretty-printed file | 0.08 s | 0.08 s | 1.00x | 1.442 / 1.449 G |
| binarytrees 18, nbody 1e7, spectralnorm 3000, nsieve 12, fannkuch 10, mandelbrot 4000, bench/memo | | | 1.00x each | within 0.1% |
| the compiler checking itself (vuc check vuc.vu) | 0.53 s | 0.53 s | 1.00x | 4.67 / 4.66 G |

bench/http (VU_THREADS=1, wrk -t1 -c50 -d10s, 5 alternating rounds, medians; the machine's load made
single runs vary by 40%, so read these as "no worse"): hello 103,084 to 109,598 requests/s
(117,140 to 124,789 per CPU-second), json 71,775 to 73,170 (72,500 to 73,909); server_std hello
101,759 to 103,736, json 61,979 to 65,811. A wrk request head is 40 bytes, so the scans have little to
skip there; the 600-byte head in header.vu is where they show.

Where it doesn't pay: tokens a few bytes long. The block's result comes through a chain of several
instructions (compare, reduce, count), longer than a few bytes' loop as written whose loads overlap;
tokens.vu runs 28% fewer instructions in the same time (its whitespace loop alone was 0.61 to 0.79 s
before the one-byte test first; its number loop, tokens of 1-5 digits, is still 4% slower on its own,
its string and comment loops faster). vlint's lexer: neutral. A pass counter that waited a few passes
before trying blocks (tried with 2, 4, 8 and 16) was slower everywhere than the one-byte test.

Attack rounds. Round 1 (1610-1625): every length 0-70 with the byte at every position, none, the last,
twice, from every start, for a while, a for, one of three bytes and a skip in a set; a bound past the
string with no match (the same panic at s[40]); a read at i + 5 past what `i + 3 < s.len` protects
(panic at s[38]); counters where i + 3 overflows and a bound of Int max (and Int min) that only the
reads can stop; UTF-8 contents (bytes above 127 unsigned, lead bytes, letters stopping at a
character); `[Byte]` lists found, skipped and compared at different lengths, a plain `[Int]` and one
kept narrow past 2^20 elements widened between scans; head_end's shape at the ends of strings and with
\r\n\r\r\n\r\n; continue and break in the step path, a pass that also counts, two steps in a pass, a
step of 5, a bound and a string the slow path changes, a Byte const, a counter starting at -3 with
reads at i + 3; a range loop past the end (panic at s[45]); a negative start (panic at s[-2]); tests
that call a function, through a var parameter, a method, a Byte function (each call made once a
position, in order); step_hoist's reads after the step (s[i + 1] after `i += 1` stays checked: panic at
s[30]), `<=` bounds, a bound past the string, i - 1000 near Int min (overflow); a test reading before
its bound, two adjacent bytes compared, a second string shorter than the bound (panic at b[37]). Found
nothing in the compiler (my own expected values were wrong three times). Round 2 (1626-1627), after
`let c = s[i + k]`: lets in one branch, typed, a var (not followed), a let then counted, range loops
with continue and break, a scan nested in another's slow path, a scan called from a closure, a var
parameter counter, a Byte the slow path changes, a scan in a par loop's body, a struct field, a
12-branch elif chain: found nothing. Every new test was also built with the portable path (NEON off),
with gcc 14, and for x86-64 (run under Rosetta: the SSE2 path): the same output.

Following `let` made two of round 1's reference loops (written with a let) scans themselves, which
the run_cli.sh check caught by counting; their tests now call a function in them, as the others do.

Tests: all 1207 targeted tests, run_cli.sh with a check for the --checks note (all 66 others pass but
`build --static`, which fails on macOS), try.sh (ASan/UBSan, the C audit) clean on every new test.
Not run here: the full gate, Linux (CI).

## Round 5 integrated (branch integrate-round5)

Three round-5 branches merged onto main (c5ec5ffa), one at a time: idea-tls-hoist, idea-used-fields,
idea-early-exit-vec. idea-regions was left out of this round. The only conflicts were CHANGELOG.md
(each branch adds its own section: all kept) and vuc_seed.c (taken from one side, then rebuilt by
compiler/build.sh, which reached its fixed point in one build). No source file conflicted: the
branches touch separate code (rt/runtime.c's thread-locals; c3_expr.vu and rt/json.c's decoding;
c4d_scan.vu, s_while and s_range in c4_stmt.vu, vu_b16 in rt/runtime.c). tls-hoist keeps its test
numbers 1529-1532.

Attack round on the interactions (tests 1540-1545; every one passes try.sh, ASan/UBSan clean and the C
audit without warnings, and gives the same output built with `VU_SCAN=0` and with `-DVU_NO_FTL`; the
task tests also pass 3 rounds under ThreadSanitizer): scans over strings made on each pass with slices
of them kept (1540); from_json in a loop, fields never read but still checked, views kept past the
pass (1541); 24 tasks scanning, decoding and allocating while they switch mid-pass, so a thread's free
lists (VU_FTL) serve many tasks in turn (1542); returns, break, continue and `?` from inside scanning
loops, and a decoded view returned from inside a scan of it (1543); a task panicking after a scan and
a yield while the others allocate (1544); 16-byte scans over from_json's views (they start anywhere in
the text and end just before it), every length 0 to 70, compared with an unscanned loop (1545). Found:
nothing. (An earlier version of this round, written while regions were still in, found nothing either.)

Measured on the shared M1 Max (load 1.3-3.8 from other sessions): instructions retired and peak RSS
from `/usr/bin/time -l`, medians of 5 alternated runs; old = main c5ec5ffa's compiler (built with
build.sh), new = this branch's; every output the same.

| program | old | new |
|---|---|---|
| the compiler checking main's vuc.vu (the same input) | 5.097 G, 398 MB | 5.136 G (+0.8%), 399 MB |
| the compiler checking its own source | 5.097 G | 5.115 G (+0.3%) |
| bench/scan/findbyte.vu | 15.77 G, 0.83 s | **1.52 G** (-90%), 0.07 s |
| bench/scan/header.vu | 24.01 G, 1.63 s | **15.10 G** (-37%), 0.98 s |
| bench/scan/skipws.vu | 3.54 G | **1.29 G** (-64%) |
| bench/scan/tokens.vu | 7.39 G | **5.35 G** (-28%) |
| examples: binarytrees 18, nbody 1e7, spectralnorm 3000 | 2.871 / 1.754 / 2.745 G | the same (±0.05%) |
| examples/json.vu on a 30 MB pretty-printed file | 1.832 G, 182 MB | 1.842 G (+0.5%), 182 MB |
| bench/mem recs 200000 10 | 2.350 G, 139 MB | 2.286 G (-2.7%), 150 MB (see below) |
| bench/mem btp 20 (a par loop) | 16.25 G | **14.99 G** (-7.8%; -7.6% against this branch built with `-DVU_NO_FTL`) |
| bench/http hello, req/s (wrk -t1 -c50 -d10s, VU_THREADS=1) | 184.8k | 185.2k (noise) |
| bench/http json, req/s | 70.4k | **82.0k** (+16%; 4 of 5 rounds above every old one) |

What got worse: examples/json.vu +0.5% instructions (it has no from_json; idea-used-fields measured
+0.2% on it); the compiler +0.3-0.8% (noise level). recs's peak memory varies run to run with main's
compiler (120 to 172 MB over 9 runs), so its +7.6% median is within that spread. The HTTP rates are
lower than the ~221k/73k measured on main earlier because the machine was busier (load 3.5); old and
new alternated, so the comparison stands. An earlier hello run at load 1.3, 5 alternated rounds:
220.2k old, 223.0k new.

Tests: tests/run_quick.sh '' (1226 targeted, all pass), run_cli.sh (66 of 67: `build --static` can't
link on macOS), run_memory.sh (8 of 8), the compiler built with `--san` compiles itself to the same C
as the seed. Not run here: the full gate; Linux is CI's.

## JSON scanned a word at a time (branch idea-rt-simd)

The decoder's two hot scans in `rt/json.c` now read 8 bytes at a time in a register: the end of a
plain run of a string (`vu_jplain`, which every string, key, skipped value and to_json's escaping
goes through: the first quote, backslash, control character or byte from 0x80, found with the usual
has-a-zero-byte trick, whose lowest flagged byte is exact) and runs of spaces in whitespace
(`vu_jws`: one compare when the next byte is a token, the first two bytes of a run one by one, then
8 spaces at a time).

Tried and measured slower: NEON (30% fewer instructions and 35% more time on M1: each 16-byte step
waits on moving its result back to a general register, and JSON's runs are mostly under 16 bytes);
finding the first non-space of a word with a count of trailing zeros (each step's address waits on
the last result, where a byte loop runs ahead on prediction); and the whitespace loop in a function
of its own (the call cost more than it saved: 0.61 s against 0.52 s).

Measured against main after round 5 (which already checks unread fields without copying them): M1
Max shared with other sessions, user time, medians of 3 alternating runs, all outputs identical:

| program | main | branch |
|---|---|---|
| bench/rtscan/jdocs R=1500 (256 different orders: indentation 2, 4, tabs or none; 3 to 40 items; `python3 bench/rtscan/gen_docs.py` first) | 2.03 s, 33.78 G instructions | 1.57 s (1.30x), 25.88 G |
| bench/rtscan/jdec (bench/http's order, the same document every time) | 0.56 s, 10.41 G | 0.52 s (1.08x), 9.29 G |

The single-document number is smaller because the branch predictor learns one document's byte
loops; the varied documents are the honest measure. The string built-ins were looked at too:
`lower`/`upper` already go 8 bytes at a time, and `find`, `count` and `split` use libc's memchr,
so nothing changed there.

Attack round 1: a differential fuzz, 48,000 generated documents (escapes, lone surrogates, bad
escapes, control bytes, invalid UTF-8, whitespace runs of every length, deleted bytes; about a third
decoding), decoded and re-encoded by main's build and this one: identical output and error messages,
and clean under ASan. Every length 0..40 with each special byte at the start, middle and end and the
string ending at the text's end: identical. Found nothing. Test 1700 keeps the length sweep, with
its counts checked against Python's json.

## s = s[a..b] in place (branch idea-rt-simd)

The memory-reuse idea, narrowed by measuring what Vu code actually does: across the compiler, the
tools, the standard library, the examples and the benchmarks (220,000 lines), `x = x.map(...)` and
`x = x.filter(...)` never appear, and lists can't be sliced into themselves, but `s = s[a..b]` on a
Str appears 280 times (parsers cutting a word off the front of the rest, trims). It now compiles to
`vu_str_reslice`: the same bounds check and panic, and when the variable owns its buffer the bytes
stay in it, moved to the front (`s = s[0..k]` only sets the length): no allocation and no free. A
static or view string, or a buffer over 256 bytes that would keep less than a quarter of itself (so a
huge string cut to a sliver still gives its memory back), gets a new string as before.

| program (M1, user time, medians of 3; main after round 5) | main | branch |
|---|---|---|
| bench/rtscan/reslice (a tokenizer: rest = rest[k..rest.len], w = w[0..w.len - 1]) | 0.62 s, 6.40 G | 0.50 s (1.24x), 4.37 G |
| the compiler checking itself (19 such assignments) | 4.625 G | 4.623 G |

Short strings stored inline (the other allocation idea) was measured and dropped: the compiler checking
itself makes 7.3 million short-string allocations (6.1 million of 16 bytes or less), each a pop from a
per-thread free list, about 4.7% of its instructions at most; inline storage would put a branch in the
400-odd places that read a string's bytes and would break views of a short string whose owner moves.

Attack round: tests 1701 (a literal, owned strings cut at both ends, bounds that read s and call
functions on it, a var parameter, emptied and regrown from the kept buffer, both sides of the
quarter rule, loops read by a closure, every cut of a 6-byte string; checked against Python) and 1702
(the out-of-bounds panic, unchanged). Found nothing. All 1229 targeted tests pass (on main after round 5).

## One read less a request, measured and dropped

`net.recv` reads until the socket says it would block, so a keep-alive connection spent a read
that returned EAGAIN on every request before waiting. A version that skipped that read after a short
one (the socket is watched edge-triggered, so no wakeup can be lost) did what it meant to: under wrk
(-t1 -c50, hello), 600,000 requests made 23 such reads instead of about one each. But the HTTP bench
didn't move: six alternating rounds, VU_THREADS=1, M1, median 215k req/s with it against 220k without
(the spread of each is about 10k). A failed read on an empty socket costs too little against the
rest of a request (about 4.7 µs), so the change was taken out.

## Build time, looked at again

Release builds of big programs were already split: vlint (1.13 million lines of C) builds in 24.7 s on
10 cores (184 s of CPU; one C file would take 110 s), and again unchanged in 3.3 s, of which 2.6 s is
the front end. The front end's profile on vlint put 17% in the compiler's own `join`, a loop that
grew its result piece by piece; it now calls the built-in `sep.join`, which measures first and
copies once. That measured smaller than the profile suggested: checking vlint, 19.71 G instructions
to 19.60 G (0.6%, 5 alternating runs), since most of that time was the bytes themselves. Nothing else in
the front end's profile stands out (the next lines are 6% and below).

## Counters stepping by a literal checked once (branch idea-step-k)

step_hoist (round 5: a while loop whose counter only steps by 1 has its reads and sums checked once
before it) now follows a counter that steps by any literal from 1 to 4096 (`i += 2`, `i += 3`, steps
of different sizes in the branches of an if). A read after the step is in range up to the bound minus
the largest step, so only reads that far in are checked before the loop; the rest keep their checks.
A step of 4097 or more, a step by a variable, or a counter passed with `&` leaves the loop as before.

The C compilers already drop the checks of a loop that only reads the list its bound names (`while i <
xs.len: s += xs[i]; i += 2`: the same instructions with and without this, clang and gcc 14). What
they can't drop is a read of another list:

| bench/rtscan/stride (xs[i] * ys[i] + ys[i + 1], i += 2; M1, user time) | main | branch |
|---|---|---|
| clang | 0.30 s, 6.07 G | 0.26 s (1.15x), 5.17 G |
| gcc 14 | 0.29 s, 5.48 G | 0.21 s (1.38x), 4.28 G |

Loops counting down (`while i >= 0: ...; i -= 1`) aren't followed yet.

Attack round: 1703 (steps of 3, of 2 with reads after the step, of 1 or 5 in two branches, 4096
hoisted and 4097 not, a Str stepped by 2; lengths 0 to 31, starts at and past the end; checked
against Python and main's build), 1704 (a read past the end on an odd length: the same panic) and
1705 (a negative start: the check before the loop fails and the checked loop panics at the first
read, as before). Found nothing.

Full gate before the merge, on the M1 Max (tests/gate.sh, 52 minutes): GATE FAILED, and every failure
was this machine's: AddressSanitizer can't detect leaks on macOS (run_json, run_modules, run_ffi, the
servers' suites), Apple clang has no OpenSSL headers (the 11 programs run_differential reported, all
TLS or web programs, and 754 under TSan) and crashes on r22_13_chain_20000's 20,000-term expression,
and the Python references differ in version (the fetch server's tokenizer and guard, time zones,
Unicode 15.1 in run_norm). main (dfada2f7) fails run_mcp_fetch.sh with the same counts (16, 30, 1421,
1500 of 3000), and run_json.sh with leak detection off passes 109 of 109. Linux is CI's.

## Narrow lists stored element by element (branch nl-store-widths)

Found while measuring language ideas against C: `zs[i] = xs[i] * 3 + ys[i]` over three lists of 4M ran
2.5 times the instructions of the same program with narrow lists off (VU_NL=0), and twice C's time.
`var zs = [0] * n` is kept at 1 byte, and a loop's copies (nl_versions) are made for the lists it
uses most, at most two of them (16 copies): the stored list, counted a quarter, got none, so every
store tested the width and took the general way, never vectorized. With the list alone it did get
copies, but they were chosen once for the outer loop: the first pass's values widened it to 2 bytes,
and every later pass ran the general copy too.

Two changes in c4_stmt.vu, for a list a loop changes only by storing each element in turn (`xs[i] = v`
at the counter of a range loop around the store, and no push or sort: nl_streams):
- nl_here: when only a loop nested in this one stores it so, at that nested loop's own counter, the
  nested loop makes its copies, each time it starts, by the width the list has then.
- nl_versions: one that still gets no copies is widened to 8 bytes for good before the loop
  (vu_nl_widen to 3), and is a plain 8-byte list in every copy.
A list stored at other places keeps what it had. Both were measured the wider way first, and both
lost on bench/round4/narrow_lists/graph.vu: its distances and queue widened to 8 bytes took 2.9 s
instead of 2.2 (more of the search's random reads missed the cache), and left to the loop over a
vertex's few edges, which tested their widths each time it started, 4.0 s. A list stored by an inner
loop at the outer loop's counter stays with the outer loop (outer.vu: the two-pass inner loop starts
2M times).

Measured on the M1 Max, `--release`, instructions retired and user time, median of 3, old = main
(c91d9b76), outputs identical:

| bench/nlstore | old | new |
|---|---|---|
| three.vu (C with int64_t arrays: 1.71 G, 0.12 s) | 5.32 G, 0.26 s | 2.14 G, 0.15 s |
| store.vu (C: 0.91 G, 0.07 s) | 3.91 G, 0.17 s | 0.75 G, 0.06 s |
| alone.vu | 3.12 G, 0.25 s | 1.31 G, 0.07 s |
| outer.vu | 4.06 G, 0.20 s | 1.20 G, 0.07 s |

bench/round4/narrow_lists (bench.py, 5 runs, main against this branch): sum, hist, gather, sort and
graph the same instructions (to 0.1%) and times within the runs' spread; graph's C is the same size.
The compiler checking itself: 4.802 G against 4.814 G.

Attack rounds: (1) my own review: a list stored by a two-pass inner loop at the outer loop's counter
was sent to the inner loop, which would test its width 2M times; the nested loop must store at its
own counter (outer.vu, now 3.4 times fewer instructions instead of more). (2) tests 1706 and 1707,
over 2^20 elements so the lists are narrow: widths grown pass by pass to 2, 4 and 8 bytes and
negative, the stored list among three and alone, stored at an outer counter, from its own elements
elsewhere while widening, beside a pushed list, a loop of no passes then a push, and `break` out of a
loop that widened its list before starting: all as Python computes them, ASan/UBSan clean, no C
warnings. Found nothing. (3) a narrow list as a parameter: only borrowed parameters take one, which a
function can't store into, so the widening can't reach a caller's list. Found nothing.
Tests: tests/run_quick.sh '' (1235 targeted, all pass). Not run here: the full gate (macOS can't run
it, see 0.4.0's gate note); Linux is CI's.

## The compiler's boxed-return pass in one read (branch box-variants-once)

A profile of `vuc check compiler/vuc.vu` (Instruments' Time Profiler, M1 Max) put 10-13% of it in
memchr, all from `box_variants`: for each function returning a struct or enum whose optional is
boxed, it searched every generated function body (about 10 MB of C for the compiler) for
`vu_box_B(fn_NAME(`, so the cost grew with the number of such functions times the size of the
program. It now reads the bodies once, collecting every boxed call in a set (`boxed_calls`), and each
function looks itself up. `ffi_reach` likewise returns at once when `ffi_entry` marked no function,
instead of searching every body for the mark.

- `vuc check compiler/vuc.vu`: 4.88 G instructions to 4.20 G (median of 3; both compilers built the
  same way, without PGO). vlint (20.2 G) and vtsc (10.2 G) check in the same instructions as before:
  few of their functions return boxed values.
- The generated C is byte for byte the same as before on the compiler, vlint and the seven
  benchmark examples (binarytrees, fannkuch, json, mandelbrot, nbody, nsieve, spectralnorm).

## Building the compiler three times as fast (branch compile-speed)

A cold release build of `compiler/vuc.vu` took 22.9 s on the M1 Max (85 s of CPU) though its parts
took under 6 s each, except two: 17.7 s and 14.0 s. They held the runtime's text, which
tools/gen_runtime.vu wrote as one `s += "..."` statement a line: `rt_runtime` was a function of 15,830
lines of C, `rt_norm` 13,030, and the C compiler's inliner and back end grow faster than a function's
size. The generator now joins lines into statements of about 32 KB (the text is the same, byte for
byte; the C of json, nbody and vtsc compiled by both compilers is identical).

- The compiler's own cold release build: 22.9 s to 7.6 s (85 s to 51 s of CPU); its C 283,600 lines
  to 214,500. `compiler/build.sh`: 91 s to 51 s.
- A split build now starts its parts biggest first (vlint's 26,000-line part, with a 16,750-line
  function, had been started 14.5 s into the build): vlint's cold build 26.4-26.8 s to 25.6-25.9 s
  with the same C. Small; programs whose time is spread over many parts don't change.
- tests/run_split.sh: the rebuild check compares the C compiler's share (each time less the unchanged
  rebuild's), since a quick build of the compiler is now 2.8 s, a third of it the front end.

Measured and not changed: `-O2` for release builds compiles the compiler with 10% less CPU and runs it
the same (3.74 G instructions checking itself), but saves vlint only 7%; `-O1` saves 26% and costs 9%
more instructions. The precompiled header costs a part 0.05 s. Since the compiler of November 29,
vlint's C grew from 897,000 lines of functions to 1,057,000 (and its build from 153 s of CPU to 194 s);
`VU_NL=0` takes back 4% of that, `VU_NO_VERSIONING=1` 5%: the rest is spread, not found here.

## Interface values kept in place and called directly (branch iface-inline)

The first of the five ideas measured against Vu's own programs (a `[Shape]` of Circle and Rect values
took 0.99 G instructions and 0.09 s for 50 passes over a million, the same as an enum 0.42 G and
0.04 s). Two changes:

- **Kept in place.** When every type that implements an interface is plain data of at most 4 words,
  its values are the table and a union of those types (`struct D_Shape { const void *vt; union {
  T_Circle a0; T_Rect a1; } u; }`), as an enum's variants are, instead of a pointer to a heap block.
  Making one allocates nothing. A value lent to a borrowed parameter is copied into one (it's only
  read) instead of pointing at the argument; the drop has nothing to free.
- **Called directly.** An interface with at most 4 types tests the table's `id` (1, 2, ... in impl
  order) and calls that type's function by name, which the C compiler inlines; the table's own entry
  is the last case. The id, not the table's address: each part of a split build has its own copy of
  the table.

Measured (M1 Max, median of 3): the `[Shape]` benchmark 0.98 G / 0.09 s to 0.61 G / 0.05 s, the
enum version's time. Its resident memory went from 36 MB to 51 MB, the same as the enum version's: a
24-byte element in a list grown by pushing, where the heap version's list held 16-byte ones.

Attack rounds: a program changing values through `var` in a list, a variable and a field, moving them,
lending them, putting them in optionals, maps and channels, five types (past the direct chain), types
that own strings (on the heap, called directly) and a function that fails printed the same as the
compiler before the change, under the sanitizers too, and in a build split into 40-line parts. Round 1
found my own test's mistake (lending to a `var` parameter isn't allowed); round 2 found the first
version's extra word (a pointer kept for lent values: 67 MB), removed by copying lent values. New tests
1708 and 1709; the 65 targeted tests about interfaces pass.

## Parallel recursion (branch fj-recursion)

The second of the five ideas: a pure function that sums over a tree's two links
(`if l = t.left: n += f(l, ...)` then the same for `t.right`) runs the second call on another
thread while the first runs (SPEC.md, "Parallel recursion"). Nothing in the program says so: the
compiler finds the pattern (`fj_find`), and the function's purity, the borrowed tree (nothing can
change it meanwhile, and its nodes are reached once) and arguments that can't panic make the result
and the panics the same as in order.

- **Runtime** (`vu_fj_*` in `rt/runtime.c`, on the pool `par for` uses): the second call goes on a
  queue with its arguments in a record on the thread's own stack of them; the caller takes it back
  if no thread has, or helps with deeper ones until it's done. Forks stop after 7 levels (127 calls a
  session). A call that panics on another thread is caught there (the calls it had queued taken back
  or waited for) and run again on the caller's thread, uncaught, where the calls in order reach it.
- **When it pays**: one call in 64 of an idle place runs in order, timed; a call or a session over
  0.3 ms turns the place on, one under turns it off.
- **What a call that doesn't fork costs**: the function gets a copy without its places
  (`fn_f__fjs`), which every call goes to while the place isn't forking and below the 7 levels. The
  first version, with the check at every node, ran 3 million calls on a 7-node tree in 0.16 s
  instead of 0.05 (an atomic count at every call, then the queued call's record in every frame);
  the copy brought it to the same 0.05 s, 1.006 G instructions against 0.937 G.

Measured (M1 Max, 10 cores, median of 3): 16 subtrees of depth 17, each node 200 steps of an LCG,
summed 3 times: 4.09 s to 0.62 s (4.08 s to 4.64 s of CPU); the 3 million calls on a 7-node tree,
0.05 s either way. The compiler, vlint and vtsc have no such function, so their C is unchanged.

Attack rounds:
- Round 1: the first runtime's queue never shrank (a slot was cleared, its top never came down),
  so after 512 queued calls nothing more was queued and every look scanned the 512 slots: 2.7 s and
  11 s of system time instead of 0.6 s. Fixed: slots are reused and the top comes down. The calls
  taken back also ran a level too high, so more than 7 levels forked.
- Round 2: panics in the second call only, in both (the first's must win), in a queued call whose
  own calls were queued, and 150 pairs of random nodes failing, against the build without forks:
  the same message, line and exit code every time (120 more runs of the fixed cases too). The same
  under AddressSanitizer and UndefinedBehaviorSanitizer and under ThreadSanitizer (no reports), and in
  a build split into 40-line parts.
- Round 3: arguments of the second call that weren't names (`f * 1.5`, `not neg`) left a function
  without its place; Float arithmetic, literals and `not` are now allowed (Int arithmetic can
  overflow, which would put its panic first). Two functions with places got trampolines of the same
  name (temporaries are numbered per function): the function's name is in it now. A function that
  prints gets no place; three links fork the first two; a place in a loop; a chain a million deep.
New tests 1710 and 1711 (also under ThreadSanitizer, by name); the 246 targeted tests about trees,
par loops, unordered loops, recursion and interfaces pass.

## Small lists returned on the stack (branch small-lists)

The third of the five ideas: 3-vectors as `[Float]` in a hot loop took 5.87 G instructions and
0.37 s for 20 million passes, where the same loop with a struct took 0.29 G and 0.08 s. Each pass made
four lists (two `scale`, two `add`) and freed them.

- **Copies that write into the caller's array.** A function returning `[T]` (T Int, Float, Byte or
  Bool) whose every `return` is a list literal of the same n elements (n at most 16) always returns
  exactly n of them (`rs_prepare`). Where its result lands in a list on the stack, the call goes to
  its copy `fn_f__rs(T *vu_o, ...)`, whose returns work out the elements in order, run the drops and
  store them into `vu_o` (`gen_rs_copies`); the call's own C is made as usual and only its result's
  line is changed (`rs_call_code`), with a list made, copied and freed as the fallback.
- **Where it lands.** The lists on the stack (`stack_list_ok`, before only literals and `[v] * N`)
  now also take a `let` of such a call, and a `var` assigned literals or calls of the same n
  (`p = add(p, d)`: the elements go into a separate array first, since the call may read `p`, and
  are then copied in; `write_check` as for any assignment). A call like that lent to a read-only
  parameter (`add(v, scale(p, k))`) gets an array and a header of its own, with nothing to free.

Measured (M1 Max, median of 3): the 3-vector loop 5.87 G / 0.37 s to 0.29 G / 0.08 s, the struct
version's numbers, with the same output. vlint has 18 such functions (`line_col`, `prop_span`,
`token_range`, ...): 2.279 G to 2.271 G instructions on its test folders, the same output on each
probe folder. (A whole-folder run of vlint over `vtests` and `probes` together gives a different
output from run to run with either build: not from this change, and not looked into here.)

Attack rounds:
- Round 1: reassigned from calls that read the list (`rot`, a swap written as a literal), from
  literals, lent straight to calls, a function with several returns, one that builds a list first
  (dropped after the elements are worked out), a recursive one, Bool and Byte elements, an argument
  with an effect (printed in order), lists pushed to or kept in a list (on the heap, as before) and
  an index past the end: the same output and panic as the compiler before, clean under the
  sanitizers, no C warnings. My own model of the test had a wrong expected value (`rot([1, 1, 2])[2]`
  is 1).
- Round 2: assigning while a loop borrows the list, and assigning a `let`, are rejected with the
  same messages as before; a closure can't assign a captured variable, so the assignment path never
  meets one.
New tests 1712 and 1713; the 113 targeted tests about stack lists, lists, spare buffers, regions and
narrow lists pass.

## `s + ""` copies inline (branch str-copy)

`s + ""` (or `"" + s`) is how Vu code keeps its own copy of a Str it only borrows: the compiler's
source alone does it over 800 times. It went through `vu_str_concat`, a general concatenation. Now
it is `vu_str_copy`, an inline function: when `s` is static text (a literal, capacity 0, never
freed), the copy shares it, as `vu_str_concat` already did, with no call at all; otherwise it copies
the bytes once.

- A benchmark copying names into a list in a loop (id/str_copy): 5.78 G to 4.58 G instructions,
  0.42 to 0.32 s.
- `vuc check compiler/vuc.vu`: 3.73 G to 3.59 G instructions (-3.8%).

Attack round 1: copies of literals, of built strings, of struct fields that change afterwards, of
list elements, of slice elements, of map values, and of temporaries returned by calls (which must be
freed), copies used in a loop and kept, and `"" + ""`. The results match the previous compiler.
They are clean under ASan, UBSan and LSan, the C has no warnings, and 201 targeted tests (str, concat,
copy, interp, move, borrow) pass. It found nothing (test 1714_str_copy).

Interned or hash-carrying map keys were measured and not done. The map already stores each key's
hash, tags its index with part of it, and caches the last hash, so what remains is hashing the bytes
and following the pointer to them. Reaching Int-key speed needs a different string representation,
which every part of the runtime touches.

## A path tracer (examples/render.vu)

`examples/render.vu` is a CPU path tracer in about 300 lines: a closed box with a light in the
ceiling, a mirror sphere, a glass sphere (Fresnel reflection and refraction) and a grid of small
colored ones. Every diffuse hit samples the light directly, paths end by Russian roulette, and the
rows run on threads with `par for`. The random numbers are splitmix64 seeded by the pixel, and there
is no trig or pow, so the image is the same bytes on every run and thread count.

The same algorithm, written the plain way in each language, is in `bench/rd.c`, `rd.rs` and
`rd.go`, and `bench/render.sh` builds them, checks that every image is the same bytes as Vu's (they
are, Go's too), and times them. On an M1 Max (10 cores), median of 5, with other work on the
machine, so a few percent either way is noise:

| | 512 x 512, 64 paths, 10 threads | 256 x 256, 64 paths, 1 thread |
|---|---|---|
| Vu | 0.848 s | 1.700 s |
| C, Apple clang 21 (OpenMP from libomp) | 0.837 s | 1.689 s |
| Rust 1.85, std threads | 0.858 s | 1.739 s |
| C, gcc 14 (OpenMP) | 0.979 s | 2.003 s |
| Go | 0.986 s | 1.986 s |

Vu's C goes through clang, so for the same algorithm clang is the ceiling: Vu is within 1% of it
(it runs 6% more instructions, its checks, in the same cycles: 2.721 G against 2.733 G at 256 x 256
x 32 on one thread). It was 9% behind until two changes to the program, both about the list of
spheres being kept as one list per field (struct-of-arrays):

- With shape and color in one struct, the loops that test every sphere read 4 of its 8 fields, so
  the layout cost model split it. The list is about 60 spheres, which fits in L1, so the split
  bought no bandwidth and cost loads (one struct lets the C compiler load cx, cy and cz, r2 in pairs):
  11.95 G instructions split, 10.94 G as one list. Shape and look are now two lists (`Ball` and `Look`),
  as renderers usually keep them.
- `Ball` was still split, by a setup loop that ran twice (the clearance test against the two big
  spheres). The model weights a loop 4x per level of nesting, not by how often it runs, and that loop
  sat three deep. It now uses the two centers directly.

Both are limits of the cost model, which has no trip counts, and are left as they are here.

Found while writing it: `vu fmt` moves a comment on the first line of a block out to the block's
parent's indentation; and a call that passes one struct to two borrowed parameters (`dot(a, a)`)
gets a `-Wrestrict` warning from gcc's audit (it is well-defined C: neither pointer writes). The
example avoids both.

Checked: `tests/try.sh` (ASan, UBSan, LSan clean, same output, no C warnings), the same image from
the default, `--debug`, clang and `--malloc` builds (it's now in `run_differential.sh`), and
`vu fmt` leaves the file as it is. Not measured: anything on the GPU.

## Characters as shapes on a skeleton (char/, branch char-proof)

The question: can a model design 3D characters for games when vertices are the wrong thing for it
to write? `char/` tries the other way. A character is a short text file: a skeleton with
proportions, and named shapes on its joints, blended and carved (`char/README.md` has the format).
`vchar` turns it into a turnaround sheet the model looks at, and into a `.glb` with a mesh, a rig,
skin weights, a walk cycle and baked color, normal and roughness/metal maps. Everything is Vu:
the distance function, surface nets on sparse blocks, a software rasterizer, a PNG encoder with its
own deflate, the bake and the glTF writer. Measured on an Apple M1 Max.

Six tests, all run:

- **Recognizable:** a knight, a goblin, a robot, a wizard and a fox-folk traveler, written from a
  one-line prompt each and fixed by looking at the sheets: 2 to 4 rounds each. Two of the fox's
  four rounds were partly spent on what turned out to be vchar bugs (below).
- **Game-ready:** all five `.glb` files load in Godot 4.7 (headless, through a throwaway project),
  skinned (19 bones, 22 for the fox's tail), with the color, normal and ORM maps, tangents and
  the walk; rendered walk frames show no tearing. The wizard's robe follows only the hips, so it
  stays rigid while the legs move under it.
- **Editable:** longer arms 1 changed line, a bigger helmet 1 line (`grow head 1.25`), a child 2
  lines (`scale 0.7`, `grow head 1.2`), a tail 7 lines (3 bones, 4 parts; it sways in Godot), a
  sword for the staff 5 lines. All five load in Godot with the walk.
- **High fidelity cheaply:** the game model (15k to 23k triangles, 1024² maps) against the dense
  surface (0.5 to 1.8 million triangles), five views each: SSIM 0.76 to 0.92 and PSNR 20.7 to
  28.3 dB; the same mesh without maps SSIM 0.66 to 0.89 (the maps add 0.4 to 3.5 dB a view). Not good
  enough on thin, sharp features: a helmet rim or a visor slit comes out jagged, because the
  mesh is uniform. A finer mesh decimated by error would fix it; not tried.
- **Fitting:** `vchar fit` finds params from pictures alone. Its pictures are soft thickness
  images, which change smoothly with the params, so Levenberg-Marquardt can step them all at
  once. The robot's height, shoulders, arms, legs and bulk, started 8 to 40% from the hidden
  values, were found within 0.6% with 1 cm of noise a pixel, within 2.6% with 3 cm (arms, the
  worst), in 1.5 to 1.9 s and 50 to 56 renders; the target pictures were drawn with the surface
  bumps the fit's own leave out. The first version, sharp from the start, stuck on the far
  starts (shoulders 95% off): a part that doesn't overlap the target's gives no gradient.
  Starting with the surface smoothed over 8 cm, then 3 cm, 1.2 cm and 6 mm, fixed it. The knight's
  `build` was found within 0.15% in 0.5 s.
- **Speed:** a preview 0.24 to 0.55 s, an export 1.2 to 1.6 s.

Bugs found while designing, each fixed: `copysign` used as a sign dropped tapered capsules;
culling skipped cuts and parts when the point was inside their bounding box, leaving false
surfaces and wrong interiors; the ellipsoid's distance estimate ran short far away, and its first
fix hid small parts inside others; a rotated part's bounds were computed wrong. `check_sdf.vu`
now compares the culled distance with the full one at 200,000 random points per character
(largest difference about 1e-16). Godot's headless import crashes on embedded textures unless
they're loaded uncompressed (its own textured glTF files crash too).

## `match` on values, if expressions, a quicker `vu check` (branch vu-match)

**`vu check` makes no loop copies.** Without `--checks`, `--index` or `--caps` (whose reports describe
the copies), checking skips loop versioning: the copies add no errors. vlint checks in 1.85 s
instead of 2.02 s (user time, three runs each). All 398 reject tests give the same error under
`vu check` as under a build.

**If expressions: `a if c else b`.** Before, a value that depended on a condition took `var x = b`
and an if statement. Parsed where an `else` fallback may follow a value (so in `let`, `return`,
assignments, arguments, list and map items and interpolations); generated as C's `?:` over the two
values, each on its own path, with the paths' moves merged as an if statement's are. A `?` in either
value is refused (hoisted, it would run on both paths). The check that refused `"{"x"}"` (a brace meant
literally) now refuses only a lone string inside, so `"{"yes" if ok else "no"}"` compiles.
Attack rounds: (1) laziness (an index past the end, a logging call), owned Strs and a list moved on
one path, nil to `T?`, Int literal to Float, chains, interpolation, struct fields, a while condition:
right; two unclear messages (`g() else 0 if c else 1` said "expected end of line", an if expression
as a statement said it "computes a value"), both rewritten. (2) Precedence (`1 + 2 if c else 3 * 4`),
fallbacks inside values, closures, list items, Byte from an expected type, the same Str in both
values: nothing found. (3) Loops the optimizer rewrites (an index guarded by the condition, run 5
past the list's end, under the sanitizers), a par loop, `vu fmt` unchanged: nothing found. Tests
1734 to 1738.

**`match` on Int, Byte and Str values.** `match n:` with arms `0:`, `1, 2, 3:`, `4..=9:`, `-5..0:`,
`'a'..='z':` or `"add", "+":`, and a `_` arm, which it requires. Before, an arm had to be an enum
variant ("expected a pattern like Num(v) or _"). The checker turns it into an if chain over a
temporary (a Str subject that isn't a variable is freed at every exit of the match), comparing a Str
arm by length and then `memcmp`. Overlapping arms, a value of the wrong kind or out of a Byte's
range, an arm after `_`, `match var` and a call that can fail are rejected with their own messages.
Attack rounds: (1) extreme Ints (`INT64_MIN`, `INT64_MAX`), hex and `_` literals, Byte ranges, empty,
short and 16+-byte Strs, against a Python model: right; two messages were unclear (`5..5` said
"5 is more than 4", a Byte literal on an Int showed `'...'`), both rewritten. (2) A temporary Str
subject left by return, break and continue (sanitizers: no leak), a subject call made once, arms
changing the matched list element's fields, a generic instance, a nested function, an enum-making
match in another module, `vu fmt` unchanged: nothing found. (3) Escapes, quotes, `}}{{` and
non-ASCII text in arms: nothing found. Tests 1729 to 1733.

## Operators on your own types, `s.rfind`, `{x:e}` (branch vu-ergonomics)

Writing the character pipeline (`char/`) in Vu showed where the language got in the way: 3D math
read as `model.add(model.add(c, model.scale(r, x)), V(0.0, y, 0.0))`, and two small gaps needed
workarounds. Measured on an Apple M1 Max.

- **Operators:** `fn +(a: V, b: V) -> V` defines `+` for V (also `- * / %`, and `fn -(a: V)` for
  negation); `v += w` becomes `v = v + w`. The function is chosen by both operands' types (`V * Float`,
  `Float * V` and `V * V` are three functions), and a number literal fits a Float parameter. The
  checker turns `a + b` into the call, so moving, borrowing and error messages work as for calls.
  Operators are restricted: at least one struct or enum operand, borrowed parameters, a return value,
  no `throws`, no type parameters (yet), no `==`/`<`.
  - Cost: none when a program defines no operators (the checker only looks when it has some):
    `vuc check vuc.vu` 3.63 G instructions before and after. At run time an operator is the same code
    as a named call: a 200-million-step vector loop is 1.413 G instructions either way (0.19 s).
- **`s.rfind(sub)`:** the byte index of the last `sub`, or -1, as Python's (`""` gives `s.len`).
- **`{x:e}`, `{x:.3e}`:** scientific notation with width and zero padding, for Floats and Ints,
  the same text as Python's `format(x, '.3e')` (checked on nan, ±inf, 0, the largest and the smallest
  subnormal Float), in strings, `print` and `s += "..."`.

Attack rounds:

1. Operators on vectors, structs that own a list and a Str, enums, a generic function's instance, a
   1000-element sum, `par for`, modules, 14 misuses. Found three: `s += s` on an owning struct was
   refused (the check that `xs[f()] += v` doesn't call anything treated reading a variable as an
   effect; it now looks for calls); `vu fmt` wrote `fn + (`; a generic operator `fn +[T]` was accepted
   and silently never used (now an error).
2. `+=` on list elements' fields, an operand from `if o = opt`, a closure using unary minus, a loop
   accumulator, borrow then move, a chain of temporaries; `leaks` on macOS (ASan there has no leak
   checker) reports 0 bytes for the owning tests. Found nothing.
3. `rfind` and `:e` against Python (both ends, overlaps, multi-byte, empty; nan, inf, padding), and
   the three code paths that format. Found nothing.

Tests: `tests/targeted/1715` to `1726`, `tests/modules/64_opfn_across`.

**`std/vec`** gives `V2` and `V3` with operators and the usual geometry (test 1727).
`examples/render.vu`, the path tracer, now writes its vector math with operators
(`t1 * a + t2 * b + n * h` for `add(add(scale(t1, a), scale(t2, b)), scale(n, h))`): the same image
bytes, and 49.19 G instructions and 0.47 s for a 384² image at 64 paths, before and after.

**`vu fmt` and a unary minus before a parenthesis:** `x = -(a + b)` came out as `x = - (a + b)`
(the rule for `(` ran before the one for a unary `-`; interpolations aren't formatted, so tests rarely
showed it). Found by formatting test 1715; test 1728.

**The purity scan once a compile.** A profile of `vuc check vuc.vu` (Instruments, 20 runs) put 7.9% of
its samples in `pure_one`: the walk over every function that finds what it calls and why it isn't
pure ran three times a compile, from `autopar_info`, from `pure_why` called by `autopar_info`, and
from `pure_why` called by `ph_prepare`. Now `pure_scan` walks once and each user reruns only the
call-graph step (`pure_from`). The generated C is byte for byte the same (the compiler, vlint, vchar,
the eight examples; `vu check --pure` too).

- `vuc check vuc.vu`: 3.63 G to 3.58 G instructions, 0.414 s to 0.391 s of CPU (median of 21).
- `vuc check ts/vlint.vu`: 19.03 G to 18.81 G instructions, 2.11 s to 2.01 s.
- Looked at and left: incremental builds already recompile only the changed part (a one-line edit to
  vchar's mesher: 0.81 s of CPU against 9.3 s cold; a first measurement that rebuilt everything had
  another file changed too). The other whole-program walks (`jz_decls`, `len_literals`, `ph_calls`,
  `fr_from_json`, `thr_walk`) each run once and cost about 2%: merging them is a larger change.

## Loops on threads by themselves, big sorts on every core (branch vu-beast)

The question was where a 4x comes from now that one core runs at C's speed (every benchmark within
1.16x of C). Not from the code generator: the cores and vector lanes a program leaves idle. This
branch puts more plain loops on the pool, with their results and panics exactly as in order, and
spreads big sorts over the cores. Measured on a 10-core M1 Max (load 1.3-2.9 from other sessions).

**Element loops** (`parelem_wrap` in c1_front.vu, `s_parelem` in c4_stmt.vu). `for i in a..b:
out[i] = f(i)` (and `grid[i][j] = v`, `ps[i].x = v`, writes on only some passes) is kept as written
and, beside it, as a `par for` (op `auto`) that the checker picks when autopar's rules hold
(`ap_walk`, with the outputs as the body's own) and the outputs are lists the body uses only at
exactly the counter. Its chunks are the par loop's (16 a thread), run by `vu_par_run_auto_ck`: the
first timed, the rest on the pool only if they'd take over 0.2 ms. A panic is caught, and the first
failing chunk in order runs again: its passes only write what they'd write again. A loop that reads
what it writes (`a[i] += e`, `b[i] = f(b[i])`) needs plain elements: each output is copied aside
(`parelem__snap`), the chunks run with panics caught and noted (`vu_par_run_try_ck`), and after a
panic the lists are put back (`parelem__back`) and the loop runs as written. `for var x in xs` is that
loop over `0..xs.len` with `xs[$x]` for `x` (`parvar_wrap`); the loop as written stays.
200,000 calls of a 200-step function into `out[i]`: 0.15 s on one thread, 0.02 s (median of 5).

**Int reductions** (`parred_wrap`, `s_parred`). `s += e`, `s -= e`, `m = max(m, e)`, `m = min(m, e)`
on Ints from outside, read nowhere else: chunks (16 a thread, at most one a pass) each keep their own
sums and the sum of the absolute values they added (`A += abs(T)`), in lists indexed by the chunk.
Afterwards the sums are added on only when `|s|` plus the absolute sums fits in an Int
(`vu_red_fits`, in 128 bits): then every prefix of every order is in range, so the result is the one
in order. Otherwise, or when a chunk panicked (caught by `vu_rt_one`, a trampoline inside
`vu_par_run_auto`, which then never runs anything again), the loop as written runs from its start:
the body is pure, and the accumulators haven't changed. An Int sum of 300,000 such calls: 0.46 s,
0.06 s.

**Sorts** (`VU_PRADIX_FN` in runtime.c). An LSD radix sort of at least 2^18 elements runs its passes
in 64 parts on `vu_kpar`'s threads: one pass counts every byte for every part (bytes all keys share
are skipped), and each moving pass gives every part its own offsets (bytes in order, parts in order
within a byte), so it is stable and the result is one thread's. The threads are their own, run no Vu
code (no allocator, frames or panics) and start on first use, so a program whose Vu code runs on one
thread keeps `VU_ONE_THREAD`. Ints, Floats, Bytes, Bools, narrow lists and the keys of Str and `key:`
sorts; not `by:` (its comparison is Vu code). 4M Ints and 4M Floats sorted: 94 -> 25 ms; 16M of each:
350 -> 87 ms; 262,144: 10.2 -> 5.3 ms.

**What it costs.** The parser scans every loop once more for both rewrites (one walk for
declarations, one for outputs and accumulators): checking vuc.vu took 3.374 G instructions against
3.383 G with the rewrites cut out, 3.392 G with the scan alone and 3.447 G with everything (+1.9%;
vlint +1.3%). The 45 loops of the compiler's own source that get a parallel form account for 1.6%,
and taking out the reduction's fallback copy and the second copy of each form changed nothing, so
the cost is in the later walks over the forms; not found. The compiler itself is built with
`VU_PARMAP=off`: its C must build with bootstrap.sh's plain `cc` (no `-DVU_PAR -pthread`). The first
commit of this branch had broken that (three of the compiler's loops became par loops); a fresh
worktree bootstrapped from the seed since.

**Attack rounds.**

- Round 1 (element loops; 1739-1741): fourteen shapes against Python (nested element loops, Str
  elements, offset and empty ranges, a call from inside a `par for`, `+=` kept in order), panics on
  several threads at once, a list shorter than the range. Nothing found; ASan/UBSan and TSan clean.
  A counter shadowed in the body was my idea of an attack: Vu rejects the shadowing.
- Round 2 (sorts; 1742): Ints both ways, Floats with NaN and -0.0, `key:` sorts with ties both ways,
  Strs, a narrow list past 2^20, threads against one thread. Found: workers that woke late took a
  part of the next kernel with the previous kernel's function and context (a crash about one run in
  ten at 262,144 elements); fixed with a job on the caller's stack that workers join and leave under
  the lock. Then 120 runs clean, TSan clean. My mistakes: a 64-bit LCG that overflows Vu's checked
  Ints, and a Python model with floor `%`.
- Round 3 (reductions; 1743-1746): partial sums that would overflow in another order, a term of
  -2^63 (`abs` overflows in the chunk, the loop reruns), a sum that climbs past the top and comes
  back, an overflow early with an index failure late on another thread, `var` parameters, mixed `+=`
  and `max` (kept), Float sums (kept). Nothing found: results, messages and backtraces as in order.
- Round 4 (the full targeted suite, 1273 tests): one failure, 1328: `match var h.sh:` changed `h`
  from outside in a reduction's body, and `ap_walk` let it through, so the par loop's rule 6 rejected
  the program. The same hole was in the parallel maps before this branch (a map with a `match var` on
  an outside variable didn't compile; checked with main's compiler: 1750). Fixed in `ap_walk`.
- Round 5 (read-modify-write and `for var`; 1747-1749): plain structs' fields, a `var`-parameter call
  on the element, a `[Str]` (kept), and a panic whose message reads the element's value, so the
  copy-back shows: in order it names 15 + 120007, and so does the threaded run.

- Round 6 (the full gate, on this Mac): `vu check --checks` on four older tests showed that the
  parallel form took loops away from what they already got on one thread. A list read by a loop with
  a parallel form beside it was no longer kept narrow or as bits (`nl_uses` and `bits_reads` saw the
  par loop in the wrapper), so the lists lost their narrow form for the whole block even when the
  parallel form wasn't picked (1387, 1082). Nests that are tiled or reordered (1441, 1445, 1449),
  lookups fetched ahead (1082) and searches through an index (1306) gave way to chunks without them.
  Fixed: both walks look at the loop as written (a list an element loop writes at its counter still
  isn't kept narrow, so that loop can go to threads), and `alone_why` keeps a loop on one thread when
  it reads a list kept narrow or as bits, when `tile_would` take its nest, when it searches through an
  index (`lix_names`, split out of `lix_loop`), or when its lookups would be fetched ahead. Notes for
  loops kept in order were noise (every Float sum said "s isn't an Int"), and a note ahead of the
  tiling one broke `grep -A1`: only picked loops get a note now. The rest of the Mac gate's failures
  are this machine's (no LeakSanitizer, static linking, OpenSSL headers or Linux network stack;
  Python's Unicode tables, HTML tokenizer and time zones differ from the reference models'), as on
  main earlier; the 11 differential differences are as many as main's on this Mac. CI runs the gate
  on Linux.

**On the benchmarks.** binary-trees' `total += check(make(d))` is an Int sum the reductions take:
binary-trees 21 on the M1 Max, 2.07 s to 0.35 s (three runs each, load about 5 from other sessions),
peak memory 137 MB to 440 MB (ten threads each hold a tree). The other examples' hot loops are already
`par for` (spectral-norm, mandelbrot) or have loop-carried state (n-body, fannkuch-redux, nsieve).

**Searches** (`parfind_wrap`, `s_parfind`). A loop whose body has one `if COND: T; break` (or
`return`) at its top and is otherwise a parallel map's: the chunks (16 a thread) record their first
pass with `COND` true (`PH[C]`, `HI` for none), and one cell, `PB[0]`, holds the lowest chunk that has
found (`vu_find_hit`, a compare-and-swap); a chunk past it doesn't start, and one running stops at its
next pass. Then the loop as written runs from the first pass found (from its start after a panic, from
its end when nothing was found): `T` runs only there, so it may change anything, and the result is
the one in order. 400,000 passes of a 200-step function: a hit at pass 320,000 in 0.030 s instead of
0.266 s, at 30,000 in 0.006 s instead of 0.023 s; at 1,000, inside the first chunk, 1.0 ms instead of
0.8 ms (the other chunks wake the pool to find they have nothing to do).

- Round 7 (searches; 1751-1754): 40 targets in a range and past its end, `[Str]` searches in
  functions that return from the if, a range of negative passes, an empty one, a condition that reads
  what the if's block changes, searches nested in a loop, a list of structs through a field chain,
  empty lists, 60 searches of random lengths against Python, a panic before the first hit on another
  chunk and one after it. Found: the first form marked "nothing found" with -1, so a hit at a negative
  pass (`for i in -50..-10`) counted as none, and the loop as written started at its end: the variable
  kept its first value. Fixed with `HI` as the mark (no pass is `HI`). My mistakes: a
  `sed` that left half a loop in a test, a model of a function that always returned 0 on a match.
  ASan/UBSan and TSan clean. Then `run_cli.sh`: an outer loop in 1304 lost its index on `r`, because
  `lix_scan` saw `r` read in the search's par loop. It now looks at such a loop as written, and
  `alone_why` keeps a loop on one thread when a list it reads is searched through an index around it
  (the index is built as the searches go; the outer loop's copy without one still gets the parallel
  search).

- Round 7b (`run_selfhost.sh`, whose stage 1 is the compiler built with the parallel forms): stage 1
  never finished building stage 2 (67 minutes, spinning in `rgn_reads`). `rgn_reads` is a search
  that calls itself (`for k in e.kids: if not rgn_reads(..): return false`), and the runtime runs chunk
  0, and the chunks it keeps in place, on the caller's thread without `vu_par_inside`: so the searches
  under chunk 0 went to chunks of their own, and each level ran its first hit's pass twice (once in a
  chunk, once in the loop as written), 2^depth. Fixed three ways: `vu_red_deep`, one more inside a
  search's or sum's chunks (`vu_rt_one`, put back after a caught panic) and to the end of the block
  after `parfind__deep()`, the statement before the loop as written from the first hit, makes the
  searches and sums under them run as written (`vu_red_nch` gives 1); a search that calls the
  function it's in stays on one thread; and through another function (1758: f calls g, which calls f
  in a search) the work stays bounded (a tree of 2 million nodes: 0.024 s, 0.028 s on one thread).
  Stage 1 then builds stage 2 in 42 s. `run_selfhost.sh` also said the seed was stale: build.sh
  builds with `VU_PARMAP=off` and the script didn't, so their C differed. It now builds its stages as
  build.sh does, and has a step of its own for what found the hang: the compiler built with its loops
  on threads must build the compiler to the same C (it does; 114 s for the whole script).

**Parallel recursion without a tree** (`fj_find`, `fj_stmt_s`, `fj_begin` in c4_stmt.vu). A pure
function whose parameters are all Ints, Floats and Bools gets a fork-join site at two statements in a
row `n += f(a...)`, as a tree's function does at its two links. The second call's arguments may also
be `name + k` or `name - k`, computed with `__builtin_add_overflow` before the first call: an overflow
keeps the site from offering the call, and the in-order path then panics in its place. And a single
long call now forks: the site's timed call (one in 64) used to run in order to its end with the calls
under it in `f`'s copy without sites, so a program that calls `f` once never forked. Now the calls
under a timed one keep their sites (`vu_fj_want`'s 4), one in 64 of them reads the clock, and past
0.3 ms the site turns on there; a session that ends under such a call leaves it on (otherwise the next
look at the clock turned it on again for a session of a few calls: Fibonacci of 32 took 2.5 s, 300
times its time in order, until that was fixed). A million leaves of 50 steps split in halves: 0.336 s
to 0.042 s; Fibonacci of 40: 0.402 s to 0.056 s, of 36: 0.059 s to 0.013 s, of 32: 8.6 ms to 5.5 ms.

- Round 8 (parallel recursion without a tree; 1755-1757): Fibonacci, a range in halves, Bool and
  Float arguments against Python; leaves panicking in both halves (the first half's message, 30 runs
  of 30) and in the second only; a second call's `k - 1` overflowing after its first call ran; 1710
  and 1711 (the tree's sites, whose timed calls changed too) still pass. TSan clean. Found: the
  Fibonacci slowdown above, by measuring. My mistakes: `print` of an Int, an unsplit `$a` in zsh.

**Pipelines** (`parpipe_wrap` in c1_front.vu, `s_parpipe` in c4_stmt.vu, `vu_par_run_pipe`). Any
loop that the other forms don't take, but that makes a pure call on every pass whose arguments mention
the loop variable and nothing the loop changes, gets its calls made first, for every pass, in chunks
on the pool; then the loop runs as written, in order, with each pass's result moved in place of its
call (`parpipe__take`; the results list's buffer is then freed without its elements). Folds, Float
sums, loops that print, push or build maps keep everything but the call in order, so the result is
the same bits. A sum's wrapper holds a pipeline as its loop as written, so a Float sum, which the
reductions refuse, still gets one. A fold over 300,000 calls of a 150-step function: 0.22 s to
0.028 s; a Float sum of the same calls: 0.215 s to 0.030 s. A call of a few nanoseconds made the loop
slower (0.083 s to 0.11 s for 20 million passes: the results are stored and read back), so the first
chunk also has to show 15 ns a pass (now 0.083 s both ways).

- Round 9 (pipelines; 1759-1761): folds, Float sums, struct and Str results moved into lets, a
  `continue` before the call, a call reading a list the loop changes, against Python; a panic on a
  later chunk after prints (same output and message as built with `VU_PARMAP=off`); nested pipelines
  inside a pipeline's call; TSan, ASan/UBSan and macOS `leaks` clean. Found: the results list lost
  chunk 0's part (the parallel map's join skips part 0, which a map fills in place); a call's result
  passed on to `push` was a move out of a list element, which the checker refused (1758's tree build
  failed to compile), so results are now moved out one by one; a statement after `if ...: continue`
  isn't run on every pass, so its call would be made for passes that skip it (a Collatz count of 0
  would never end; found by reading, not run), and the scan now stops there; a generic call
  (`pick(ws, h(i))`) failed to compile with "unknown name 'i'": the results list is typed outside
  the loop and a generic's type comes from its arguments, so the loop variable is now LO there (or the
  list's first element), and a generic whose result's type only its use decides
  (`let xs: [Int] = none(i)`) is left in the loop; and the cheap-call slowdown above, by measuring. My
  mistakes: `struct` for `type`, `+=` on a missing map key.

**Loops on threads in libraries.** A library's function that `throws` turned every parallel form
off, since a panic there goes back to the caller by `longjmp`, and a parallel map's failing chunk
parks its thread for good (the caller's stack, which the other chunks read, would be gone). The
forms whose chunks catch their own panics (`vu_rt_one`: sums, searches, pipelines, element loops
that read what they write) wait for every chunk and then run the loop as written on the caller's
thread, so they now run there. A parallel map's wrapper holds a pipeline as its loop as written, and
inside such a function (`vu_in_lib()`) that runs instead. The search guard `vu_red_deep` is put back
when a panic leaves the function, and a child of `fork` (a Python using multiprocessing) marks the
pool broken, so its loops run in order rather than wait for threads it doesn't have. Pipelines also
no longer count the built-in methods that only read (`names[i].lower()`) as changes to their
receiver; a receiver the call reads must have a type of the language's own, so a method of the
program's own named `lower` still counts. A fold of 300,000 calls in a library: 0.37 s to 0.05 s;
the `vu speedup` port of jellyfish's closest names among 5,000: 1.15 ms to 0.89 ms a call (the rest is
mostly passing the 5,000 strings in from Python). difflib's `get_close_matches` port isn't helped:
its loop filters with `continue` before its expensive call.

- Round 10 (libraries; `tests/run_lib.sh`, `tests/lib/par.vu`): a fold, a map of Strs, a search and
  a sum in functions that throw, each with a panic on a later chunk: the error comes back, the next
  calls are right and as fast; from 8 threads at once; in a child of fork; ASan/UBSan clean. Found:
  the map in the jellyfish port wasn't a pipeline, as `.lower()` counted as a change to `names`.

**Parallel recursion over lists, and at two lets.** Fork-join without a tree took only Int, Float
and Bool parameters and two statements `n += f(...)`. A parameter may now also be a list that f
only reads (not `var` or `own`): the task's word holds its pointer, and the second call's list must
be a name, which the first call can't change. Two lets in a row (`let a = f(...)`, `let b =
f(...)`, b's arguments not reading a) run as the same site: `fj_lets` makes them `$A += f(...)` and
`$B += f(...)` on hidden Ints that start at 0, then `let a = $A` and `let b = $B` as written. A list
of small Ints was kept narrow (`nl_prepare`), and the function's copy for narrow lists has no sites,
so it never forked (a million-element sum in halves: 0.268 s either way); a function that would get
sites (`fj_could`) now takes its lists as lists: 0.268 s to 0.040 s, and as two lets 0.135 s to
0.022 s. Each of four such functions over lists of Ints, two lists swapped at each level, Strs and
lists of lists: 5 to 6 times faster.

A function returning a Float forks too (the trampoline stores the result's bits; a let pair's hidden
sums start at -0.0, which adds to any x as x, so `let a = f()` keeps a -0.0): adaptive Simpson to
depth 17, 0.248 s to 0.046 s; a Float sum over a list in halves, 0.321 s to 0.056 s; both bit for bit
as Python.

And the most common way to write it, `return f(a) + f(b)` (or `let v = f(a) + f(b)`), in a function
f returning an Int or a Float: optimized builds write it as `let fj__aN = f(a)`, `let fj__bN = f(b)`
and the statement on them (`fj_split`, before checking: the same calls in the same order and the
same add), which the let pairs then fork. A million-element sum in halves written so: 0.155 s to
0.020 s; its Float twin, 0.130 s to 0.020 s. The two calls may be combined by any operator that
computes both sides or be another function's only two arguments, and sit first in a larger expression
(`max(f(a), f(b)) + 1`, `(f(a) * f(b) + 7) % m`, `f(a) - f(b) * 0.5`): those three over a million
elements, 0.09 s to 0.02 s (1769). Each call need only be the first thing its side computes: what the
first side computes after its call goes into a let between the two (`cnt(l) + 1 + cnt(r)`,
`(h(l) * 7919 + h(r)) % m`, `max(w(l) * 0.5, w(r) - 1.0) + 0.25`), run once the first result is bound
and before the join, while the second call may be running; a queued call that panics is run again in
place at the join, so a panic in the middle let still comes first (30 runs of 30, 1774). The middle
let may not hold `&` arguments, methods or lambdas, which could change what the second call reads.
Those three over a million elements: 0.04 s to 0.01 s (1773).

And recursion returning a list, at two lets (merge sort: `let a = msort(xs, lo, mid)`,
`let b = msort(xs, mid, hi)`, `return merge(a, b)`): the hidden vars are empty lists and the site's
statements `$A = f(...)` and `$B = f(...)`; the trampoline moves the second list into a block of its
own, which the join moves it out of and frees. Two million Ints: 0.17 s to 0.07 s (the last merge is
in order); lists of Strs and of structs with Strs, built on the other thread, sanitizers and TSan clean
(1770, 1771). Quicksort over filtered lists (`let a = qs(lo)`, `let b = qs(hi)`) forks the same way:
0.21 s to 0.08 s.

Read-only parameters of forked recursion may be maps, structs (not a tree's first parameter), enums
and Strs as well as lists, passed by the caller's pointer (`fj_shared`): a struct holding a list and a
Str, a Str and a map, two million passes, 0.05 s to 0.02 s; TSan clean (1772). vlint's probes 135/135
and vtsc's vtest 815/815 with this compiler: neither has a site.

- Round 11 (parallel recursion over lists, lets, Floats, `return f() + f()`, lists returned, shared parameters and work between the calls; 1762-1774): against Python; panics in both halves
  (30 runs of 30, as `n +=` and as lets); a var first, a typed let, a second call reading the first's
  result (kept in order), a parameter passed on; TSan clean. Found: the narrow copies above, by
  measuring; and the copy of f without sites skipped the second let (it was marked done for the site
  and the copy has none), "unknown name 'b'". My mistakes: `"w" * n` (Vu has no Str repetition).

**Adaptive memoization shared between threads.** A loop on threads whose passes call a cached
function with keys that repeat across threads computed each key once per thread: every thread's
cache had its own copy of the work. Behind each thread's cache, a function whose key and result are
numbers now has a level every thread shares (amemo.c, VU_AMS_ON: programs that run threads): open
addressing, 8 probes, an entry's tag 0, 2 (being written) or the key's hash, stored with release after
the key and value; entries are never removed, and a key with no room stays in the thread's cache. A
pass that misses its thread's cache looks there before calling, and counts what it finds as a hit.
On `t += cost(v)` over 400,000 keys, 20,000 distinct, `cost` 3,000 steps (`--memo-force cost`):
0.27 s and 2.44 cpu-s with per-thread caches, 0.05 s and 0.28 cpu-s shared (one thread uncached:
4.8 s). memo test 21 (two Int keys, Float keys with 0.0, -0.0 and NaN, Float and Bool results, more
keys than the shared level holds; TSan 3 rounds clean); run_memo 21/21.

**Functions cached by default.** An optimized build without `--memo-*` now caches, with no training,
the functions that can be cached whose arguments are Int, Bool or Byte, whose result is a number, and
which call themselves or loop about 256 passes or more (memo_auto, memo_work: a literal-bounded loop
counts its passes, any other 1,000), unless their recursion forks; 4,096 entries a thread and 65,536
shared, each cache off below 1 hit in 10 (the existing switch). The program above, plain `vu build`:
0.59 s and 5.4 cpu-s before, 0.05 s and 0.28 cpu-s now.
What it cost, measured, and what changed because of it:
- mandelbrot's inside(cr, ci) was cached in the first version: no hits, the cache off after 16,384
  lookups, and 7.7% more instructions (3.50 G against 3.25 G) from the check left on every call. Float
  arguments are out now (they come from continuous ranges), and a loop with literal bounds counts its
  passes (inside's 10 x 5 is too few). No example program caches anything now.
- vlint caches 7 functions (vtsc 4, vgolint none), its output the same on a code-master package, its
  serial instructions within run-to-run noise (9.99-10.33 G against 10.18-10.23 G); none of its caches
  turns off.
- A build with caches wasn't split (`memo == ""` gated it), so vlint's release build took 130 s instead
  of the split build's few. The caches' state is VU_G now, one for all of a split build's parts (the
  wrapper and the function may land in different parts), and such builds split as any: vlint 28.5 s
  cold, 3.6 s rebuilt; split_state.py finds no static state in the parts' header; run_split checks a
  build in parts of 40 lines (1777).
- The compiler's own optimized build is made with VU_MEMO=off, so that its C is its --debug build's
  (build.sh's fixed point); built with caches (2 functions) it writes the same C and checks vuc.vu in
  the same time.
- run_memo's plain builds are made with VU_MEMO=off, so its C check still compares a build with
  nothing cached.
1777: cached functions on threads with repeating keys, one with keys that never repeat, a Bool
result, a Float argument (not cached), a recursion that forks (not cached); sanitizers and TSan clean.

**A loop on threads lost to a list kept narrow.** In that same program the sum ran on one thread,
4.8 s against 0.59 s on ten: `xs` was kept narrow (1-8 bytes an element), and a loop reading a list
kept narrow stays on one thread (alone_why). A list read by a loop with a parallel form whose passes
do enough to be worth threads (a call or a loop, pm_work) and doesn't change it isn't kept narrow any
more (nl_uses); loops whose passes do little, or that write the list (which keeps them on one thread
anyway), still read it narrow. The first version left out that last condition and widened 1387's `d`,
written by its outer loop: run_cli's report checks caught it. Narrow-list targeted tests 27/27,
run_memory 8/8, run_cli as before.

**Found by the gate.** (1) Adaptive memoization lost recursive functions (run_memo's fib and ed:
"cached: none"): they now fork, and the copy without sites bypassed the cache. A function the memo
counts (`--memo-train`) or caches doesn't fork: a cached recursion does less work than a forked one.
memo_ccheck.py drops a cached function's fork pieces from the plain build before comparing.
(2) A loop the compiler puts on threads failed to build when it read a list it can't change at
another index (`a[j + 1]` beside `a[j]`, a parameter without var): every list indexed by the counter
was treated as split between the threads. Only lists the loop can change are split now (run_tile.sh
100/100 again, from 89; 1775).

**Looked at and left.** An Int loop writing a list (`ys[i] = (ys[i] * 3 + xs[i]) & mask`): Vu 0.356
s for 409.6M elements, C without checks 0.159 s, C with the checks deferred into a flag 0.350 s, so a
tried copy for list writes wouldn't help: ARM has no 64-bit vector multiply. Fork-join for any two
pure calls in a row (the parallel recursion only takes a tree's two links): a larger change.
n-body's remaining 29% to Rust needs the list's length known when compiling.

**Purity through a context struct's fields.** A function taking a struct that holds a handle (a
`Memo`, an `Ffi`, a channel, a closure) among its fields was impure even when it never touched the
handle, so a typical checker or linter function, `ty(c: Ctx, node: Int)`, could never run on threads
in a loop or be computed once. Now taking such a struct keeps a function pure while it reads none of
the fields whose type holds a handle (pure_guarded, pure_bfield: by the field's name, so a same-named
field of another type only makes more functions impure), and a loop on threads may use such a struct
(ap_walk refuses a read of one of those fields from it, from a value the body made, or from one it
computes). An enum carrying a handle stays impure to take (a `match` binds it with no field read), as
does a generic struct whose type argument is a handle.
- Pure functions, outside std (`vu check --pure`): vlint 2,404 → 2,568 of 6,252; vtsc 370 → 527 of
  2,658; golint 709 → 944 of 2,204 (and 490 → 634 deterministic but writing a var parameter).
- Loops on the pool: golint 35 → 68, vlint 64 → 66.
- Speed: none measured on the tools. vgolint's output on x/tools is the same and it takes 0.33 s either
  way; their hot loops change their context (`var c`) or go through C tables, which no purity rule
  makes pure. What still keeps most loops of the three on one thread isn't purity: a map or filter
  through a value that isn't a variable (`for x in c.items`), a range with a call or an index in it,
  a `continue`.

**Str arguments cached by default, for recursion on a different Str.** memo_auto took only numbers;
it now takes Str arguments and results when the function calls itself with a different Str in one of
those places: edit distance recursing on slices, 10.0 G instructions uncached and 21 M cached (eight
words, every pair). 512 entries (its first window ends after 4,096 lookups); a key over 64 bytes isn't
looked up. Two narrower first tries, measured on vlint's serial instructions (2,177 M uncached):
- Every Str function that loops or calls itself: 230 functions cached in vlint, mostly scanners whose
  Str is a whole file (too long a key, but the wrapper's checks stay on every call): 2,229 M, +2.4%.
- Every Str function that calls itself: 3 glob matchers passing their pattern and path on unchanged
  with indexes, hashing both whole Strs at each step to save a few compares: 2,190 M, +0.6%. A smaller
  first window didn't change that; building vlint with just those 3 left out did (2,179 M).
- Now: vlint caches the 8 it did, 2,180 M (+0.05%, noise), the same output.
1778–1780: functions taking context structs with channels and closures among their fields, through a
view, a nested struct, a list, a callee, an enum, a generic box and a list of closures (every send in
order), a pure one summed on the pool; Str caching with eviction (a Stern-Brocot path for 2,301
fractions, 3 rounds), keys over 64 bytes and a glob left uncached; sanitizers and TSan clean.

**Rows hoisted, counters in one lookup, maps through anything, exit and eprint on the pool.**
What changed:
- Rows of a list of lists read in a loop (`b[k][j]`, `b[k + 1][j]`, `b[k - 1][j]`) are checked once
  before it, with an index the loop doesn't change (list_key, row_key, list_len, rowuse in
  c4_stmt.vu). A 512x512 Int matrix product: 0.85 s before, 0.42 s now (clang's C of the same loops
  0.49 s). `s += "{x} "` appends without printf: a string-building loop 0.79 s before, 0.22 s now.
  (Both measured earlier in this batch, on this machine.)
- `m[k] += x` and `m[k] = m.get(k, d) + x` look the key up once (counter_update, map_insert); a field
  read, a map get or an element read of static text shares it instead of copying (vu_str_copy).
- A parallel map's list or range ends that aren't names are computed once before it, as the loop
  computes them anyway (pm_bound; one with a `?` or an `else` in it keeps the loop in order:
  pm_movable). `continue` is allowed in a map. `xs.push(v)` on a list variable is the built-in, not
  a program's function named push that can exit.
- `exit` and `eprint` reached in a chunk on the pool jump out as a panic does, and the chunk runs
  again in order on the loop's thread, where they take effect (vu_ap_effect in the runtime). So
  functions that can reach them now run in maps, sums, searches, pipelines and unordered loops.
  Parallel recursion still leaves them out (ap_exits). A chunk stopped by an eprint without exit
  loses what it allocated, so the program then ends without the leak check (vu_lost_end).
- `vu check` without `--checks` makes no parallel forms of loops, and neither does a debug build (as
  it has no parallel recursion): checking takes each loop as written, and debug C compiles faster.
- vlint: a lint worker reuses one tree, and `ast.clear_nodes` didn't empty `mod_start`, `deprec` or
  the decorator tables, so a file read what the worker's previous file had left. jsdoc diagnostics
  depended on which worker took which file: `vlint vtests probes` gave 4 different outputs in 6 runs
  before, 1 in 6 now (and the same as with one thread). A bisect blamed a commit that only added a
  probe; it had made the race likelier, and the tree was the cause.

Loops on the pool across vlint, vtsc, golint, vjq and vuc (`vu check --checks`): maps and filters
547 → 1,083, pipelines 201 → 226, searches 179 → 206, Int sums 10 → 20. "It calls F (can exit)" was
304 loops' reason and "it calls push" 147's; both are gone.

Measured (instructions retired, median of 3; wall time), the last main against this:

| workload | before | after |
|---|---|---|
| json (40,000 records) | 4.525 G, 0.48 s | 3.952 G, 0.45 s |
| vuc check vuc.vu | 4.238 G, 0.50 s | 4.015 G, 0.51 s |
| vuc's own C, --debug build | 4.604 G, 10.7 s | 4.504 G, 7.1 s |
| vlint vtests probes | 2.092 G | 2.072 G (output now the same every run) |
| vgolint on x/tools | 19.78 G, 0.33 s | 20.33 G, 0.34 s (all threads' instructions) |
| vjq tests, vjq_big | 15.71 G, 6.70 G | 15.71 G, 6.72 G |
| binarytrees, nbody, fannkuch, nsieve, mandelbrot, spectralnorm, render | | unchanged (within 0.1%) |

Attack rounds, and what each found:
1. A list's push in a parallel loop beside a program function named push that exits, and an
   interface method of that name: the count of loops kept serial didn't move until the check also
   covered method calls (fixed); 1794.
2. exit and eprint in maps, sums and searches on the pool: the first exit in order wins, an earlier
   panic beats a later exit, an earlier exit beats a later panic, warnings come in order and nothing
   leaks under LeakSanitizer (1795, 1796, a run_cli check with 27 runs). Nothing found (one expected
   message of mine was wrong: my mistake, not a finding).
3. Building the compiler itself optimized (the benchmark's build) failed twice: a pipeline picked a
   call standing alone as a statement whose function gives nothing (fixed: such a call is never
   computed ahead, pp_pick and pp_why), and the loop as written, outlined cold, used the caller's
   key hash cache, which isn't handed over (fixed in cold_else; 1797). run_cli found the front end
   moving `fs.list(folder)?` out of a loop header, where `?` isn't allowed (fixed: pm_movable).
4. The benchmark found vuc check 18% slower: the compiler's own source now has 197 parallel maps,
   each formed and generated by vu check. Fixed by making none in vu check and debug builds (above).
5. The full gate on macOS: as the last one, or better (targeted 1324/1324, run_tile 100/100, the same
   11 differential differences), except run_tools: `vu test` left a debug build's .dSYM folder in
   TMPDIR, since its build no longer takes the path parallel forms took (fixed: rm_tree).

**Byte scans through struct fields.** The 16-bytes-a-step skip (c4d_scan.vu) took reads of a Str or
[Byte] variable only, so a scanner keeping its text in a struct (`p.src[i]`, the usual shape of a
parser) ran byte by byte. It now takes a Str or [Byte] field of a struct variable, in reads and in
bounds (`while i + 1 < p.raw.len`). The last block's start is computed once before the loop only when
the loop writes nothing through that struct: vscan counted only assignments to names, so the first
version hoisted it past `p.src = "short"` and tested blocks of the freed string (a panic at index 37
instead of 21, found by the attack test, 1799; fixed by also taking every root the loop writes,
pp_written). Measured against the commit before (instructions, median of 3; outputs the same):
vjq's tests 15.71 → 14.22 G (-9.5%), json 3.95 → 3.82 G (-3.4%), vjq_big -0.8%; the other workloads
within 0.4%. 1798 (two fields, an offset, a field length bound, the struct changed on passes not
skipped), 1799 (a field replaced by a shorter string mid-loop).

**Copy loops as one block copy.** `for i in a..b: out.push(src[i])` with plain elements (Int, Float,
Byte, Bool), src a list of the same type or a Str onto a [Byte], now checks `0 <= a <= b <= src.len`
once, makes room for `b - a` more in out and copies with one memmove; otherwise (and for lists kept
narrow or as bits) the loop runs as written, with every check it does, so a range past the end fails
on the same index with the same message. src may be out itself: only its first len elements are read,
after the room is made (a self-copy whose range reaches past the old length, which reads elements the
loop itself pushes, takes the loop as written). a and b are names, numbers, fields and + - * of those.
vjq's input reading appends each chunk this way: vjq_big 6.67 → 5.94 G (-10.9%, 0.73 → 0.59 s); the
other workloads within 0.6%. Attack rounds: (1) the first version never fired: the loop's statement
is wrapped in an expression statement node (my own mistake, not a finding); (2) 1800 (distinct lists
of four kinds, a self-copy through a struct field within the old length and one past it, a > b,
a == b, an empty source, a list element's field), 1801 (a range past the end, after an empty range
with a negative bound), 1802 (a negative start), 1803 (Str sources: a literal, a built string, a view
s[a..b], a struct field, then one past the end): nothing found.

**Fewer copies of strings, and splits of fixed text at compile time.** A batch of small cuts found by
profiling json, vjq and vlint. `return NAME` of a local Str moves it out from inside a loop or block
instead of copying it. Appends reserve room inline (`vu_str_reserve`'s common case at the call, the
rest in `vu_str_grow`), and `s += "text"` and `s += str([b0, b1, ...])` put their bytes straight into
s (`str([...])` of at most 16 Bytes no longer builds a list). A `let` view of a struct's Str field is
copied only when the field it views (or a path containing it) is written, not any field of the
struct (`let s = p.src` while a tokenizer sets `p.pos`). Pieces of static text (split and slice of a
const or a literal) are that text in place, and `s.split(sep)` of fixed text is split when compiling,
into a static table. Searches' and sums' chunk bounds (`vu_red_lo`) use 64-bit arithmetic unless the
range passes 2^32, not a 128-bit division per chunk. Byte scans (c4d_scan.vu) now take chains of
fields (`it.st.b[i]`) and spans at a variable start (`s[i + v + k]`, `b[o1 + i] != b[o2 + i]`). In
jq/: `line_at` counts on from its last answer, a native's id is found in the NATIVES text with one
search, and `fed_lines` finds a line's end with a scannable loop. In ts/vlint: a folder's ignore files
are opened only when its listing may hold them (about 2,400 failed opens fewer on vtests + probes).
Measured against aa0d425d (instructions, median of 3; every output's md5 the same): vjq's tests
14.28 → 2.11 G (-85%; the static pieces and compile-time splits alone take it 11.95 → 3.39 G, since
its natives table was split on every lookup), json 3.78 → 3.05 G (-19%), vuc check 4.06 → 3.78 G
(-7%), vuc building C 4.54 → 4.25 G (-6%), vjq_big 5.93 → 5.58 G (-6%), vlint 2.14 → 2.10 G (within
its noise: its count includes the kernel's work), vgolint 19.97 → 20.18 G (+1%, threaded, and earlier
pairs measured +0.4%: not shown to be real or noise), the rest within 0.8%. Attack rounds:
1. return-move: nested functions, captures, match arms, forced memoization (1850). Nothing found.
2. Views of other fields: methods, list-field views, element structs (round 1); swap and closures
   over views (round 2) (1852). Nothing found.
3. The other changes: each one's tests passed clean under the sanitizers on the first run (1851,
   1853-1860; 1858 checks `str([300])` still panics, 1860 a span read past its end still stops at the
   bound). Nothing found; the mistakes were mine (test syntax, one expected value computed by hand,
   then from Python). jq/test.sh passed after every jq change; vlint's outputs on folders with
   ignore files (exact, upper-case, `--ignore-path`) are the same as before. The full gate and
   vlint's oxprobe were not run.

**vgolint, 20.2 → 18.6 G.** Four changes, each measured against the one before (instructions, on
xtools; the output's md5 the same throughout):
- *Lent strings.* A function that returns one of its parameters' strings (`return t.names[i]`,
  with or without `+ ""`) gets a second copy, `fn_f__v`, returning a view instead of a copy. A
  caller uses it where it only reads the result: as an argument, as an operand of `==`, `<` or `+`,
  or in a `let` (a view that is copied when its owner changes or moves, like other soft views). It
  falls back to the copying call when another argument changes the owner, when the owner goes to an
  `own` parameter, or inside a par loop. vgolint -j 1 13.91 → 13.59 G (-2.3%).
- *vgolint: nilness facts per package.* An imported package's assignments and parents (sc_g3) are
  built once for the package, not again for every function analyzed in it. -j 1 13.61 → 13.28 G
  (-2.4%).
- *vgolint: in-module packages parsed once.* Each worker re-checked these packages' function
  bodies (depbody) from a fresh parse. The full parse is now kept in the shared tree cache (`full:`
  keys) and appended. -j 10 19.7 → 18.9 G.
- *Crowded pool.* Loops the compiler made parallel by itself (vu_par_run_auto, vu_red_nch,
  vu_pm_go) run in place while running tasks already fill the pool's threads (`vu_tasks_on`,
  counted where a thread switches into and out of tasks). vgolint's workers are tasks, and the
  pipelines in their loops only took turns with the other workers on the same cores. -j 10
  19.0 → 18.8 G, the same as a build with automatic parallel maps turned off. The count costs one
  atomic add per switch: a channel ping-pong of 1.28 M switches went from 1.045 to 1.056 G (+1%).

Whole suite (run.sh, median of 3, two interleaved runs each): vgolint 20.16/20.19 → 18.66/18.63 G
(-7.6%). The other workloads moved by under 1% (vlint, json and vuc_c, within run-to-run noise),
with the same outputs. A smaller try, reserving the body package's tree lists before appending
(ast.append is 13% of vgolint), saved 0.3% and was dropped.

Attack rounds:
1. Lent strings, 1900–1902: the owner changed through another argument or a var parameter, moved
   into an `own` parameter, replaced whole, grown in a loop or captured by a closure while a view
   lives; views of views, loops with break and early returns, recursion. Nothing found.
2. Lent strings, 1903: an `own` parameter returned (moved), swap, a map value removed, `Shared`
   values, a Str parameter reassigned or appended to, a `for var` binding. Nothing found.
3. Crowded pool, 1904: 24 tasks (more than threads) each running a pipeline, a sum and a filtered
   push loop, with the same loops outside tasks. Nothing found. Running in place is always allowed
   (it's what a loop does when the pool is busy), so a wrong count can only cost speed.

Suites: targeted (1333 tests), run_differential (the same 11 differences as before on macOS),
run_memo, run_tests, run_mt (79 of 80; 754_http_ssrf doesn't build here without OpenSSL headers).
run_modules and run_json fail on this machine before running anything (ASan's detect_leaks isn't
supported on macOS). The full gate wasn't run.

**The compiler checking and building itself, 36% fewer instructions.** What changed:
- `vu check` and debug builds parse loops without their parallel forms (the parser's plain mode),
  instead of building every wrapper and then never choosing it. Debug builds (`vu run`,
  `build --debug`) also make no loop versions or tiles, as `vu check` already didn't, so a debug
  build's C is no longer the optimized build's C (vuc's own: 10% less C). `compiler/build.sh` now
  takes its fixed point from an optimized build's C, emitted without running the C compiler, and
  `tests/run_selfhost.sh` does the same.
- `vu check` (without `--checks`) stops after its last check and doesn't indent or keep `#line`
  lines of C it throws away.
- `str([b1, b2, ...])` of 1 to 64 Bytes builds the string from a C array, with no list: a loop of
  `out += str([c])` and `str([c, c + 1])` 916 M to 661 M instructions.
- `s.is_utf8()` skips ASCII 8 bytes at a time.
- In the compiler's own source: the lexer matches operators on bytes and keywords with an `in`
  list (a switch), the from_json view scan runs only in functions with a from_json let, string
  chains and C string literals copy less, and a source is checked with `is_utf8` before the
  byte-by-byte scan that finds where it goes wrong.

Measured (instructions retired, median of 3, Apple M1 Max), the start of this batch against its end:

| workload | before | after |
|---|---|---|
| vuc check vuc.vu | 4.046 G, 0.53 s | 2.583 G, 0.33 s |
| vuc's own C, --debug build | 4.541 G, 7.5 s | 2.895 G, 7.0 s |
| vlint, vgolint, vjq, vjq_big, json, binarytrees, nbody, fannkuch, nsieve, mandelbrot, spectralnorm, render | | within 1% (the same output) |

Checks and attack rounds:
1. Debug builds without parallel forms or versions: old and new compilers built and ran 1,350
   programs (targeted, valid, examples) as debug builds; the only differences were stack-depth
   counts in deep-recursion tests and races between tasks. `vu check` and `vu check --checks` gave
   the same output on 1,427 programs. run_cli.sh gained `cli/par_loops.vu` (maps, filters,
   element loops, sums, searches, pipelines, `for var`): a debug run prints what `--release`
   prints, and three broken versions of it give the same error from check and build. Nothing found.
2. `str([...])` of Bytes: element order with side effects, 64 and 65 elements, a zero byte, map
   keys, chains, `?` and `else` inside the list, Ints that are not Bytes (rejected), 256 (doesn't
   fit), every place a value can go (1950 to 1954). Three rounds, nothing found.
3. The lexer: `vu check` and `--checks` of 1,494 programs (the selfhost lexer cases included) the
   same before and after; run_selfhost.sh unchanged. Nothing found.
4. `is_utf8`: a bad or cut-off sequence at every offset in and across a word, after a good one and
   near zero bytes (1955), and 20,000 random strings against Python's strict decoding; 123 sources
   with a bad byte at different places, and CRLF sources, checked by the old and new compilers.
   Nothing found.

Not checked: the full gate (not run for this batch); on macOS, run_selfhost.sh's stale-seed check
and r22_13_chain_20000, and run_cli.sh's `--static` check, fail before and after this batch.

## Ordinary programs: short strings, interpolations, strip, rows of grids (bench/workloads)

Nine new workloads in `bench/workloads/`, each making its own input and running 0.05 to 0.6 s:
wordfreq (split, lower, strip, count in a map), sortrecs (parse records, sort by several keys),
csvroll (CSV lines into per-key running sums), calc (an expression tokenizer, parser and evaluator),
graph (BFS and Dijkstra on an adjacency list), lru (an LRU cache over a map and a list), vm (a
bytecode interpreter), hof (map, filter and closures over lists of records) and life (the game of
life on a wrapping `[[Int]]` grid, plus a flood fill). Profiling them found these, all general:

- Short copies and compares without a call: appends, slices and copies of at most 16 bytes use two
  overlapping loads (`vu_copy_small`), and `<`, `==` and sorts compare strings under 17 bytes with
  two big-endian loads, in any buffer. `s += "{n}"` writes an Int's digits straight into s.
- An interpolation of several pieces (`"{a}:{b}"`, not printed) is built in a 128-byte buffer on
  the stack and copied out once at its size, not grown piece by piece.
- One-byte searches (`split` on a one-byte separator, `find`) compare the first 16 bytes at once
  before calling memchr: most fields are shorter than that.
- `s.strip()` (and `lstrip`, `rstrip`, with literal chars) is read in place when it is only read:
  by `lower`, `upper`, `replace`, `find` and the other reading methods, comparisons, `in`, and map
  lookups. Slices are read in place as map keys too (`m[line[a..b]]`, `m.get(s[..k])`).
- Indexes into a row of a list of lists (`g[up][(x + w - 1) % w]`, `b.rows[y][...]`) are proven in
  range once before the loop, as they already were for a list variable, when the loop leaves the row
  index and the rows alone; otherwise they stay checked.

Measured against 7655d76b (instructions retired, median of 3, Apple M1 Max; every output's md5 the
same): wordfreq 3.037 → 2.606 G (-14%), sortrecs 3.419 → 2.985 G (-13%), csvroll 3.756 → 3.528 G
(-6%), calc 5.237 → 5.174 G (-1%), lru 4.363 → 3.998 G (-8%), hof 4.624 → 4.247 G (-8%), life
2.497 → 1.930 G (-23%, all from the row proofs); graph (2.35 G) and vm (1.74 G) unchanged. The
benchmark suite: vgolint 20.66 → 20.08-20.33 G, vjq 2.12 → 2.05 G, vuc check 3.82 → 3.80 G, vuc
building C 4.30 → 4.28 G, the rest within 1% (the counts drifted by about 1% during the session:
the same binaries measured 3.80 and 3.85 G for vuc check an hour apart). Gaps left: graph's hand-written C
(same algorithm) runs 1.48 G against Vu's 2.36 G, mostly bounds checks on adjacency lists indexed by
values read from other lists; calc's time is mostly allocating its tree nodes. Attack rounds:
1. Short copies: print-buffer boundaries and appends that exactly fill a reserve (2000-2002).
   Nothing found.
2. Stack-built interpolations: contents checked against Python, shorter and longer than the 128-byte
   buffer, in loops and nested (2003, 2004). Nothing found. One-byte searches: split and find on
   all 256 byte values (2005). Nothing found.
3. Strip and slice views: a default that changes the root, `&` arguments, map keys, loops (round
   1); sort keys, while conditions, closures (round 2) (2006). Nothing found; two mistakes were
   mine (a slice past the end that Python clamps, an interpolated list).
4. Row proofs: rows shorter than the first, a row replaced or pushed to inside the loop, a row
   index that moves in the inner loop, a row chosen by a field, a row index past the end (2007-2010;
   the panics match the compiler before the change). Nothing found. The full gate was not run.

## vgolint, vjq and json profiled again (branch r2v)

Profiled after the previous speed rounds (lent strings, nilness facts per package, byte scans
through field chains and the rest). What was left, with the general fixes first:

- **Pushes onto a list in a field** (`t.k.push(e)`, `t.a.b.push(e)`) in a counted loop are made
  room for once and stored in place, as pushes onto a list variable already were, when the loop
  names the struct nowhere else (nothing else in it can reach the list). Lists in a `for var`
  element or a map value are left as written.
- **Copy loops grow their list by doubling.** `for i in a..b: out.push(src[i])`, turned into one
  memmove, made room for exactly b - a more elements: a copy loop run again and again onto one list
  (a few elements each time) copied the whole list each time. A loop copying 7 elements 200,000
  times: 132 M → 43 M instructions.
- `s += t[a..b]` copies a short slice with two overlapping loads instead of calling memmove (json
  3.086 → 3.063 G, median of 7).
- vgolint: the workers share the facts `ssa.body_fact` works out from the bodies of the module's
  own functions (does it return, is it pure), in a SharedMap keyed by the function's full name. Each
  worker had worked out, and type-checked bodies for, every one it needed: 18.8 G with 10 workers
  against 13.4 G with one, most of the difference in `depbody.package_body`. An answer depends only
  on the function (its package's functions are worked out afresh for each answer, and the packages
  it calls can't call back: Go has no import cycles), so whichever worker shares it first, it's the
  one any other would have found; one that read an answer still being worked out (which those rules
  rule out) stays with its worker. `ast.append` copies a file's tree a column at a time, each column
  a memmove or a fused push. Computing every fact of a package once its bodies are checked (to save
  other workers checking them) measured worse (17.9-18.0 G) and was dropped.
- vjq: `type` gives one of six strings made before the first input, not a new string each call
  (`numbers` is `select(type == "number")`): vjq_big 5.38 → 4.90 G. A string with escapes is checked
  for bad UTF-8 only when a raw byte of 128 or more follows its first escape (escapes only make valid
  sequences, and the bytes before were checked by the scan): 5.57 → 5.37 G. `fed_lines` counts the
  whole lines of a file in one loop: 4.89 → 4.82 G. Copying the runs between escapes in one move,
  and skipping indentation 16 bytes at a time, measured worse on these short runs and were dropped.

Measured against 7d298ae3 (instructions retired, median of 5, Apple M1 Max, every output's md5 the
same): vgolint 18.72 → 16.65 G (-11%), vjq_big 5.58 → 4.83 G (-13.5%), vjq 2.04 → 1.97 G (-3%),
json 3.05 → 3.06 G in the suite's run (3.086 → 3.063 G interleaved, median of 7), vuc check 2.64 →
2.60 G, vuc building C 2.95 → 2.92 G, vlint 2.14 → 2.06 G (it varies by about that between runs), the
benchmarks unchanged. vgolint with one worker: 13.39 → about 13.1 G.

Attack rounds:
1. Field pushes and copy loops: values, empty and backwards ranges, a var parameter, nested fields,
   a list that already had room, a copy loop run 200,000 times onto a field and onto a variable, a
   list copied onto itself, an element that panics midway (2150-2152). Nothing found.
2. Elements that are structs, Bools (also with `VU_BITS=1`), Bytes and Floats, a let before the
   push, a recursive struct's field, loops that name the struct elsewhere, `for var` elements, map
   values, a fused push in a par loop's body, a range too long to make room for (2153, 2154).
   Nothing found; two mistakes were mine (`by` is a keyword, a hand-computed sum).
3. vgolint's shared facts: the same output (md5) on x/tools with 1, 3, 7 and 10 workers and
   `--default=all`, and through the result cache, before and after; repeated runs give the same
   output. vjq: jq's own tests (721 of 721), `-c .` on the 65 MB document, 3,000 strings mixing
   escapes, surrogates and bad UTF-8, `type` as keys, under `--seq`, `--stream`, `--run-tests` and
   `inputs`, and line numbers over several files, long lines, CRLF and standard input, all the same
   as before. Nothing found.

Found and not fixed: vgolint's output depends on how many workers run on x/tools (a govet
ifaceassert report in go/callgraph/cha/cha.go:63 appears with `-j 3`, not with 10), in the
compiler before these changes as after. The full targeted suite passed (1367); the full gate was
not run.

**vgolint: packages compiled again for an external test (2026-12-06).** The worker-count dependence
above was in vgolint, not the compiler. When an external test package `x_test` imports a package `p`
that imports `x`, go test compiles `p` again against `x` with its in-package test files
(`p [x.test]`). vgolint gave `x` that variant (`load_pkg`'s `x [test]`) but kept one `p` per worker
for every target: a worker that linted `ssa_test` and then `cha` gave `cha` the `ssautil` bound to
`ssa [test]`, so `ssa.Instruction`'s `Block() *BasicBlock` (from `b.Instrs`) and
`ssa.CallInstruction`'s (from the plain `ssa`) named two different `BasicBlock`s, and ifaceassert
reported an impossible assertion (the other direction, a `p` loaded for a plain target reused by
`x_test`, was wrong the same way). Now, in an external test's run, a module package that imports the
tested one (directly or not, by its non-test files, read with the scanner once per worker) gets its
own key, `p [x.test]`, as go test's. The finding was wrong: `CallInstruction` embeds `Instruction`,
and `go vet -ifaceassert ./go/callgraph/cha/` is clean. On x/tools (`--no-cache --no-config
--default=standard`, `VGOLINT_DEP_CACHE=0`): `-j 1, 2, 3, 4, 7, 10`, and `-j 3` through a cold and a
warm result cache, give the same output (115 issues; `-j 1, 3, 4` had given 116 before, `-j 2, 7, 10`
115). Instructions retired (median of 3, interleaved, `/usr/bin/time -l`): -j 1 12.79 → 13.07 G (+2.2%:
the packages importing a tested one are checked again for its external test, as go test compiles
them again), -j 3 14.38 → 14.42 G, -j 10 16.52 → 16.77 G. `golint/tools/variants.sh VGOLINT` lints a
module of both directions (`tools/variants/`, which `go vet` passes) with -j 1 to 4 and fails on any
finding: the old vgolint fails with -j 1 (two findings), and so did a first version of the fix that
reused a `p` already loaded under its plain key. The full gate was not run.

## Ordinary programs, round 2: index checks, list headers, exit, lent fields (bench/workloads)

Profiling the nine workloads again found these, all general:

- Indexes known never negative get one signed comparison (`vu_atn`, `vu_str_atn`) instead of the
  unsigned one. They cost the same, but the C compiler drops the signed one under a test of the same
  index (`if l >= h.len: break`, `l + 1 < h.len and h[l + 1] ...`), which it can't do for the unsigned
  one. An index counts when it is built from literals, `.len`, and Int locals bound only by `let`
  and range loops (and assigned only such values) with `+ * / | ^ % >> & max min`; parameters,
  consts, names changed through `&` or as a method's receiver, and names bound any other way don't.
  `.len` doesn't count in a program where some struct or enum (generic ones included) has a field
  named `len`. `vu check` skips the analysis.
- A narrow `[Int]`'s out-of-line changes (growing, widening, narrowing past 2^20 elements,
  `[v] * n`) work on a copy of its header, so the C compiler keeps a local list's length and buffer
  in registers in the loop around them instead of reloading them after every call.
- Main's last drops are left out of release builds for values that hold only memory (strings,
  lists, maps, structs and enums of those): the process exits next. Sanitizer and `--malloc` builds
  keep them, so leak checks still see every free.
- A struct literal made only to be lent to a call (`csv_line(Sale(i, regions[r], ...))`) lends its
  Str fields' bytes from the variables they're read from instead of copying them, when the callee is
  a Vu function with no `var` or `own` parameters and the arguments contain no `&`, call, closure or
  method call that could change or free what's lent.
- A call of `main` is now an error: its C (`fn_main()`) never compiled.

Measured against 7d298ae3 (instructions retired, median of 3, Apple M1 Max; every output's md5 the
same): graph 2.366 → 1.960 G (-17%), vm 1.741 → 1.542 G (-11%), csvroll 3.533 → 3.487 G (-1.3%),
sortrecs 2.991 → 2.970 G (-0.7%); calc 5.02-5.19 G both before and after (it runs on threads, and
varies by 3% from run to run), lru 3.99 → 4.00 G, hof 4.26 → 4.25 G, wordfreq 2.61 G, life 1.900 →
1.919 G. The life difference doesn't come from the C: the C of every commit in the round, compiled
the same way, measures 1.922-1.924 G. The benchmark suite: vgolint 18.63 → 18.44 G, bt 1.526 →
1.515 G, vuc check 2.639 → 2.647 G, vuc building C 2.965 → 3.005 G (+1.3%: it does the analyses
above), the rest within 0.3%. Attack rounds:
1. Exit drops: values made in nested scopes and loops, main returning from a match arm, a while
   and nested blocks, with channels, a Shared value and an own closure in scope (2050, 2052). Found a bug older than the change: a call of `main` made C that
   didn't compile; it's rejected now (2051). Round 2 found nothing.
2. Never-negative indexes: a match binder, a const named like a local, a closure parameter, `&`,
   a method's receiver and `-=`, a range counting down from a negative start, a struct field named
   `len`, an index one past the end, swap with an index from `find`, and a heap and a scan checked
   against Python (2053-2061). Nothing found in two rounds. A third round, after the analysis was made
   cheaper, found a bug in this round's own change: a generic struct's field named `len`, first used
   in a function generated after another one, didn't count, so an index made from it lost its
   `i < 0` check and could read before the list (2065). Fixed; the panic matches the compiler before
   the change.
3. List headers: pushes past capacity, widening by a push and by a store, narrowing past 2^20
   elements, `[v] * n`, all in loops with pops (2062). Nothing found.
4. Lent fields: the callee copying the fields, returning one, keeping one in a list, a map, a struct
   it returns, a closure or an optional, growing a copy, with the strings lent then replaced so the
   sanitizers would see a freed one read (2063 and a scratch program); and literals that must keep
   copying: an `own` parameter, `&` or a method call in another argument, a nested literal, writing
   through a `Shared` value's `.unique` (rejected: it needs a `var` parameter) (2064). Nothing found
   in two rounds. My own mistakes in tests (not findings): `by` used as a name, a closure written
   with `:`, a borrowed struct returned without copying, a hand-computed expected value. The full gate
   was not run.

## A faster compiler: literal compares, the parser's tokens, lean check and debug builds

Profiling `vuc check vuc.vu` and `vuc build vuc.vu --debug --emit-c` (xctrace, and a call counter
built with `-finstrument-functions`) found these:

- `s == "text"` and `s != "text"`, with the literal on either side, compare the string's length and
  then its bytes against the literal's bytes as constants (`vu_str_eq_lit`, inlined: one or two
  loads up to 16 bytes, memcmp past that). No Str is made for the literal. This applies to every
  program; the compiler's own source has thousands of these compares on token kinds and node kinds.
- The parser no longer copies a token it only skips, or one where it only reads the line or the
  text (`skip`, `take_line`, `take_v`, `expect`, `expect_v`).
- Lean builds: `vu check` (without `--checks`), debug builds and plain `vu run` skip the analyses
  that only optimizations read: thread_scan, the `*_prepare` passes, field ranges, autopar facts,
  from_json views, element facts, hash caches, tree sums, bits, narrow lists and regions. Release
  builds (and `--profile`) run them all, and their C is the same, byte for byte. A debug build's
  C is about 5% smaller (no specialized copies).
- Finding a Str's last use in a block (where a copy can become a move) follows only the names that
  can be in the block's scope, plus the compiler's own `$` names. It used to count every name
  mentioned anywhere in the block, including field and function names.

Measured against 7d298ae3 (instructions retired, median of 3 to 5 runs, Apple M1 Max; every
output's md5 the same): vuc check 2.600 → 2.161 G (-17%), vuc building C (debug) 2.932 → 2.459 G
(-16%). Step by step, for check and building C: literal compares 2.60 → 2.46 and 2.93 → 2.79; the
parser 2.46 and 2.79 (2.477 → 2.460 for check); lean builds 2.46 → 2.18 and 2.79 → 2.49; last use
2.18 → 2.16 and 2.49 → 2.46. The rest of the suite: vjq 2.038 → 1.998 G, json, bt, nbody, fannkuch,
nsieve, mandel, spectral, render and vjq_big within 0.5%. vlint (2.08 → 1.98) and vgolint
(18.58 → 18.73) run on several threads, and their counts move about 10% between runs, so they show
nothing either way. Attack rounds:
1. Literal compares: literals of 0 to 20 bytes (every size class of the loads), copies and views
   changed at the first, middle and last byte, the literal on the left, `!=`, escapes, a zero byte
   and UTF-8 (2100); call results, interpolations, pops, chars, slices, concatenations and map
   values, with side effects counted (2101). run_quick on str, match, eq, cmp and text: 158 passed.
   Nothing found.
2. The parser: run_selfhost.sh unchanged (only the two known macOS failures); the C of vuc.vu the
   same. Nothing found.
3. Lean builds: `vu check` gave the same output and exit code with the old and new compilers on
   1,367 targeted programs, and every output test run with `vu run` (a lean debug build) printed
   what it expects. The release C of every targeted test, example, module program and tool
   (vlint, vgolint, vjq, vuc) is the same as before. A debug-built vuc checks vuc.vu. Nothing found.
4. Last use: the first version changed the release C of 8 programs (1666-1668, 487-489, 501, 758):
   the compiler's own `$t` names (a hoisted `?`), which are declared while the block is generated,
   weren't followed, so a move became a copy. Fixed by following every `$` name. After that, release
   and debug C were the same as before for all 1,446 programs, check output the same on 1,367, and
   there is a new test of last uses in nested blocks, loops, hoisted `?` and `own` arguments (2102).
   run_quick on move, last, str, own, hoist and try: 296 passed. run_debug.py passed; run_cli.sh
   passed except the known macOS `--static` failure. Nothing more found.

Not checked: the full gate (not run for this batch). A `--profile` build of vuc hung once (99% CPU)
on its eighth `check` run in a loop. That build was only for profiling, and the hang wasn't
investigated or reproduced.

**Literal compares inlined only when optimizing.** Merging the round showed the compiler's debug build
(`vuc build vuc.vu --debug`) taking 8.8 s instead of 6.6 s, with fewer instructions in vuc itself and
7% less C: `vu_str_eq_lit` (s == "text"), `vu_copy_small` and `vu_str_cat_slice` were
`always_inline`, and at -O0, where nothing folds, clang pasted 6330 copies of the literal compare's
body and their debug information into vuc's C. They are now forced inline only under `__OPTIMIZE__`
(VU_AINL); the older always_inline helpers (checked arithmetic, narrow lists) are unchanged. The debug
build: 5.9 s (main before this batch: 7.1 s); instructions retired in release builds unchanged on every
workload.

## Allocation from slabs, throwing mains' exit, vlint's walk listings (branch vu-faster3)

Profiling vlint (`vlint vtests probes`) and examples/json found these:

- Short strings' buffers (the 16-256 byte classes) and small lists' (multiples of 8 up to 1,024
  bytes) are carved from 64 KB slabs when their free list is empty, instead of malloc'd (about 100
  instructions a call on macOS). The slabs are cut, in order, from one 32 GB reservation made with
  `MAP_NORESERVE` the first time one is needed, so a carved buffer is told by its address alone.
  `free` and `realloc` are redirected after the runtime's allocator (`vu_free_any`,
  `vu_realloc_any`): a carved buffer goes back on a free list of its slab's size, and realloc moves
  it to malloc'd memory. Every other buffer goes to the C library. A carved buffer is never given back
  to the system. With several threads, one that a thread's full list can't take goes to a shared list
  under a mutex, and threads take from that list before they carve more. On one thread, the thread's
  own list takes it. Carving is off in `--malloc` and sanitizer builds, in WebAssembly, for programs
  with C glue or exported functions (`VU_NO_CARVE`: C code may free the buffers itself), and when the
  reservation fails.
- A `main` that throws skips its last drops too, as one that returns already did (values that hold
  only memory; sanitizer and `--malloc` builds still free them). Returns inside a lambda in main
  don't count.
- examples/json: a string with an escape no longer scans the rest of the string first to size its
  buffer.
- vlint: the file walk's folder listings (one `opendir` each, as before) go into the table the
  module graph's `kind_of` reads. Looking up configuration files (`config_in`) and vtsc's `stat_kind`
  ask that table first. They use only folders already listed and never list one just to answer.
  The serial module graph (one thread, or fewer than 8 files) resolves from the listings, as the
  workers do. On vtests+probes, stats fell from 6,059 to 655 and opendirs from 1,333 to 1,207.
  The output is identical: md5 6e01feca, `oxprobe --saved` 135/135, vtest.sh and batch_test.

Measured against the branch point, 422d9d7c (instructions retired, median of 5, Apple M1 Max; every
output's md5 the same):

| workload | before (G) | after (G) | change |
|---|---|---|---|
| json | 3.035 | 2.359 | -22% |
| vuc check | 2.143 | 1.963 | -8.4% |
| vuc building C | 2.487 | 2.313 | -7.0% |
| vgolint | 16.784 | 16.645 | |

json fell step by step: 3.07 → 2.84 (exit drops), → 2.72 (json.vu), → 2.36 (carving). vlint went
from 2.09 to 1.91 G, but half of its count is kernel work and it varies by about 10% between runs,
so this is the stat counts more than a measurement. vjq, vjq_big, bt and the other benchmarks
stayed within 0.3%.

On bench/workloads:

| workload | before (G) | after (G) |
|---|---|---|
| calc | 4.98 | 4.70 |
| csvroll | 3.48 | 3.22 |
| graph | 1.96 | 1.71 |
| sortrecs | 2.97 | 2.73 |
| vm | 1.54 | 1.40 |
| hof | 4.25 | 4.21 |
| wordfreq | 2.61 | 2.67 (+2.3%) |
| life | 1.91 | 1.91 |
| lru | 4.00 | 4.01 |

I compared each program's C built as is with the same C built with `VU_NO_CARVE`:

- csvroll (1.5 M carved buffers) and sortrecs (1.2 M) gained from carving itself.
- vm carves 7 buffers and wordfreq 7,115, so their changes (-9% and +2%) are the C compiler's
  inlining. Whether `vu_free_any` is inlined changes how vm's interpreter loop is compiled, and the
  free-list fallbacks' register saves change wordfreq's. Making the carving paths noinline gave
  wordfreq back half of its 2% and took all of vm's gain, so the inline version stayed.
- calc and graph use parallel loops and weren't separated this way.

Not kept:

- Carving in programs with C glue, with `free` and `realloc` redirected in the glue too and
  `<malloc.h>` included first. It made no difference to vlint: 1.848 G before, 1.861 G after, at
  the low end of its spread.
- `malloc_zone_batch_malloc` to fill the free lists: +1.3%.

Attack rounds:
1. Exit drops in a throwing main: throws from nested blocks, loops, a match arm, and after early
   returns, with lists, maps, structs and strings live (2350, 2351). The error path is clean under
   ASan, and the five exit-drop tests pass. Nothing found.
2. Carving:
   - Every size class mixed, with growth past 256 and 1,024 bytes, so buffers are realloc'd out of
     the slabs and freed back into them, with contents checked (2352). Strings taken and grown and
     lists of every carved size (2353). Instrumentation confirmed both the realloc and the free of
     carved buffers.
   - Tasks: four producers whose lists and strings a consumer on another thread frees past its
     lists' caps (2354). In one run, 462,930 buffers went to the shared lists and 57,056 were carved
     again from them. Its peak memory is the same as before (about 28 MB), with 18% fewer
     instructions.
   - A failed reservation and a reservation of only a few slabs, both forced by editing the C: the
     output was the same, falling back to malloc.
   - run_quick on carve, exit_drop, 235*, str_, list_, map_, chan and task: 236 passed.
     run_json.sh: 109/109 with `detect_leaks=0`, since macOS's LeakSanitizer can't run it.
   - Nothing found.
3. vlint's listings: the output is identical on vtests+probes with the default threads and with
   `--threads 1`, `oxprobe --saved` 135/135, vtest.sh and batch_test. Nothing found.

My own mistakes in tests (not findings):
- `.copy()` on a list.
- A slice passed to `str()` without a name.
- `Str * Int`.
- A borrow error in an `if x = c` binding.
- Hand-computed expected values (all replaced by Python's).
- Loops that the compiler parallelized, which turned off the one-thread build the tests meant to
  cover.

Not checked:
- The full gate (not run for this batch).
- Linux and arm64, including the memory suite, which reads /proc.
- `run_ffi.py` and ASan's leak checks on macOS.
- vlint against a live oxlint (not installed; only the saved outputs).

## Allocation across threads: bounded free lists for par loops, batches handed over, inlined list buffers (bench/workloads)

Profiling the allocation-heavy workloads (calc, lru, hof, wordfreq, sortrecs) found that calc's par
pipeline (the sources lexed on the pool, parsed in order) spent 0.65 G of its 5.1 G on threads: run
with `VU_THREADS=1` it took 4.46 G. The cause was general:

- **Programs with par loops never had the multi-thread free lists.** Those paths were written for
  OpenMP and tasks (`_OPENMP || VU_MT`) and were never switched on when par loops moved to Vu's own
  pool (VU_PAR). So strings and list buffers made on a worker and freed on the main thread piled up on
  the main thread's lists without limit while the workers called malloc for new ones, and boxed nodes
  that each par loop hands to the shared pool were never taken back. Resident memory on macOS
  (`/usr/bin/time -l`; the tests in `tests/memory` read `/proc`, so they pass on macOS whatever
  happens): calc 45 MB for 300 rounds and 152 MB for 1,200 (now 8 and 9 MB), tests/memory/str_par
  602 MB (now 12 MB), node_par 413 MB (now 4 MB). `VU_SEVERAL` (tasks, par loops on either pool) now
  selects them.
- **Full lists are handed between threads in batches.** Each thread keeps, per size, its list and one
  spare batch. A full list (VU_SKEEP strings, VU_LKEEP bytes of list buffers) becomes the spare, and a
  spare already there goes to a shared stack for that size; an empty list takes the spare, or a batch
  from the stack, before malloc. Before, a program with tasks called malloc and free for every buffer
  past the limit. Buffers come from malloc only when a thread's two lists and the stack are empty, so
  together they never outnumber what was alive at once plus two batches a thread. With several threads
  VU_LKEEP is 64 KB (was 256 KB): tests/memory/list_par took 231 MB with 256 KB, 129 MB with 128 KB
  and 73 MB with 64 KB (158 MB before this change), for the same instructions. The slow paths are calls
  that the fast paths end with, so `vu_sfree_` still saves no registers, and `vu_give_chunk` is out of
  line (inlined into every node's release it stopped the C compiler inlining a type's drop into its
  list's: 4% more instructions in calc).
- **List literals, escaping closure environments and list drops** get and give their buffers by an
  inlined copy of the free-list path (`vu_lalloc_in`, `vu_lfree_in`, VU_AINL); other sites still call
  `vu_lalloc` and `vu_lfree`. calc's parser builds a two-element list for every operator: 4.61 → 4.47 G
  on one thread.

Measured against 422d9d7c (instructions retired, median of 5 for calc, 3 for the others, Apple M1 Max,
a loaded machine; every output's md5 the same): calc 5.07 → 4.59 G (-9.6%; 4.75 G after the first
change), lru 4.00 → 4.00 G, wordfreq 2.61 → 2.61 G, sortrecs 2.96 → 2.97 G, and hof 4.24 → 4.31 G
(+1.6%: hof's strings stay on one thread, and the bounded lists cost it a compare on every free
and a call on each of its 675,000 mallocs; with all the multi-thread paths cut out of its C it measures
4.25 G). The benchmark suite: vuc check 2.16 → 2.08 G (vuc has par loops), vuc building C 2.49 →
2.42 G (vuc's peak resident memory checking itself 274 → 270 MB), json, vjq, vjq_big, vlint and
the benchmarks within noise (vlint and vgolint vary by 2-10%
between runs). Attack rounds:
1. Batches between threads: strings in all five size classes and list buffers of many sizes made on
   par workers and dropped on the main thread, round after round (2300), and made by one task and
   dropped by another (2301), each value checked against Python; also under `--san-pool` (the pools
   with freed buffers poisoned), ThreadSanitizer, and release builds with 1, 3 and 10 threads.
   Nothing found. The first version handed the whole list over when full and took a batch when
   empty, with a cap on the shared stack: hof, whose 700,000 live labels passed the cap, freed and
   re-malloced 344,000 of them (+4.6%); and a list going back and forth across full handed a batch
   over and took it back on every step. Both were mine and are fixed (the spare batch, no cap).
2. The same three programs built with `VU_CDEFS="VU_SKEEP=3 VU_LKEEP=48"`, so nearly every free and
   allocation goes through the hand-over paths: `--san-pool`, ThreadSanitizer and 10-thread release
   runs all clean, the same output; calc the same output. Nothing found.
3. Inlined list buffers: list literals of Int, Str, list and Float elements and escaping closures made
   and dropped in loops, checked against Python, in malloc and pool sanitizer modes (2302). Nothing
   found. One of my expected values was wrong (computed by hand; Python's agreed with the program).

run_quick on par_, task, spawn, box, drop, chan, autopar, pipe, node and parmap (185 passed) and on
closure, lambda, lit, drop, env, box, enum, list_, map_, sort and memo (321 passed); run_mt.sh (2
rounds, TSan and optimized): 80 passed, 754_http_ssrf doesn't build here (no OpenSSL headers on this
machine, before the change too). The full gate was not run, and the memory tests weren't run on Linux.

## Str + interpolation built in one buffer (bench/workloads)

hof's profile showed that `"n" + "{i}"`-style sums cost more than the interpolation alone: a `+` chain
with an interpolated operand built each interpolation into its own string (a stack buffer copied
out with `vu_str_unstack`) and then concatenated the pieces. Now a `+` chain of Str values where
any operand is an interpolation with code in it becomes one interpolation (`a + "#{i}" + ","` is
built like `"{a}#{i},"`): one buffer, the spare seed a loop reuses, no intermediate strings. And
`s += a + "{x}"` puts the pieces into `s` one by one, as `s += "{a}{x}"` already did. Chains of plain
text keep the old path.

One behaviour changed, to what the spec says: the old `+` built the interpolation before reading the
variable on its left, so `a + "{f(&a)}"`, where `f` appends `!` to `a` and
returns its length, gave `ab!3`; now operands are read in the order written, `ab3`, as
interpolation and function arguments already were.

Measured against the previous commit (instructions retired, median of 3, every output's md5 the
same): hof 4.31 → 3.74 G (-13%), sortrecs 2.97 → 2.86 G (-3.6%), calc, lru and wordfreq the same.
Against 422d9d7c, after both changes: calc 5.15 → 4.59, hof 4.25 → 3.74, sortrecs 2.96 → 2.86,
lru 4.00 → 4.00, wordfreq 2.61 → 2.60 G. The benchmark suite is unchanged (vuc check 2.09 G, vuc building C 2.42 G; vlint and json measured
alternately with the previous build, 5 and 3 runs each: 2.35 and 3.08 G for both).

Attack rounds:

1. Folded `+` where pieces borrow or change: a variable changed through `&` by a later piece, a let
   in a loop taking the spare buffer, values kept in a list past the loop, a slice view, a map value,
   a variable assigned its own sum and then `"{d.len}" + d + d`, long strings past the stack buffer
   (2303, 2304, values from Python). Found the evaluation order above (`ab!3`, the old compiler).
2. `s += a + "{x}"`: list elements, negative numbers, non-ASCII text, a `&` change in the middle of
   the chain, a target that outgrows its buffer many times (2305). Nothing found.
3. Every output test in tests/targeted whose source adds a Str and an interpolation (169), run with
   `vu run` and compared: all pass. run_quick on str, interp, concat, fmt, spare, chain, format, text,
   plus, last, move, own_, lend and append: 268 passed. The full gate was not run.

**Merging the two allocator changes.** Carved buffers (the json and vlint branch) and free lists handed
between threads (the allocation branch) each passed their own tests, but merged, the compiler's own
stage-2 build aborted now and then: free and realloc were redirected to vu_free_any only after the
hand-over code and the one-thread full-list path, which still called the C library's free, and that
aborts on a carved buffer. The redirect now comes right after vu_free_any's declaration, before any
code that frees. 2355 (200,000 one-element lists and short byte lists freed past the free-list limit)
aborted with exit 134 on the merge and passes now.

## vgolint profiled again (branch r3v): lazy package bodies, shared answers, map copies

vgolint spent most of its extra work on packages imported from the same module. Each worker checked
every function body of such a package before any analysis asked for it. And each worker worked out
the same cross-package answers again: an imported function's SA4023 nilness and its SA5012 slice
facts.

- **Bodies checked when reached** (golint/tc.vu `check_body`, `check_bodies`): an imported package's
  declarations are checked as before, but a function body only when an analysis reads it (ssa's
  noreturn and pure, vet's noreturn), or the whole package when an analysis walks all of it.
- **Shared cross-package answers** (sc_g3 `imported_nil`, sc_g4 `needs_pairs`): published in the
  workers' shared fact map, keyed by the package's variant (`Pk.lkey`: `x [test]` and `p [x.test]`
  see different files, so they get different answers) and the function's full name. A linted target
  also publishes its own SA5012 facts (non-test files of in-module, non-std packages) for the
  workers that import it later.
- **One worker lints imports first** (`deps_first`): with -j 1 the folders are linted in import
  order, so the facts a package publishes are there when its importers need them.
- sc_g4's IR model keeps each node's block, order and graph in arrays instead of maps. SA4023's
  nilness gives a block's last successor edge the block's state by a swap instead of a copy. govet
  stdversion builds its symbol table once per worker instead of once per package.
- **Map copy loops** (compiler, all programs): `for k, v in SRC: DST[k] = v`, where the map has Str
  keys and plain (copyable) values and the body is nothing else, becomes one call to
  `vu_mcopy_M`. When DST is empty and SRC has no removed entries, that call allocates the entries
  and one key chunk of the exact size, and copies keys, values, hashes and the index directly.
  Otherwise it adds entry by entry, as the loop did. DST and SRC are names or field chains (SRC may
  also be indexed: `hs[i].m`), with different roots. The usual borrow and frozen checks apply.

Measured against r3v_base (origin/vu-faster3 422d9d7c), instructions retired, Apple M1 Max, every
output's md5 the same:

- vgolint -j 10, median of 5: 17.03 → 13.88 G (-18%). In the run.sh suite (two interleaved rounds
  of 3): 16.56 → 13.74 G and 16.80 → 14.07 G.
- vgolint -j 1, lowest of 5: 13.31 → 11.78 G (-11%).
- Step by step (-j 1 unless noted): lazy bodies and shared answers, -j 10 16.8 → 15.1; node
  arrays 13.31 → 13.09; map copies 13.06 → 12.74; the nilness swap 12.71 → 12.61; the stdversion
  table and the target's shared facts 12.35 → 12.0 (-j 10 14.3 → 13.7); imports first 11.96 → 11.78.
- The rest of the suite: unchanged within 0.3% (vuc check 2.149, vuc building C 2.49, vjq 1.93,
  vjq_big 4.80, bt, nbody, fannkuch, nsieve, mandel, spectral, json, render). vlint runs on several
  threads and moved 2.02 → 2.05 and 2.02 → 2.35 between rounds. It doesn't use map copies in a hot
  path, and its numbers are noise.

Lazy bodies alone saved nothing at first: sc_g3 and sc_g4 still walked 115 of the 154 imported
packages whole. They only paid off once those answers were shared (-j 10, without lazy bodies:
15.54 G; with them: 15.11 G).

Output checks for every vgolint change:
- golint/xtools at -j 1, 3 and 10.
- A generated module of cross-package SA4023/SA5012 cases at -j 1, 2, 3, 4 and 8, with the
  standard checks and with all of them.
- x/net, x/text and x/crypto, with standard and with all, at -j 1, 4 and 10, against the output
  from before.
- golint/tools/variants.sh at -j 1 to 4.

All the same.

Attack rounds:
1. Map copies, first version: it set the new map's capacity to its entry count. With one entry,
   growth (`cap + cap/2`) left the capacity at 1, and the next add wrote past the end. An ASan build
   of vgolint found it (it segfaulted without ASan). Fixed: the capacity is at least 4. Tests:
   copies into empty and non-empty maps, one entry and then grown, a source with removals (2250);
   the borrow check while looping over the destination (2251) and over a frozen map (2252); copies
   through `var` parameters, returns, closures, recursion and nested map values (2253).
2. Map copies: struct and enum values, a list element's field as the source, a destination that had
   entries and lost them all, copies of copies with removals between them, and 3000 keys (2254).
   Five programs that must be rejected (copies into the map being looped over, into a frozen
   map, into a field of the source's root) gave the same messages from the old and new compilers.
   run_quick on map, each, copy, borrow and frozen: 105 passed. An ASan build of vgolint printed
   the same output with no reports. Nothing found.

The whole targeted suite (run_targeted.sh with the new compiler): 1,392 passed, 0 failed.
Tried and dropped: finding the end of a `//` comment in vgolint's scanner with `find` instead of a
byte loop (12.138 → 12.148 G, no gain).

Not checked: the full gate (not run for this batch).

## vjq's number literals and intern table, buffers taken at once (branch vu-faster4, r4j)

vjq_big (`vjq -c '[..|numbers]|add'` on a 65 MB document) spent most of its parse on number
literals, not on strings: a 17-digit fraction (`0.5802282732638497`) cost 6,800 instructions and one
with an exponent (`1.6933647436740774e+25`) 8,900, against 780 for a six-digit integer. Each went
through `canon_lit`, which built jq's canonical text in three byte lists and then formatted the
double (`fmt_num`, three more lists) to compare the two.

- **fmt_num** (jq/jv.vu): when Vu's shortest repr of a double with a fraction has no exponent, it
  is jq's text already (repr writes plain only with the point at most 3 places left of the first
  digit and 16 right of it, inside jq's plain range; a fraction means no trailing zeros). Checked
  against the old function on 600,000 doubles from about 1e-31 to 1e36: all the same.
- **canon_lit**: a plain decimal that is its own canonical text (`plain_canon`: no '+', no extra
  leading zeros, a digit after the point, the first nonzero digit at most 6 places right of it) is
  compared with the double's text in place. One already in canon_lit's scientific form
  (`d.dddE+n`, or with 'e', which becomes 'E') is kept as it is without formatting the double:
  canon_lit's scientific text has an 'E' and fmt_num's an 'e', so they never matched anyway.
- **parse_num_token**: a literal of digits, a point between digits and an exponent goes to
  `float()` as its own bytes instead of being rebuilt as digits plus `e{exp}` (anything float()
  refuses still takes the old path, `num_text`).
- **Intern table**: each interned key keeps its hash (`ihash`, beside `ilog`), so growing the table
  and undoing a parse don't hash every key again, and the table grows at one key per bucket instead
  of two (648,814 distinct keys in vjq_big).
- **Buffers taken at once** (runtime, all programs): `lower()`/`upper()`, string copies
  (`vu_str_dup`, behind `s + ""` and copies of views) and two-piece concatenation (`vu_str_concat`)
  take their buffer from `vu_salloc` at its final size and copy short strings inline, instead of
  growing an empty string through `vu_str_grow`.
- **Short tails in lower()/upper()**: after the 8-bytes-a-step loop, a 4- to 7-byte ASCII tail
  (most of a short word) is mapped as two 4-byte words that may overlap, instead of byte by byte.
  Checked in C against the byte rule on 24 million strings, every ASCII byte at every place
  (wordfreq 2.525 → 2.510 G).

Measured against origin/vu-faster4 (390680a3), instructions retired, Apple M1 Max, every output's md5
the same:

| workload | before | after |
|---|---|---|
| vjq_big | 4.787 G | 4.288 G (-10.4%) |
| wordfreq | 2.665 G | 2.510 G (-5.8%) |
| lru | 4.023 G | 3.791 G (-5.8%) |
| calc | 4.625 G | 4.538 G (-1.9%) |
| vuc check | 1.980 G | 1.903 G (-3.9%) |
| vuc building C | 2.315 G | 2.237 G (-3.4%) |
| vjq (jq's tests) | 1.916 G | 1.890 G |

Step by step on vjq_big: the intern table 4.84 → 4.71 G, fmt_num and plain literals in place
4.71 → 4.64, float() on the literal's bytes 4.64 → 4.60, scientific literals kept 4.60 → 4.30. Per
literal (300,000 of a kind): 17-digit fractions 6,800 → 3,080 instructions, scientific 8,900 →
3,080, three-decimal fractions 1,690 → 1,180. The rest of the run.sh suite and bench/workloads
(csvroll, graph, hof, life, sortrecs, vm, bt, nbody, fannkuch, nsieve, mandel, spectral, json,
render) are unchanged within 0.6%. vgolint (13.61/13.87/13.80 → 13.88/13.68/13.65 G over three
runs each) and vlint run on several threads, and their numbers are noise.

Output checks for the vjq changes: jq/test.sh (all 721 of jq's tests pass); 1,200,000 generated
literals (plain decimals with leading and trailing zeros, signs, 0 to 22 fraction digits; and
scientific ones with either 'e', signs, leading zeros in the exponent, exponents past the double's
range) printed with `.`, `tostring`, `tojson` and `.*1` by the old and new vjq: identical. On a dozen
edge cases both also print what /usr/bin/jq prints, except `9e1234567890123`, which both print as
`9E+123456789012` (jq: the largest double), as before; several inputs streamed through a pipe in 777-byte
pieces (undoing parses), keys collected with `keys`: the same as the old vjq and jq.

Attack rounds:
1. lower()/upper(), copies and concatenation at every length from empty to 70 characters, ASCII
   and two-byte characters, the results grown afterwards (2400). Nothing found.
2. The same past the small-buffer classes (a 120,000-byte string), static text on either side,
   empty pieces, a loop of concatenations each cased again (2401); copies of views (split pieces,
   strip results, slices) kept in a list and a map while the source is overwritten (2402). Nothing
   found (one test of mine first used `Str * Int`, which Vu doesn't have).
3. run_quick on lower, upper, case, concat, copy, carve, dup (34 passed) and on str, interp,
   split, strip, map (249 passed).

4. The short tails: every ASCII byte at every place of a 4- to 7-byte tail, after no prefix, an
   8-byte prefix and a two-byte character (2403); run_quick on the 18 targeted tests that call
   lower() or upper() (23 passed). Nothing found.

The whole targeted suite (run_targeted.sh, before the short tails): 1,407 passed, 0 failed.

Tried and dropped: a separate scan for runs of spaces in jq's skip_ws (4.30 → 4.37 G: the
compiler already scanned that loop 16 bytes a step), and writing is_delim out in parse_literal so
the delimiter scan could be vectorized (it wasn't; no gain).

Not checked: the full gate (not run for this batch).

## Sort comparators, per-pass buffers for split lists and counted keys, number formatting (bench/workloads, branch r4c)

Profiling csvroll and sortrecs again found these, all general:

- **A Str comparator's `a < b or (a == b and ...)`** (also `>`, the `==` with its sides swapped, a
  longer `and` chain, and nested comparators) computes `vu_str_cmp` once and keeps its result for
  the `==` (`lex_or` in c3_expr.vu). `a` and `b` must be names or field chains (`x.dept`, `p.i.tag`);
  indexes and calls are compared as before. The C compiler couldn't merge the two calls itself.
- **`let f = line.split(sep)` made on each pass of a loop** takes the loop's spare list buffer
  (spare_prep), as `var xs: [T] = []` already did: the list of views grew from nothing (several
  reallocations for five fields) and was freed on every pass. Same rules as the other spares: a list
  that may be kept past its pass (moved, returned, pushed, captured) doesn't take it.
- **A Str key only counted in a map** (`m[k] = m.get(k, d) + x`, map_insert's counter_update, which
  copies a new key into the map) no longer stops `k` from taking the loop's spare buffer
  (`spare_counter` in c4_stmt.vu). The map must be a variable declared before the loop with Str keys
  and Int or Float values, and d and x literals or other variables.
- **Joins and stack-built strings copied out** copy 17 to 32 bytes with four overlapping 8-byte
  loads instead of calling memcpy (`vu_copy_mid`). Putting the same case in `vu_copy_small`, which is
  inlined at every append, cost lru 2.4%, calc 1.9% and hof 1.8%, so it's only in those two places.
- **`{x:.N}` without a width** writes its digits straight into the string: `vu_fixed_fast` returns
  the length, so there is no strlen and no padding pass.

Measured against origin/vu-faster4 390680a3 (instructions retired, Apple M1 Max, median of 5 for the
workloads and of 3 for run.sh; every output's md5 the same):

| workload | before (G) | after (G) | change |
|---|---|---|---|
| csvroll | 3.190 | 2.586 | -18.9% |
| sortrecs | 2.613 | 2.421 | -7.3% |
| calc | 4.618 | 4.616 | 0 |
| wordfreq | 2.662 | 2.665 | +0.1% |
| hof | 3.637 | 3.653 | +0.4% |
| lru | 4.013 | 4.025 | +0.3% |

csvroll step by step: counted keys 3.19 → 3.10, vu_copy_mid 3.10 → 2.99, `{x:.N}` 2.99 → 2.90,
split lists 2.90 → 2.58. sortrecs: 2.613 → 2.415 from the comparator alone. hof's and lru's C is
the same but for the runtime (vu_copy_mid in vu_str_unstack, the fixed formatting); their 0.3-0.4%
is that, or layout, and wasn't looked into further.

The run.sh suite, both compilers building and running the base tree's sources (so vuc check reads
the same vuc.vu): vuc check 2.011 → 2.011 G, vuc building C 2.351 → 2.340, vgolint 13.887 → 13.890,
vjq 1.918 → 1.916, vjq_big 4.814 → 4.823, json 2.382 → 2.380, bt, nbody, fannkuch, nsieve, mandel,
spectral and render within 0.3%. vlint (several threads) read 1.979 → 2.392 in that run and
1.983/1.972 → 1.980/1.980 in two more of 5 each: noise. Wall times moved within the noise of a
machine running a test gate (vuc building C 6.34 → 6.49 s in one run). The compiler's own check is
unchanged: its profile has none of these patterns hot.

Attack rounds:
1. The comparator: sorts of 400 records by a comparator with strings of 0 to 17 bytes (around the
   8- and 16-byte paths of vu_str_cmp), `>`, swapped `==`, an `and` chain, a nested comparator, plain
   names, and an `==` on other operands (no sharing), against Python's sorted (2450). Nothing found.
2. The comparator in an if, a while condition, a closure capturing a name, a const, a var
   parameter changed between calls, and index operands (not shared) (2451). Nothing found.
3. Counted keys: short, 16+ and 300-byte keys, Float values with `-`, continue and break, a key
   also pushed (not reused), a key read after the update (2452); maps declared inside the loop (one of
   Str values, where the key may move into the map) and a var parameter (2453). A program that
   shadowed the map's name inside the loop, meant to fool the map lookup, is rejected by the language
   (locals can't shadow), so that case can't happen. Nothing found.
4. vu_copy_mid: every length from 0 to 40 as join items, a 24-byte separator, and interpolations
   kept in a list (2454). Nothing found.
5. `{x:.N}`: precisions 0 to 17 on 22 values (-0.0, halves, 1e18, past 1e19, subnormals), nan,
   -inf, widths and zero padding, and an append right at the end of a 128-byte stack buffer, against
   Python's format (2455). Nothing found.
6. Split lists: field counts growing and shrinking from 1 to 40, continue and break, pieces used as
   map keys and pushed, the split string changed after the split (its pieces copied first), nested
   loops, and a split list kept in a list of lists (not reused) (2456). Nothing found.

Each test passed tests/try.sh (ASan, UBSan and LSan clean, the C audited). run_quick on sort, cmp,
compar, str_, lex, order, closure, lambda (180 passed); spare, map, count, key, word, freq (153);
join, interp, unstack, concat, build_ (16); str_, text, fmt, format (68); float, fmt, format, fixed,
prec, interp (36); split, spare, view, soft, own_, each, loop (159). Every compiler change rebuilt to
a fixed point (the compiler's own C uses the split spares and counted keys). The whole targeted suite
(run_quick.sh _): 1,411 passed, 0 failed.

Tried and dropped: vu_copy_small itself up to 32 bytes (above).

Not checked: the full gate (not run for this batch); Linux and arm64, including the memory suite,
which reads /proc (the new spares keep at most what the existing ones do, VU_SPARE_MAX).

## vgolint profiled again (round 5, branch r5v)

Profiled at -j 1 (xctrace) on x/tools (`run --no-cache --no-config --default=standard ./...`), golint/
only, no compiler change. Instructions retired, median of 5 interleaved runs on a machine shared with
five other sessions:

- **SA4023's block merge** (sc_g3 `in_state`): a block's in-state merged its predecessors' through a
  set of every key; a key only in the state so far keeps its value (`pmerge(v, 0)` is `v`), so only
  the predecessor's keys are merged in, in the same order. -j 1 12.33 → 11.76 G.
- **`ast.items`** copies the list slice (one allocation of the right size and a memcpy) instead of
  pushing item by item. 11.78 → 11.60.
- **Subtrees from the package walk** (`vet.sub`): `walk_pkg`'s preorder is kept on the target's `Pk`
  with each node's place and subtree size (a node's subtree is a run of the preorder), and 21 checks'
  `preorder(t, [n])` copy that run instead of walking again. Nodes outside the walk (generated files,
  imported packages) and a tree where a node is reached twice fall back to walking. 11.84 → 11.24.
- **An in-module imported package's tree made its full size once** (`ast.reserve` in
  `add_target_shared`): every file's tree first, then the columns reserved for all of them. 11.36 →
  11.17 (noisy; -j 10 13.03 → 12.94).

Together: -j 1 12.33 → 11.48 G (-6.9%), -j 10 14.12 → 12.98 G (-8.1%). Output byte-identical at -j 1,
3 and 10 (and with `--default=all --max-issues-per-linter=0 --max-same-issues=0`, 13,928 lines), and
`golint/tools/variants.sh` passes, after each change. No compiler or runtime change, so no targeted
tests or attack rounds; not checked: the 21-repo and x/ module comparisons with golangci-lint
(`tools/gd.py`, `gox/cmp.py`), and Linux.

### vjq: numbers and the parser's small steps (vjq_big 4.29 → 3.97 G)

All in jq/ (no compiler or runtime change). Per value of an array, measured on generated inputs
(instructions retired, M1 Max): `true` 442 → 328, an integer 701 → 554, a 16 to 17 digit float
2983 → 1369, and `..|numbers` on top of parsing 802 → 736.

- `skip_ws` returns at once when the next byte isn't whitespace (most calls: after a value, after a
  comma in compact input), before setting up its 16-byte scan.
- A plain decimal that is its own canonical text is kept as a literal over the input's bytes
  whatever its double prints (a K_LIT whose text is the double's behaves as lit_num's K_NUM: both
  compare through `lit_text`), so 16 and 17 digit floats no longer format their double to compare
  it, and the condition comes from what the number scan already knows (no second scan).
- Clinger's exact case for any mantissa up to 2^53 (it took 15 digits at most), with a table of
  powers of ten: most 16 digit floats skip `float(str(...))`.
- Generator natives without value arguments (`select`, `recurse`, `path`) are called directly,
  not through `gen_args`.
- A literal's bytes are tested for a digit before the eleven delimiter compares.

vjq_big 4.288 → 3.972 G (-7.4%, 0.53 → 0.50 s), the same output; vjq's tests 1.886 → 1.890 G (noise).
jq/test.sh: 721 of 721. Checked old against new: 12,528 runs (literal number forms of every kind,
long and short floats, exponents, overflow, leading zeros, random nested documents with strings
and escapes, 30 filters including sort, unique, group_by, `==`, tojson, paths, select and
recurse, each with -c, pretty, --stream, --seq, -r and -n) and 125 runs on malformed input
(errors and messages): no difference. Tried and dropped: a separate scan over a string's
printable ASCII run (no change: strings here are about 6 bytes).

Then the interpreter's share of `..|numbers` (736 → 663 instructions per value on top of parsing):
a call to a top-level def without parameters (`numbers`, `scalars`, `values`...) runs its body
directly instead of through call_user's setup, `select(f)` with a simple `f` is evaluated in ev_call
(not through nat.call, the generator dispatch and nat.gen), and binop tests `==` and `!=` before the
arithmetic operators. vjq_big 3.972 → 3.868 G (-2.6%); vjq's tests 1.890 → 1.893 G (noise).
jq/test.sh 721 of 721; old against new, 14,688 more runs with no difference: user defs with and
without arguments, a redefined `numbers`, nested defs, recursion, closures over `$vars`, path
expressions (`path`, `paths(f)`, `|=` on selected values, `del`), try/catch, reduce, foreach,
label/break, `limit`, `first`, `any`/`all`, `$__loc__`, each with -c, --stream, -n with inputs and -s.

## A faster compiler, round 5: variable snapshots as lists, one name walk a block, plain resolution (branch r5c)

Profiling `vuc check vuc.vu` again (xctrace, eight runs merged, inclusive counts) showed three
kinds of waste in the compiler's own source:

- The variables' states saved at every branch and loop (`snapshot`, `restore`, `merge`, used to find
  moved values on some path) were two maps keyed by variable, each state a copied Str. A snapshot is
  now three lists side by side (ids, a state code, the moved line); comparing two snapshots looks at
  the same position first (they are nearly always taken with the same scopes) and searches only when
  that misses. `merge2` no longer copies both snapshots to call `merge`.
- A block's statements were walked twice for their names (`last_names` over the block, then
  `count_names` again for each statement as it was generated), and the names it follows
  (`rest_want`) were computed twice. One walk a statement now gives both.
- Module resolution looked through every scope for every name, even when the name resolves to
  itself (always, in the main file of a program with no other modules). Such a name is now left
  alone without the scope lookup, and that main file keeps no scopes and looks up no names.

Measured against a65bca67 (instructions retired, median of 5, Apple M1 Max, a machine shared with
other sessions): vuc check vuc.vu 1.793 → 1.517 G (-15%), vuc building its own C (debug) 2.101 →
1.845 G (-12%), before the last step below. Step by step for check (built the same way, each against
the one before): resolution 1.893 → 1.882, one name walk 1.882 → 1.852, snapshots 1.852 → 1.639,
no name lookups in a plain file 1.624 → 1.611. The C is unchanged,
so the debug build's wall time (mostly clang at -O0) moves only by vuc's own share; on the loaded
machine it measured 6.7 and 8.0 s, which says nothing either way. Attack rounds:
1. Old and new compilers on every targeted, reject and valid program (1,458): `vu check` output and
   exit code, release C and debug C byte for byte the same (1,021 of them produce C). Release, debug
   C and check output of vuc, vlint, vgolint (multi-module), vjq (multi-module), json and render
   the same; for the last step again (1,022 producing C), and check output and release C of the 54
   module programs in tests/modules the same. Nothing found.
2. Moves on some paths: breaks and continues from inner scopes, if-bindings, match arms, a hoisted
   `?` in a condition, closures capturing a branch's let, moves in nested loops; check output the
   same as the old compiler's on each, and two new tests (2457, 2458). run_quick on move, loop,
   break, continue, match, iflet, own_, shadow, scope and maybe: 180 passed. Nothing found.

Not checked: the full gate (not run for this batch); Linux and arm64.

## Lent sort keys, a Str key's map entry kept (bench/workloads, branch r5m)

- **`xs.sort(key: fn(e) => e.name)`**, a key that is a Str field of the element (or `fn(s) => s` on
  a `[Str]`), no longer calls the closure and copies every key: `vu_sort_key_strf` reads each
  element's string in place as a view (the field's offset in the element), computes the order from
  those, frees only the key array, then moves the elements. Other keys (nested fields, captured
  values, a closure stored in a variable) are computed and copied as before.
- **A Str variable's hash cache (vu_hc)** also keeps the map and entry of its last hit. A later
  lookup, set or slot of that key in the same map checks that entry first (a live entry whose key is
  equal is the one, whatever happened to the map in between) and skips the probe of the index, a
  likely cache miss in a big map: `if k in m: let i = m[k]` probes once.

Measured against origin/main a65bca67 (instructions retired, Apple M1 Max, median of 5; outputs the
same): sortrecs 2.409 → 2.352 G (-2.4%), lru 3.785 → 3.723 (-1.6%), hof 3.652 → 3.650, wordfreq
2.507 → 2.508 (its count is already one lookup). The run.sh suite (median of 3, then 5 for the
ones that moved in the first run while tests ran beside it): vuc check 1.910 → 1.914, vuc building C
2.243 → 2.251, vjq_big 4.289 → 4.293, vgolint 13.552 → 13.565, json 2.383 → 2.388, vjq, bt, nbody,
fannkuch, nsieve, mandel, spectral and render within 0.2%; vlint (several threads) 2.294 → 2.301
in the second run, 1.912 → 2.231 in the first: noise.

Attack rounds:
1. Lent keys: empty strings, a slice of another string as a key, keys with long shared prefixes
   (past the 8-byte radix step), reverse, a generic struct, `[Str]` sorted by itself, the names
   changed after the sort, and the cases not lent (a nested field, a captured prefix changed after
   the sort, a closure in a variable), against Python's sorted (2560); a list inside a struct field,
   elements with optional and list fields, reverse from an expression, one and zero elements (2561).
   Nothing found.
2. The kept entry: the key's entry removed, the map grown past and compacted below its index,
   replaced by another big map at the same address, another map in between, Str values (2562); one
   key across three maps in a list that are swapped between places, with entries removed and added
   (2563). Nothing found.

Each test passed tests/try.sh (ASan, UBSan and LSan clean, the C audited). run_quick on sort (24),
map (107), str/count/lookup/key (175), and the whole targeted suite (1,419 passed, 0 failed). Not checked: the full gate (not run), Linux and arm64, and
tasks sharing a key's cache (vu_hc is a local of one function, so it never crosses threads).

## vlint's module graph skips plain object types (branch r5l)

The module graph parses every TypeScript file's top level (function bodies are already skipped), and
on vlint's own cases most of that went into object types: `vtests/distributive-omit-count/a.ts`
(931 KB of `{ p0: 0; p1: 0; ... }`) was parsed member by member twice, once for its module record
and once for the lint. An object type or interface body whose members are all `name: T;` /
`name?: T,` with T a number, a plain string or a name that isn't a keyword (`simple_members`,
ts/parse.vu, on in the graph's lite parse only) is now stepped over byte by byte. Anything else is
parsed as before, so a syntax error inside a type still drops the file's record as it did: an
earlier version that skipped every object type whole (as function bodies are) changed import(default)
on two files with an error inside a type (`typeof import.meta`, `{ a: import }`), and was dropped.

Measured against origin/main a65bca67 (instructions retired, Apple M1 Max, median of 5 or 7, output
md5 the same): `vlint --threads 1 vtests probes` 1.83 → 1.70 G; `vlint vtests probes` (run.sh)
1.919 → 1.801 G.

Checked: `./oxprobe.sh --saved probes/*` (135 the same; oxlint itself isn't installed here),
batch_test.sh (0 failed), and two attack rounds of import-plugin cases (import/default, named,
namespace, export, no-cycle... on .ts and .tsx files with types holding braces in strings, template
types, comments, mapped types, newline-separated members, `import.meta` and keywords as types, and
unclosed or broken object types): the output the same as before, one and several threads. vtsc
(which never parses in lite mode) rebuilt: vtest.sh 815 ok, 0 FAIL.

## Raw strings and for i, x in xs

**Raw strings.** Every Vu string interpolated, so a regex, a Windows path, a JSON document or a piece
of C needed every brace doubled and every backslash and quote escaped. `r"..."` has no escapes and no
interpolation: `r"(\w+)@(\w+)\.com"`, `r"C:\new\table"`. It ends at the first `"`; to hold one, put
`#`s after the `r` and as many after the closing quote, as in Rust: `r#"{"a": [1, "x\n"]}"#` ends at
the first `"#`. `r"""` is the raw form over several lines, with `"""`'s rules for lines and
indentation. The lexer turns each raw string into the ordinary literal of the same text (backslashes,
quotes and braces escaped or doubled), so everything that takes a literal takes a raw one with no
change elsewhere: `const`s, match arms, `const` parameters (the SQL APIs: a raw string joined with
run-time text is still refused), `re.compile`, map keys. A raw string inside an interpolation
(`"{r"}"}"`) and a `"""` inside a one-line raw string are scanned past correctly; `vu fmt`
prints raw strings as written (`r"""` keeps its `r`). Only one program could read differently: a
variable named `r` followed, with no space, by a comment that starts with a quote (`r#"...`), which
is now an unclosed raw string; nothing in the repository does that.

**for i, x in xs.** `for i, x in xs` was an error on a list ("goes through a map's keys and values").
It now gives each element and its index on lists, slices (`xs[a..b]`: `i` counts from 0, as Python's
`enumerate(xs[a:b])`), list literals, and the pieces of `s.split()`, `s.chars()` and `s.codes()`
(still taken one at a time, `i` counting the pieces); `for i, var x` changes elements in place, and
`_` can stand for either name. A `Str` stays not iterable (as `for b in s` is): the message now says
`for i in 0..s.len` with `s[i]`, or `s.chars()`. The index is the loop's own C counter, read-only (`i
+= 1` is "loop counter 'i' can't be modified"), and the element is borrowed exactly as in `for x in
xs`, so the borrow rules are the same (pushing to `xs` inside is refused; moving `x` out is refused).

What the loop optimizations see: a loop over a list of numbers or plain structs whose body doesn't
name the list was already rewritten into a range loop (`for $x in 0..xs.len: let x = xs[$x]`);
for `for i, x` the counter is `i` itself, so it's the index loop the program would have written, with
loop versioning and range proofs (`ys[i]` unchecked when `ys.len >= xs.len` is checked once before
the loop). A dot product written three ways (200 passes over 1M Floats, instructions retired, M1
Max): `for i, x in xs` 598.8 M, `for i in 0..xs.len` 600.8 M, `for x in xs` with a counter 601.4 M.
Lists of plain structs are still split per field (struct-of-arrays) with the index as the rewritten
loop's counter, list literals stay on the stack, big-map lookups of the elements are still fetched
ahead. Parallel maps and filters and narrow Int lists don't apply to `for i, x` loops (the parser
can't tell a list's from a map's two names; `for i in 0..xs.len` gets them), and the passes that look
at a list loop's element name were checked to use the element, not the index, or to leave the loop
alone (the JSON-alias walk, the grouped-prefetch walk, a search through an index, the struct-of-arrays
scan). Two name counters missed a map loop's second name (`ef_decls`, `fr_lets`): fixed, though no
wrong range came of it in a probe (a sibling `let v = 0` and then `xs[v]` in `for k, v in m` still
stopped with its index error).

Tests 2740–2759 (raw strings: forms, blocks, literal uses, unclosed ones, const parameters; enumerate:
lists, `var`, slices and split pieces, borrow and move rejections, a var index, assigning the index,
a Str, generics, closures, throws, maps beside lists, par loops, struct-of-arrays, rewritten loop
shapes), and five lexer cases in tests/selfhost (an unclosed raw string and raw block, text after
`r"""`, two names on a range, a raw string with braces, backslashes, `#` and a variable `r` before a
comment). The C of every other program (examples, golint, vjq, vknip, vlint, and all 1,025 targeted
and valid tests that compile) is byte for byte what the compiler before this change made.

Attack rounds: (1) the tests above, with `vu check --checks`, found that list literals and struct
lists lost their optimizations under `for i, x` (lit_fusable and the struct-of-arrays check refused
any loop with two names: now allowed; a slice loop or `for var` over a struct list keeps it whole, as
before); (2) `_` as the index (`for _, x in xs`) failed with
"unknown name '_'" in the rewritten range loop (and would have in the struct-of-arrays one): it now
gets a hidden counter; also tried there and fine: `"""` inside a raw string on one line, raw strings in
an interpolating `"""` block, `own fn` closures capturing `i` and `x` stored and called later, a
5,000-element [Bool] list read at `i + 1`, a field view, generic `for i, var x` through a var parameter; (3) the
message for `for var i, x` was reworded so that the old "keys can't be changed" still appears
(targeted 155 checks it); `for i, x in f()?` and `in (f() else [...])`, `for i, var o` over
optionals, spawn in the loop, big Int- and Str-key maps looked up from the elements (fetched ahead,
right sums), debug builds of every new output test, and `vu check --index` (the index and element
get their types for hover): found nothing new; (4) raw consts and `r"""` in an imported module (and
their error lines there), a generic `for i, x` from another module, `r"...".len` and `.split` on a
raw string, returning an element or a list built from two indexes out of nested loops, `for i, var sh`
with `match var` on enum elements: nothing found.

Checked: the targeted tests above and 349 others on loops, slices, splits, literals, strings and the
struct-of-arrays rewrite (all passed, ThreadSanitizer runs of the par ones included);
tests/run_fmt.sh (2,713 passed: formatting twice changes nothing, the same C after formatting);
tests/run_selfhost.sh (fixed point, the seed alone rebuilds it, 71 of 72 edge cases; its two failures
aren't from this change: r22_13_chain_20000 crashes this machine's clang with the old compiler too, and
"vuc_seed.c is stale" because the script builds stage 2 without build.sh's `VU_MEMO=off`).
Not run: the full gate (the machine was shared), arm64, Linux.
## Tasks held up by a task that never waits: what pins a started task, and placement tried (branch vu-faster6)

A task that has started stays on its thread, so a task woken from a channel or a timer waits behind
a task on its thread that computes without waiting, even while other cores are idle.
`bench/workloads/tasks_skew.vu` measures it: one task that computes for about 1.0 s, and PAIRS
ping-pong pairs over one-place channels (`tasks_skew PAIRS ROUNDS N FIRST`; FIRST=1 spawns the
computation before the pairs); the time the pairs finish goes to stderr. With 4 pairs of 2,000
rounds (about 0.003 to 0.05 s on their own) on 10 threads, the pairs finished at about 1.0 s, held
behind the computation, in 5 of 8 runs with FIRST=1 and 3 of 8 with FIRST=0; with 8 pairs (17 tasks
on 10 threads, so some pair must share a thread with it) in 7 of 8 with FIRST=0 and 5 of 8 with FIRST=1. No runtime change came
out of this round; what was found:

- **Why a started task can't move.** Not the allocator: a block freed on another thread goes to that
  thread's free lists (rebalanced through the shared stacks), and a carved slab's under `vu_cv_mu`, as
  channels and par loops already need. It's the C compiler: it treats a thread-local's address as
  fixed for the whole function. Checked with clang: on arm64 macOS both a `__thread` variable's
  address and a VU_FTL accessor's (the asm in runtime.c) stay in x19 across a call it can't see
  into; for x86-64 Linux it folds `&v == &v` across such a call to true, and keeps the address glibc's
  `__errno_location` (declared const) returns in rbx. Every frame of a waiting task (the program's
  functions, the runtime's) may hold such an address: the free lists, `vu_top`, `vu_iobuf`, errno,
  Memo's state, `--profile`'s `tp` in each frame. Moved to another thread, it would go on using the
  first thread's free lists while that thread does. So no point where a task waits is safe to move it
  from, and making one would need every thread-local reached through an accessor that is computed
  again after every call that may switch (an asm with a memory input the switch is seen to change),
  for every one of them (on Linux too, where it's one instruction now), plus errno: not attempted.
- **Placing new tasks apart, tried and dropped.** A count of the tasks that belong to each thread,
  and new tasks started on a thread none belong to (or an idle one), a task about to start on a busy
  thread handed to an idle thread with none, and a thread with tasks of its own stealing only tasks
  that would wait behind another. On tasks_skew it worked when there are fewer tasks than threads
  (4 pairs: 0 of 8 held up, either order; 8 pairs: 4 of 8 with FIRST=0, 7 of 8 with FIRST=1). But
  tasks that talk over channels share a thread today because a thread that steals a new task, then
  waits, steals its partner next; spread out, every message wakes another thread. Instructions retired
  (medians, 3 runs, while a full gate ran): main reading a million Ints from one producer (chan(16))
  0.34 → 3.03 G, 300,000 through chan(1) 0.39 → 13.5 G, 8 workers over two chan(64) 0.56 → 2.51 G,
  4 ping-pong pairs (50,000 rounds) 2.50 → 9.88 G. Each part alone was no better: only protecting
  main's thread still split main from its producer (3.07 G, 13.6 G); only the stealing rule kept the
  producer but lost the pairs (5 runs: 7.2 to 9.8 G against 0.34 G in 3 of 5 before) and the workers
  (1.4 to 3.5 G against 0.56 to 1.4 G).

What would fix it, left for later: moving started tasks (the accessors above), or yielding at loop
back edges in programs that use tasks (sound, since the task stays on its thread, but a check in every
loop costs instructions and vectorization).

Tests: 2660 (a never-waiting task spawned before and after six ping-pong pairs: every pair and the
computation come back), 2661 (a task spawns 40 tasks and then computes; all of them come back). Both
passed tests/try.sh (ASan, UBSan and LSan clean, the C audited) and 3 ThreadSanitizer runs each
(`CC=clang ./vu build --tsan`: exit 0, the expected output, no reports). run_quick on
2660 2661 task chan spawn select: 79 passed, 0 failed. The policy experiment's outputs were the
same in every run (about 200). Not run: the full gate, Linux and arm64 (the x86-64 Linux check above
is of clang's generated assembly, not a run). Wall times were taken while a full gate used every core,
so only the instruction counts and the held-up counts are worth comparing.
## Const lists, maps, structs and variants (branch vu-faster6)

`const NAMES = ["a", "b"]` used to fail ("a const must be a number, true/false, text ..."), and with
no global state a lookup table was built in `main` and passed down to every function that read it.
Now a const can be a list, map, struct or variant built from constants, at any depth, naming other
consts (`const TABLE = [PRIMES, [1, 2]]`, written in any order, across modules as `geo.NAMES`), with a
type when the value doesn't give one (`const WORDS: [Str] = []`); `[0] * N` works too.

- **Semantics: a borrowed parameter that every function has.** Each function (and closure) that names
  one gets a read-only variable of a new kind, `const`, so indexing, `.len`, `in`, `for`, slices,
  `let v = C`, `match`, JSON and read-only parameters (generic ones too) work as they do on a
  parameter, and so do the refusals: changing it (`push`, `C[k] = v`, `&C`, `for var`) says "'C' is a
  const, which can't be changed"; moving it (`var xs = C`, an `own` parameter, `return C`, `[C]` in a
  function) says "can't move const 'C'". A Str read out of one is copied, as from any borrowed value. A
  local or parameter may shadow it. Closures don't capture it (a closure that reads only consts stays a
  plain function value), and par loops and tasks read it directly. It holds only plain data: a
  closure, channel or `Shared` value (even a left-out field defaulting to `shared_map()`) is refused.
  Reading one is pure: `vu check --checks` shows a function that reads a const computed once outside a
  loop.
- **Code.** A list of number or text literals is static data: the elements in a `const` C array and a
  list header whose capacity is 0 (a view's: nothing frees or grows it). Anything else is a C global
  built once by `vu_consts_init`, called first in `main` (and from a `--lib` library's constructor),
  before any thread starts. Neither is ever freed: a task may still be reading one as the program
  ends, and what a global points to is reachable for LeakSanitizer. In a split build the globals are
  `VU_G`, one copy for every part. A struct field's default may name one (each value gets its own copy).
- **Measured** (instructions retired, Apple M1 Max): a keyword map and a weight list read 20 million
  times from a function, as consts 2.699 G, passed as parameters 2.728 G (the same work, two fewer
  arguments a call). The compiler doesn't use the feature, so its own C is unchanged apart from the
  new code.

Attack rounds (each new program through tests/try.sh: ASan and UBSan clean, the C audited; TSan on
the thread test):

1. Lists of every element type, maps, structs and enums, nesting, refs in any order, threads, closures,
   generics, shadowing, copies, purity, the refusals (2800-2819, modules/65). Found: a negative literal
   in a static list made C that didn't compile (`vu_neg(3, 9)` isn't a constant initializer: now
   written `(-3)`); a const reading another's parts (`const N = P.len`) said "unknown name 'P'" (now
   says a const can hold another whole but not read its parts); `[P[0]]` was called "a constant" in
   the error (now "an index or slice"); a const struct that leaves out a field whose default names a
   list const said "unknown name" (defaults are now written out, and ordered among the consts); a
   generic struct (`Pair(a: 1, b: "x")`) was refused as a call.
2. Str elements pushed into owned lists, optional and Byte lists, Int-keyed and empty maps, deep
   nesting, 5,000- and 3,000-element static lists, duplicate keys, overflow in a const's arithmetic
   (panics at startup, as a scalar const's does), `--lib` (a C program calling an exported function
   that reads a const map), split builds (VU_SPLIT=always, four parts). Found: `const Z = [0] * 4` got
   the generic "a const must be" error (a repeated list now counts as an aggregate).
3. Loops the optimizer rewrites (a list of structs summed in a nested loop, a byte scan over a const
   [Byte], a matrix product over a const [[Float]], indirection through a const index list, Str
   methods in a loop), return and if-expression moves, `vu test` on consts. Nothing found.
4. `--debug` builds, `vu test`, `vu def`, `vu fmt` (typed and multi-line consts print back the same,
   idempotently). Nothing found.

run_quick on const, default, closure, lambda, par_, spawn, task, generic, shadow, struct, enum, map_:
380 passed, 0 failed. run_tools.py (vu test, vu lsp): 31 passed. Selfhost cases r40_* (a typed
multi-line const, `const X: = ...`, `const X: [Int]` with no value, `[1] [2]`).

Not checked: the full gate (not run for this batch); Linux and arm64; LeakSanitizer itself (macOS's
ASan doesn't support detect_leaks, so try.sh's leak check and run_modules.py, which fails 40 module cases
here (two checked by hand: the abort is ASan's "detect_leaks is not supported"), couldn't run it; the globals keep what they hold reachable, which is
why LSan shouldn't report them, but that's reasoned, not run).

CI on Linux found a leak in test 2803 that macOS's sanitizer can't see (it has no leak checker). A const built at start-up and named only by other consts' values (`BIG` there) is written and never read. In a one-file build its global is `static`, so gcc drops it, along with the only pointer to its list. Such globals are now marked `used`. gcc-14 at -O1 keeps `VC_BIG` with the change and dropped it before.
## Tuples and multiple return values (branch worktree-agent-abfd03c909291033a)

`fn f() -> (Int, Str)` used to be rejected, and a function that returned two things needed a
`type Pair[A, B]` of its own. Now:

```
fn divmod(a: Int, b: Int) -> (Int, Int):
  return a / b, a % b                 # or return (a / b, a % b)
let (q, r) = divmod(17, 5)            # var (q, r) to change them; _ skips one
let t = divmod(9, 4)                  # t.0, t.1; t.0.1 for nested ones
var scores: [(Str, Int)] = []         # in lists, maps, optionals, fields, generics, channels
```

How it's built: a tuple type `(A, B)` is the instance of a generic struct `2tuple[T0, T1]` with fields
named `0` and `1` (templates for 2 to 16 elements, made by `collect`; a name can't start with a digit,
so no program can write or redefine one, and nothing had to be reserved). Its type text is
`2tuple[A, B]`, which the existing generic machinery resolves to an instance, so moves, copies (a tuple
of plain values is plain), C layout, freeing, optionals kept in place, generics, closures and channels
needed no new code. `(a, b)` is a call that builds the struct, its type arguments inferred from the
elements or the expected type; `t.0` is a field read with the field rules (`let v = t.0` of a list is a
view that freezes `t`). Messages show `(Int, Str)`, never the instance's C name (`disp`, `tn`).

- Both `return a, b` and `return (a, b)`: the first is the multiple-return form people expect from
  Python and Go, the second is just a tuple value, so it comes free; neither is ambiguous, since a
  `return` takes one expression.
- `let (a, b) = e` is parsed into a hidden `let tup__N = e` (a name no program can write) and one
  `let a = tup__N.0` per name marked as a take. When the hidden let owns the tuple, each take moves its
  element out (a plain C copy of the field, no copy of the list or string), `_` frees what it skips, and
  after the last one the tuple counts as moved. When the tuple isn't the function's (a parameter, a
  struct's field, a loop binding) the hidden let is a view, and each name is the ordinary `let` of its
  element (a view or a copy), so the rules and messages are the ones a field already has. Because the
  names are ordinary lets, every pass that looks at a block's declarations sees them. The hidden let is
  never built in a region (its elements leave it).
- The lexer reads digits right after a `.` as an element index, so `t.0.1` is two elements, not
  `t` and the Float `0.1`; `t.01` and `t.0x1` are errors.
- JSON: a tuple is an array of its elements; reading needs exactly that many.
- Structs have no `==` and can't be interpolated, so tuples don't either (the task said "if structs
  support it"; they don't). Not done: nested patterns (`let ((a, b), c)`, an error that says to take it
  apart in two lets), `for (k, v) in`, assigning to `(a, b)` (an error that suggests `swap`), an `impl`
  for a tuple type, and tuples as SOA candidates (only struct items are, as with other generic
  instances).

Tests: targeted 2700 to 2719 (10 output tests, 10 rejects), tests/modules/65_tuples_across (a module's
tuple types and functions used from main), and eight lexer and parser cases in tests/selfhost
(`t27_tuple_*`). `vu fmt` prints the new syntax back unchanged and is idempotent on all of them, and
formatting keeps their C the same (checked as run_fmt.sh does, on these files).

Attack rounds:

1. Misuse, as messages: destructuring an Int or a struct, the wrong number of names, an element past
   the end, `(nil, 1)`, `(Int,)`, `()`, assigning to a tuple, `t.01`, a frozen tuple pushed to, a moved
   tuple used again. Found: a missing element said `type 2tuple__G3_Int3_Str has no field '2'` (the C
   name; the same line printed a generic struct's C name, `Pair__G...`, as the code shows: fixed for both
   with `tn`); assigning to
   `(x, y)` gave only the generic "can only assign to a variable" (now says to assign each or use swap).
2. Behavior under the sanitizers and in release builds: owned lists, strings, maps and optionals moved
   out of tuples in loops and branches, skipped elements freed, tuples of tuples, tuples in lists, maps,
   optionals, structs (with defaults) and enum variants, generic functions and structs over tuples,
   closures over and returning tuples, typed and message errors, a channel of tuples, par and unordered
   loops. Found: `f() else (nil, "y")` couldn't tell the type of `nil` (the fallback was probed with no
   expected type before being given the call's; generic structs had it too: `else Pair(nil, "")`);
   a loop that builds a list of tuples wasn't run as a parallel map (`vu check --checks`: "it calls
   2tuple"), because the auto-parallel check didn't know a generic struct's construction is pure (so
   neither was one building a `Pair`, by reading the check); a struct field's default
   couldn't be a tuple (`size: (Int, Int) = (80, 24)`). All fixed.
3. Less likely uses: own and var parameters of tuple type, fork-join shaped recursion returning tuples,
   trees holding tuples (regions), destructuring a loop binding and a list element (views), a Str element
   moved to an own parameter, a list element popped, Shared, 17 elements, capabilities and borrowing
   closures in a tuple, tuple map keys, match on a tuple, modules. Found: `(fs, 1)` said "Fs can't be a
   type argument" (now: "a tuple can't hold Fs"). `from_json` of an object where a tuple was expected
   said "expected a list" (now "expected an array of 2 elements").
4. Optional tuple results, function types returning tuples, typed errors with tuple results, a list of
   300,000 plain tuples read one element at a time (also with `VU_SOA=full`), `.0` on an optional, a list,
   a Float literal and a struct, and a borrowed element given to an own parameter. Nothing found.

Each output test passed tests/try.sh (ASan, UBSan and LSan clean, the C audited with the gate's warning
flags); the probes also ran with `vu run --release`. The whole targeted suite (run_quick.sh _): 1,435
passed, 0 failed. run_fmt.sh: 2,706 passed, 0 failed. run_selfhost.sh: fixed point, and the eight new
edge cases as recorded; on this Mac it also reported the seed stale (it builds stage 2 without
build.sh's `VU_MEMO=off`) and `r22_13_chain_20000.vu` different (Apple clang crashes on its 20,000-term
expression), neither from this change. run_modules.py can't run its output cases on macOS (it asks for
LeakSanitizer); 65_tuples_across passed tests/try.sh instead.

Not checked: the full gate (not run for this batch), Linux and arm64.
## while v = opt:, if v = opt and cond:, optional chaining x?.name

Three forms for optionals (SPEC.md, "Control flow"):

- `while v = opt:` (and `while var v = opt:`) is read by the parser as `while true:` / `if v = opt:
  ...` / `else: break` (parse_while_let, c1_front.vu), so the optional is evaluated on every pass,
  break and continue are a loop's, and the binding borrows exactly as `if v = opt` does: a place it
  binds stays frozen for the body; a call's value (`while v = pop_front(&q)`) is the pass's own, so the
  body may change q. A `?` in it runs on every pass (it's hoisted inside the loop, before the if).
- `if v = opt and cond:` (and elif): the if node's first kid is a `letand` (the optional, then the
  conditions); if_chain evaluates the condition in the binding's scope, the block in a scope of its
  own, and with an else, a flag says whether the block ran (`if (!ok) { else }`), so the else runs
  when either test fails. What the condition moves is merged as moved on some paths for the else and
  after (it runs only when the optional isn't nil). Several bindings, `if a = f() and b = g(a):`,
  become an if inside the first one's block, so they can't have an elif or else (that block would
  also be the else of the later bindings: an error that says to nest them). `or` after a binding is an
  error that says why.
- `x?.name` and `x?.m(args)`. `?.` is a token (`?` then `.`, not `..`). `f()?.name` already meant "pass
  f's error on, then read the field" (compiler/c6_pkg.vu, std/mail.vu, mcp/git and three more use
  it), so the parser keeps that tree, a field (op "?.") of a try (op "?."), and the checker tells the
  two apart by type: after a call that can fail, the try is hoisted as any `?` is (old meaning);
  after anything else, it's optional chaining (oc_gen, c3_expr.vu). `f()??.name` does both. The value
  is the field as an optional (an optional field isn't wrapped again, so `a?.b?.c` chains); the next
  `.` applies to the optional. Plain data, Str and Str? are copied; any other field gives a read-only
  view (a place in x's variable, as a field read is), and one of a temporary is an error. A method
  call's arguments run only when x isn't nil (their moves are merged as some-paths); a method that
  changes its receiver (a var first parameter, or push/pop/sort... on a list) binds x for writing, as
  `if var` does; one that can fail is an error. The whole thing is one C statement expression, so
  it runs where it's read. Messages added: `?.` on a non-optional, assigning or pushing through `?.`,
  `x? .name` on an optional (says to drop the space), and the "may be nil" message for `x.name`
  now mentions `x?.name`.

Attack rounds:

1. (While writing it) inline optional result types (`Int?` that the program never names) weren't
   registered, so their C struct was missing: the result type is now registered (reg). A method that
   changes its receiver failed with "'q?' is a read-only binding": such methods now bind x for
   writing.
2. Moves in a call's arguments and in a condition after a binding (freed exactly once, ASan/LSan),
   closures (one capturing a local), a generic struct's field, a par loop over `[Q?]`, a `?.` call
   nested in a `?.` call's arguments, functions returning optionals, `while v = next(&i)?`. Found: a
   `?.` in a while condition was emitted once before the loop (an endless loop), and one on the side
   of `and`/`or`/an if expression that isn't taken still ran its method: oc_gen's code is now one
   `({ ... })` expression (a view's is `(*({ ...; &r; }))`, its variable declared outside).
3. Plain-struct (inline) optionals with `while var`, an interface value's method, an enum's method,
   map and Str optionals (`m?.get(k, 0)`, `s?.upper()`), two bindings with conditions between them;
   misuse: `&x?.n`, `for x in x?.items`, `x?.n` alone on a line, unknown fields and methods, `.len.len`,
   a `T?` given where `T` is expected, the binding used after a while. Nothing found.

Tests: 2780-2799 (7 output, 13 reject), each output test through tests/try.sh (ASan, UBSan and LSan
clean, the C audited, release run the same); tests/selfhost r40_* (7 lexer and parser cases). The
whole targeted suite: 1,441 passed, 0 failed. run_selfhost.sh: fixed point, the seed alone rebuilds
the compiler, 73 of 74 edge cases; the one that isn't, r22_13_chain_20000.vu, is this machine's clang
crashing (Illegal instruction) on its C, which is byte for byte what the compiler before this change
makes; its "seed is stale" line compares with a build without VU_MEMO=off, which build.sh sets (the
compiler before this change differs from its seed the same way). run_tools.py (vu test, vu lsp) 31
passed. vu fmt prints the new tests back unchanged (a comment as a block's first line is moved to
column 0 by vu fmt, as it was before this change). Not checked: the full gate (not run: other gates
were using the machine), Linux, arm64, vu lsp with the new forms open.
## Default parameter values and named arguments (branch vu-faster6 + defaults)

`fn f(a: Int, b: Int = 2, c: Str = "x")` gives trailing parameters defaults, and a call can name its
arguments after the positional ones: `f(1, c: "y")`, `f(c: "z", a: 7)`. Until now the first was a
parse error and the second "named arguments are only used when creating a struct".

The rules are the struct fields' (SPEC, "Variables and functions"): a default is a constant (a
literal, a const, `[]`, `{}`, `nil`, or a struct or variant built from those), checked once where
it's written and made again at each call that leaves it out, so it can't read earlier parameters.
Once one parameter has a default the rest need one; a `var` parameter can't (the caller passes the
variable, `f(x: &v)`), `own` and `const` ones can. Arguments are evaluated in the order written, then
the defaults. Naming works for top-level, generic, nested and extern functions, method syntax
(`x.f(k: 1)`, the receiver being the first parameter), interface functions (called by name, as a
method, through an interface value, under a bound; the defaults go in the interface's signature, an
impl's function can't have them) and `spawn`. A function used as a value has its whole signature, and
calls through values stay positional (named arguments there say so). Closures can't have defaults.
Structs keep their rule (all named or all positional).

How: a pass right after module names are resolved (`np_items`, c5_build.vu) walks every function
body with its scopes and rewrites each call by name of a function it knows (top-level, interface,
or a nested function in scope) into the plain call: arguments in parameter order, the ones left out
replaced by copies of their defaults (with fresh ids and the call's line). So purity analysis,
memoization (`rec(n - 1) + rec(n - 2, m: m)` is still cached), closure specialization, const-parameter
checks, extern calls, fork-join and the struct-of-arrays pass all see an ordinary call and needed no
change. `x.f(...)` needs x's type, so `method_call` fills those with the same `np_fill`. An argument
moved out of written order carries its written place (in its node's `ival`); `call_args` and
`hoist_tries` (the `?` calls moved ahead of a statement) evaluate in that order (`written_order`), and
`lam_inline` leaves such calls alone. Defaults' names are resolved in the module that writes them,
so a module's default can use its private consts.

Fixed on the way: a struct field's default that names a const read a local variable of the same
name where the struct was built (or failed on its type). Now that's an error naming both, for fields'
defaults and parameters' ("the default of parameter 'x' (of lim()) uses 'LIM', but a local variable
here has that name").

Cost: `vuc check compiler/vuc.vu` retired 1.60-1.62 G instructions before and 1.62 G after (two runs
each, a machine shared with other builds: within noise; the pass is one walk of the tree).

Tests: targeted 2720-2725 (defaults of every kind, written order with effects, moves, `&` and `?`,
methods and interfaces, generics, nested functions and closures, par loops, recursion and memoizing,
throws and spawn, corners) and 2726-2739 (unknown, repeated and positional-after-named arguments, a
missing required one, defaults on var parameters, not trailing, not constant, of the wrong type,
named arguments through a function value, a default hidden by a local, for fields too, impl
defaults, a var argument named without `&`); tests/modules/65_defaults_named (private consts and
variants as defaults, qualified, from-imported and method calls); tests/ffi/47_defaults_named;
tests/selfhost np_* (8 parser and checker edge cases). 597's expectation changed: named arguments
reordered with run-time text for a const parameter are now rejected by the const check.

Attack rounds:
1. Basic calls and every error: a default naming a const that a local hides at the call read the
   local (an old bug of fields' defaults too). Fixed as above.
2. Generics, nested functions, interfaces (plain, generic, bounds, values), modules, extern, par
   loops, spawn, memoizing: naming the receiver of a method call said "given twice: by position and
   by name"; it now says it's the value the method is called on. Nothing else (my own test mistakes
   aside).
3. SoA lists, exported functions, `else`, function values' signatures, locals shadowing a function
   (lambda parameters, match bindings, loop variables, a fn value), built-in methods named like user
   functions (`m.get`, `xs.push`, `s.split`), TSan: nothing. Then evaluation order: `f(b: p()?,
   a: q()?)` ran q first (hoist_tries walked arguments in parameter order). Fixed; reading the code
   for other evaluators found lam_inline, now skipped for such calls.
4. `?` and effects in method-syntax calls, struct defaults inside parameter defaults, duplicate
   parameters, mutual recursion, calls before the definition, coercions in defaults: a hidden name
   inside a struct a default builds was reported at the declaration, not the call. Copied defaults
   now carry the call's line, and errors in them add "(in the default of parameter 'i')" (a type
   parameter's default of the wrong type now points at the call too).
5. A generic interface's default of type T (right and wrong instance), loops with parallel forms
   (release builds), generic functions over SoA lists, built-ins and variants with named arguments,
   `vu fmt` (unchanged and idempotent on messy input): nothing found.

Checked: tests/try.sh on every new program (ASan, UBSan, LSan clean, C audited), the whole targeted
suite (1,441 passed, 0 failed, before rounds 3-5's fixes; after them the 313 matching named, default,
own_, struct, method, iface, generic, nested, closure, try_ and the new numbers: 313 passed),
run_selfhost.sh (the 8 new cases pass; r22_13_chain_20000 fails here because Apple clang crashes on
its C, with the old compiler too, and "the seed is stale" because the script builds without
VU_MEMO=off: with it, the compiler's C equals the seed), run_pure, run_memo, run_tests, run_tools
(lsp, vu test) and run_fmt (2,714 passed) as they are, and run_modules (60 passed) and run_ffi (50 of
53: the three par-loop checks fail on this Mac with the old compiler too) with leak detection off,
which macOS's ASan doesn't have. Not checked: the full gate, Linux and arm64, the debugger suite.
## par for: a chunk split after it is taken (bench/workloads/par_skew.vu, branch vu-faster6)

A `par for` hands its passes out in chunks of cnt / (threads * 16) from one counter, and a chunk,
once taken, ran to its end on that thread. When the work sits in a few passes the thread holding
their chunk finished long after the rest: in `par_skew cluster` (8 adjacent passes holding half of
the work, all in one chunk) one thread ran all 8 while the others waited.

Now each thread on the pool publishes what is left of its chunk in a slot of its own (cur and hi
packed in one 64-bit word, so it changes with one compare-and-swap) and runs it a batch at a time; a
thread that finds no chunk left takes the upper half of the slot with the most left, instead of
stopping, and runs that the same way. In the runtime only (`vu_par_split_chunks` in rt/runtime.c):
the compiler's chunk size and the order chunks are handed out are unchanged.

- **Batches by the clock.** A batch starts at one pass and doubles while it takes under 10 us,
  halving past 40 us (VU_PAR_BATCH, 20 us), and a thread starts from half its last batch when it ran
  the same loop last (a loop in a loop doesn't ramp up each time). A pass under a batch's time is
  claimed with the others (one compare-and-swap on the thread's own cache line a batch, no shared
  counter a pass, so soa_par's fine-grained case stays as it was); a heavier pass is claimed alone,
  so what is left after it can move.
- **Only what's worth moving.** A slot holding less than half its owner's batch (about 10 us of
  work at its rate) isn't taken, so the end of a fine-grained loop doesn't move a few passes'
  cache lines between cores.
- **Units.** Slots count units of u = cnt / 2^31 + 1 passes, so their bounds fit in 32 bits: 1 pass
  below 2^31 passes, 2^33 for the whole Int range.
- **Left as they were**: unordered loops' chunks (4096 passes, fixed by the language: their
  boundaries are part of the sums' order), element loops and reductions on vu_par_run_auto, fork-join
  jobs (all with no slots, `vu_pj.sl` NULL, whole chunks as before), a par loop that runs on its own
  thread (nested, one thread, the pool busy), and the OpenMP build. A panic or exit in a pass stops
  the program as before, whichever thread runs it; nothing waits by spinning (a thread that finds
  nothing to take returns to the pool).

Measured on the Apple M1 Max (10 cores) **while full test gates of other branches ran** (load
averages 10 to 90), so the wall times are noisy; instructions retired are steadier. Median of 5
runs, base = the branch before this change:

| workload | wall before | after | CPU use before | after |
|---|---|---|---|---|
| par_skew cluster 2000 1000000 | 2.98 s | 0.94 s | 184% | 589% |
| par_skew cluster, 4 threads (3 runs each) | 3.30-3.76 s | 1.50-1.96 s | 146-165% | 283-359% |
| par_skew tri 3000 2000 (pass i costs i) | 2.63 s | 2.45 s | 474% | 509% |
| par_skew fine 200000 2000 | 0.23 s | 0.22 s | 404% | 441% |
| par_skew half 2000 1000000 (one pass = half), 3 runs | 3.24 s | 3.05 s | 171% | 178% |

(cluster, tri and fine: before and after run in turn, 5 times each, load average 25 to 33.) `half`
can't get faster: its one pass is half the work, and the wall time is that pass (the thread running
it already had little else). `tri` had a tail of about one chunk; its 7% is inside this machine's
noise today, so it isn't claimed. The par examples, run in turn the same way: soa_par 0.22 s
both, spectralnorm 5500 0.25 to 0.21 s, mandelbrot 8000 0.635 to 0.66 s over 10 runs each (the same
C built with and without slots, so only the runtime differs: 1.07 to 1.04 s); their CPU time is the
same before and after, and these differences are inside the noise both ways.

Instructions (G, median of 5; the loops that don't change get the same count within noise):

| | before | after |
|---|---|---|
| mandelbrot 16000 | 52.339 | 52.299 |
| spectralnorm 5500 | 9.145 | 9.177 |
| soa_par 4000000 50 (bench/design) | 3.834 | 3.835 |
| par_skew fine 200000 2000 | 6.817 | 6.899 |
| par_skew tri / half / cluster | 36.35 / 16.23 / 16.17 | 36.44 / 16.22 / 16.14 |
| nbody 5000000, fannkuch 10 (no par loop) | 0.877, 1.343 | 0.877, 1.342 |

`fine` (2,000 par loops of 200,000 one-line passes, 160 chunks of about 1 us each a loop) is the
worst case: +1.2% instructions (7 interleaved runs each), about half of it the two clock reads a
batch (taking them out: 6.92 to 6.88 G) and half the slot's bookkeeping. Its wall time didn't
change (above).

Not done: a cluster of heavy passes among passes a thousand times cheaper is still run by one
thread when one batch, sized by the cheap passes before it, covers the whole cluster (test 2641's
first version, light passes of 10 steps around 8 of 20,000: no split at 2, 3 or 10 threads). Capping a batch at half of what
is left would split it, but makes every chunk at least log2(chunk) batches, which `fine` pays
for in full.

Attack rounds:

1. Targeted tests 2640-2649: one pass half the work (2640), 8 heavy adjacent passes in one chunk
   (2641), triangular loops heaviest last and first (2642), 0, 1, 2, 3, 5 and 7 passes (2643),
   steps by 3, 5 and 7 and inclusive ranges (2644), negative counters (2645, 2649), a panic in the
   heaviest pass (2646), exit(0) from the upper half of a heavy chunk (2647), one loop run 40 times
   cheap then heavy (2648); each pass also counts its runs, so a pass run twice or never shows. My
   first versions had 1-pass chunks at 10 threads (nothing to split: a count of steals said 0) and
   two test mistakes (an Int overflow in 2644, two printed lines in 2645), not findings. Found: gcc
   -Wextra's missing-field-initializers on the serial path's job (fixed), and the cheap-then-heavy
   cluster above (a limit, kept).
2. 2650 (a panic in the half a thief takes), 2651 (the whole Int range: units of 2^33 passes, a
   panic in pass 5 comes at once), 2652 (2^31 + 5 passes: units of 2); by hand, 2^31 + 5 passes
   each setting its own byte (all exactly 1) and 2^32 passes by 256; every test at 1, 2, 7, 64 and
   256 threads and 60 times each at 3, 10 and 16; a --debug build's backtrace from a split pass; a
   random loop checker (lengths to 6000, steps 1-5, inclusive or not, a run of 1-40 heavy passes
   anywhere) against the same loop in order, 24 seeds x 40 loops at 2, 5, 10 and 33 threads and
   under ThreadSanitizer at 2, 4 and 7 (a deliberately broken steal, taking one pass too many, gave
   12 and 32 errors, so it catches that). Nothing found.

ThreadSanitizer (CC=clang vu build --tsan; this Mac has no Archer, so run_targeted skips it here):
tests 2640-2652 at 2, 3 and 4 threads, and all 100 targeted tests with a `par for` at 3 threads:
exit codes and output as expected, no reports (95_deep_recursion_par doesn't overflow under TSan,
the same with the compiler before this change). run_targeted on every test named `par` (180 passed,
0 failed); tests/try.sh on par_skew (sanitizers clean, the C audited, also with gcc-14 -Wall -Wextra
without OpenMP, which is what compiles this code). Every runtime change rebuilt to a fixed point.

Not checked: the full gate (not run for this batch); Linux, arm64 Linux and x86-64 (the slots use
64-bit compare-and-swap and posix_memalign only); wall times on an idle machine.
(**Later**: the slots belong to each par for's job on the pool's list, and a chunk of one pass gets
none: "One pool for concurrent, split and nested par loops".)
## Nested par loops share the pool (branch vu-par-nested)

A `par for` can't be written inside another, but a par body may call a function that has one, and
until now that inner loop always ran in order on the thread running the pass (`vu_par_inside`). An
outer loop with fewer passes than threads (`par for p in 0..3` on 10 cores, each pass a big inner
loop) used 3 cores. Now (runtime only, `vu_nest_run` in compiler/rt/runtime.c):

- A par loop reached in a chunk of a par loop on Vu's pool takes its chunks from a counter of its
  own, and before each chunk reads `vu_par_idle`, the count of pool threads waiting for work (workers
  out of outer chunks, and the outer loop's own thread waiting for them). Once one is idle it
  publishes the loop on a list (`vu_nests`) and wakes them; they take chunks from the same counter.
  Help first, publish late: an inner loop started while every thread was busy still gets help in
  the outer loop's tail, and while all are busy an inner loop costs one atomic add a chunk, as
  before.
- The chunks are the ones the loop computed (`cnt / (threads * 16)` passes), each runs whole on one
  thread, and the publisher, once no chunk is left, takes the loop off the list and waits for the
  threads still running one of its chunks. Helpers never wait on the loops they help, so nests of any
  depth (and recursion with a par loop) end.
- Not inside a chunk that catches its own panic (an unordered loop's, a search's: `vu_ap_jmp`) or in
  an exported function that can fail (`vu_lib_jmp`): a panic there jumps back on its thread, past the
  loop's wait, so those inner loops run in order as before. Unordered loops, maps and searches inside
  a `par for` still run in order (SPEC.md's rule unchanged); a `par for` in an in-order loop that is
  itself in a pool chunk can still be shared. OpenMP builds are untouched.
- `vu_par_done` is now broadcast rather than signalled when the last worker finishes (a publisher may
  wait on it too, for its helpers).

Measured on an Apple M1 Max (10 cores) with other sessions running beside it (load average 20 to 50:
first while a full test gate ran, then after it ended), so wall times are noisy; instructions retired
are not. bench/workloads/par_nested.vu (an outer par for of P passes, each a par for of 4000 passes
of 100,000 steps), median of 5, each run as wall time and CPU (user + sys over wall):

| P | before, during the gate | after, during the gate | before, after it | after, after it | instructions |
|---|---|---|---|---|---|
| 2 | 3.04 s, 64% | 0.63 s, 306% | 0.94 s, 197% | 0.28 s, 689% | 8.02 → 8.06 G |
| 3 | 1.11 s, 250% | 0.47 s, 617% | 1.04 s, 282% | 0.57 s, 512% | 12.03 → 12.04 G |
| 4 | 1.01 s, 374% | 0.65 s, 592% | 1.06 s, 361% | 0.77 s, 505% | 16.05 → 16.04 G |

Single-level par loops, instructions (median of 5, outputs the same; two runs): mandelbrot 2000
0.832 → 0.830 G and 0.826 → 0.825 G, nbody 5000000 0.875 → 0.874 G and 0.874 → 0.874 G,
spectralnorm 1500 0.704 → 0.705 G and 0.701 → 0.701 G. An outer loop of 2000
passes, each a nested par for of 37 short passes (2623): 0.037 → 0.039 G (publishing in the outer
loop's tail, thousands of times).

Attack rounds:
1. A panic in an inner chunk (on a helper or the loop's own thread: that panic, exit 101, the
   backtrace through the inner and outer functions in a debug build, 2624), exit(0) and eprint in
   inner chunks (2625), three levels deep (2621), inner loops of 0 to 5 passes (one chunk: in order;
   a few one-pass chunks: published, 2622), an outer loop of 2000 passes (2623), 13 uneven outer
   passes (inner loops publishing mid-loop, 2626), recursion with a par for 4 levels deep (2627),
   chunks allocating Strs and lists freed on other threads (2628), an unordered sum in inner passes
   (2629), three tasks with nested loops at once (2630), a stack overflow in an inner chunk (2632).
   Nothing found in the change. On macOS, ThreadSanitizer builds of a stack overflow on the pool
   never end (2632 and the existing 1183 alike): TSan's, not the pool's.
2. An unordered loop on the pool whose passes run a par for, one of which panics (the inner loops stay
   on their chunk's thread and the first failing chunk runs again in order, 2631), an inner loop
   stepping by 3 and one writing struct fields (2633), VU_THREADS 1, 2, 3 and 64 on every test, 40
   rounds of 2621/2623/2627/2630 at varying thread counts, ThreadSanitizer at 3 and 16 threads.
   Nothing found.

Each test ran in a release and a ThreadSanitizer build (`CC=clang ./vu build --tsan`, exit code and
output checked, no reports); tests/run_mt.sh now includes them. run_quick on par and unordered: 196
passed, 0 failed; tests/run_lib.sh (par loops in exported functions): 16 passed; tests/try.sh on
2621 (sanitizers clean, C audited), and the generated C of the pool path (`-DVU_PAR`, no OpenMP)
audited with gcc-14 -Wall -Wextra: no warnings. Not checked: the full gate, Linux and arm64, and
wall times on a quiet machine. (**Later**: a nested loop is a job on the pool's list, shared only
once its chunks left are worth 50 us: "One pool for concurrent, split and nested par loops".)
## Comprehensions (and why there is no .map/.filter)

`[x * 2 for x in xs]`, `[x for x in xs if x > 1]`, `[i * i for i in 0..n by 2]`, `["{k}={v}" for k,
v in m]`, nested clauses (`[x * 10 + y for x in 0..3 for y in 0..x if y > 0]`) and map comprehensions
(`{w: w.len for w in words}`) were parse errors; now they're the loop people write. The parser turns
one into a node `compr` holding `var $cN = []` and the loop that fills it (`for x in xs: if c:
$cN.push(e)`, or `$cN[k] = v`), and wraps that loop as it wraps any loop written out (parmap_wrap,
par_wrap), so the comprehension is a parallel map or filter exactly when the loop would be. The
checker runs the two just before the statement holding the comprehension, at the same point as a
hoisted `?` (hoist_tries, c4_stmt.vu: `comprs`), and the comprehension's value is `$cN` moved out.
The element type comes from probing the element with the loop's counters declared in a throwaway
scope (`compr_type`); a `let` with a type or a `return` from a function returning a list or map gives
it instead (`let fs: [Float] = [1 for x in xs]`). Everything else (borrowing the list looped over,
the for loop's move rules for the element, counters that can't shadow locals, a `?` failing at the
first failing pass, reserve before pushing, `vu check --checks`) is the loop's own.

Measured: `let ys = [work(x) for x in xs if x % 3 == 0]` and the same three lines written out compile
to the same C, line for line (6,539 lines each, release build), up to temporary names and the source
line numbers in `VU_AT`; both are parallel filters.

Where a statement might not compute it (the right of `and`/`or`, an if expression's value, an `else`
fallback, an `elif` or `while` condition, a const or a field default) a comprehension is refused with
a hint to name it on a line of its own, as `?` is; and one that calls functions is refused after a
call in the same expression (it would run first).

**No `.map(f)`/`.filter(f)`.** They can't be cheap where it counts: a function taking `f` calls a
function value on each pass, and a loop that does is kept in order (`vu check --checks` on a generic
`fn map[T, U](xs: [T], f: fn(T) -> U) -> [U]`: "kept in order on one thread: it calls a function value
(f)"), where the comprehension is a parallel map. Rewriting `xs.map(fn(x) => e)` into a comprehension
would hijack programs that define their own `map` or `filter`, as tests/targeted/428_closure_basics.vu
and ts/lsupp.vu do (methods are any function
whose first parameter takes the receiver). Such a generic function written in Vu keeps working as a
method, with known closures called directly; SPEC says comprehensions are the way.

Attack rounds (tests 2760-2779, 12 parser cases r40_compr_* in tests/selfhost):
1. Lists, ranges with `by` and `..=`, map keys and values, nested and filtered clauses, map
   comprehensions, Str fields of structs, generics, closures (an expression body, nested functions,
   closures as elements), `?` in the element and the filter, typed lets and returns, empty
   iterables, a panicking parallel comprehension, nested comprehensions as element and as iterable,
   one inside a loop that is itself a parallel map, misuse (moves, shadowing, `and`, `while`, `elif`,
   `nil`, void elements, order of calls, Str, `for var`, changing the list). Found: a comprehension
   as another's element failed ("can't be used here": probing the outer element generated the inner
   one; a probe now types it without running it, `g.probing`); doubled hints in the refusals; a Str
   looped over reported "can't tell the type of an empty list" (now the for loop's message); a
   second element before `for` (`[1, x for x in xs]`) reported "expected ']'" (now says a
   comprehension has one value).
2. Fields and slices looped over, a comprehension as the list of a parallel map, `&` arguments in
   the element, `else return` in the element, `?` and comprehensions in one statement, Int lists kept
   narrow, a comprehension inside `par for`, `for var`, `match`, repeated map keys, modules, `vu
   lsp` hover and definition on a comprehension's counter, a generic function moving struct
   elements. Found: a slice of a list looped over (`[f(x) for x in b.items[10..20000]]`) was typed as
   a Str (static_type takes every slice for one), so the loop reported "needs a list"; the probe now
   types a list's slice as the list.
3. Comprehensions inside sums, searches, unordered loops and pipelines (each loop kind's parallel
   form copies the body with the comprehension in it), a parallel comprehension under ThreadSanitizer
   (clang, macOS), fmt of multi-line comprehensions (unchanged, and a second run changes nothing).
   Nothing found.

Each output test passed tests/try.sh (ASan, UBSan and LSan clean, the C audited), in debug and
release builds; the whole targeted suite passed (1,441 passed, 0 failed), and run_selfhost's edge cases
(the 12 new ones as recorded; r22_13_chain_20000 differs here because Apple clang crashes on it, and
the script's seed check differs because it builds without build.sh's VU_MEMO=off; neither was rerun before this
change). Not checked: the full gate (not run), Linux and arm64. Seen and left alone: `vu fmt` writes
`0..(n % 7)` as `0.. (n % 7)` (in any range, not only a comprehension's; the C is the same).

## Par loops at the same time share the pool (branch vu-faster6, pool-share)

Vu's pool ran one par loop at a time: `vu_par_run` took a trylock on the pool, and a loop started
meanwhile (from a task on another thread) ran all its chunks on its own thread, even after the
first loop ended and the pool sat idle. Two busy tasks each running a par loop didn't share the
cores. Now every loop on the pool (`par for`, the loops the compiler runs on threads by itself
through `vu_par_run_auto`, and a parallel recursion's session) is a job on a list under the pool's
mutex. Its caller takes its chunks too; a free pool thread takes the job the fewest threads are in
(then the one with the most chunks left) and stays in it until its chunks run out, then picks
again; a caller waits only for the threads in its own job. Threads still park on a condition
variable (no spinning), the chunks are the same (an unordered sum's bits don't change), and a
parallel recursion's sessions stay one at a time (their queue is global). The pool's threads now
start through `pthread_once`, since two loops may start them at once.

A thread doesn't leave a job while it has chunks: a loop that starts while every pool thread is in
a long one gets threads only as other loops end (its caller always works on it). Moving threads
between jobs between chunks would need a check in `vu_par_chunks`'s loop, which was left alone
here.

Measured on an Apple M1 Max (10 cores) against a65bca67, while a test gate and other sessions kept
the load average between 30 and 90: the wall times are noisy (median and best of 5), the
instruction counts and CPU times much less so. `bench/workloads/par_tasks.vu TASKS ROWS [LOOPS]`:
TASKS tasks each run a par loop over mandelbrot rows, task k's k times as long as task 1's.

| run | before: wall median / best | after: wall median / best | CPU (user+sys) before / after |
|---|---|---|---|
| 2 tasks, 1500 | 0.60 / 0.59 s | 0.15 / 0.13 s | 0.91 / 0.96 s |
| 4 tasks, 1500 | 1.28 / 1.22 s | 0.53 / 0.50 s | 3.01 / 3.17 s |
| 4 tasks, 1500, 3 loops each | 4.21 / 3.91 s | 2.40 / 2.16 s | 9.54 / 9.47 s |
| 1 task, 3000 | 0.36 / 0.31 s | 0.27 / 0.23 s | 1.24 / 1.26 s |

So CPU over wall went from 1.5 to 6.4 cores with two tasks and from 2.4 to 6.0 with four (on a
machine whose other load took a share of the cores); the results' md5s are the same. Single loops,
instructions retired (median of 7, every output's md5 the same): mandelbrot 2000 0.826 → 0.826 G,
mandelbrot 8000 12.978 → 12.989, nbody 0.874 → 0.875, spectralnorm 0.702 → 0.702, binarytrees
1.515 → 1.514, fannkuch 1.338 → 1.337. 2,000 short par loops in a row (1028's): 0.436 → 0.132 G and
0.28 → 0.07 s of CPU, since a caller no longer waits for every pool thread to check in, only for
those that joined its job. The cost: eight tasks and main each running 400 loops of 17 to 80 passes
(2604's program) went from 0.070 to 0.161 G and 0.01 to 0.17 s of CPU (wall 0.01 → 0.02 s): those
loops ran on their own threads before, as the pool was busy, and now each one joins the list and
wakes threads for a few microseconds of work. Not addressed in this round.

Attack rounds:
1. Four tasks and main running 30 par loops each at once (2600); a panic in one of two concurrent
   loops (2601); a parallel unordered loop's first-in-order panic (2602) and an `exit` in a chunk
   (2603) beside tasks' par loops; eight tasks and main running 400 loops of 17 to 80 passes (2604);
   parallel recursion in main and two tasks beside par loops (2605); tasks spawning tasks whose par
   loops call functions with par loops (2606); unordered Float sums in four tasks with the bits of
   the same loop alone (2607). Nothing found.
2. A par loop whose caller jumps out of its own chunk to a catcher on the same thread: a panic in a
   par loop inside the first chunk of an Int sum the compiler runs on the pool (that chunk runs on
   the sum's thread, with a catcher). The job, on the caller's stack, stayed on the list: a
   segmentation fault in 4 of 5 runs (2608); the old pool left its trylock held and ran the loop on.
   Fixed: `vu_par_mine` catches the jump (vu_ap_jmp, or an exported function's vu_lib_jmp), stops the
   job's chunks, takes it off the list, waits for its threads, and jumps on. 10 of 10 runs right.
3. A pool thread parked by a stack overflow inside an unordered loop's job beside tasks' loops
   (2609: the caller waits for every thread in the job but the parked one); Int sums whose passes
   run par loops, in three tasks and main (2610). Nothing found.
4. `eprint` in chunks of unordered sums in three tasks beside par loops (2611: every message once,
   each sum right, as with the old compiler). Nothing found.

Every new test passed tests/try.sh (ASan, UBSan, LSan, the C audited) and ThreadSanitizer builds
(`CC=clang ./vu build --tsan`, 3 runs each with OMP_NUM_THREADS 2 and 4, exit code and output
checked: 2600-2608, 2610, 2611). 2609 and the old 1183 (stack overflows) time out under TSan on
macOS with the old compiler too, so they weren't TSan-checked. tests/run_quick.sh par task chan
_fj_ autopar parmap unordered parred, after the last change: 263 passed. tests/run_lib.sh (loops in a library from 8 threads, and after fork): 16 passed.

Not checked: the full gate (not run for this batch: another gate was running on the machine);
Linux, arm64 and OpenMP builds (the `#if VU_PAR && !_OPENMP` path is the only one changed); the
exported-function half of `vu_par_mine` (a panic there on a pool thread still ends the process, so
no test can make it land on the caller reliably).
## One pool for concurrent, split and nested par loops (merge of pool-share into vu-features1)

Three changes to Vu's pool were made apart, and the two already merged ("par for: a chunk split after
it is taken", "Nested par loops share the pool") assumed the pool's single job (`vu_pj`, under the
trylock `vu_par_busy`) that the third ("Par loops at the same time share the pool") replaced with a
list. Merged (compiler/rt/runtime.c, the `#if VU_PAR && !_OPENMP` part only), they fit as one pool:

- **Every loop on the pool is a job on one list** (`vu_par_q`, under `vu_par_mu`): a `par for`, an
  unordered loop, element loop or Int sum run through `vu_par_run_auto`, a parallel recursion's
  session, and now a nested par loop. A pool thread that is free takes the job the fewest threads
  are in, then the one with the most left, and runs it until nothing in it is left; it parks on
  `vu_par_go` when no job has anything left (no spinning). A job's caller always works on it and
  waits only for the threads in its own job. `vu_par_mine` (a jump out of the caller's own chunk
  takes its job off the list first, test 2608) is unchanged.
- **Split chunks: the slots are the job's.** A `par for` job carries its own slots; slot i belongs to
  the pool's thread i and slot 0 to the caller (`vu_par_me`, a thread-local), so a thread that leaves
  a job and comes back finds its slot, and loops in several tasks each have their own. A free thread
  also joins a job whose chunks are all taken when a slot still holds passes worth stealing (the
  same test `vu_par_steal` uses). A loop whose chunks are one pass each (cnt / (threads * 16) under
  2, as in loops of a few dozen passes) gets no slots: nothing in a chunk can be split, and eight
  tasks running 400 such loops each (2604) paid twice the instructions for them (0.34 G against 0.17
  G without).
- **Nested loops are jobs too**, with `root` set to the top-level job they run in. Help first,
  publish late, as before: the inner loop runs its chunks from its own counter and, once a thread is
  idle, times one chunk and goes on the list only if the chunks left at that rate are worth
  `VU_NEST_WAKE` (50 us); a loop too short to share is timed again after 1, 2, 4... chunks, so it
  costs a handful of clock reads. Without the timing, nine callers each running 300 outer loops of 3
  passes with an inner loop of 20 one-line passes (2672) published thousands of tiny loops: 0.22-0.26 G
  against 0.15 G with it. The publisher takes the job off the list once no chunk is left and waits
  for its helpers; helpers never wait on what they help (a thread waits only on jobs it started, and
  those started after any job it is helping), so nests of any depth end.
- **A caller waiting for its job's threads helps only the jobs nested in it** (`vu_par_pick(root)`):
  its outer loop's tail still gets the caller's thread, as in the nested change, but a task's loop
  never waits on another task's loop. Not where a panic would jump back past the wait (`vu_ap_jmp`,
  `vu_lib_jmp`), and not in unordered loops' or fork-join jobs (their callers wait as before).
- `vu_par_go` is broadcast only when a pool thread is waiting on it, and `vu_par_done` at a nested
  job's start only when a caller is waiting there to help.

Unchanged: chunk boundaries (an unordered loop's chunks are still 4096 passes, and its sums' bits the
same), panic, `exit` and `eprint` in chunks (vu_ap_*), VU_TRACE backtraces through stolen halves and
nested chunks (checked by hand on 2670's --debug build), fork (the child runs loops in order), the
OpenMP build.

Measured on the Apple M1 Max (10 cores) against 50889eb2 (split and nested, one job at a time), the
machine mostly quiet (load average 3 to 14 from other sessions); median of 5 interleaved runs, wall /
user+sys CPU / instructions, every output's md5 the same:

| run | before | after |
|---|---|---|
| par_tasks 2 1500 | 0.56 s / 0.88 s / 3.955 G | 0.10 s / 0.95 s / 3.957 G |
| par_tasks 4 1500 | 1.19 s / 2.97 s / 13.146 G | 0.33 s / 3.19 s / 13.152 G |
| par_tasks 4 1500 3 | 1.57 s / 9.42 s / 39.420 G | 0.99 s / 9.60 s / 39.424 G |
| par_tasks 1 3000 | 0.13 s / 1.27 s / 5.268 G | 0.13 s / 1.27 s / 5.268 G |
| par_nested 2 / 3 / 4 (4000 x 100000) | 0.20 / 0.30 / 0.41 s | 0.21 / 0.31 / 0.41 s |
| par_skew cluster 2000 1000000 | 0.63 s / 15.966 G | 0.63 s / 15.965 G |
| par_skew tri 3000 2000 | 1.30 s / 36.045 G | 1.31 s / 36.047 G |
| par_skew fine 200000 2000 | 0.21 s / 7.007 G | 0.21 s / 7.045 G |

`fine` is +0.5% instructions (7 interleaved runs each: 6.99-7.01 against 7.00-7.05 G), its wall time
the same; not tracked down (a free thread now also scans a job's slots under the mutex when it picks
one). Instructions of the examples, median of 5, twice: binarytrees 1.518 / 1.518 G, nbody 0.873 /
0.873, fannkuch 1.335 / 1.335, mandelbrot 2000 0.825 / 0.825-0.826, spectralnorm 1500 0.706 / 0.706.
Small loops against the pool-share branch alone (conc, no slots and no nesting): 2,000 loops of
1,000 passes in a row (1028) 0.482 G before, 0.158 G conc, 0.326 G after (the slots' bookkeeping on
a loop of a few microseconds; still a third under before); 2604 0.055 / 0.160 / 0.171 G; 2672 0.052 /
0.110 / 0.149 G (wall at most 0.02 s each). Before, those loops ran on their own threads whenever
another one had the pool.

A limit of the timing: an inner loop whose first chunks are cheap and whose heavy passes come only in
its last few chunks may never be shared (the retimes come at chunks 1, 3, 7, 15...). As with the
split's cheap-then-heavy cluster, kept.

Attack rounds:
1. 2670 (three tasks and main; in task 0's loop the 8 heavy passes in one chunk are split, each runs
   a nested loop, and one nested pass panics: that panic, exit 101), 2671 (`exit(0)` in chunks of two
   tasks' loops at once beside main's: exit 0), 2672 (above), 2673 (four tasks and main, par loops
   nested six deep), 2674 (main's outer loop of 2 nested passes while three tasks run long split
   loops: main helps only its own). My first 2670 and 2671 overflowed an Int in main's sum (test
   mistakes). Found: 2606 (from the pool-share branch) printed `3 3 3 -1` once under ThreadSanitizer
   at 64 threads: four tasks each sent two messages to one channel, and two tasks' pairs interleaved;
   the test's mistake, not the pool's (now one message each). The cost of tiny loops (2604, 2672)
   above, fixed by the one-pass rule and the timing.
2. Every nested test (2620-2633, 2670-2674) built with VU_NEST_WAKE=0, so every inner loop is shared
   as soon as a thread is idle (the old rule, the path the timing now mostly skips), at 2, 3, 10 and
   64 threads and under ThreadSanitizer at 3, 4 and 16; 2670-2674 and 2600-2610, 2621-2630, 2641, 2650
   8 rounds each at 2, 3, 4, 7, 10, 16 and 33 threads (on the final runtime). Nothing found.

Every test of the three changes (2600-2611, 2620-2633, 2640-2652) and 2670-2674 ran in a release and a
ThreadSanitizer build (`CC=clang ./vu build --tsan`) at VU_THREADS and OMP_NUM_THREADS 1, 2, 3, 10 and
64: exit code and output as expected, no reports (2609, 2632 and 1183, stack overflows, in release
builds only: TSan on macOS never ends on them, as before). tests/run_quick.sh par task chan _fj_
autopar parmap unordered parred: 306 passed, 0 failed; tests/run_lib.sh: 16 passed; tests/run_mt.sh:
108 passed, 1 failed (754_http_ssrf: clang can't find openssl/ssl.h for its TSan build here, the same
with 50889eb2's compiler); tests/try.sh on
2673, 2674 and 2641 (sanitizers clean, the C audited); the pool's C (`-DVU_PAR`, no OpenMP, release
and VU_TRACE) with gcc-14 -Wall -Wextra: no warnings from it. Not checked: the full gate (not run for
this batch), Linux, arm64 and OpenMP builds, and the exported-function half of `vu_par_mine` (as
before).

## Small syntax: not in (branch vu-syntax7)

`x not in xs` was a parse error ("expected end of line, found 'not'"), so code wrote `not (x in xs)`.
The parser now reads `not` followed by `in` after a value as one comparison and builds the same
node `not (x in xs)` would (`bin in` under `un not`, c1_front.vu `parse_cmp`), so everything after it
(the inline compare against a literal list, the hash index search, the Str hash reuse, `vu check
--checks`) sees what it saw before. It sits where `in` sits: a comparison that doesn't chain
(`a not in b == c` is "comparisons can't be chained"). A `not` after a value without `in` says so
("'not' after a value: write 'x not in xs', or 'not x' before the value"). `vu fmt` keeps it as
written (it's token based; `4  not   in xs` becomes `4 not in xs`). Inside brackets, `not` and `in`
may sit on different lines; outside, a line ending in `not` is an error.

Tests 2900 (lists, maps, substrings, literal lists, generics, a closure, a comprehension filter, a
`while` condition, `not x not in xs`; expected output from the same program in Python), 2901-2902
(rejects), selfhost r41_not_newline_in and t41_not_in_bracket_newline.

## Small syntax: counting down with by -k (branch vu-syntax7)

`for i in 10..0 by -1` was an error ("the 'by' step must be positive"). A step written with a minus
(`by -1`, `by -k`, `by -(a + b)`) now counts down: `i = a, a - k, ...` while `i > b` (`i >= b` for
`..=`), Python's `range(a, b, -k)`. The direction comes from how the step is written, not from its
value, so it's always known when the loop is compiled: `by k` must be positive when the loop starts
and `by -k` must have `k` positive, each a panic otherwise ("loop step must be negative, got 0"), and
a literal 0 is an error. So no step loops forever, and no optimization ever has to guess a
direction. The cost: `let s = -1` then `by s` panics instead of counting down (the panic says to
write `by -n`). Python's rule (the value's sign decides) would have needed every loop with a runtime
step to be compiled twice, or to lose its versioning, which `for j in i * i..n by i` sieves rely on.

A loop counting down is one plain copy (c4_stmt.vu `s_range_down`): counted passes as for a positive
step (`cnt = a > b ? ((u64)a - (u64)b - 1) / k + 1 : 0`, `i = a - n * k` in unsigned arithmetic), and
for `..=` the overflow-checked form the positive `..=` uses, so `mn + 10..=mn by -1` stops at Int's
minimum. None of the loop optimizations is made for it (versioning, scans, tiles, unrolling, prefetch,
par): every index is checked. Positive loops compile to the same C as before, except that the panic
for a runtime step that isn't positive now carries the hint. The interval reasoning that drops index
checks from an outer loop (`rp_block`) gives a down loop's counter `(b, a]` (it gave every range
loop `[a, b)`, which a down loop would have broken). `par for ... by -1` is an error (a par loop's
passes have no order). The non-negative-counter analysis (`nn_drop`) already rejected a counter whose
step isn't a non-negative expression.

Tests 2903 (18 (a, b, k, inclusive) cases including Int's ends, against Python's range; literal
steps, a comprehension, break and continue, nesting), 2904 (a runtime magnitude of 0 panics), 2905
(literal 0), 2906 (par), 2907 (a down loop nested in a versioned loop keeps its check and panics at
index 5).

## Small syntax: several variants to an enum arm (branch vu-syntax7)

Literal arms already took several values (`1, 2, 3:`); enum arms now do too: `Red, Orange: ...`,
`Num(v), Neg(v), Pair(_, v): return v`. Bindings are allowed when every variant binds the same set
of names with the same types (positions may differ: each name points into whichever variant the value
is, `T *v = tag == k1 ? &p1.v : &p2.v`), checked per arm with messages naming both variants ("each
variant of an arm must bind the same names: Num binds v, Neg binds w", "'v' is Int in Num but Str in
Word"). The rule is the simplest one that keeps a binding one place with one type, so the arm's body
is compiled once and borrows as any arm does (`match var` writes through, a list element stays
frozen). `_` can't be one of several patterns, `|` is reported with the comma form, and `ok`/`err`
can't share an arm (they bind different kinds of values).

The parser keeps the extra variants as `alt` nodes after the arm's body (c1_front.vu
`parse_pattern`), so `arm.kids[0]` is still the body and `arm.names` the names it binds for every
walker that declares, resolves or scans (none needed a change); only `s_match` reads them
(`arm_pats`, `or_names`, `pat_field` in c4_stmt.vu). Programs without or-arms compile to the same C.

Tests 2908 (fieldless arms, same names at different positions, `match var` writing through, a
generic enum, a call's result), 2909-2918 (different names, types, a variant twice, `_`, `|`, a
missing variant and a needless `_` still reported, a name bound on one side only, ok/err, the borrow
of a list element), tests/modules/66_or_arms (qualified `geo.Circle(_), geo.Square(_)` and variants
imported with `from`, also with VU_SPLIT=always).

## Small syntax: aligned interpolation and s.ljust / s.rjust / s.center (branch vu-syntax7)

Format specs took a zero flag, a width, a precision and `x`/`e`, for numbers only (`{s:8}` was "format
specs like :8 apply to numbers, not strings"). They now take Python's alignment and fill before the
width, `[[fill]align]0?width(.prec)?[xe]?`: `{name:<12}`, `{n:>8}`, `{title:*^30}`, `{n:0<4}`,
`{x::>8}` (a `:` fill); a Str takes a width (left-aligned by default), a precision that keeps its first N
characters (`{s:.10}`), and a zero flag that fills with zeros (`{s:05}` is `ab000`, as Python). A
number or a Bool with an alignment is written as before without its width, then padded. Widths count
characters as `char_count()` does (code points; a bad UTF-8 stretch counts once): Python's `format()`
counts code points too, so the results are Python's for valid text. The fill is one ASCII byte, not
`{` or `}` (Python takes any character; a byte keeps the padding a memset).

The pieces are appended as before and then padded in place by `vu_str_fmt_at` (rt/runtime.c: cut to
the precision, count, memmove, fill), in all three ways an interpolation is built (a new Str, a print,
`s += "..."`), and a `panic("...")` message with an aligned piece goes through the Str path (printf
can't center). Interpolations without an alignment, and every non-Str value without one, compile to
the same C as before.

`s.ljust(w)`, `s.rjust(w)` and `s.center(w)` take a width from anywhere (a variable width inside the
braces, `{x:>{w}}`, wasn't added: the method covers it without nested braces in specs), and an
optional fill of one character (any character: `"x".ljust(4, "中")`; a fill that isn't one character
is a panic with Python's message). `center` follows Python's `str.center`, which differs from `^`:
the odd character goes left when the width is odd.

Tests 2919 (alignments, fills including `:`, `'` and `\`, Str precision and zero fill, non-ASCII,
numbers, hex, Floats, Bools, an expression; expected from Python's `format()`), 2920 (126 method calls
over widths -1 to 9, fills, non-ASCII, a slice receiver, a width from `arg()`; expected from Python),
2921-2926 (a two-character fill panics, `{s:>4x}`, width 1001, a panic message with alignment, wrong
arguments). Attack rounds: 1. 1,600 random (value, spec) pairs over Str, Int, Int's ends, hex, Float
and Bool, built as a print, a let and `+=`, against Python's `format()`. Found: a Str with a zero
flag (`{s:<0.0}`, `{s:05}`) was refused, where Python fills with zeros; it now does, and then all
1,600 were equal (one program also run under ASan and UBSan with the C audited). Also found writing
the tests: a `:` fill (`{x::>8}`) read as part of the expression; the parser now takes it. 2. A second round (struct fields, list elements, a call's Str, a generic `T`
as Str, Int, Bool and Float, a nested string, Byte, `eprint`, width 1000) found nothing.

## Small syntax: a match doesn't freeze what it matched where it needn't (branch vu-syntax7)

`match p.toks[p.i]:` with an arm `RParen: p.i += 1` was refused ("'p' can't be modified while the
loop/binding ... is borrowing it"): `s_match` froze the matched place's variable for the whole match.
Now it freezes it only around the arms that bind something. An arm that binds nothing (or only `_`)
has had its variant read by the `if (sp->tag == k)` before it runs, and nothing after it reads the
place again, so it may change, replace or move the value. And when the enum is plain data (copied by
`let`, `g.enums[t].copy`) and the match isn't `match var`, its arms bind copies of the values (`T v =
payload.f`, a read-only binding of kind `bind`) instead of pointers into the place, so no arm freezes
anything: `match xs[0]: Num(v): xs[0] = Num(99)` leaves `v` as it was, as a copy would. For an enum
that owns something (a Str, a list), an arm that binds still freezes the place (its bindings point
into it), and `match var` binds the values themselves and locks the place as before.

Every program that compiled before compiles and behaves the same. The C changes only for matches on
a plain-data enum's place with arms that bind (a copy where a pointer was); the C compiler reads the
field either way.

Tests 2927 (the parser pattern with `p.i += 1` in binding and binding-free arms, an owning enum
replaced, a list pushed to and a value moved out in binding-free arms, `match var` popping in a
binding-free arm), 2928 (an owning enum's binding arm still freezes the list), 2929 (`match var` on a
plain enum still locks), 2930 (copies keep the old value), 2931 (a copied binding is read-only, with
its own message). Attack round: a plain struct bound out of a plain enum held in a struct field, the
field replaced in the arm, the binding captured by a closure, a generic plain enum (`Opt[Int]`) in a
`var` parameter changed at the matched index, the same generic enum over Str still freezing, `for
var` elements replaced in the arm: found nothing.

## Small syntax: slices with a bound left out (branch vu-syntax7)

`s[..3]`, `s[2..]`, `xs[..n]`, `xs[i..]`, `p.items[1..]`, `ps[i].name[1..]` were parse errors. The
parser fills the missing bound: an Int 0 for the start, and `base.len` for the end, with the base
copied under new node ids (`fresh_copy`, c1_front.vu: the checker keys what it learns by node id). So
`xs[i..]` is exactly `xs[i..xs.len]`, with every rule of a slice (views, freezing, bounds checks,
`s = s[a..b]` reusing the buffer, `for x in xs[i..]`): the C of a program using them is identical,
byte for byte, to the same program with the bounds written out (checked on a program with each kind:
a Str loop trimming `s = s[1..]`, a splitting loop, a generic list, a struct field). Because the base
is read twice, a slice to the end needs a base that reads the same both times with no effect: a name,
or fields and elements (indexed by a name or a literal) of one; `f()[1..]` is an error saying to name
the value first (evaluating it once would have needed a slice node of its own in every place that
handles slices, for a form that's rare). `s[..]` is an error, and negative indexes stay out
(`xs[-1]` is still bounds-checked: Python's meaning would hide bugs).

Tests 2932 (Strs, lists, a field of an element, a comprehension, a loop, a copy; expected output from
the same program in Python), 2933-2936 (`[..]`, a call's result, an open slice past the end panics,
a view to the end freezes its list), selfhost r41_slice_all and t41_slice_open (a `]` on the next
line). Attack round (trimming loops, a splitting loop, a generic `[T]`, a field assigned its own
slice, empty Strs, `s[s.len..]`, VU_SPLIT=always): nothing found.

These six features (branch vu-syntax7) together: the whole targeted suite passed (1,624 passed, 0
failed, macOS, VU_TARGETED_JOBS=5), `tests/run_fmt.sh` passed (3,031: every file formats to itself and
compiles to the same C), `tests/run_tools.py` passed (31), and `tests/run_selfhost.sh` gave the 4 new
cases as recorded, with the two failures it gives on macOS before this branch too (r22_13_chain_20000,
which Apple clang crashes on, and the seed check, which builds without build.sh's VU_MEMO=off). The
new output tests also ran as debug builds and with VU_SPLIT=always. Not checked: the full gate,
Linux (LeakSanitizer; `tests/run_modules.py` needs it, so 66_or_arms ran only through tests/try.sh),
arm64.
## Set[T] (branch vu-types7)

`Set[T]` for Int, Byte, Bool and Str elements: `var seen: Set[Str] = {}`, set literals `{'a', 'e'}`
(braces without `:`; `{}` stays the empty map or set, typed by where it goes), set comprehensions
`{x for x in xs if c}`, `s.add(x)` (true when x was new), `s.remove(x)`, `x in s`, `s.len`,
`for x in s` in insertion order, `a | b`, `a & b`, `a - b`, `a ^ b` (new sets: a's elements in a's
order, then b's), `s |= t` and `s -= t` in place (`&=`, `^=` and a set combined with itself go
through the new set), JSON as a list (an element listed twice in the input is kept once), consts,
field defaults, generics (`fn f[T](s: Set[T])`, unified with the set's element type) and every
container. Chosen over the proposal's `set(xs)`: a comprehension `{x for x in xs}` says the same
without a new built-in name (functions named `set` exist in the repo: golint/tc.vu, ts/rc_vref.vu).

How it's kept: the checker's type for `Set[K]` is the map type `{K: ~set}`, `~set` a value type that
is a `bool` in C, always true (`is_set` in c2_types.vu). So a set is the map template (rt/map_ic.c,
rt/map_sc.c) instantiated with a bool value, and inherits all of it: hashing and flood protection,
the dense-key array for Int keys, insertion order, moves, borrows (no add/remove inside `for x in s`),
read-only use in `par` loops, Str elements copied in or moved at a variable's last use, drops; the
checker gives sets their own messages and refuses map forms (`s[x]`, `s[x] = v`, `.get`, `for k, v in
s`, `+`, a map literal where a set is expected and the reverse). Its C type is distinct from
`{K: Bool}` (`M3_StrSet`), so a program with both instantiates both. `x in {a, b}` is tested as `x in
[a, b]` (scanned in place, no set built). The Str-key loop that fetches lookups and inserts ahead in
stages (each_str_pf) takes `s.add(k)` as an insert, as it takes `m[k] = v`; the Int-key insert
prefetch (ins_prefetch) doesn't yet know `.add`. Programs that use no set compile to the same C as
before.

Measured (instructions retired, M1 Max, release builds, two runs each; scratch benchmark of 200,000
Str keys inserted, then 4,000,000 membership tests, which the loop runs in parallel): `Set[Str]` with
`s.add(k)` and `k in s` 655.6 M / 657.0 M against `{Str: Bool}` with `m[k] = true` and `k in m`
656.7 M / 656.8 M; inserts alone 117.5 M / 118.4 M against 118.3 M / 118.4 M (before `.add` joined
each_str_pf the set's inserts took 7 M more, 124 M against 117 M). The membership loops compile to the
same C up to the type's name. 2,000,000 random Int inserts and lookups: 477-488 M for the set against
556-562 M for the map (the map's inserts are fetched ahead, which costs instructions; wall time 0.06 s
both).

Attack rounds (tests 2950-2968, 7 parser cases r41_set_* in tests/selfhost):
1. Basics against Python's insertion-ordered dict model (2950), 20,000 random operations on Int sets
   that go from the dense array to hashing and on Str sets, with every operator and in-place form
   (2951), JSON both ways with errors and paths (2952), consts, defaults, var/own parameters, generics,
   closures, optionals, lists and maps of sets, par loops reading one, Str elements moved and copied
   (2953), and the misuses (2954-2967). Found nothing in the compiler (my own test mistakes: a set
   used after `var s2 = v` moved it, which is the rule; a set literal straight inside a string's
   `{...}` is a literal brace, now in SPEC).
2. `a |= a`, `a -= a`, `a &= a`, temporaries from calls as operands and loop iterables, Str elements
   from fields, slices, list elements and concatenations, a generic struct holding a `Set[T]`,
   channels of sets, `{}` as an argument, Int extremes, Byte 255, sets of map keys, nested
   comprehensions, a program's own `type Set:` and generic `type Set[T]` (they take the name),
   `VU_SPLIT=always`, `--release`, `vu fmt` (unchanged, idempotent) and `vu def`. Nothing found.

Each output test passed tests/try.sh (ASan, UBSan clean, the C audited with the gate's warnings).
Not checked: LeakSanitizer (macOS has none; every set allocation is owned as a map's is: operands
are borrowed, temporaries dropped by bw_end, JSON and computed Str elements taken with vu_mtake),
Linux and arm64, the full gate.

## Structural == and != (branch vu-types7)

`a == b` and `a != b` on lists, maps, sets, optionals, structs, tuples and enums with payloads, at any
depth, were errors ("can't compare", "compare them with match instead"); now they compare what the
values hold: lists element by element (lengths first), maps and sets as Python's dicts and sets (the
same keys, each with an equal value, in any order), optionals nil-aware, structs and tuples field by
field, enums by variant then fields. `x in xs` on a list of such values uses the same test. Floats
compare as Float `==` does (a NaN anywhere makes two values unequal; Python's dataclass `==` would
say true for the same NaN object, by identity, which Vu has no notion of). Both sides must have one
type; `Int? == Int` stays an error (tests/targeted/369 as before), and an empty literal takes the
other side's type (`xs == []`, `[] == xs`). Two older tests pinned the refusals and now pin the new
meaning: tests/targeted/134 compares two maps in different orders (equal) and a changed one, and 585
refuses `in` only on structs that can't be compared (a function field).

A type's own equality: `fn ==(a: T, b: T) -> Bool` (the operator functions' rules: borrowed
parameters, can't fail), used wherever a T is compared (directly, as a field, an element, a map
value, by `in`), with `!=` its opposite. Before, `==` couldn't be defined at all; the user's wins
over the field-by-field test everywhere. `vu fmt` writes `fn ==(` without a space, as `fn +(`.

How: each type compared gets one C function, `vu_eq_T(const T *a, const T *b)`, registered when a
comparison needs it (`eq_expr` in c3b_calls.vu) and written with the JSON code (`eq_code`), its
prototype first, so a recursive type's function calls itself instead of being generated without end.
Numbers and Bool compare in place, Str with `vu_str_eq`, plain enums by tag (as before), a type with
`fn ==` through that function. Operands are borrowed (`bw_begin`), never moved; a temporary operand
(a call's result) is dropped after. What can't be compared is refused with the path to it: `can't
compare Box values with '!=': Box.b.on is a function value (fn(Int) -> Int), which can't be
compared; compare the parts you mean, or give Box its own fn ==(a: Box, b: Box) -> Bool` (functions,
channels, interface values, capabilities, connections, Shared values; "holds" for one inside a list,
map or optional). The struct-of-arrays rewrite already kept `[P]` unsplit under `==` on the lists;
`ps[i] == qs[j]` on split lists works too (tested with --release).

Measured (instructions retired, M1 Max, release): two lists of 1,000,000 structs (two Floats, an Int,
a Str) compared 20 times, an element changed between rounds: `ps == qs` 1,267.2 M / 1,269.8 M,
the same loop written by hand (`a[i].x != b[i].x or ...`) 1,266.6 M / 1,267.1 M. A 300,000-node linked
list compares in a loop (the C compiler turns the generated function's tail call into one); a
left-leaning tree 12,000,000 deep stops with `panic: stack overflow (recursion too deep)`, as deep Vu
recursion does.

Attack rounds (tests 2970-2980):
1. 160 random nested values (struct with a list of optionals, a map of lists, a set, an enum with
   payloads, a recursive optional link; Floats from 0.0, -0.0, 1.5, NaN), every pair compared against
   Python's dataclasses (2970); each kind and `fn ==` (2971, 2972); the refusals (2973-2979). Found:
   an `Int? == 3` would have been accepted (the right side typed by the left, so 3 became `Int?`),
   changing what tests/targeted/369 pins; both sides' types must now match. `[] == xs` failed in the
   probe of the empty literal ("can't tell the type of an empty list"); empty literals now take the
   other side's type. The messages for a list of closures read "[fn(Int) -> Int] is a function
   value"; now "holds".
2. Recursive enums (boxed variants), maps with struct values in another order, Byte-key and Str-value
   maps, optional plain enums and structs kept in place, list elements, `in` on enums, generic
   structs, `fn ==` in generic functions and on fields, a list of structs split into field lists
   (`VU_SOA=full`). Nothing found.

Each output test passed tests/try.sh (ASan, UBSan clean, the C audited). Not checked: LeakSanitizer
(macOS), Linux, arm64, the full gate. Analyses that look at `==` as a pure operator (pure calls in
loops) treat a user's `fn ==` as they already treat a user's `+`: as the operator, not as a call.

## copy(x): a deep copy (branch vu-types7)

`copy(x)` copies any value all the way down (Python's `copy.deepcopy`): lists, maps, sets,
optionals, structs, tuples and enums with payloads, at any depth, recursive types included. Before,
programs wrote a `copy_*` function per type (knip's plugins.vu, std/json.vu's `copy`, the whatwg
fetch code). `x` is only read (borrowed, never moved or frozen), so `xs.push(copy(xs[0]))`,
`d.kids.push(copy(d))` and `d.tags = copy(d.tags)` work. What can't be copied is refused with the
path to it, the same test `==` uses but without a type's own `fn ==` counting: `can't copy H values:
H.f is a function value (fn(Int) -> Int), which can't be copied; copy the parts you mean`, and
`can't copy a channel (Chan[Int])` for one at the top. `copy` stays an ordinary name: a function of
the program's own named `copy` (generic or not, called as `copy(d)` or `d.copy()`) is called instead,
and so is a module's within that module (std json keeps calling its `copy`, while the main file
gets the built-in); a local named `copy` is a variable, as before.

How: `b_copy` in c3b_calls.vu. Plain values (numbers, plain-data structs and enums) are the value;
a call's result or any other value made in the expression is already nobody else's and is used as
it is; otherwise each type copied gets one C function `vu_cp_T(const T *a)` (`cp_code`, written
after `eq_code` with prototypes first, so a recursive type's function calls itself). Lists of plain
values copy with one memcpy (`vu_sub`), Str-key maps of plain values with `vu_mcopy` (entries,
hashes and index as they are), other maps entry by entry in their order (removed entries left out),
optionals and boxed enum variants into new boxes, Str with `vu_str_copy` (a literal's bytes shared).

Measured (instructions retired, release): 2,000 structs of a Str and a `[Int]` copied 200 times,
`copy(rs)` 91.7 M / 89.6 M, the loop written by hand (new list, each Str `+ ""`, each `[Int]`
pushed) 105.4 M / 107.1 M. A 3,000,000-node linked list copies; 30,000,000 stops with `panic: stack
overflow (recursion too deep)` (the copy isn't a tail call, unlike `==`).

Attack rounds (tests 2981-2994):
1. Each kind against Python's deepcopy (2981, 2982): 1,000 plain structs, maps and Int-key maps with
   removed entries, a Str-key map given back a removed key, sets, enums with plain, owned and
   plain-struct variants, `[Bool]` and `[struct]` fields, a view, copies in a comprehension; places
   (2983): a field, a map element, a `[Bool]` list kept as bits, a loop variable, a tuple, generic
   functions, std json with its own `copy`. Each in plain, `--release`, `VU_SOA=full` and
   `VU_SPLIT=always` builds, the same output. Nothing found.
2. Deep uses (2984): a 300,000-node list (3,000,000 by hand), a copy through a `var` parameter,
   `xs = copy(xs)`, `m[a] = copy(m[b])`, copies of empty lists and maps, a tuple holding a set; user
   and generic `copy` functions (2986, 2987); the refusals (2988-2990, 2992, 2993). Found (in
   Set[T], not copy): a tuple or generic type holding a set was named by its C name in messages
   (`2tuple__G9_M3_StrSet5_L_Int`); `demangle` now reads a set's name, `(Set[Str], [Int])` (2994).
3. A copy put into what it came from (2985): `xs.push(copy(xs[0]))`, `d.kids.push(copy(d))`,
   `d.tags = copy(d.tags)`, `s = s | copy(s)`, `s |= copy(s)`; `copy` in a generic function used
   with a function type (2991, refused at the instance); the cost against the hand-written loop.
   Nothing found.

Each output test passed tests/try.sh (ASan, UBSan clean, the C audited). Not checked: LeakSanitizer
(macOS), Linux, arm64, ThreadSanitizer (copies in tasks), the full gate.

## Maps: dense buckets of values, lookups inlined (branch vu-maps)

Where the time goes first (vgolint, the Go linter, one worker: 10.70 G instructions; a profile with
the map functions kept out of line, and counters in its C): about 11% of the time in map code, a
third of it in `{Str: Int}` scopes looked up through a hash cache, the rest in Int-key maps keyed by
AST node ids. Those keys are 8 to 30 apart on average and come in no order (more than half of the
lookups are in maps where over half the inserts come before a larger key), so 20 M of the 25 M Int-key
lookups went to the hash table (about 27 instructions each, against 7 in a dense map). Growing maps
(rehashing, turning dense) was under 0.3%: sizing maps ahead by allocation site wouldn't pay here.

What changed (rt/map_ic.c, map_io.c, map_sc.c, map_so.c):
- A dense `{Int: V}` map's buckets hold only the value: the key is the bucket's number plus `dbase`,
  as in the values-only layout, so a bucket takes the bytes of a value (half for `{Int: Int}`, a
  sixteenth for `{Int: Bool}` and `Set[Int]`). Turning a values-only map into the ordered dense one
  now only builds the order list.
- How sparse a dense map may be is a byte budget: as many value buckets as fill the bytes of 2
  buckets of a key and a value, and 4 at least (`vu_dsp`): 4 for `{Int: Int}` and bigger values (as
  before, at half the memory or less), 26 for `{Int: Bool}` and sets. A budget of 4 (8 for
  `{Int: Int}`) was 0.15% fewer instructions on vgolint but 0.3% more, and 3% more memory, on the
  compiler checking itself; 2 is fewer on both. A key put back in a dense map with more buckets than
  6 times the most keys it held turns the map hashed, instead of adding `idx` (4 bytes a bucket).
- The Int-key lookups (`vu_mfindv`, `vu_mgetor`, `vu_mget`, `vu_mhas`) are always inlined: a dense
  map's costs no call, a hashed map's one call instead of two. The inserts (`vu_mset`, `vu_mput`,
  `vu_mslot`) were too at first (vgolint 0.9% fewer instructions with both, 1.8% bigger binary), but
  see the fix below.
- The Str-key lookups through a hash cache (`vu_mgetorc`, `vu_mhasc`, `vu_mgetc`, `vu_mfindvc`) are
  always inlined, probe and all: the compiler checking itself 1.2% fewer instructions, vgolint 0.6%,
  vlint 0.1-0.4% (two runs), for binaries 9%, 2.6% and 2% bigger. Inlining only an empty map's case and the cached
  entry, with a call for the rest, kept about a fifth of that.

Measured (instructions retired, Apple M1 Max, median of 5 alternated runs, the same sources built by
the compiler before and after, outputs identical):

| program | before | after | |
|---|---|---|---|
| vgolint, one worker (RSS) | 10.686 G (450 MB) | 10.501 G (445 MB) | -1.7% |
| compiler checking itself (RSS) | 1.984 G (291 MB) | 1.954 G (288 MB) | -1.5% |
| compiler building itself | 2.346 G | 2.319 G | -1.2% |
| vlint | 2.128 G | 2.126 G | -0.1% |
| vjq tests (7 runs each) | 1.87809 G | 1.87816 G | 0 |
| vjq on 40,000 objects | 3.829 G | 3.831 G | 0 |
| the six examples, json, render | | | binaries unchanged |

(vgolint's RSS varied 446-461 MB between runs of the same binary.) Binaries: the compiler 8.21 to
9.01 MB (+9.7%), vgolint 6.37 to 6.66 MB (+4.5%), vlint 19.3 to 20.0 MB (+3.6%); vgolint's C took
about as long to compile (68-71 s user either way).

Tried and left out: the key's own bucket checked before the group probe in a hashed Int-key map (54% of
vgolint's hashed lookups find their key there): vgolint 0.2-0.3% fewer, but a loop of lookups that
mostly miss 8% more (3 more instructions a miss). `VU_DMIN` 2 or 4 (small maps dense sooner): vgolint
1.4% and 0.3% more. One-key `VU_DSPARSE` for every map at 16 or 32: 1.2% and 1.8% fewer on vgolint, at
7% and 9% more memory.

Not maps, seen on the way: a release build of a program over 6,000 lines of C is split into parts
compiled apart (`split_build`), which costs vgolint 4.4% more instructions than one C file (11.16 G
against 10.70 G; `VU_SPLIT=off`): the parts can't inline each other's functions.

Attack rounds (tests 2995-2997, tests/memory/int_map_spread.vu):
1. Random sets, removes, gets and `in` against Python dict models: `{Int: Int}` with keys 1 to 50
   apart from 0, 5, -300 and 1,000,000, some given a key 2^40 away (2995); `{Int: Bool}` and
   `Set[Int]` 1 to 100 apart, with the set operators (2996); `{Int: Str}` and `{Int: [Int]}`
   overwritten, removed and moved out of the buckets when the map turns hashed (2997). Counters in
   their C showed every layout reached (hashed, dense, hashed for good after dense). Nothing found.
2. The map, dense, set, JSON, `==`, `copy`, hash-cache and memo targeted tests (214), and the whole
   targeted suite. Nothing found.
3. Memory: 1,000,000 `{Int: Bool}` keys 20 apart (dense: about 25 MB, a table about 38 MB), 1,000 of
   them removed and put back (hashed, not 80 MB of `idx`), then `{Int: Int}` 3 apart. On macOS the
   test reads no RSS (it passes without measuring); its peak there was 128 MB before, 131 MB after.
   Not checked on Linux.

Each new output test passed tests/try.sh (ASan, UBSan clean, the C audited), and built with gcc 14.
Not checked: LeakSanitizer (macOS), Linux, arm64, the full gate.
## Lent lists: a slice of a borrowed list returned without a copy (branch vu-copy)

A function that returns a slice of a list it only reads (`var o = t.L[a..b]; return o`, or another
such function's result, as golint's `items(t, l)` and vlint's `kids` and `list_of` do) used to copy
the slice into a new list on every call. Now each such function also gets a lending copy,
`fn_NAME__vl`, that returns a view of the caller's list (no allocation, no memmove), and the caller
uses it where the result is only read while the list it came from stays as it is:

- a `for x in f(...)` loop and a `let xs = f(...)` that later statements only read (`len`, indexing,
  loops, borrowed arguments);
- an argument to a borrowed parameter, when no `var` argument of the same call can write what the
  view looks at.

What "can write" means comes from a new analysis (`wp_prepare`): for each function and `var`
parameter, the paths under it the function may write, through its callees, to a fixed point (pushes
kept apart from other writes: a push to the list holding the view's owner moves the elements, not
their buffers). When the root is written anyway while a view lives (assigned, moved, pushed to, or
passed with `&` to something that writes the path), the view takes its own copy first, the way a
`let x = s.field` Str view already did (soft paths now follow list elements, not only fields). A lent
result is dropped only when it owns its buffer (`if (x.cap) drop`). Programs see the same values:
the copy is taken before any write that could change them.

Measured (instructions retired, median of 5 alternated runs, Apple M1 Max, identical output md5s),
origin/main against this branch: vgolint 12.861 G to 12.739 G (-0.95%; 604 of its 719 calls to
`items` lend), vjq 1.894 G to 1.836 G (-3.1%), the compiler checking itself 2.002 G to 1.996 G
(-0.3%), the compiler building itself -0.1%, vlint -0.5% (9 runs; vlint swings between about 1.84 G
and 2.26 G from run to run on either build, so a 5-run median can land on either mode), examples/
within ±0.03%. Not kept: re-enabling carving for programs with C glue and larger free-list
buffers (no gain measured).

Attack rounds (tests 3080-3087):
1. Loops over lent results while the root is written, grown by 300 pushes (realloc), truncated,
   replaced, its element replaced or popped (3080); lent arguments beside a `var` argument whose
   callee writes the same path through mutually recursive functions, a disjoint path, or pushes to
   it (3081); lets through wrappers and mixed returns (a literal on one path, a view on the other),
   the root written or moved afterwards, a lent let moved into an `own` parameter, a closure, and a
   slice panic inside the lending copy with the same message and trace (3082). Nothing found
   (mistakes of my own: `by` as a field name, `clear()` on a list).
2. Float, Byte and Bool lists, `for i, x`, return/break/continue out of lent loops, nested lent loops
   (3083); a lent let returned, stored in a struct, pushed, moved, assigned to the root (3084: none
   lend, as intended); method syntax with `var`-receiver methods, recursion, `Shared` values and
   `par` loops (3085); the write-path analysis against `for var`, `sort`, `swap`, `&g.t`, `&g.k[0]`,
   `if var` on an optional and default arguments, checked to lend exactly where paths are disjoint
   (3086); pushes to the list owning the lent list inside loops and callees (3087). Nothing found.

The whole targeted suite passed (1676). Each new output test passed tests/try.sh (ASan, UBSan clean,
the C audited). Not checked: LeakSanitizer (macOS), Linux, arm64, ThreadSanitizer, the full gate.
## Split builds inline across their parts (branch vu-split)

An optimized build of a big program (more than about 6,000 lines of C in its functions) is split
into parts compiled in parallel and cached one by one, but a part couldn't inline a function of
another part: vgolint built split ran 4.3% more instructions than built as one C file
(`VU_SPLIT=off`). `split_link` (compiler/c5_build.vu) now arranges the parts before they're compiled:

- a function of up to 80 lines of C is copied, `static inline` and renamed `vu_cp_...`, into every
  part that calls it (and what those copies call, one level more), and the calls there call the copy;
  not copied: an extern function's (the glue is in part 0 only), one marked noinline, and one with a
  static variable that isn't a constant table (a tried loop's "failed once" flag must stay one);
- a function named only in its own part (and not in the header or glue) is `static` there, so the C
  compiler can inline it into its one caller and drop it, as in one file;
- each part declares the functions it names, and the header keeps only the declarations it needs
  itself. Before, every declaration was in the header, and a par loop's function is declared with
  parameter names made from node ids: an edit that shifted the nodes of a module changed the header,
  and so every part was compiled again.
- quick builds (-O0, `vu run`, `--debug`) get the last two, no copies (nothing is inlined at -O0).
  `VU_SPLIT_COPY_LINES=N` sets the copies' limit (0: none) and `VU_SPLIT_LINK=off` turns all of it
  off, for measuring.

Measured on an Apple M1 Max with clang (Apple clang 21), instructions retired, median of 5 alternated
runs, every output identical (md5); "one" is the same program as one C file:

| program (workload) | split before | split now | one file |
|---|---|---|---|
| vgolint (xtools, `-j 1`) | 11.18 G | 10.65 G (-4.8%) | 10.71 G |
| compiler (`vuc check vuc.vu`) | 2.12 G | 1.99 G (-6.1%) | 1.99 G |
| vlint (`vtests probes`) | 1.84 G | 1.76 G (-4.4%) | 1.74 G |
| vtsc (vtests/narrowing) | 0.800 G | 0.776 G (-3.0%) | 0.765 G |
| vjq (`--run-tests jq.test`) | 1.909 G | 1.898 G (-0.6%) | 1.882 G |
| fannkuch (the only split example) | 1.335 G | 1.335 G | 1.335 G |

With gcc 14 (Homebrew, on macOS with `VU_CDEFS=VU_NO_FTL`: gcc can't link the macOS thread-local
fast path in a split build, before this change as after it), vgolint: 12.88 G split before, 12.22 G
now (-5.1%), 12.58 G as one file (gcc's single file inlines less than the parts with copies do).

Build time (vgolint's 546,000 lines of C, 74 parts, wall on a loaded 10-core machine, so rough):
cold 12.5-12.8 s before, 14.2 s now (the copies are compiled in every part that calls them); no
change 1.3 -> 1.5 s (the analysis: about 0.1 s); an edit inside one function 2.0 -> 2.1 s; an edit
that shifts a module's nodes (adding a string to a list) 12.6 -> 2.1 s (the header no longer
changes); an edit to a small function called from 24 files (ast.items) 1.8 -> 10.2 s, since each
part with a copy is compiled again. Limits measured: 40 lines left vlint 1.4% above one file
(vgolint equal, cold 13.6 s); 150 lines gained 0.3% more on vgolint for cold 15.8 s.

Not taken: ThinLTO (`-flto=thin` through a CC wrapper, with ld64's cache) gave vgolint the one-file
count (+0.4%) with the same cold build time, but an edit inside one function took 9.0 s to rebuild
instead of 2.0 (the link redoes the imported modules), it needs the linker's LTO plugin, and gcc's
`-flto` has no incremental cache before gcc 15. The compiler's own build (`compiler/build.sh`)
isn't split (it uses `--emit-c`, which builds one file), so it is unchanged; its stage 1 (a
`--debug` build) is split and gets the static functions and per-part declarations.

Attack rounds:
1. (on a Python model of the arrangement, before writing it in the compiler) a copy calling a
   function that had been made static in its own part (undeclared in the copy's part): a function a
   copyable one calls is never made static; an extern function copied away from the glue it calls
   (undefined symbols at link): extern functions aren't copied.
2. the compiler built split with it: functions named other than fn... and vu_lam... (`vu_amw_` memo
   wrappers, `vu_main`) lost their declarations from the header, since the scan for names only
   follows those two prefixes: such declarations now stay in the header and those functions aren't
   touched.
3. targeted tests 3000-3003 (names like the C functions' in strings, escaped quotes, apostrophes in
   comments and Byte literals; functions as values, recursion, mutual recursion, closures; a panic
   inside a copy; a loop's "failed once" flag shared by callers in several parts, a par loop calling a
   copy), each optimized split into parts of 5 lines against one file: nothing found. Then every
   targeted output and panic test and example (1157 programs) optimized, in parts of 40 lines,
   against one file (`RUNOPT=--release SPLIT_LINES=40 tests/run_split.sh`): all the same.
   `tests/run_split.sh` now also runs 3000-3049 and every 25th such test that way.
## Faster: list growth and allocation (branch vu-grow)

Profiled vgolint (golint/main.vu, `-j 1`, no caches, built with `VU_SPLIT=off`; xctrace Time
Profiler, and instruction counts read with `thread_selfcounts` around the runtime's growth paths):
`vu_lgrow` was 6% of its samples, the C library's malloc, free and realloc 6%. Counted: 5.3 million
grows of small lists (91 instructions each, 4.5% of the run; 2.5 million of them a list's first
buffer), 106,000 reallocs of big ones (2.2%, most of it the copy, spread over many sites), and 5.2
million calls of `vu_lfree(NULL, 0)`, each ending in the C library's `free(NULL)`. Three changes:

- A list's first buffer comes straight from the free lists, with their usual case inlined, and a
  buffer moved from one free list's size to another's takes and gives back inline: before, a first
  push called `vu_lalloc` and then `vu_lfree(NULL)`. `vu_lgrow` is now always inlined: left to clang,
  the longer body stopped being inlined, and vjq's whole-file filter then ran 1.4% more instructions
  (the old body made noinline does the same: its callers compile differently).
- `vu_lfree` of NULL returns at once (an empty list's drop: 5.2 million times in that run).
- Programs with C glue keep carved buffers (VU_CARVE, the slabs that replace malloc for small
  buffers) when the glue only calls free and realloc and links no library (`carve_ok`,
  c5_build.vu): the glue is compiled after the runtime's macros that send free and realloc to it, so
  its own calls handle a carved buffer. Carving stays off when the glue links a library, names
  free or realloc other than in a call (a struct member, a function pointer, a declaration), calls
  getline, getdelim, reallocf or malloc_size, or includes a malloc.h (glibc's declares free and realloc
  again, after the macros); comments and literals don't count. vgolint and vjq carve now; vlint's
  glue includes malloc.h, so it doesn't.

Measured (instructions retired, median of 5 alternated runs, macOS arm64, a machine another session
loads; outputs compared by md5, all the same): vgolint `-j 1` 10.70 -> 10.39 G (-2.9%), max RSS 469
-> 467 MB; over perf/run.sh's workloads (default threads): vgolint 12.85 -> 12.27 G (-4.5%), the
compiler checking itself 1.99 -> 1.97 G (-1.1%), emitting its own C -1.0%, vlint (vtests, probes)
-0.9%, examples/json printing -0.9%, vjq +0.1% and its whole-file filter +0.1% (run-to-run noise
is about that), binarytrees +0.07%, nbody, fannkuch, nsieve, mandelbrot, spectralnorm and render
unchanged; the six benchmarks at their full sizes unchanged within 0.06%.

Measured and not kept: lists past 1 KB growing 4x instead of 2x (-0.3%, max RSS +8%); a capacity
remembered per push site (a static each push site updates when its lists grow, used for the next
list's first buffer): capped at 8 times the first capacity -0.3% with RSS +3%, at 256 times +1.4%
instructions and RSS +50%; a size class computed with clz (no change); `vu_lgrow` out of line with
the new body (the compiler checking itself -2.5%, but vjq's filter +1.4%), marked cold (vjq -0.25%,
the compiler -0.1%) or preserve_most (vjq +0.7%). Bulk appends were already one reservation and a
copy (`for x in b: a.push(x)`, push loops with a known count). Not tried: merging the capacity tests
of lists pushed together (ast.node's ten pushes), since each test is two instructions of a push.

Attack rounds:
1. Growth (3130-3132): lists of Bytes, Ints, 24-byte structs and Strs grown from empty to every
   length up to 200 and past 1 KB, checked at each step and grown again from the buffers that went
   back; lists dropped empty (never pushed, popped empty, reassigned `[]`), reserved from empty under
   and over 1 KB, swapped with an empty one, maps of empty lists; lists grown in tasks and dropped by
   main (buffers moving between threads' free lists) and in par loop passes. Run plain, release,
   `--san-pool`, under tests/try.sh (ASan, UBSan) and ThreadSanitizer (3132). Nothing found.
2. Glue and carving (tests/ffi 48, 49, and a release check in run_ffi.py): glue that mallocs, reallocs
   and frees its own buffers next to the program's carved ones and reallocates a Str the runtime made
   (release: carved; same output as the sanitizer build); glue with a struct member named free and free
   taken as a pointer (not carved, builds and runs; carved, its C doesn't compile); SQLite's glue (links
   a library: not carved); vgolint split (`VU_SPLIT=always`) with every job count, the same output.
   Found by reading, before any test failed: glibc's malloc.h declares free and realloc again after
   the macros (would not compile), and a declaration of its own of either; both now turn carving off.

The whole targeted suite passed (1,671 tests). Not checked: Linux (glibc's allocator,
`tests/run_memory.sh`'s resident-memory tests), the sanitizer half of run_ffi.py (macOS's AddressSanitizer has no leak detection, so those cases fail here before
and after), the full gate.

Fix, after the gate (tests/run_selfhost.sh): the seed built by Apple clang 21 (clang-2100.4.1.1) at
`-O1`, as that suite builds it, panicked rebuilding the compiler ("index 2 out of bounds for a list of
length 2", rc 101); at -O2, and built by Homebrew clang 19 or gcc 14 at -O1, it worked. The cause is
a miscompile, not the maps' code: bisecting LLVM's passes (`-mllvm -opt-bisect-limit`, 572,529 passes)
puts it at one IndVarSimplify run on the last loop of `stmts` in c4_stmt.vu. That run turned the loop's
exit test (`i + 1 == kids.len`) into `kids.len == 1 or div`, so a block of more than one statement
that doesn't end the function ran on to the index check after its last statement. Nothing in the
loop is undefined that I could find: the seed built with ASan and UBSan at -O1 rebuilds the compiler
byte for byte, and taking `restrict` out of the seed didn't help. What exposed it was forcing the
inserts inline in every caller. Only one call site needed to stay a call (the `{Int: Str}` set in
`place`) for the panic to go away. So the inserts are plain `static inline` again, and the lookups
stay forced. Measured, against the branch before the fix (5 alternated runs): the compiler checking
itself 0.6% fewer instructions, vgolint 0.4% more, vlint 0.3% more, json 0.3% more, the others
unchanged. Against main: vgolint 2.1% fewer, the compiler 1.2% fewer, vlint 0.4% fewer, json 0.3%
fewer, vjq unchanged; no program slower. Binaries a little smaller: the compiler 8.97 MB, vgolint
6.56 MB, vlint 19.7 MB. tests/run_selfhost.sh's "the seed alone builds the same compiler" passes
again; its other two failures here ("vuc_seed.c is stale" and edge case r22_13_chain_20000) fail the
same way on main (a65bca67), so they aren't this branch's. No targeted test: only the seed compiled
by that compiler at -O1 shows it, and run_selfhost.sh checks exactly that.

## Faster: tiny functions inlined across split parts, copied lets as views, Byte predicates in scans (branch vu-hot9)

Profiled vgolint again (golint/main.vu, `-j 1`, the default split build; xctrace Time Profiler on a
binary linked with `-no_deduplicate`). Nothing stood out: the lexer's `next` was about 6%, the type
checker's `lookup` 1.6%, realloc's copies 1.3%. What was left was many small calls between split
parts that clang declined to inline, copies of strings that were only read, and scan loops that
stopped at a helper call. Three changes:

- **Tiny copies always inlined.** `split_link` (c5_build.vu) already copies functions of up to 80
  lines of C into the parts that call them, as `static inline`. Clang still declined many of them
  (its limit for `inline` is 325). A copy of at most 30 lines of code (`#line` and `VU_AT` lines not
  counted; `VU_SPLIT_AI_LINES=N` sets it, 0 turns it off) is now emitted
  `static inline __attribute__((always_inline))`. This applies only when the copy doesn't call
  itself, has no `jmp` (a tried call's longjmp), and calls only small functions that call no small
  functions themselves. Functions in their own part are left to clang. Without the depth test,
  forcing every copy gave the same -2.3% on vgolint but made the compiler 63% bigger.
- **`let x = P + ""` is a view.** `let x = P` (P a Str name, field or index chain) was already a
  soft view: no copy, unless P's root is written while x lives. `let x = P + ""` and `"" + P`, the
  idiom CLAUDE.md recommends for keeping a copy, now take the same path (`copied_place`, c4_stmt.vu).
  So the copy happens only when it's needed, at the write, and these lets don't take a spare buffer
  in loops. The view is now held by value (`vu_str_lend`), not as a pointer into the list. A push
  onto a list above the view (a callee write path ending `.+`) therefore no longer forces the copy.
- **Byte predicates in 16-byte scans.** A scan loop's condition may call a function that takes 1 to
  4 Byte parameters, returns Bool, and is a single `return E`. E is made of the parameters, literals,
  Byte consts, `not`/`and`/`or` and comparisons (`bp_prepare`, c5_build.vu). The scan substitutes
  the body for the call (`scan_pred`, c4d_scan.vu), so `while i < n and is_ident(s[i])` is
  vectorized like the same test written inline. Named or `&` arguments, a function name shadowed by
  a local, and body names that collide with the loop's own names keep the plain loop.

Measured on an Apple M1 Max with Apple clang 21, instructions retired, median of 7 alternated runs
against main (c73df659), every output identical (md5):

| program (workload) | main | now |
|---|---|---|
| vgolint (xtools, `-j 1`) | 10.10 G | 9.83 G (-2.6%) |
| vgolint (default threads) | 11.68 G | 11.31 G (-3.2%) |
| vjq (`--run-tests jq.test`) | 1.836 G | 1.801 G (-1.9%) |
| vlint (vtests, probes) | 1.803 G | 1.798 G (-0.3%) |
| json (examples/json) | 2.356 G | 2.354 G (-0.1%) |
| the compiler checking itself | 2.011 G | 2.012 G (+0.05%, noise) |
| vjq whole-file filter | 3.863 G | 3.864 G (+0.03%, noise) |
| binarytrees, nbody, fannkuch, nsieve, mandelbrot, spectralnorm, render | | unchanged (within 0.02%) |

Contributions to vgolint `-j 1`: tiny copies -2.3%, the let views -0.3 to -0.45%. The scan
predicates gave -1.3% on a benchmark of golint's scanner (its identifier loop is now vectorized)
and are below noise on the whole program. vjq's gain is the let views.

Each count includes the kernel's instructions. One `open` costs about 110,000 of them here, and
vgolint opens 2,325 files and 686 folders a run (about 3% of its count). With other sessions running,
the same binary read 10.07 to 10.41 G. Only alternated runs compare.

The costs are size and compile time, from the tiny copies (split builds only). Binaries: vgolint +4%,
vlint +3%, the compiler built split 10.88 -> 11.68 MB (+7.4%). Cold build CPU: vgolint +6%, the
compiler +10%. `compiler/build.sh` emits one C file and isn't split, so the installed compiler and
the seed don't get the copies.

Measured and not kept:
- the 20-line limit for tiny copies: -2.0%. 40 lines was no better than 30.
- `-inline-threshold=500`: vgolint -2.3%, the compiler -5.7%, but the compiler 37% bigger and its
  build 63% slower.
- `-inlinehint-threshold=600`: vgolint -2.2%, but the compiler 22% bigger and json +0.36%.
- functions in their own part also forced inline: vgolint (threads) +0.3%, vlint +0.9%.
- `vu_mfindx` forced inline: -0.1%.
- `vu_str_cat` and the string builder's pieces forced inline: the compiler -2.4%, but 20% bigger,
  and json slower.
- a two-byte check before the vector loop of a scan: the scanner benchmark +7.6%.
- `-fomit-frame-pointer`: -0.8%, but macOS on arm64 requires the frame pointer.

What's left, and what wasn't changed: the type checker's `expr1` still copies a string at a let
view, because a callee of `lookup` swaps a whole element of the list it views (a write to the root).
Opening files is the program's own cost.

Attack rounds:
1. Let views (3250, 3251): a copy-let's root changed by callees through `var` parameters. The callees
   push onto the viewed list, set an element, pop, recurse mutually, swap an element, and grow the
   list while a view of it is an argument beside `&root`. Also: map values, a Str field, the view
   passed to an `own` parameter, stored in a list, captured by a closure, the root moved, views in
   loops whose root grows or is reassigned. Found: the first version still copied in loops (the spare
   buffer path took these lets before the view did), and it copied at every push onto the viewed
   list. Fixed: `copy_chain` in `spare_kind`, and views held by value with `@` paths. The tests pass
   on both versions; these were found by reading the C.
2. The compiler failed to build itself in a release build:
   "'small' is split between the threads of the par loop". The bug was already in main: a loop the
   compiler put on threads itself split every mutable list it named, even one it only read, and then
   refused the program's later use of that list. `par_split` (c4_stmt.vu) now splits a list in an
   automatic par loop only if the body writes it: an assignment or `&` target, a method call on it,
   or `for var`/`if var`/`match var` over it. 3252 is the reduced program; main rejects it in a release build (`vu check` passes it). It is
   clean under ThreadSanitizer.
3. Tiny copies (3253): accessors and chains of them, recursion, mutual recursion, a function value,
   a list passed `var`, and an index panic inside a forced-inline copy (same message and line). Then
   every targeted output and panic test and example, optimized and split into 40-line parts, against
   one file (`RUNOPT=--release SPLIT_LINES=40 tests/run_split.sh`: 1,175 programs): all the same. gcc
   14 (`VU_CDEFS=VU_NO_FTL`) builds vgolint (same output) and the compiler (checks itself) with the
   copies. Nothing found.
4. Byte predicates (3254): letter and digit tests in nested scans, `or` of two predicates, `not` of
   one, a predicate that uses a Byte const while a local in the caller has the const's name (the
   collision check keeps that loop plain), a local in `main` shadowing the const, a two-parameter
   predicate over `s[i]` and `s[i + 1]`, UTF-8 bytes, runs longer than a 16-byte block. Expected values
   from Python. Found: `bp_prepare` first borrowed the checker state while filling it (a compile
   error in the compiler's own source), so it now collects into a local map. Nothing found in the
   scans. Not tested: named and `&` arguments (rejected by `scan_pred`, keeping the plain loop).

The whole targeted suite passed (1,691 tests). tests/run_selfhost.sh: "the seed alone builds the
same compiler" (the seed built by Apple clang at -O1) passes. Its two other failures ("vuc_seed.c is
stale" and r22_13_chain_20000) also fail on main. Not checked: Linux, the full gate.
## Page faults: where they come from; lists of big elements start smaller (branch vu-par9)

The question: a minor page fault costs about 7,300 kernel instructions on this M1 (a C test that
touches fresh pages), and `/usr/bin/time -l` counts them in "instructions retired": vgolint on x/tools
takes 33,700 of them at -j 1 (about 0.25 G of 10.1 G) and 68,000-70,000 at -j 10. Were they allocator
churn (big blocks given back to the system and faulted in again, maps rehashed into fresh tables,
lists regrown through fresh mmaps) that the runtime could recycle?

What was measured, on macOS 26 (vgolint -j 1 unless said):

- The faults are the resident memory, nearly one for one: 33,700 faults of 16 KB against a peak RSS of
  450-470 MB, and 1,700 of them come with starting up (vgolint on an empty folder). At exit, `vmmap`
  shows malloc's zone 421.9 MB allocated, 415.6 MB resident, 0% fragmentation, plus 28 MB of carving
  slabs; at -j 10, 900.9 MB allocated, 887.4 MB resident, 73 MB of slabs. There's no allocator slack to
  take back.
- Large blocks don't come back as fresh pages: macOS's malloc keeps nearly everything (408 MB of 446 MB
  in its small regions, 4.7 MB in large ones) and reuses it. An interposed malloc (DYLD_INSERT_LIBRARIES)
  that caches every freed block of 16 KB, 128 KB or more by size class and serves later mallocs and
  reallocs from it (12,800 hits) left the faults where they were (33,800-34,600 against 33,900).
  The program allocates 1.69 GB over the run against 403 MB alive at the peak, and the difference is
  all recycled.
- The per-thread free lists don't strand much at -j 10: VU_SKEEP 512 instead of 4096, and VU_LKEEP
  16 KB, changed nothing beyond the run-to-run spread (68,200 / 69,300 / 68,800 faults, medians of 7).
- Faulting in batches is barely cheaper: `madvise(MADV_WILLNEED)` on 256 KB to 1 MB ahead of the
  writes took 5-7% off the cost of a fault; superpages (VM_FLAGS_SUPERPAGE_SIZE_ANY) aren't available
  on arm64 macOS. Not worth a change.
- So what's left is the data itself. vgolint's live memory at exit, by where it was allocated: 47% lists
  sized by `reserve` (the AST columns copied into the shared trees), 27% AST columns grown by push, the
  rest small. That's the program's, not the runtime's; the -j 10 doubling is the per-worker copies
  described in golint/NOTES.md ("What more workers cost").

What it found in the compiler: checking itself, its resident memory (293 MB) was 206 MB of carving
slabs, and a peak of 185 MB of those were 1 KB list buffers: a syntax tree node is 256 bytes, and a
first push gave its `kids` list room for 4, though most nodes have one to three children. Now a list's
first buffer (a first push's, or a list literal's, which starts from the same size) holds 4 elements
as before, at least 16 bytes, but 2 of an element over 64 bytes and 1 over 128 (Rust's Vec starts at 4
up to 1 KB elements; Go's append starts at one). A list that keeps growing pays one or two more early
doublings of small buffers. Tried: 2 for over 128 bytes (13,200 faults, 204 MB), 1 for over 64 or
2 for over 32 (the same as the one kept, within 1%).

`fs.read` reads a regular file into one buffer of the size `fstat` gives (open, fstat, read), instead
of a FILE's pieces copied into a string that doubled past 64 KB. A file with no size (a pipe, a device,
Linux's /proc files, which say 0) or one that grew is read in 64 KB pieces as before. The same bytes and
messages; it measured within noise (vgolint 3 M fewer instructions and 140 fewer faults, the compiler
the same).

Measured against main (5-7 alternated runs, medians; instructions, page faults, peak RSS; every
output identical):

| program | before | after |
|---|---|---|
| compiler checking itself | 1.783 G, 19,133, 293 MB | 1.746 G (-2.1%), 11,404 (-40%), 176 MB (-40%) |
| vgolint -j 1 | 10.104 G, 33,737, 449 MB | 10.101 G, 33,681, 448 MB |
| vgolint -j 10 | 11.679 G, 69,557, 993 MB | 11.661 G, 70,409, 1003 MB (spread: ±1,000 faults) |
| examples/json (22 MB document) | 1.543 G, 13,345, 206 MB | 1.528 G (-1.0%), 13,213, 204 MB |
| vjq `[..|numbers]|add` (same file) | 2.673 G, 12,850, 169 MB | 2.671 G, 12,489, 163 MB |
| vjq `-c .` | 2.109 G | 2.109 G |
| vlint on ts/vtests | 1.005 G, 3,360, 47 MB | 0.999 G, 3,406, 47 MB |
| binarytrees, nbody, spectralnorm, nsieve, fannkuch, mandelbrot, render | | unchanged (within 0.1%) |

Attack round 1: lists of 136-byte and 72-byte elements of every length up to 40, grown from empty and
from literals of 1 to 5, popped, truncated, sliced, sorted and nested, and a tree of 256-byte nodes with
0 to 3 children (3200, against Python); index 1 of a one-element list of big elements (3201, the usual
panic); fs.read of files of 0 to 200,001 bytes around the old pieces and the string classes, appended
to after, a folder, a missing file and /dev/null (3202, against Python, and the same output as main's
build). Found nothing. The whole targeted suite passed (1,689 tests); tests/run_mt.sh (TSan) 108 of 109, the one failure 754_http_ssrf not building here (no OpenSSL headers for clang), as on main.
Not measured: Linux. glibc's malloc gives blocks over its mmap threshold (128 KB at first, raised as
such blocks are freed) back with munmap and trims the heap's top past M_TRIM_THRESHOLD, so there
churn could show up as faults where macOS showed none; tests/run_memory.sh reads /proc and so passes
vacuously here.

## Thread-locals without a call, lean drops of Str lists (branch vu-hot10)

Three runtime changes found by profiling vgolint and the compiler, all automatic, with the same output:

- **Carve cursors and the map drop depth in the per-thread pools.** The cursors of the 64 KB carving
  slabs (5 string classes, every list size) and the depth counter of nested map drops were `__thread`
  variables. On macOS each access is a call to `_tlv_get_addr` (about 12 instructions). They now live
  in the string and list pools, which are already reached through the fast thread-local slot (`VU_FTL`).
- **Par loops' per-thread state in one FTL, and no library check outside libraries.** The state of
  automatic par loops (a pipeline's count, the nesting depth, a reduction's failure flag, the jump
  buffer) was in four `__thread` variables; it is now one struct behind one fast slot. A program with
  no exported functions is built with `VU_NO_LIB`, so the checks for whether a library call is
  running (`vu_lib_jmp != NULL`) become constants that the C compiler removes.
- **A list of Strs is dropped with the frees inline.** `vu_sdrop_n` looks up the thread's string pool
  once for the whole list and puts each owned buffer back on its class's free list directly. Views,
  static text and empty strings are skipped as before, and a full free list or a big string takes the
  old path.

Measured against main 244f2a0a (instructions retired, medians of 5 to 7 alternated runs, every output
identical; Apple M1 Max):

| program | before | after |
|---|---|---|
| vgolint -j 1 | 9.846 G | 9.802 G (-0.45%) |
| vgolint -j 10 | 11.288 G | 11.245 G (-0.38%) |
| compiler checking itself (built by build.sh) | 1.757 G | 1.749 G (-0.46%) |
| compiler checking itself (split --release build) | 1.962 G | 1.924 G (-1.97%) |
| vjq --run-tests jq.test | 1.801 G | 1.794 G (-0.35%) |
| examples/json (22 MB document) | 2.309 G | 2.304 G (-0.21%) |
| vlint on ts/vtests and probes | 1.701 G | 1.693 G (-0.46%; its runs spread 6-30%, so this is noise) |
| vtsc, vjq on a big file, the benchmark examples | | unchanged (within 0.15%) |

Tried and dropped: `-O2` instead of `-O3` (vgolint +4.2%). Also looked at: vgolint's file system calls
(about 2,300 opens and 690 directory reads; `openat` and `getdirentries` cost the same in the kernel,
and skipping the read at end of file would save about 0.08% but changes behavior); realloc copies
(about 456 MB, mostly lists of 1 to 64 KB, where growth by remapping would fault more than it saves);
and lending copies for functions that return another lending function's call (an estimated 0.5% on
vgolint, not done: it needs a fixed point over the call graph and a change to how calls are generated).

Risks: the fast-slot keys in use are now 6 of 16; the pool structs are larger (cursors for every list
size class); `VU_NO_LIB` depends on the compiler finding the `(exported functions)` marker in the C it
writes, and tests/run_lib.sh (16 of 16) checks that libraries still catch panics.

Attack round 1: lists of Strs at every string size class and the sizes on each side of it, mixed with
static text, empty strings, split views, slices and concatenations, dropped whole, reassigned, popped,
and kept in a list of lists and in a struct field (3350); map trees deeper than the drop-depth limit
built and freed in eight tasks at once, in a par loop and on main, with strings carved on every thread
(3351); and a program with no list of Strs and no exported functions under the warning audit (3352). All
three were checked in Python. Found nothing. run_quick over par, pipe, autopar, fork-join, reductions,
drops, carving and slabs passed (307 tests), tests/run_lib.sh passed, and the whole targeted suite
passed (1,697 tests). Not measured: Linux, where `__thread` costs no call, so the first two changes
should matter less there.

Round 2 on the same branch:

- **Lending copies for wrappers.** A function returning Str whose return is another lending function's
  call, on its own parameters or parts of them (`return sc.callee_name(&g, fs, &c, call)`), now gets
  a lending copy too. The functions that have one grow to a fixed point, so chains and recursion count.
  In that copy, the return calls the other function's lending copy. What comes back is a view of the
  parameters or a string of its own, which the caller frees as before. A call on a local's string, or
  a local hiding the function's name, doesn't count. The compiler's own C grew by 8% (more lending
  copies; 718 lending calls against 579), and vgolint's binary by 0.5%. vgolint -j 1: -0.15%. The
  estimate of 0.5% was too high: most of the copies saved were short. Everything else was unchanged.
  **Not merged** (reverted when the branch was consolidated, round 10): 0.15% wasn't worth 8% more C
  in the compiler; its tests 3353 and 3354 went with it.
- **Par loops time their first chunk with the counter register.** On Apple silicon, an automatic par
  loop's decision whether threads pay read `clock_gettime_nsec_np`, which goes through
  `mach_absolute_time`. Each loop did this twice, and this was 0.6% of vgolint's samples. The runtime
  now reads CNTVCT_EL0 directly (24 MHz, so ticks * 125 / 3 are ns), and falls back to the call if
  CNTFRQ_EL0 says otherwise. Only differences of these times are used, and the counter is never 0 (the
  "none" value). The decisions are the same: a heavy par loop still went parallel (0.34 s real, 0.75 s
  user, as before). vgolint -j 1 -0.19%, -j 10 -0.29%; the compiler checking itself (split build)
  -0.48%.

A fresh profile of vgolint -j 1 (5 runs, 5,281 samples), after these changes:
- realloc is 3.4% of the samples, mostly memmove inside it, from AST columns growing in the parser
  and `ast.append`. Small blocks can't be grown in place by remapping (looked at in round 1).
- open is 6.2%, the kernel's cost for 2,327 different files, each opened once. An interposer logging
  every open, opendir and stat found no file opened twice, only 144 folders listed twice, about 0.2%,
  which only golint itself could avoid.
- The lexer (`scan.next`, 5.3%) is already the 16-byte whitespace scan.
- Map lookups (`tc.lookup`, the Int-keyed maps) come from golint's algorithms.

Measured against main 244f2a0a with everything on the branch (instructions retired, medians of 5-7
alternated runs, outputs identical):

| program | before | after |
|---|---|---|
| vgolint -j 1 | 9.819 G | 9.749 G (-0.71%) |
| vgolint -j 10 | 11.409 G | 11.283 G (-1.11%) |
| compiler checking itself (built by build.sh) | 1.762 G | 1.756 G (-0.39%) |
| compiler checking itself (split --release build) | 1.973 G | 1.927 G (-2.33%) |
| vjq --run-tests | 1.800 G | 1.794 G (-0.34%) |
| vlint, vtsc, vjq on a big file, json, the examples | | within noise or up to 0.3% lower |

Attack round 2: wrapper lending (3353): chains of wrappers, recursion, a var parameter changed
before the return, a scalar argument computed by a call, compared and let-bound results while the
source changes, and the two cases that must not lend (a local's string, a local hiding the function).
Lent strings through var-parameter wrappers (3354), held in lets while the list and map they point
into are replaced, then sliced. Par timing with the counter (3355), a heavy and a light loop. All three
were checked in Python. The first versions of 3353 and 3354 had mistakes of mine: Python's `%` and
slicing differ from Vu's, and the main build agreed with the Vu result. After those were fixed, found
nothing. run_quick over the lending, view and borrowing tests passed (165), and over the par,
pipeline, fork-join, reduction and parmap tests (286). tests/run_modules.py passed 63 of 63; on macOS
it needs `detect_leaks=0`, since macOS ASan has no leak detection. Every runnable program built five
ways (run_differential.sh's checks, run in parallel) printed the same output. The only failures were
11 TLS programs that clang can't build here (no OpenSSL headers), as on main. The whole targeted suite
passed (1,700 tests). Not run: tests/run_mt.sh (TSan).
## Memo values computed in place: `m.get(key) else value` (branch vu-share10)

**The feature.** `m.get(key) else EXPR`: the first task to ask for `key` runs `EXPR` right where it is,
as its own code, and the value becomes the key's frozen `Shared` value for every task; a task asking
meanwhile waits, later ones read it in place. Unlike `m.get(key, fn(k) => ...)`, whose closure can only
read what it captures, the expression may change the asking task's variables (`m.get(pkg) else
load(&checker, pkg)`): a worker can work out a shared answer with its own mutable state (a type
checker's tables, caches) without building a fresh copy of that state for the computation. The key is
claimed before `EXPR` runs and the Memo's handle is shared for it, so `EXPR` may change the key's
variable or replace the field that held the Memo. Refused: `else return/break/continue/fail`, `else x =
v`, a call that stops the program, `?` inside it (each would leave a claimed key with no value and its
waiters waiting forever), and `m.get(key)` with neither form. The runtime already split a Memo get into
claim and fill (`vu_memo_claim`/`vu_memo_fill`); the compiler calls them around the expression
(`memo_else`, c3b_calls.vu), and the "can't wait" and cycle checks hold as for a closure (the cycle
message now says `m.get(key)`).

**Why this and not a frozen shared base under each worker's tables.** The question was vgolint's
per-worker cost: at -j 10 each worker builds its own `tc.Prog` and loads imported packages again (on
x/tools, 2,358 package loads at -j 10 against 933 at -j 1). A list or map over a frozen `Shared` base
(reads fall through, writes go to an owned layer) needs a base worth sharing, and vgolint's can't be
made: its type checker is lazy (files parsed, objects typed, expressions cached as a name is first
needed) and gives objects, types and node ids in the order each worker happens to need them, so two
workers' tables don't agree on any id, and a base built before the workers start would have to be built
on one thread (the declaration work is roughly 15-20% of the 9.8 G at -j 1 by time samples, an estimate:
longer than the whole 0.26 s run at -j 10). Measured instead where the extra instructions go: with the in-module imported
packages' bodies switched off (a throwaway patch, wrong output), -j 1 ran 7.7 G and -j 10 8.15 G, so of
the 1.55 G gap about 1.1 G was those bodies (loaded per worker for facts that were already shared per
function: 266 body loads at -j 10 against 151) and 0.45 G the declarations. The bodies are what a
shared answer per package fixes, and what stopped vgolint from sharing one per package was that a Memo's
computation couldn't use the worker's own `tc.Prog`.

**vgolint uses it** (`tc.Prog.pfacts`, one `Memo[Str, {Str: Int}]` for the run):
- `ssa.pk_facts`: an in-module package's exported functions' never-returns and purity answers (the
  `n`/`p` facts) as one table, made in place by the first worker that needs one (from the package's
  bodies, `body_facts`) or by the worker linting that package (`publish`, from the target it has just
  checked), whichever comes first; the others wait and read the table in place.
- sc_g4's needs_pairs: the package's slice facts (`E` + `Pk.lkey`) the same way (`pairs_of`, and the
  linted package's `share_facts`), instead of a marker in a SharedMap that two workers could both miss.
- `depbody.has_body`: SA4023's two checks of whether a function's body can be found no longer load the
  package to find out (with the tables in, they were what first loaded 61 body packages at -j 1 and 90
  at -j 10 on x/tools).
- Tried and dropped: sc_g3's nilness answers as a table for the whole package (every exported function
  worked out when one is asked): -j 1 9.66 → 10.3-10.7 G and -j 10 11.07 → 11.55 G, since only a few of
  each package's functions are ever asked about; and leaving a body package's declarations to be typed as
  they're needed (-0.08 G at -j 10, within the noise at -j 1, not worth the parity risk).

**Measured** (x/tools, `run --no-cache --no-config --default=standard`, `VGOLINT_DEP_CACHE=0`, M1 Max
shared with another session; medians of 5 alternated runs; output md5 dbb0d775 for every run):

| -j | before | after | wall before | wall after |
|---|---|---|---|---|
| 1 | 9.839 G | 9.634 G (-2.1%) | 1.08 s | 1.02 s |
| 2 | 10.392 G | 10.293 G (-1.0%) | 0.63 s | 0.63 s |
| 4 | 10.816 G | 10.619 G (-1.8%) | 0.39 s | 0.38 s |
| 10 | 11.394 G | 11.051 G (-3.0%) | 0.26 s | 0.25 s |

Body package loads on x/tools: -j 1 151 → 109, -j 10 266 → 167. The goal set for this round (-j 10
under 10.0 G) wasn't reached: what's left of the gap is the declarations each worker loads (0.45 G) and
the body packages nilness still loads per worker (86 of the 167 at -j 10; their answers depend on the
package's variant and only a few functions' are asked for). Same output, at -j 1, 3 and 10, with every
issue shown, on x/tools, x/net, x/text, x/crypto, x/sys, an older x/tools, tools/variants and
tools/synth.

**Attack rounds.**
1. 3300-3318: in place with the caller's state changed, once per key; 8 tasks on several threads over
   50 keys (each computed once, by whichever task asked first); a par loop; struct values with lists
   and maps read in place by 6 tasks; the handle's variable (a field, a list element) replaced during
   the computation (ASan clean); the key's variable changed by it; nested keys (Fibonacci); its own key
   (reported), two tasks waiting for each other's keys (reported), a sleep inside (reported); rejects for
   else return, else panic, an assignment, `?`, a moved list used after, a wrong value type, writing the
   stored value, `.value` off the temporary, and `m.get(key)` alone. Found nothing in the compiler. My
   own mistakes: headers whose attack line wrapped onto a second line, and two task tests that sent
   three values per task on one channel (tasks on other threads interleaved them: seen only under
   --san-pool's timing).
2. 3319-3322: Str, Byte, Bool and temporary keys, Str and optional values, a borrowed Str as the value
   (copied), a statement whose handle is dropped (LSan clean), a generic function with the closure form
   beside it, a par loop whose computation writes a variable from outside (refused), a plain loop the
   compiler may run on threads. Found nothing.
3. A typed `let` (`Shared[Int]?`), a `?` in the key, a push of the result, `vu fmt`: nothing.
ThreadSanitizer (`CC=clang ./vu build --tsan`) on 3301, 3302, 3316 and 3318: no reports.
The whole targeted suite (tests/run_targeted.sh): 1717 passed, 0 failed. The gate wasn't run on this branch.

**Round 2.** sc_g3's imported nilness (SA4023) no longer checks every body of the package it asks about:
the asked function's body is checked first, then each function's as the analysis reads it, and every
body assigning to a package-level variable's name when that variable's values are read (from a syntactic
index per package). Bodies it alone checks on x/tools: about 2,950 → 126 at -j 1 (the others are checked
anyway by the noreturn/purity facts and SA5012's pairs, so -j 1 barely moves). Medians of 5 alternated
runs, same machine, md5 dbb0d775 every run:

| -j | main | round 1 | round 2 | wall (all three) |
|---|---|---|---|---|
| 1 | 10.056 G | 9.613 G | 9.579 G | 1.02 / 1.00 / 1.01 s |
| 2 | 10.358 G | 10.262 G | 10.191 G | 0.61 / 0.60 / 0.59 s |
| 4 | 10.772 G | 10.585 G | 10.503 G | 0.37 / 0.37 / 0.36 s |
| 10 | 11.330 G | 11.014 G | 10.911 G | 0.23 / 0.23 / 0.23 s |

Still short of 10.0 G at -j 10. Measured why: the nilness answers cost the same at -j 1 and -j 10 (216
and 223 analyses, 64 and 72 package loads), so they aren't the repeated work; what -j 10 repeats is
the exported facts of packages not linted yet (23 loads at -j 1, 71 at -j 10) and the imported
declarations (0.45 G). Tried and dropped: those facts per function in `g.facts` (+0.13 G at -j 10:
workers asking at once each work the same answers out). Ids per package, for declarations checked once
into a frozen shared table, were judged too large for the gain (every id column and the interned types
are per worker, read everywhere; at most 0.45 G): not built. Same output at -j 1, 3 and 10 with every
issue shown on x/tools, x/net, x/text, x/crypto, x/sys, an older x/tools, tools/variants and tools/synth.
No language change this round, so no new targeted tests.

## Faster: building big programs, Str moves at a field's last use (branch vu-self11)

The goal was fewer instructions for the compiler on itself and on big programs, and for the programs it
builds, with nothing changed in what they do. Profiled with xctrace on `-g` builds of the compiler.

**Building (emitting C) was quadratic in a few places**, none of them in checking:
- **Write paths** (`wp_prepare`, c5_build.vu: which parts of a `var` argument each function may write)
  walked every function's body again in every round of its fixed point, and kept each path list
  unsorted, pruning every path against every other. Now each function is walked once into
  per-parameter lists of static paths and of calls that pass a parameter on (`WpCall`), a round
  redoes only the functions whose callees' answers changed (stamps), and `wp_norm` sorts a list and
  prunes each path against the last one kept (more than 256 paths: the whole parameter, as before).
  The 40-round bail-out is kept.
- `c_refs`/`par_roots` take the name patterns once instead of building them per call, and skip
  prefixes no name has.
- `memo_c_effect` (whether a function's C does something a memo can't repeat) searched the C text
  once per runtime prefix (about 20 finds over each function); now one pass over the `vu_`
  occurrences, choosing by the character after it.
- `t_nest`/`acc_shape` (tiling) and `parpipe_wrap` reject a loop before copying its nodes, and
  list-literal ranges are read without a copy (`ef_init`).

The C emitted is identical, byte for byte, for every targeted test and example and for vuc.vu,
golint, vlint, vtsc and vjq, with memo on and off (checked before each commit).

**Str moves where a copy was made** (c2_types.vu, c4_stmt.vu):
- A Str field read at its struct's last use (`return p.name`, or passed to an `own` parameter) is moved out
  (`VU_MV`) instead of copied, when the struct is a plain local not used again, not frozen and not
  under a soft view of that field (`fld_last_use`, `soft_under`).
- A Str local of an outer block used for the last time in a branch that returns (`if c: return
  s + x`) is moved there: the branch runs once and leaves the function, so nothing after it reads the
  local (`outer_last`; the block's Rest knows its first return, `block_ret`, and whether the current
  statement is a loop).

Tried and dropped: counting names per field path (to move more fields) cost more checking time than
it saved; expanding last-use answers to every outer local, not only before a return, the same; one
scan of a par loop's C into a set of identifiers instead of a `has_word` search per variable (+0.33%
building golint: the loops' text is short and the set costs more than the searches).

**Measured** (instructions retired, M1 Max shared with other sessions, medians of 5 alternated runs;
both compilers built by build.sh; `VU_MEMO=off CC=true`, emitting C with `--emit-c`):

| | main | vu-self11 |
|---|---|---|
| `vuc check vuc.vu` | 1.759 G | 1.753 G (-0.3%) |
| build vuc.vu | 16.87 G | 4.98 G (-70.5%) |
| `check golint/main.vu` | 2.370 G | 2.356 G (-0.6%) |
| build golint | 13.49 G | 7.15 G (-47.0%) |
| `check ts/vlint.vu` | 7.334 G | 7.305 G (-0.4%) |
| build vlint | 39.18 G | 18.72 G (-52.2%) |
| build vtsc | 62.48 G | 24.35 G (-61.0%) |

The programs built by it: the moves changed a few dozen lines of C in vtsc, vlint, vgolint and the
compiler, 2 in vjq, and none in examples/. Same output and within noise: vgolint -j 1 on x/tools
9.866 → 9.874 G (+0.09%, md5 dbb0d775 every run), vtsc on vtests/narrowing 0.698 → 0.696 G, vlint
`--threads=1 ts golint` 1.683 → 1.680 G, vjq `[..|numbers]|add` on an 18 MB document 3.469 → 3.470 G.

**Attack rounds.**
1. 3400 (field moves: a view of the field and a copy-let taken before the move, a field of a field,
   the struct used again later, the same field twice in one statement, a struct made in each pass of
   a loop and one declared outside it, a closure borrowing the struct, the field moved into a map as
   key and value, an enum holding the struct, a struct in a list) and 3401 (branch returns: own
   parameters, the condition naming the local, an elif after, a loop between the declaration and the
   branch, a match arm, nested ifs, a fail after the move, the local in the return expression itself,
   a struct field, a break in the branch's loop): outputs computed in Python and the same with the main
   compiler, ASan/UBSan/LSan clean with try.sh. Found nothing.
2. The emitted C compared between the old and new compilers for every targeted test and example
   after each write-path and building change: no differences.

The whole targeted suite (tests/run_targeted.sh): 1723 passed, 0 failed. The gate wasn't run on this branch.

## Faster: `vu build` and `vu run` end to end (branch vu-cc11)

After vu-self11 cut the Vu-to-C step, most of a build of a big program was the C compiler. Profiled with
clang's `-ftime-trace` on every part of the split builds of golint and vlint: about a third of the time
clang spent on a part went to the runtime's static functions, which every part compiled again, and
codegen was 38% of the total.

- **The runtime's cold and never-inlined functions are compiled once** (`VU_ONCE`, compiler/rt/runtime.c,
  map_ic.c, map_io.c, box.c): reports and panics (`vu_fail`, `vu_panic`, `vu_oob`, ...), the par pool and
  its runners, `vu_npush_slow`, a map's rehash and dense changes, a box type's chunk pool. In a split
  build their bodies are `#ifndef VU_PART`, so only part 0 compiles them (hidden visibility) and every
  part calls that copy; in one file they are static, as before, and the machine code is the same.
  Moving the hot string helpers (`vu_split_view`, number parsing) the same way made vgolint 0.6% slower
  (they stop being inlined): only cold or noinline functions moved.
- **A string view's copy before a call is emitted once** (`soft_copy_paths`, c2_types.vu): the guard
  that copies a soft view when the callee may write what it views was emitted once per write path of
  the callee, so the same guard could repeat hundreds of times (280 in one function of golint, `ssa.exported_facts`). The
  compiler's own C: 315,573 lines to 291,995.
- **`s += "..."` with 8 or more text and Str pieces is one call** (`append_pieces`, c4_stmt.vu;
  `vu_str_tmpl` in runtime.c): a static const table of `{text, length}` and `{NULL, argument}`
  entries and the distinct Str arguments, instead of an inline reserve and copy per piece. Fewer
  pieces, or any piece that isn't text or a plain Str, are appended as before. A first version that
  built the table at run time saved nothing: clang still compiled a store per entry.
- Split jobs are ordered by lines of C (part 0 counts the shared header too), not by bytes.
- **One-file builds with clang take the system headers from a precompiled header** (`sys_pch`,
  c5_build.vu): the headers the runtime includes, precompiled once per set of C compiler options in
  `~/.cache/vu/pch` (at most 8, 5 MB each), and given to clang with `-include-pch`; the program's own
  includes then cost nothing (include guards). Parsing them was 0.07 s of the 0.25 s of an optimized
  build of nbody. The machine code is the same (otool). A precompiled header clang refuses (clang or the
  SDK changed) is deleted and the build runs without it; other errors are the C compiler's, as before.
  gcc and split builds don't use it; `VU_SYS_PCH=off` goes without.
- **`vu run` moves the binary into its cache** instead of copying it, and runs it from there: macOS checks
  a new file the first time it runs (0.15-0.25 s here), and the copy was a new file, so the second run
  of a program paid it again. A cache on another volume still gets a copy.

**Measured** (M1 Max shared with other sessions, so CPU time is the reliable number; cold builds with an
empty cache, two runs each, which agreed within 2%):

| `vu build` (release, split) | before: wall, CPU | after: wall, CPU |
|---|---|---|
| compiler/vuc.vu | 17.8 s, 145.2 s | 15.2 s, 125.5 s (-14%) |
| golint/main.vu | 15.9 s, 134.6 s | 13.5 s, 113.6 s (-16%) |
| ts/vtsc.vu | 21.2 s, 163.0 s | 18.9 s, 144.6 s (-11%) |
| ts/vlint.vu (one run, machine loaded) | 65.4 s, 318.4 s | 61.1 s, 279.4 s (-12%) |
| examples/nbody.vu (one file) | 0.26 s, 0.31 s | 0.20 s, 0.23 s |
| `vu run hello.vu`, not cached | 0.44 s, 0.20 s | 0.38 s, 0.14 s |
| `vu run hello.vu`, second run | 0.17 s | 0.01 s |

Rebuilds after a one-line edit: golint about 6.0 s and vlint about 7.3 s, before and after (the
front end, 2.6 s for vlint, and the one part that changed). The first one-file build with a new set of
options also makes the precompiled header (about 0.3 s, once).

The programs built: the same machine code for nsieve, json and vjq (otool, addresses aside), and
within noise elsewhere (instructions retired, medians of 5, built as one file): vgolint on x/tools
11.212 → 11.185 G (md5 dbb0d775), vlint 1.711 → 1.707 G, vjq tests 1.785 → 1.785 G, vjq_big 3.826 →
3.839 G (+0.3%, same code), the compiler checking itself 1.932 → 1.923 G, binarytrees, nbody,
fannkuch, mandelbrot, spectralnorm and render unchanged, nsieve 0.720 → 0.722 G and json 2.337 →
2.350 G (same code). vgolint `-j 1`, split: 9.865 → 9.870 G (+0.05%).

**Attack rounds.**
1. 3550 (template appends: struct fields and list items, empty and non-ASCII pieces, calls, the same
   place repeated, 7 pieces and a non-Str piece (the inline way), a `var` parameter's field appended to
   itself) and 3551 (an index out of range inside a piece still panics with the same message): outputs computed
   in Python, ASan/UBSan/LSan clean with try.sh. Found: the first version rewrapped the borrow
   wrappers of every piece at each piece (quadratic: +0.6% checking the compiler); fixed.
2. tests/run_split.sh (every program built split and compared with its one-file build): passed after
   `VU_ONCE`. The precompiled header: a corrupted one is replaced and the build still succeeds; the
   sanitizer and audit builds of try.sh use their own.

The whole targeted suite (tests/run_targeted.sh, which now builds through the precompiled header):
1725 passed, 0 failed. The gate wasn't run on this branch.
## The six benchmarks against C and Rust on Apple clang (branch vu-bench11)

Where Vu stands on this Mac (M1 Max, Apple clang 21, rustc `-C opt-level=3 -C target-cpu=native
-C codegen-units=1`, C `clang -O3 -mcpu=native`, one thread, instructions retired and wall, outputs
identical; the machine was shared with another session, so walls are ±10%):

| program | Vu | C | Rust |
|---|---|---|---|
| binary-trees 20 (VU_THREADS=1; C with Vu's allocator, bt_pool.c) | 15.1 G, 1.10 s | 13.7 G, 1.80 s (malloc: 128 G, 7.1 s) | |
| n-body 20M (Rust: the same program with `[Body; 5]`, no LTO) | 3.46 G, 0.47 s | | 6.08 G, 0.70 s |
| fannkuch-redux 11 | 16.3 G, 2.04 s | 14.5 G, 2.14 s | 13.1 G, 2.21 s |
| nsieve 13 (before → after) | 2.85 → 2.56 G, 0.62 → 0.61 s | 2.61 G, 0.66-0.76 s | 3.58 G, 0.63 s |
| mandelbrot 8000 | 13.0 G, 3.46 s | 14.5 G, 3.49 s | |
| spectral-norm 5000 | 7.5 G, 1.23 s | 11.5 G, 1.19 s | 11.0 G, 1.20 s |
| render 256 x 256, 32 paths | 10.9 G, 1.19 s | 10.3 G, 1.19 s | 10.3 G |

The README's ideas were already in: n-body's list of five is length-specialized with its loops
unrolled (round 11, "Length copies' loops unrolled whole"), nsieve's `[Bool]` is bits where bits win
(Linux; bytes on Apple's chips, where bits measured slower), and fannkuch's flips check `hi < len` once
per flip, not per swap.

- **Stepped loops' last value in 64 bits.** A loop `for j in a..b by s` whose indexes are checked
  once before it starts needs the counter's last value, `a + (b - 1 - a) / s * s`. It was computed in
  128 bits, a `__modti3` call before every such loop: in nsieve, one for every prime (4.4M calls at
  size 13), about 60 instructions each. The check runs only when the loop runs (a < b, a <= b for
  `..=`) and s > 0 (checked before), so `b - 1 - a` fits in 64 unsigned bits and the quotient times s
  doesn't pass it: the division is now the 64-bit one the loop's header already makes for its pass
  count (the C compiler shares the two). nsieve 13: 2.845 → 2.555 G instructions (-10.2%), below C's
  2.61 G; its wall is memory-bound (0.62 → 0.61 s). The other seven examples' C is unchanged, and
  vuc, vlint, vgolint and vjq built by the new compiler are the same binaries byte for byte.

Looked at and not changed (measured on hand-edited C):
- fannkuch: the 11% more instructions than C are spread over the per-permutation work; the largest
  single piece, `flips += 1`'s overflow check, is 1.9% of the instructions and no time (2.04 vs 2.07 s).
  Vu is already ahead of C and Rust in time.
- render: the sphere loops compile to the same instructions as C's; the 6% is spread thin.
- gcc-14 on nsieve: a stepped loop written `for (j = a; j < b; j += s)` (the hoisted check making
  `b + s` safe) is 13% fewer instructions with gcc but no faster, and 72% more with clang, which can't
  count the passes of that form under `-fwrapv`: the counted form stays.

Attack rounds. 1: targeted 3450 (stepped loops at every start 0-3, length 1-100 and step 1-1000, `..`
and `..=`, an affine index `xs[i - a]`, a sieve with a stepped outer loop, ranges at the top and bottom
of Int where `b - a` needs all 64 unsigned bits, against a Python model) and 3451 (a stepped loop whose
last pass is one past the end still panics there, with the same message): found nothing. 2: the 100
targeted tests matching step, range, loop and by_: all pass. The whole targeted suite (tests/run_targeted.sh): 1723 passed, 0 failed. The
gate wasn't run on this branch.
## Faster: substring search in vectors, constant text folded, pure constant calls kept once (branch vu-tools11)

Profiled vjq and vlint fresh (xctrace Time Profiler on `-Wl,-no_deduplicate` builds). All changes are
general (runtime and codegen); no program's Vu source changed.

**What changed.**
- `s.find`/`in`/`replace`/`split` on text (`vu_memmem`, rt/runtime.c): the rarest-byte `memchr` stage
  now hands over, once it has seen too many false candidates (`4 + offset/64`), to a new vector stage
  (`vu_memmem3`) that tests the first byte, the rarest byte and the last byte of the needle 16 or 32
  places at a time (new `vu_b16_none`), checks the few survivors with `vu_mem_eq` (two overlapping 8- or
  4-byte loads a side for needles of 4-16 bytes, else `memcmp`), and falls back to libc `memmem` only
  when that also misses too often. Needles over 32 bytes go straight to it. Candidates of the first
  stage are compared the same way.
- `s.count(c)` of one byte (`vu_count_byte`): counted in byte lanes, summed every 255 blocks (new
  `vu_b16_sum`; SSE2 `psadbw`, NEON `vaddlvq_u8`, a portable fallback).
- `"lit" + CONST + "lit"` where every part is literal text or a text const is folded into one literal
  at compile time (`str_op`, c3_expr.vu) instead of being built on every evaluation (vjq built
  `" " + NATIVES + " "` per lookup).
- Pure calls with constant arguments computed once (`once_prepare`/`once_call`, c3b_calls.vu): in an
  optimized build, a call to a plain function that the purity analysis passes (or whose only effect is
  that it may stop the program), returns Str/Int/Float/Bool/Byte or a list of those, does real work (a
  loop, a call, or a costly Str method), and gets only literals or text consts as arguments, keeps its
  first result in a per-call-site static (claimed with a CAS, published with release/acquire, so tasks
  are safe) and later evaluations copy it. A result over 1 MB (or a [Str] over 4096 items) isn't kept.
  Not used in tried loops (their copy returns what it has when it fails) nor where the result is lent.
  A call that panics stores nothing (the program stops as before). In vjq this caught
  `bison.ints(TABLE)` per parse, `nat.lookup` with literal names and `names()`.

**Measured** (M1 Max shared with another session; instructions retired, medians of 7 alternated runs,
output md5 identical for every workload; base = origin/main 1b93b89b):

| workload | before | after |
|---|---|---|
| vjq `--run-tests jq.test` | 1.809 G | 0.951 G (-47.4%) |
| vjq `-c .` (31 MB) / `[..\|numbers]\|add` | 2.124 G / 2.690 G | 2.120 G / 2.688 G (-0.2% / -0.1%) |
| vjq other filters on records.json (5) | | -0.1 to -0.3% |
| vlint plain, --threads=1 / default | 2.107 G / 2.163 G | 2.103 G / 2.161 G (-0.2% / -0.1%) |
| vlint --type-aware, 1 CPU / default | 4.448 G / 4.657 G | 4.446 G / 4.633 G (-0.1% / -0.5%) |
| vgolint -j 1 (x/tools) | 9.865 G | 9.854 G (-0.1%) |
| vuc check vuc.vu | 1.931 G | 1.933 G (+0.1%, spread 1-2%) |
| examples/ (8) | | -0.2 to +0.5% (json +0.5% with a 3.2% spread: noise) |

The vjq-tests gain step by step: memmem's vector stage -13.4%, folding constant text -10.8%, memmem
tuning -3.8%, byte counting -10.8%, once-calls -19.6%, the two-load candidate compare -1.6%. Also same
output on jq's man, onig, base64 and optional tests and vjq's cli_test.py (130/130).

**vlint.** Nothing here moves it, and no generic hotspot was found: its counted instructions are
dominated by kernel work (process spawns, temporary files, opens in its own glue), and its Vu code's
self time is spread thin over many rules. Note that `/usr/bin/time -l` doesn't count child processes:
the `--type-aware` workers (`vlint --vtsc-worker`) are not in the vlint numbers above.

**Tried and not kept** (microbenchmarks): unrolling the vector stage to 64 bytes (slower), choosing the
three filter positions by byte rank (slower), going straight to the vector stage without `memchr` first
(slower on needles with a rare byte).

**Attack rounds.**
1. 3500-3501: find (with a start), count and replace through every memmem stage (a table where the
   rarest byte is on every entry, runs of one letter with another last byte, needles of 2-70 bytes at
   the start, middle and last 31 places, starts negative and past the end); folded constants changed
   afterwards, used as needles, holding braces, quotes, backslashes, newlines and UTF-8, shadowed by a
   local, mixed with a variable and an interpolation, empty. Found nothing.
2. 3502-3503: once-calls whose copies are changed (pushed, assigned, appended) without reaching the
   next call's value, every kept type, a lent slice of a const argument, values over the size limits, a
   function that prints (not pure: runs every time), calls from eight tasks at once (TSan: no reports),
   a recursive caller, and a call that panics on a later constant after earlier ones were kept (same
   panic, same message). Found nothing in the tests; review found two gaps: a
   once-call inside a tried loop could keep the partial result that loop's copy returns on failure,
   and a lent result (`__v`/`__vl` copies) would have been handed out as owned. Both now skip the cache.
3. The full targeted suite: 1725 passed, 0 failed (before the round-2 guard; 3500-3503 and the
   once-call tests rerun after it).

**Risks.** Once-calls trust the purity analysis: a function it wrongly calls pure would now run once.
Kept values live until the process exits (at most about 1 MB each, one per call site). Checked on
macOS arm64 only; the SSE2 and portable paths of `vu_b16_none`/`vu_b16_sum` were not run.
## Faster: small Str wrappers lend; where vtsc's time goes (branch vu-tsc11)

**Small wrappers lend.** A function that returns a parameter's string or a field reached through it
(fn_f__v) now also lends when it is a short wrapper whose returns are either a literal or another
lending function's call. vtsc's `nm(c, id)` is the shape: `if id < 0: return ""`, then
`return name_text(c, id)`. This is commit 346370a5's wrapper lending, left out of vu-share10, with a
size limit added (40 nodes, `VR_WRAP_NODES` in c5_build.vu). A lending copy is a second copy of the
function. Without the limit, the compiler's own C grew 8% for 0.15% on vgolint. With it, the C grows
0.75% (vuc_seed.c is 313,589 → 315,928 lines).

Measured against main 1b93b89b on a plain `--release` build (instructions retired, Apple M1 Max,
medians of 5 alternated runs, outputs identical every run):

| program | before | after |
|---|---|---|
| vlint --type-aware (13 type-aware rules, 600 generated modules, caches off) | 5.290 G | 5.216 G (-1.39%) |
| vtsc -p on the same 600 modules | 3.832 G | 3.797 G (-0.92%) |
| vtsc, other workloads (generated, a narrowing test, two large vtests) | | -0.01% to -0.39% |
| vlint (plain), vgolint -j 1, vjq, vjq on a big file, the compiler checking itself | | -0.04% to +0.10% |
| examples/ | | within ±0.08% |

**Tried and dropped.** Turning carving (VU_CARVE slabs) on for vtsc means taking the `malloc.h`
includes out of its glue. It measured +0.13% on the 600 modules, +1.08% on the generated workload,
and -1.35% / -2.55% on the small ones, so it was dropped. Also set aside:
- Growable lists seeded on the stack: about 0.6% by estimate. It is complex, and tasks run on their
  own mmap'd stacks, which makes it risky to check at run time whether a pointer is on the stack.
- Stack buffers for temporary interpolated Str arguments: about 0.3%.

**Where vtsc's own time goes** (xctrace Time Profiler and coverage counts on the 600 modules). These
costs are vtsc's algorithms, not the compiler's, and ts/ was not changed:
- Every process spends about 215 M instructions loading the lib .d.ts files: about 123 M reading and
  parsing them, and 9 M in link_parents. A trivial file costs 213 M in all.
- `new_mapper` builds a key list on each call and then does `ik_get` followed by `ik_put`: two hashes
  and two walks, about 200 K calls.
- `cl_ints` copies C-table rows into new lists: 951 K list allocations per run. That is out of about
  3.86 M list buffers per run, most of them lists that get returned.
- The SharedMap lookups in `instantiate1` are memory-bound, at about 130 ns per get.
- `narrowed` builds `"=" + p` marks and Str keys: 198 K marks lists and 131 K concatenations. It
  also uses "{s}" Int-to-Str keys in Str-keyed maps.
- `nm_set`'s 256-entry pages and the growth of `parse.n` nodes cost page faults.
- Shares of the profile: vtsc's own code 60%, maps 10%, allocation about 4%.

Attack rounds:
1. 3353 and 3354 (restored from 346370a5). 3600: wrappers through a Shared value as vtsc's `nm` does.
   Results are compared, kept in lets, passed on and concatenated while the names list grows, is
   replaced, and the Shared value is re-made. A wrapper over the size limit gives the same strings
   and gets no lending copy. Found nothing; my own mistake was writing `Shared(t)` for `share(t)`.
2. 3601: wrappers that lend a parameter's string, called with temporaries (a concatenation, an
   interpolation, a call's result) and kept in lets after the variable is replaced. Also mutual
   recursion, a wrapper in a loop condition, and a list element changed afterward. The C uses the
   lending copies of all four functions. Found nothing; my own mistake was `print(..., end:)`, which
   Vu doesn't have.
Every expected value was computed in Python, and try.sh was clean (ASan/UBSan/LSan, C audit).
run_quick over the lending, view and borrowing tests passed (103). The whole targeted suite
(tests/run_targeted.sh): 1,725 passed, 0 failed. The gate wasn't run on this branch.

## Round 12B: runtime speed (branch vu-r12b)

**Failed checks branch to their report (ARM64 release builds).** A small function with two
bounds or overflow checks, like the accessor `g.pk[pi].t.k[n]`, saved and restored its frame record
(x29, x30) on every call. It was three of its seven or so instructions. The cause: each failure
path called a noreturn report (`vu_oob`, `vu_overflow`), and clang can move the save onto the cold
path only when a function has a single such call. Now the failure paths jump with an inline-asm `b`
to `vu_oob_j`, `vu_str_oob_j` and `vu_ovf_j` (`VU_OOB`, `VU_SOOB`, `VU_OVF` in `rt/runtime.c`).
Their arguments go to x0-x2 through 16 bytes taken on the stack. The report never returns, so
nothing needs the return address, and such functions have no frame. Messages and exit codes are
unchanged. Debug, profile and sanitizer builds keep the calls (`VU_TRACE`, `VU_MALLOC`, ASan, TSan
and MSan all turn it off, and so does `VU_NO_JUMP`), so their reports and backtraces don't change.

**The thread-local fallback keeps x30 (macOS).** The slow path of a thread-local lookup
(`_tlv_get_addr`) used a `blr` inside the inline asm, which clobbered x30. So any function whose only
call was that lookup needed a frame, for example `drop_L_Int`, a free onto the thread's list. The
lookup now lives in one out-of-line stub per variable (`_vu_tlvs_NAME`, emitted once, in part 0 of
a split build). The asm reaches it with a `b` and keeps the way back in x17. The stub saves x17 and
x30 below the 128 bytes a leaf function may use under sp.

Instructions retired, release builds, the median of 9 alternated runs (5 for the rows marked *),
with identical output (md5) in every run:

| program | before | after |
|---|---|---|
| the compiler checking itself (`vuc check vuc.vu`) | 1.956 G | 1.930 G (-1.32%) |
| vgolint -j 1 on x/tools | 9.824 G | 9.750 G (-0.75%) |
| vjq --run-tests jq.test | 0.968 G | 0.961 G (-0.75%) |
| vlint --threads=1 (vtests, probes) | 2.111 G | 2.102 G (-0.39%) |
| vlint --type-aware | 4.290 G | 4.282 G (-0.19%) |
| vtsc, generated modules (gx2) | 3.969 G | 3.951 G (-0.45%) |
| vtsc -p, a real project | 3.866 G | 3.865 G (-0.01%) |
| vtsc, the narrowing test | 0.3596 G | 0.3601 G (+0.15%) |
| vjq on a big file, sums and group_by * | | -0.05%, -0.13% |
| examples/json | 1.535 G | 1.538 G (+0.17%) |
| the other five examples * | | -0.18% to +0.14% |

All three measurements put examples/json above its baseline (+0.17% to +0.31%). The first version
passed the arguments in fixed x0-x2 register variables, which made json +0.27% and moved
the other programs about as much as the final version. Freeing the registers and moving them
through the stack reduced json's regression only to +0.17-0.21%. The json example spends its time
in code that has no such checks, so the remainder is probably layout.

**Tried and dropped.** clang's `preserve_most` on the slow paths that hot code calls (`vu_grow_*`,
`vu_lalloc`, `vu_lfree`, `vu_sfree_`). It moved callee-saved spills out of callers (vet.push_child,
13 M calls in a vgolint run, went from four saved pairs to one), but the callees then save every
register on each call, fast paths included. Results: the compiler checking itself +1.26%, vgolint
+0.19%, vjq +0.33% (vtsc on gx2 -1.04%). The bounds above, measured earlier for vgolint: removing
every bounds check saves 10.3% and removing every overflow check 0.6%, so the checks' remaining cost
is the comparisons themselves.

Attack rounds:
1. 3650: a two-check accessor fails on its second index after 21 good calls. 3651: an outer
   index fails. 3652: a negative string index. 3653: an overflow in a two-operation function after
   ten prints and a value at the edge. Built as release, the whole targeted suite with output or
   panic expectations (1,205) behaved as in sanitizer builds. Found nothing.
2. 3654: negating Int.min. 3655: a [Bool] list (the bit list's check) read past its end. 3656: an
   index failure inside a task on another thread. 3657: Int.min / -1 after checked divisions that
   don't overflow. Found nothing. My own mistake was a `m % -1` line, which is an overflow in Vu and
   ended the test a line early. The same release run with the final compiler: 1,212 passed, 0 failed.
Every expected value was computed in Python. try.sh was clean on all eight (ASan/UBSan/LSan, C
audit). run_quick over jump/oob/overflow/bound/index/panic/range/task/thread/spawn passed 272/272.
The ELF form was checked with clang `-target aarch64-linux-gnu` (frameless accessor, a JUMP26
relocation to `vu_oob_j`). gcc on Linux ARM64 wasn't tried here (no cross compiler on this machine;
CI builds it). The whole targeted suite (tests/run_targeted.sh): 1,744 passed, 0 failed. The gate wasn't run on this branch.

## Round 12D: compiler analyses for runtime speed (branch vu-r12d)

**Probe fusion.** When the rest of a block looks up one key in one map two or more times (`k in m`,
`m[k]`, through field chains like `g.defs[name]`), the first lookup keeps the entry it found in a
local pointer and the later ones reuse it. A use inside a loop counts twice. The pointer is set back
after any statement that may change the map or the key. The exceptions are `m[k] = v` and writes to
sibling fields, which leave the entry in place. A statement that changes them in some other way (a
call with the map as a `var` argument, `m.remove`, `m.clear()`, a reassignment, `k += ...`) does its
own lookups plain. A loop that writes the key opens no entry, and a later statement can still open one.
Lambdas, cold paths moved out of line (`fn_vu_cold`) and `par` bodies start with no entries. Maps that
are sets are left out. `VU_PF=0` at compile time turns it off; `vu check` skips it (no C is kept). Debug and sanitizer
builds use it too, so try.sh's ASan/UBSan runs exercised it.

**View steal and view moves.** `let l = s.f + ""` lends `s.f` and copies it only when `s.f` is
written. When the write replaces the whole field (`s.f = "..."` from text, another variable or an
interpolation that doesn't read `s`), exactly one view lends it, and that view is the whole field, not a
slice, the view now takes the old buffer and the field starts empty. Nothing is copied. At the view's
last use, a view that owns its buffer is moved out rather than copied.

Instructions retired, release builds, the median of 5 alternated runs, before the round (vu-r12b) and
after it, with identical output (md5) in every run:

| program | before | after |
|---|---|---|
| vgolint -j 1 on x/tools (md5 dbb0d775) | 9.795 G | 9.726 G (-0.70%) |
| the compiler checking itself (`vuc check vuc.vu`) | 1.951 G | 1.942 G (-0.42%) |
| vtsc -p, a real project | 3.907 G | 3.894 G (-0.34%) |
| vlint --threads=1 (vtests, probes) | 2.109 G | 2.104 G (-0.22%) |
| vtsc, the narrowing test | 0.3602 G | 0.3594 G (-0.21%) |
| vjq group_by on a big file | 0.5325 G | 0.5311 G (-0.25%) |
| vlint --type-aware | 4.311 G | 4.313 G (+0.06%) |
| vjq --run-tests jq.test | 0.9621 G | 0.9623 G (+0.03%) |
| vtsc, generated modules (gx2), 9 runs | 3.977 G | 3.978 G (+0.00%) |
| the six examples, examples/json and vjq on numbers | | -0.07% to +0.04% |

vtsc on gx2 isn't steady: in 9 runs of each build, the counts spread from 3.90 G to 4.05 G. One
5-run median put it at +0.45%. The 9-run medians are base 3.977 G, probe fusion alone 4.009 G and
the final build 3.978 G, each inside that spread. Measured one step at a time: probe fusion gave
vgolint -0.52% and vtsc -p -0.77%. The steal and view moves gave the compiler checking itself -0.41%
(vgolint -0.03%, because the label it lends there is usually empty).

**Tried and dropped.** Fusing `m.get(k, d)` with `k in m`: few such pairs in the workloads.
Sharing a lookup between index chains (`a[i].f` then `a[i].g`): the bounds checks are most of the
cost, and the chains differ. Stack buffers for short string arguments: at most about 0.2% in any
workload. The remaining copies of lent lists and string views happen because a callee's write path
overlaps the view, for example `ssa.ex` writing `.f_pk.[].f_t`. Telling those apart needs write
paths that know the index, so they stay copies.

Attack rounds:
1. 3750: lookups of one key with the map rehashed, cleared, swapped, replaced whole and changed
   through a `var` call between them, the key changed by `+=` and through `&`, a loop that removes and
   re-adds the key, sibling fields written, Str keys with the hash cache, a list value pushed to while
   other keys go in, and a closure reading the entry. 3751: the entry removed through a `var` call
   before the same key is read again must panic with "key not found". Found one bug, by building the
   workloads in release: a cold path moved out of line (`fn_vu_cold`) used the entry pointer of the
   function it came from (undeclared in C). The pf state is now saved and emptied around cold paths
   and lambdas, and reset per function.
2. 3752: views whose place is replaced whole. The cases were two views of one place, the place set
   from the view itself, a loop, a sibling write first, a local, a list element, a write in one branch
   only, and the view pushed into a list. 3753: stolen views as map keys with the hash cache, swapped back and forth,
   pushed each pass of a loop, returned from one branch, read in the interpolation that replaces their
   place. Both passed. Then run_quick over view/soft/lend/steal/take/move/copy/str_ found a real bug in
   an existing test, 836_str_slice_view: the steal also matched a slice view (its path is the field's
   path without the `@`), so the slice got the whole old string ("hellozz" for "ellzz"). The steal now
   needs the view's path to be the whole field's (`@` + path). 3754 covers it: a slice of a field then the
   field replaced, views of two fields, a whole view next to a slice, a concatenation from the old
   value. After the fix the quick set passed 226/226.
Every expected value was computed in Python. try.sh was clean on all five (ASan/UBSan/LSan, C audit).
The whole targeted suite (tests/run_targeted.sh): 1,749 passed, 0 failed. The gate wasn't run on this branch.

## Round 12E: attacking probe fusion, the jumps to the report and the view steal (branch vu-r12d)

**Probe fusion: a method call counts as a read only when it's the built-in.** pf_w took `m.keys()`,
`m.values()`, `m.len()`, `m.count()`, `k.find()` and the rest of a list of read-only method names as
reads of the map or the key, by name alone. But `x.f()` calls the program's own function `f` when no
built-in of that name exists for x's type, and passes `&x` when its first parameter is `var`
(method_call). The only built-ins on a map are `get` and `remove`, and an Int key has none. So
`fn count(var m: {Int: Int})`, which inserts 100 keys, called as `m.count()` between two lookups of
one key, left the entry pointer in place: the second `m[k]` read freed memory (ASan:
heap-use-after-free) or gave a wrong value (a quick build printed 103079215209 for 5). `k.find()` with
`fn find(var x: Int)` changed the key, and the next `m[k]` read the old key's value (22 for 32).
pf_ro_call now asks what method_call asks: a name on the list is a read only when it's a built-in for
the receiver's kind (`builtin_method`), or when no function of the program's own has that name
(`method_fn`). The key's kind is kept with each entry's names (pf_names). vgolint's C is
byte-for-byte the same as before the fix.

Attack rounds (tests 3800-3803; every expected value was computed in Python):
1. Probe fusion. These found nothing: a map changed through a struct passed by var and a method
   with `var self`, a closure and a nested function reading the entry, `m[j] = m[k]` and
   `m[j] += m[k]` inserting other keys (the value is computed before the insert, checked in the C),
   values of struct, Str and list kinds rebuilt from the entry 200 times while the map grows, a
   parallel map and an unordered loop reading the entry (their chunk functions declare entries of
   their own), and locals that shadow a key (an error in Vu). It found one bug: functions of the
   program's own named like read-only built-ins (above). 3800 covers `count`, `find`, `keys` with
   `values`, and `lines` on a field chain. The old compiler printed `70 90194313261 101 | 10 22 | ...`.
2. Probe fusion again, across value kinds: Bool, Byte, `Int?`, enum, map, Float values and Bool keys,
   seven maps each grown by 300 inserts while the entry is kept (3801). Jumps to the report: release
   builds compared with `VU_CDEFS=VU_NO_JUMP=1`, `--debug`, `VU_SPLIT=always` and `--profile` builds
   of 15 programs: list and string indexes, a string slice, overflow, `%` and `/` by -1 at Int.min,
   negation, a [Bool] list, a failure in a task on another thread, at depth 100,000 and in deep
   recursion, in a function with a 16-element list and a long interpolation, through a closure
   (3803), in a `par for` chunk, an unordered loop and a parallel map on the pool, and in parallel
   recursion's second call. Every build gave the same message, line and exit code (101). A `--lib`
   library's exported `throws` functions returned the same errors with and without the jumps, called
   from a C program and from 8 C threads (whose thread-locals take the `_vu_tlvs_` fallback). The
   binary branches to `vu_oob_j` (objdump). Found nothing. The view steal: a view of a view, a steal in
   each pass of a loop and a `while` with `break`, `continue` after the steal, the stolen buffer
   assigned to another struct's field, a view moved to an own parameter and a map key in later loop
   passes, steals in a function with a `var` struct (3802). All matched Python, ASan/LSan clean.
   Found nothing.
3. A check of a sibling analysis with a similar name list (spare_uses: a loop body's let reusing the
   last pass's buffer, with `parts.find(&b)` and `xs.count(&b)` calling the program's own functions
   that keep their `own` argument). It found nothing.
My own mistake: 3803 first expected index 6, but "hello"[5] is already out of bounds.

Not covered here: gcc on Linux ARM64 (no cross compiler on this machine). A stack overflow's report
drops what was printed before it when stdout is a pipe (the signal handler can't flush stdout safely).
That happens in every build, not only with the jumps, so it's left as it is. try.sh was clean on
3800-3803 (ASan/UBSan/LSan, C audit). run_quick over _pf/map/probe/steal/view/lend/soft/jump/oob/
overflow/in_ passed 339/339. The whole targeted suite (tests/run_targeted.sh): 1,753 passed, 0
failed. The gate wasn't run on this branch.
## Round 12A: compile speed (branch vu-r12a)

The goal was a faster `vu build` with nothing changed in the programs built: fewer instructions in the
compiler's own work (checking, emitting C, the split build's bookkeeping) and in the C compiler.
Profiled with `sample` on the compiler building vtsc, vlint, golint and itself.

**Where emitting C went** (the C emitted is identical byte for byte before and after every change):
- **The struct-of-arrays pass** (c4b_soa.vu) copied the whole program (`copy_node` of every function)
  to rewrite it, and recorded every expression's type for its analysis. It now rewrites the program's
  nodes in place (moving statements and kids, `soa_expr_own`), the type record (`ety_put`, c3_expr.vu)
  keeps only types that name a candidate list (`[P]` found by a bracket scan over the candidates, not
  a substring search per candidate) or a generic, and the analysis stops as soon as no candidate is
  left (`soa_all_bad`, checked before the loops, per function and before choosing). vtsc, the one
  big program where the rewrite applies, still builds twice as before (the first pass is discarded).
- **Write paths** (`wp_prepare`) work on interned path ids (`WpIn`: each prefix of a dotted path
  interned once, parents as ids) instead of strings cut and compared in every round; the same rounds,
  the same cut at 6 parts and the same 256-path give-up, checked by dumping `g.wp` for vtsc, vlint,
  golint and vuc before and after.
- **The runtime's templates** (lists, maps, boxes) were Vu interpolations rebuilt for every
  instantiation; `tools/gen_runtime.vu` now writes them as plain text filled by `rt_fill` (one pass,
  only an exact `@@NAME@@` replaced).
- **fj_split** (recursion split into forked halves) copied each level's statements; it moves them.

**Where a split build's own work went** (`vu build` and `vu run` of a big program, before any C is
compiled):
- **SHA-256** (each part's C is hashed for its cache key) took a third of it. On a target with the
  ARMv8 SHA2 instructions (`__ARM_FEATURE_SHA2`: every Apple CPU) the block function uses them
  (`vsha256hq_u32`, rt/crypto.c); elsewhere the portable code is unchanged. Checked against Python's
  hashlib on every length 0..300 and 2700 random lengths with random split `add`s, both versions, and
  by tests/run_crypto.sh (602 passed).
- **split_link** scanned every part's whole text a second time to rename the calls of the small
  functions copied into it (`sp_rename`). `sp_refs`, which already scans each function once, now
  records the offset of each call it sees, and a part's text is spliced from those (`sp_renamed`): a
  function's text starts and ends outside any string or comment, so scanning it alone finds what
  scanning the part found. (A first version kept the renamed set as an `[Int]` of stamps: the list
  was kept narrow and the part loop versioned for it, 11,000 more lines of the compiler's own C. A
  `[Bool]` reset after each part doesn't.) The parts are identical: compared file by file for the five
  big programs and the examples, release and debug, and with `VU_SPLIT=always` for all 1,737
  targeted tests.

**Measured** (instructions retired, M1 Max shared with another agent, medians of 5 alternated runs;
both compilers built by build.sh; `CC=true`; "emit" is `--emit-c` of the release C, "split" a
`vu build` with a fresh cache, so its parts' bookkeeping and hashing are counted):

| | main | vu-r12a |
|---|---|---|
| check vuc.vu | 1.760 G | 1.758 G (-0.1%) |
| emit vuc.vu (release / debug) | 4.972 / 1.979 G | 4.335 G (-12.8%) / 1.980 G |
| split build vuc.vu (release / debug) | 7.870 / 3.371 G | 5.522 G (-29.8%) / 2.746 G (-18.6%) |
| check golint | 2.351 G | 2.350 G |
| emit golint (release / debug) | 6.990 / 2.715 G | 6.347 G (-9.2%) / 2.718 G |
| split build golint (release / debug) | 10.534 / 4.644 G | 7.856 G (-25.4%) / 3.810 G (-18.0%) |
| check vlint | 7.260 G | 7.258 G |
| emit vlint (release / debug) | 18.639 / 8.318 G | 15.909 G (-14.6%) / 8.289 G (-0.3%) |
| split build vlint (release / debug) | 26.989 / 13.663 G | 19.391 G (-28.2%) / 11.230 G (-17.8%) |
| check vtsc | 4.130 G | 4.132 G |
| emit vtsc (release / debug) | 24.153 / 4.710 G | 15.118 G (-37.4%) / 4.718 G |
| split build vtsc (release / debug) | 28.508 / 7.555 G | 16.870 G (-40.8%) / 6.256 G (-17.2%) |
| nbody (check / emit / build) | 0.020 / 0.042 / 0.043 G | 0.020 / 0.041 / 0.042 G |

The C compiler's part is unchanged for every program but those using SHA-256 (the same C, so the
same clang work): the compiler's own source changed, so building the compiler got cheaper with it:
bootstrapping from the seed (`cc -O2 vuc_seed.c`, cc1 instructions) 481.4 → 437.7 G (-9.1%); a cold
release split build of vuc.vu's C 1,019 → 970 G summed over its parts, the biggest part 76.8 → 52.8 G
(measured at the fourth commit; the later two changed only the runtime's SHA and split_link).

The programs built: the emitted C is identical for every targeted test, module test, memo and net
test, the examples and the big programs, except the SHA-256 block function where a program uses it.
vgolint -j 1 on x/tools 9.818 → 9.802 G (md5 dbb0d775 every run); the six examples' C is identical.

Tried and dropped (measured): not versioning hoisted loops that call user functions cut golint's C by
7.9% but cost vgolint 0.66% (with a 150-node callee limit: 2.75% less C, +0.12%); -O2 for release
parts is 18% cheaper for clang but changes the code; compiling small cross-part functions once out of
line would have saved only about 3% of the lines; in debug parts, `-g` is 28% of clang's time and the
`#line` directives 4%, but both are what debugging needs.

**Attack rounds.**
1. After each change, the emitted C (release and debug) compared with the previous compiler's for
   vuc.vu, golint, vlint, vtsc and the examples, then for every targeted, module, memo and net test;
   `--checks` output for the big programs; `g.wp` dumps; `vu new` templates. Found nothing (the
   comparison script's first version flagged reject tests, which write no C: my mistake, fixed).
2. 3602 (sha256 on every length 0..300, chained, with UTF-8, plus HMAC and PBKDF2), 3603 (struct lists
   in the shapes the type record drops or keeps: a map of `[P]`, `[[P]]`, a struct field, `[P]?`, a
   closure over `P`, a second struct `PP`), 3604 (three lists rewritten per field at once, named P, PP
   and PPx), 3605 (write paths 8 structs deep through var parameters calling each other), 3606 (a
   function writing more than 256 field paths), 3607 (fork-join splits inside if/else branches and a
   loop of calls): outputs computed in Python, the C identical to main's compiler, try.sh clean
   (ASan/UBSan/LSan, C audit). Found nothing.
3. The split parts compared with the previous compiler's with `VU_SPLIT=always` for all 1,737
   targeted tests, and for the big programs release and debug: identical.

The whole targeted suite (tests/run_targeted.sh): 1,742 passed, 0 failed. tests/run_crypto.sh: 602
passed. The gate wasn't run on this branch.

## Round 12C: C compile time (branch vu-r12c)

The goal was less work for the C compiler on a cold `vu build` / `vu build --release`, with no
program made slower. Measured by running clang's cc1 directly (Apple clang starts it as a child
process, so timing the driver counts almost nothing), on every part of a split build.

**Where clang's time went.** About 3-5% front end, 56% optimizer, 40% code generation, and a fixed
79 M instructions per part (an empty part with the precompiled header). Inlining remarks
(`-Rpass=inline`, `-Rpass-missed=inline`) showed a set of runtime functions that clang never or
almost never inlines (allocation refills and slow paths, `vu_str_concat`, `vu_str_grow`, SipHash,
the fork-join and parallel helpers, `vu_nsort`, the list `grow`/`reserve` templates, the Str-key
map templates' `mset`/`mindex`/free functions, list and Str-key map drops), yet every part of a
split build compiled and optimized its own static copy of each one it used.

**The change.** Those functions are now declared `VU_ONCE` (rt/runtime.c): in a one-file build
`static`, exactly as before; in a split build a hidden extern function whose body is inside
`#ifndef VU_PART`, so only part 0 compiles it and the other parts call it. The compiler does the same
for what it emits itself (`once_fn`, `drop_once` in c5_build.vu): the drops of lists with owned
elements and of Str-key maps, `vu_freenode_` and `vu_freeitems_`. The Int-key map `mset` stays
`static inline`: compiling it once cut golint's clang work by 4.5% more but cost vgolint 0.3%.

**Measured** (cc1 instructions retired summed over the parts of a cold split build, the biggest part
in parentheses; M1 Max shared with another agent):

| | vu-r12a | vu-r12c |
|---|---|---|
| golint --release | 846.4 G (40.7) | 762.5 G (35.4), -9.9% |
| vuc.vu --release | 967.3 G (54.1) | 910.1 G (53.0), -5.9% |
| vtsc --release | 1,056.1 G (79.6) | 949.6 G (68.1), -10.1% |
| vlint --release | 2,025.0 G (78.9) | 1,784.7 G (67.8), -11.9% |
| golint debug | 152.9 G | 132.9 G, -13.1% |

Part 0 grows (golint release 12.6 → 30.6 G; debug 4.5 → 6.6 G), but it compiles in parallel with
the others and stays below the biggest part. One-file builds (the examples, small programs) compile
the same functions as before: the machine code of all eight examples is identical (otool). The
programs: vgolint -j 1 on x/tools 9.499 → 9.478 G and 9.517 → 9.500 G in two series (medians of 5,
alternated; md5 dbb0d775 every run).

Tried and dropped (measured on golint, release): `-O2` for parts (-11.6% clang, +2% vgolint);
copying fewer small functions into parts (`VU_SPLIT_COPY_LINES` 30: -9.7% clang, +3.1% vgolint; 50:
-6%, +2.9%); 24,000-line parts (-3%, but each rebuild recompiles a bigger part); not versioning loops
(-7.3% clang, +0.5% vgolint, and worse for numeric code); C99 `inline` (available_externally) for
`mset` (-1%, +0.4%); merging the parallel-map stage loops (no saving); `-mllvm
-extra-vectorizer-passes=false` (-1.6%, vgolint unchanged, but it changes the vectorized code of
programs: not taken without measuring every benchmark); stripping `#line`, unwind tables, the
outliner and stack checks (each under 1%). The parallel-map wrappers are about 20% of golint's clang
work (`VU_PARMAP=off`), but they are what makes its loops parallel.

**Attack rounds.**
1. 3700 (lists of owned elements: drops, grow, reserve, nested lists), 3701 (Str-key and Int-key
   maps: insert, remove, regrow, drop, nested), 3702 (the runtime's once functions: concat, UTF-8,
   sort, SipHash, defer, parallel loops, fork-join), 3703 (an overflow panic raised from a part other
   than part 0): outputs computed in Python, try.sh clean (ASan/UBSan/LSan, C audit with the gate's
   warnings), and the same output with `VU_SPLIT=always VU_SPLIT_LINES=40 --release` (dozens of
   parts) as with `VU_SPLIT=off`. Found nothing (one expected value I typed wrong, 9900 for 4950: my
   mistake).
2. tests/run_split.sh on a copy: 1,218 programs give the same output split and whole, 22 passed, 0
   failed. Found nothing.

The whole targeted suite (tests/run_targeted.sh): 1,746 passed, 0 failed. The gate wasn't run on
this branch.

## Round 13A: allocation cost (branch vu-r13a)

The goal was to find what share of real programs' work goes to allocating, freeing, drops, Str
copies and similar bookkeeping, then cut the biggest part automatically, keeping output and
behavior the same.

**Where the time goes.** Below are the self samples (xctrace Time Profiler, release builds, several
runs each) for each workload. "Runtime alloc/free" means the runtime's own free lists and carving
(`vu_salloc`, `vu_sfree_`, `vu_lalloc*`, `vu_lfree_in`, `vu_lgrow`). "C malloc/free" means libmalloc.
"Drops" means the `drop_*` functions, with their inclusive share in parentheses.

| workload | C malloc/free | runtime alloc/free | drops | Str copy | memmove |
|---|---|---|---|---|---|
| vgolint -j 1 (x/tools) | 3.1% | 4.3% | 1.2% (1.7%) | 2.0% | 6.2% |
| vuc check vuc.vu | 2.7% | 8.5% | 5.8% (8.8%) | 5.2% | 6.3% |
| vuc build vuc.vu --emit-c | 2.1% | 7.2% | 5.6% (6.4%) | 4.1% | 9.0% |
| vtsc | 2.5% | 2.9% | 1.6% (2.5%) | 0.7% | 1.8% |
| vlint (1 thread) | 3.4% | 2.1% | 1.5% | 0.8% | 2.8% |
| vjq --run-tests | 1.5% | 5.7% | 1.1% | 2.3% | 3.8% |

About half of vgolint's memmove is list growth (realloc and copy on grow). The kernel takes 8.4% of
vgolint, 6.4% of vtsc and 47.5% of vlint, which reads many small files. Other workloads:

- `vjq -c .` allocates almost nothing (5.7% memmove).
- The json example spends 4.3% in the runtime allocator.
- binarytrees already uses regions.

Allocator calls in vgolint -j 1 (counted with an instrumented runtime):

| call | count |
|---|---|
| `vu_salloc` | 3.16 M |
| `vu_sfree_` | 2.66 M |
| `vu_lalloc` (out of line) | 3.45 M |
| malloc above 1 KB | 113 K |
| `vu_lgrow` (small) | 1.71 M |
| `vu_lgrow` (realloc, mostly 4-16 KB) | 86 K |
| `vu_str_dup` | 2.32 M |
| `vu_str_grow` | 0.55 M |

At the measured cycles per call, the allocator itself costs about 5-6% of vgolint's 9.8 G
instructions. No single path dominates, so faster free lists would gain little.

The compiler has the biggest share. `vuc check` makes:

- 1.89 M `vu_str_dup` calls, 1.57 M of them for 16 bytes or less: token text, `n.name = t.v`, node
  copies, and the code strings `gen` and `coerce` build.
- About 2.7 M `vu_salloc` and 2.7 M `vu_sfree_` calls.

One cost is easy to remove. When the work is done, `compile_source` frees the whole AST, the
checker's maps and the generated code one by one. Skipping those frees with a C patch saved 2.4%.
`main` already skips its last frees in release builds (`VU_EXIT_DROP`), but `compile_source` is a
function called from `main`, so its frees ran.

**Change 1: functions that run once, at the end of the process, skip their last frees, as `main`
does.** `onecall_prepare` (c5_build.vu) finds the functions that run at most once per process and
only at its end. To qualify, a function must:

- be plain (not generic, not extern, not a method or operator);
- be referenced exactly once in the program (no function values, no `x.f()` calls under the same
  name);
- be reached from `main` only through straight-line code: no loop, comprehension, lambda, spawn,
  select, or parallel `if` may lie between them;
- be followed by only light work up to the end of the process (`oc_stmt`, `oc_light_but`). Light
  work means built-ins, lets, prints, and a `return` or `exit` with nothing heavy in it. It excludes
  loops, closures, tasks, and calls of the program's own functions or methods. A branch that ends
  in `exit` or `return` counts as light even when heavy code follows the `if`. The rule applies
  transitively: a once function's own once callee must be followed only by light work in that
  function. And the statement holding the call must not call another candidate.

Such a function's drops at its end and at its `return`s are wrapped in `VU_EXIT_DROP`, just like
`main`'s. Release builds therefore leave those values to process exit. Sanitizer and `--malloc`
builds keep the frees, so LSan still sees every leak. Lambdas generated inside such a function don't
inherit the flag.

Because of the tail rule, a `setup()` called once before a server loop or a long computation never
qualifies, so its data can't stay for the life of the process. (The first version of this change
didn't have the rule; the coordinator asked for it.)

The rule rules out vuc's `compile_source` in `vu build`, which runs the C compiler afterwards. For
`vu check`, the compiler's own source now ends the process at the end of `compile_source` (`fin`):
it writes the report and exits there, before the syntax tree and tables are freed. That moved the
check path's existing `exit(0)` from `main` into `compile_source`.

**Change 2: Str fields move at their last use.** `let e = r.err`, `x.f = r.name` and passing
`r.name` to an `own` parameter used to copy the Str. Now the field is moved (`VU_MV`) when all of
these hold:

- it is the struct local's last use;
- it is not in a loop the local lives outside of;
- the struct isn't borrowed or frozen.

A statement that names the struct several times still moves, if each mention is a different field
path that isn't a prefix of another (`fp_ok`, c4_stmt.vu). An example is `f(r.a, r.b)`. A field
mentioned twice is copied, and so is a field whose struct is used whole in the same statement.
Closures and spawns in the statement turn the move off.

**Measured.** Instructions retired, median of 5 alternated runs, release builds, on an M1 Max shared
with another agent. Output md5 was identical for every workload and every run.

| workload | before | after | |
|---|---|---|---|
| vuc check vuc.vu | 1.9471 G | 1.8771 G | -3.59% |
| vuc build vuc.vu --emit-c | 2.3369 G | 2.3083 G | -1.22% |
| vtsc | 3.9005 G | 3.8904 G | -0.26% |
| vlint --type-aware | 4.3665 G | 4.3601 G | -0.15% |

Every other workload moved by 0.04% or less: vgolint (-0.02%), vlint, all four vjq runs,
binarytrees, nbody, fannkuch, nsieve, mandelbrot, spectralnorm, render and json. vlint (+0.25%) and
json (+0.12%) came out above that in the 5-run series, but came in at -0.02% and +0.06% when
measured again with 7 runs. vlint's C differs only in field moves and in `VU_EXIT_DROP`s at the end
of one function.

vuc emit gains less than it did with the first version of change 1 (-2.89%): `compile_source`'s
data is now freed before the C compiler runs. Peak RSS didn't change, within run-to-run noise (vuc
emit 654 MB in both).

**Tried and dropped:**

- Inlining `drop_Str`'s fast path at every call site: no instruction saving, and a 28% bigger binary.
- A branch-aware version of change 1 that would also cover `load_program`. It was worth about 0.7%,
  but it needs a path analysis.
- Free lists above 1 KB: too few calls to matter.
- Short-string optimization: measured worth up to the 5% Str-copy share, but it changes the layout
  of every Str. It is not a change for this round.

**Attack rounds.**

1. tests/targeted/3850_onecall_drops covers once functions in a chain, early returns, nested once
   calls, and a once function returning a Str. It also covers functions that must not qualify:
   called in a loop, called twice, recursive, used through a closure, used as a value, called in a
   comprehension or condition, called from a loop's function, and a function sharing its name with
   a method called as `x.f()`.

   I also added a run_cli check that builds the test with `--emit-c` and lists the functions whose
   C contains `VU_EXIT_DROP`. It must be exactly the once functions and `vu_main`.

   With the tail rule, the test gained these cases:
   - a `setup()` followed by a loop in main: not marked;
   - a once function followed by a call of another function: not marked;
   - a once function inside a branch that ends in `exit(0)`, with a heavy loop after the `if`: marked;
   - its own callee, followed by a loop: not marked;
   - its last callee, in its `return`: marked.

   The earlier phase functions, which are followed by other calls in main, are no longer marked.
   The expected list is now `fn_last_inner fn_last_phase vu_main`.

   Findings: the check's first version wrongly listed `fn_rec_depth`, because it counted the
   runtime's `#define` lines as part of the last function. That was a bug in my check, not in the
   compiler.

2. tests/targeted/3851_field_moves covers moves in a branch, after a loop, into `own` parameters,
   through a method call, with several fields in one call, and on a failing call. It also covers
   cases that must copy: inside a loop, a struct frozen by a view, captured by a closure, the same
   field twice, and the struct used whole in the same statement. The C was read for each case.

   Findings: passing a Str field to an `own` parameter still copied it. The argument code took the
   `vu_str_copy` path before the move check. Fixed in c3b_calls.vu.

3. Both tests pass try.sh (ASan, UBSan, LSan, and the C audit). `tests/run_quick.sh` passed for:
   - exit_drop, drop, region, onecall, throw, main_, fail_, early_ret: 52 programs;
   - move, view, lend, soft, field, own_, borrow, str_, last_use, frozen: 310 programs.

   This round found nothing.

4. After the tail rule:
   - `tests/run_quick.sh` passed 57 programs for exit_drop, drop, region, onecall, throw, main_,
     fail_, early_ret, check, 3850 and 3851;
   - run_cli passed 73, and failed only on `build --static`, which also fails on macOS without this
     change;
   - run_tools.py (vu test, vu lsp) passed 31;
   - `vu check` still exits 0 on a good program and 1 with the error on a bad one;
   - tests/run_memory.sh passed 9 with 0 failures.

The whole targeted suite (tests/run_targeted.sh) passed 1,748 programs with 0 failures, and
tests/run_memory.sh passed 9 with 0 failures, both before the tail rule. The gate wasn't run on this
branch.

Risk: a marked function's last locals stay allocated until process exit, the same as `main`'s. The
tail rule means only light work can run in that time. That work is built-in calls, which can still
allocate: a large `fs.read` after the call would add to peak memory.
## Round 13B: list growth (branch vu-r13b)

Round 13A put memmove at 6.2% of vgolint's time samples (about half of it list growth), 6.3% of
`vuc check` and 9.0% of the compiler emitting its own C. Those are time samples; this round measured
where the copies come from, and what they cost in instructions.

**Where the copies come from.** Counted with an interposed `memcpy`/`memmove`/`realloc`
(DYLD_INSERT_LIBRARIES, callers symbolized from a `-g` build's dSYM) and a runtime patched to count
`vu_lgrow`'s copies by call site (vgolint -j 1 on x/tools, release, unsplit):

- 5.97 M calls of `memcpy`/`memmove` from the program, 874 MB. Of the bytes, 408 MB are the C
  library's `realloc` moving lists past 1 KB (82,600 reallocs, 4.9 KB on average: below 64 KB macOS's
  allocator moves every realloc to another size class; from 64 KB up it mostly grows in place,
  measured with a C loop), 104 MB small lists' grows (`vu_lgrow`'s copy, 913,000 calls), 81 MB
  `vu_str_dup`, the rest small: 1.1 M Str map keys of 8 bytes on average copied into a map's arena
  (`vu_akey`), 1.2 M list slices copied (`var part = xs[a..b]`, 13 bytes on average).
- 1.79 M list grows that copy (by push site: the AST's ten columns in `ast.node`, `ssa.op`'s seven,
  `for x in g.pk[pi].imps[fi]: imps.push(x)`, `for o, _ in fx.vals: vs.push(o)`, ...).
- In instructions this is small: about 1.4% of vgolint's (some 15 instructions a call plus the bytes
  at 16-32 a instruction); the time share is bigger because the big copies miss the cache. The
  compiler checking itself: 1.31 M calls, 229 MB, mostly Str copies of 100-300 bytes (`vu_str_dup`,
  `vu_str_cat`, `vu_join`), 348,000 list grows.

**Change 1: presize.** A loop whose every pass pushes to a list now makes the list's room before it
starts: `for x in xs`, `for i, x in xs`, `for k, v in m` (the map's live count: removed entries skip
the body), `for i in a..b` and `a..=b`, and so comprehensions without an `if`. Each push must be a
statement of the body itself (not under an `if` or in an inner loop), the body has no `break`,
`continue`, `return`, `?`, `fail`, closure, nested function, `spawn` or `select`, and nothing else in
the body or the loop's header names the list's variable (not even a declaration or an argument of the
same name). A list pushed k times a pass gets k times the passes. Several lists pushed in one body
each get theirs (`ssa`-style columns, and struct-of-arrays columns). `VU_PRESIZE` (rt/runtime.c)
doubles the list's capacity, or a first buffer's (`VU_CAP0`), until the elements fit: the same
capacity the pushes would have reached, so the list ends with the same buffer size, made in one
allocation with no copies on the way, and peak memory doesn't change. A loop stopped early by a panic
is the exception: its list then holds room it never used; lists that would pass `VU_PRESIZE_MAX` (64
MB) are left to their pushes, so a loop of 2^40 passes that panics at its sixth still panics with the
index message and doesn't run out of memory first. `[Int]` lists kept narrow get `VU_NPRESIZE`, at
their width, and only below `VU_NL_MIN` (past it the pushes look at the values to narrow the list).
Range loops already fused (`for i in a..b: xs.push(e)` of plain values) and copy loops keep their own
reservation. Lists kept as bits, in a `Shared` value, or reached through an index aren't presized.

vgolint's copying grows 1.79 M -> 1.25 M (bytes 625 -> 501 MB), the compiler checking itself 348,000
-> 181,000. What's left in vgolint is builders that push one element per call into columns (`ast.node`,
`ssa.op`, `nb`), where no loop knows the count.

**Change 2: small copies inline.** `vu_move_small` copies up to 16 bytes with loads before stores (so
it is a memmove too) for the fused copy loops (`for i in a..b: out.push(src[i])`, vjq's literals:
47,000 of 1 byte and 117,000 of 22 in its tests), and `vu_akey` copies keys up to 32 bytes with
`vu_copy_mid`. Tried and left out: list slices copied with `vu_copy_mid` (`vu_sub`): vgolint +0.3%
(the bigger body changed how clang compiled its callers).

After both, vgolint's calls of `memcpy`/`memmove` are 4.32 M (from 5.97 M), 744 MB (from 874), realloc
copies 347 MB (from 408), and memmove's share of its time samples 5.06% (from 5.83%; xctrace, 5 runs
each, about 4,800 samples).

**Measured** (instructions retired, medians of 7 alternated runs against the branch's start, macOS
arm64 shared with another agent's gate; every output the same by md5):

| program | before | after |
|---|---|---|
| vgolint -j 1 (x/tools) | 9.642 G | 9.545 G (-1.01%) |
| vjq -c . (22 MB) | 2.110 G | 2.092 G (-0.88%) |
| vjq's tests | 0.948 G | 0.944 G (-0.38%) |
| vjq `[..|numbers]|add` | 2.677 G | 2.669 G (-0.32%) |
| vlint --type-aware, 1 thread | 4.376 G | 4.363 G (-0.28%) |
| vlint, 1 thread | 2.092 G | 2.087 G (-0.23%) |
| the compiler checking itself | 1.935 G | 1.931 G (-0.17%) |
| the compiler emitting its C | 2.415 G | 2.413 G (-0.07%) |
| vtsc | 3.862 G | 3.865 G (+0.09%; its runs spread ±0.5%) |
| vjq group_by, paths; json; the seven examples | | within ±0.05% |

Peak memory (maximum RSS) the same within run-to-run spread (vgolint 409 MB both; vtsc 270-291 MB in
both builds).

**Attack rounds.**
1. 3900 (element, range, `..=` and map loops with removed entries, comprehensions with and without
   `if`, several lists and fields, a list pushed twice a pass, a var parameter, a generic function,
   nested lists, every length 0-40 around the doublings), 3901 (2^40 passes pushing two lists,
   panicking at the sixth: the index panic, 47 MB peak as before), 3902 (shapes presize must leave
   alone: `for var` elements pushed, a push reading its own list, two lists reading each other, pushes
   under `if`, after `continue`, before `break`, an inner `while` with `break`, `?` failing part way,
   the struct replaced in the body, a closure), 3903 (lists built in tasks and sent to main, and in a
   par loop's passes; also under ThreadSanitizer), 3904 (narrow lists carried past VU_NL_MIN, widening
   values after room was made narrow, nested loops). Expected values from Python, the same output as
   the branch's starting compiler, try.sh clean (ASan/UBSan/LSan, C audit). Found nothing. While
   writing them I found the first version left out a list whose loop header named a field of the same
   name (`for x in g.pk[pi].imps[fi]: imps.push(x)`: the check for other uses counted field names);
   now a field's name doesn't count. My own test mistakes (a deadlocking channel size, syntax) aren't
   counted.
2. 3905 (elements of every kind: optionals, owned closures, maps, enums with payloads, sets, tuples,
   lists of lists, a plain struct split into struct-of-arrays columns, each column presized), 3906
   (lists reached through `for var`, `match var`, `if var`, a recursive tree's kids, a var parameter
   from recursion), 3907 (fused copies of every length to 40 from a Str, between lists and from a list
   into itself; Str map keys of every length to 300); 3900, 3904, 3905 and 3907 also built split into
   40-line parts (`VU_SPLIT=always`), the same output. Found nothing.

tests/run_quick.sh over the targeted tests about pushes, growth, narrow lists, struct-of-arrays,
comprehensions, fused and copy loops, maps and keys: 165 and 190 passed, 0 failed.

The whole targeted suite (tests/run_targeted.sh): 1,771 passed, 0 failed. tests/run_memory.sh: 9
passed, but it reads resident memory from /proc, so on this Mac it passes without measuring; Linux
(glibc's allocator) wasn't checked. The gate wasn't run on this branch.

## Round 13E: file-system cost (branch vu-r13e)

The goal was to make programs that read many files faster through the runtime and the standard
library, automatically. Round 13A had measured vlint spending 47.5% of its time in the kernel.

**Where the time goes.** Syscalls were counted and timed per call with an interposer
(`DYLD_INSERT_LIBRARIES`, wall time in each libc call; `sample` and `xctrace` can't see the kernel
here, and dtruss needs root). Times are on this M1 Max, warm caches, shared with another agent.

| workload | files | calls a file | the kernel's share |
|---|---|---|---|
| vlint, 1 thread, 74 JS packages (`-c {}` `--disable-nested-config`) | 38,328 files, 5,860 folders | open, fstat, read, read (0), close | 1.0 s of 3.6 s: open 0.67-0.75 s (17-19 us each), opendir 0.07-0.11 s, getdirentries 0.035 s, read 0.075 s, fstat 0.028 s, close 0.015 s |
| vlint, all threads, the same | the same | the same | 3.2-3.5 s of system time in 0.92 s: open 3.0 s of it (78 us each, contending) |
| vknip, a generated 60-package monorepo | 18,790 opens | open, fstat, reads, close (its own C) | 1.8-2.7 s of system time in 0.57 s: open 1.54 s (82 us each) |
| vgolint -j 1 (x/tools) | 2,327 opens, 686 folders | the same as vlint | 0.12-0.24 s of about 1 s |

What a call costs here (microbenchmarks, 20,000 to 1,000,000 calls): open and close of `/dev/null`
7.4 us, of a source file 11-17 us, a failed open 0.7-1.3 us, stat 0.8-2 us, fstat 0.36 us, a read at
the end of a file 0.36 us, getppid 0.11 us. So nearly all the cost is in the successful opens, and
every successful open pays at least 7.4 us, whatever the path, the flags (`O_NOFOLLOW`,
`O_NONBLOCK`, `O_EVTONLY`) or whether it's relative to an open folder (`openat`: no gain). Opens on
several threads contend: 4 threads 3.6 us of wall time an open, 8 threads 9.7 us. Nothing in the
runtime can make an open cheaper; it can make fewer calls.

**Change 1: fs.read makes 4 calls a file on macOS, not 5.** The buffer fstat sizes gets a byte to
spare, and a read that stops short at exactly fstat's size is the end, as the read returning 0 after
it would have said (a regular file's read stops short only at its end). A file that grew since fstat
fills the spare byte and is read on as before; one that shrank reads short of the size and goes on to
the read that returns 0. `dir.read` does the same, and reads straight into a buffer of fstat's size
instead of 64 KB pieces appended to a growing string. Linux keeps the last read: its pseudo-files'
sizes say little, and a call there costs a tenth of what it does on macOS.

**Change 2: eprint writes a line in one call.** stderr has no buffer, so the text and its newline were
two writes (1.1 us a line to /dev/null, 3.4 to a file); a line under 1 KB is now copied with its
newline into a buffer on the stack and written once (0.58 and 1.9 us). Longer lines are written as
before.

**Change 3: std/dir opens a path in one openat on macOS.** Without openat2, `dir` walked a path one
name at a time, opening each folder on the way: `d.read("a/b/c/d.txt")` was four opens. On macOS a
path of plain names (no empty, `.` or `..` name, none too long, trailing slashes dropped as the walk
drops them) is now opened with one `openat(O_NOFOLLOW_ANY)`, which refuses a symlink anywhere on the
path as the kernel resolves it, so nothing outside the folder is reachable, as before. The walk
opened each folder for reading, so a folder that can be searched but not listed stopped it (EACCES);
each folder on the way is checked first with a stat (0.8 us) against its permission bits, for the
class the process is in (owner, group, others; a supplementary group counts as unsure). A creating
open (`save`) opens its folder that way and the last name in it as the walk does. Any other path,
and any failure, goes to the walk, which does what it always did and gives its error.
`VU_DIR_WALK=1` turns this off, as it turns openat2 off on Linux. (`faccessat` would ask the kernel,
ACLs too, but cost 6 us, as much as the opens saved.)

**Measured** (median of 7 alternated runs, [min-max], the same stdout by md5 in every run):

| workload | before | after |
|---|---|---|
| dir.read of 20,000 files 5 folders deep (wall) | 1.020 s [1.02-1.05] | 0.400 s [0.40-0.41] (-61%) |
| the same, instructions | 12.70 G | 4.70 G (-63%) |
| 5,000 `dir.save`s and `dir.read`s 6 folders deep (one run each, wall) | 0.92 s, 60,026 opens | 0.47 s, 15,025 opens |
| fs.read of 38,053 files (wall) | 0.670 s [0.66-0.69] | 0.650 s [0.65-0.67] (-3.0%) |
| the same, instructions | 8.066 G | 7.936 G (-1.6%) |
| vlint, 1 thread, 38,328 files (wall) | 3.420 s [3.39-3.66] | 3.380 s [3.37-3.90] (-1.2%) |
| the same, system time / instructions | 0.92 s / 37.83 G | 0.90 s / 37.69 G (-0.4%) |
| vlint, all threads (wall; instructions) | 0.95 s; 38.27 G | 0.95 s; 38.13 G (-0.4%) |
| vknip on the generated monorepo (wall; instructions) | 0.57 s; 11.84 G | 0.57 s; 11.77 G (-0.6%) |
| vgolint -j 1 (x/tools; instructions) | 9.258 G | 9.254 G (-0.0%) |
| the compiler checking itself (5 runs, both built the same way) | 1.8665 G | 1.8682 G (noise) |

The examples' C differs from before only in `vu_fs_read` and `vu_eprint`. vlint and vgolint read
their files with fs.read and list folders with their own C (readdir, d_type), and vknip reads with
its own C, so the runtime's changes reach them only through fs.read.

**Tried and dropped:**

- Listing folders with getattrlistbulk instead of readdir: 22-31 us a folder against 18.
- Dropping fstat (reading into a growing buffer): the size is what lets a read into a buffer of the
  right size end the file; without it the read returning 0 is needed again, and a copy.
- A cap on concurrent opens, as vlint and vknip spend most of their system time in contending opens:
  on 10 threads that read 38,053 files with 46 us of work each, a condition variable capping opens
  at 1, 2 or 4 took 0.95-2.4 s against 0.85 s uncapped (system time 1.5-2.1 s against 2.9-3.2), and a
  spin with sched_yield raised system time (3.3-5.8 s). The CPU it saves isn't worth the wall time.
- mmap for large files: a Vu Str owns malloc'd memory, and the copy read makes is 75 ms of 227 MB
  in vlint's 3.4 s.
- `openat` relative to an open folder for fs.read: no gain (19.1 against 18.9 us a file).

**Attack rounds.**

1. Targeted tests 4000 (fs.read of a FIFO with a writer, symlinks to a file and to a folder, a file
   rewritten shorter, longer, empty, 1 and 4,096 bytes, /dev/null), 4001 (dir paths several folders
   deep: doubled slashes, `.`, trailing slashes, a missing or non-folder name midway, a name too
   long, 0 to 70,001 bytes, save and mkdir deep; also run with `VU_DIR_WALK=1`, the same) and 4002
   (eprint of 0, 5, 1,023, 1,024, 4,096 and 100,000 bytes, a newline and a zero byte inside, between
   prints, read back from a run of the program). Expected values from Python; try.sh clean
   (ASan/UBSan/LSan, C audit). The existing fs and dir tests (3202 among them: sizes 0 to 200,001)
   pass. Found nothing in the runtime; the first dir version was slower than the walk, as
   `O_NOFOLLOW | O_NOFOLLOW_ANY` together is EINVAL on macOS and every path fell back (found by
   counting openat calls, not by a test: the results were right).
2. Differential, old against new and fast against `VU_DIR_WALK=1`: 37 paths times 4 operations
   (symlinks to inside, outside and absolute targets, `..`, a FIFO, a `--x` and a `000` folder, an
   unreadable file, names of 300 bytes, sizes 0 to 1,000,001), the same output; 150 random trees of
   40 entries (folders, files, symlinks, FIFOs; folder modes 000, 100, 300, 311, 351, 355, 511, 711,
   755; unreadable files) with their paths varied (`//`, `./`, `/.`, trailing `/`, `/..`, a missing
   name), read, list, info, link_info and real on 10,491 paths, and 120 more with save, save to a
   new name and mkdir on 8,366: no difference. Paths of 1,000 to 2,100 bytes around PATH_MAX (the
   fast way leaves those over 1,023 to the walk): the same. Found nothing.
3. Races: a folder on the path and its parent swapped for symlinks to a folder outside, as fast as
   Python can, during 100,000 reads: errors and the right file, never the outside file (fast way and
   walk both). A file appended to and truncated during 8,000 fs.reads (release and sanitizer builds):
   every read a whole run of lines, as before. `fs.read("/dev/stdin")` from a file (fstat's size; the
   offset shared, so short of it after `os.read_stdin(3)`), a pipe and /dev/null: the same as before.
   Found nothing.

tests/run_quick.sh over fs, dir, eprint and read tests: 95 passed, 0 failed. tests/run_cli.sh: 73
passed, 1 failed (`build --static`, which macOS can't link, as before). tests/run_mcp.sh (the MCP
filesystem server on std/dir, plain and sanitizer builds, three seeds of 300 rounds against the
reference Node server, its reference installed by the script with npm): 986 answers the same in
each of the six runs. The whole targeted suite (tests/run_targeted.sh): 1,776 passed, 0 failed. The
gate wasn't run on this branch.

Not checked: Linux. Its fs.read path is unchanged (`#if defined(__APPLE__)`), std/dir's fast way is
macOS only, and eprint's change is plain stdio. Group-readable folders of another owner through a
supplementary group, ACLs that deny listing a folder its mode bits allow, and sandbox profiles: the
fast way decides from mode bits alone, so a folder whose ACL denies listing but allows search would
now be passed through on macOS (as openat2 does on Linux) where the walk stopped with EACCES.
## Round 13D: checker speed (branch vu-r13d)

The goal was to make `vu check`, the front end of `vu build`, and the editor's check on every edit
faster, keeping every diagnostic (message, line, order) and the emitted C byte for byte the same.

**Where the time went.** The profile used `/usr/bin/sample` on a build that runs the check over and over
(xctrace couldn't record: another session held the kernel's counters). Self time of `vuc check vuc.vu`
and `vuc check vlint.vu` was spread thin. These were the largest parts:

- the lexer, 7-8%;
- `count_names` (which names each statement mentions, walked again for every enclosing block), 3.5-4.5%;
- module-name resolution, about 4.5% on vuc.vu (a plain file, where every name stands for itself);
- `parse_binary` and `parse_postfix`, whose lookahead copied tokens;
- `tkind`, the type caches and `lookup`, 2-3% each;
- `presize` with nine walks for leaving statements, 1.4%;
- `str_dup` and memmove, spread over many callers.

`vu check --index`, the check the language server runs on every edit, did much more work than
`vu check`. It wasn't lean: it ran every optimization analysis and generated the full C, which made it
2.6-3.1 times the work of a plain check.

**Changes.** None of them is visible from outside, apart from the index entries described in the last item.

- **Parser lookahead.** Lookahead reads tokens in place (`pk`, `pv`) instead of copying them, and binary
  and comparison operators are recognized without copying the token.
- **Lexer.**
  - A line is moved out of the list instead of copied.
  - `rstrip` runs only when a line ends in white space.
  - Tabs are found without slicing.
  - White space and comment tokens are never sliced.
- **Searching and checking without copies.**
  - `find_sub` uses memmem.
  - Default arguments are filled without copying the callee's parameters.
  - `load_program` reports through the file's own context instead of copying it.
  - Each file's lines are kept once instead of twice.
- **`"""` strings expanded in place.** Only lines that contain `"""` are examined, and the text between
  them is copied in one piece.
- **Named arguments.** When no function has a default value, only functions called with named arguments
  are walked. The parser counts both.
- **Self-recursion.** Self-recursion is found from the tokens of a function's body. This applies to lean
  builds with memoization off (vu check, debug builds); everything else is unchanged.
  `VU_SF_CHECK=1` panics if the token classification ever disagrees with the tree walk it replaces.
  It was run over every test program and the big programs without a panic.
- **Module resolution.**
  - A single map of live scopes replaces the stack search.
  - In a plain file, a type name with no module part is returned as it is.
- **Small fixes.**
  - `str_fold` and `drop_leftmost` copy only what they use.
  - Loop versioning skips its scan when no copy can be made.
  - `presize` finds leaving statements in one walk.
- **`vu check --index` runs lean, like `vu check`.** The index and its diagnostics come from the front end.
  - The diagnostics are identical for every test program.
  - The index entries for variables are now the front end's view of the file. They used to include
    variables declared in the optimizer's own copies of loops:
    - parallel-reduction copies (`parred__LO27`, ...);
    - unordered-loop copies;
    - tiled copies;
    - versioned copies, listed again.

    The language server offered those names in completion.
  - The map-copy loop rewrite (`for k, v in m: d[k] = v`) is skipped under `--index`. The index therefore
    lists its `k` and `v`, which it missed whenever no parallel copy happened to declare them.
  - `vuc.vu`'s `for var q in pending` loop variable is now listed too.

**Numbers.** Instructions retired, median of 5 alternated runs. The comparison is the branch's starting
compiler and the final one, both from build.sh.

| `vu check` | before | after |
|---|---|---|
| the compiler (vuc.vu) | 1.702 G | 1.517 G (-10.9%) |
| vgolint (golint/main.vu) | 2.227 G | 1.942 G (-12.8%) |
| vlint (ts/vlint.vu) | 6.929 G | 5.948 G (-14.2%) |
| vtsc (ts/vtsc.vu) | 3.959 G | 3.379 G (-14.7%) |
| examples/nbody.vu | 0.0196 G | 0.0191 G (-2.7%) |

| `vu check --json --index` (the language server) | before | after |
|---|---|---|
| the compiler | 4.485 G | 1.594 G (-64.5%) |
| vgolint | 6.197 G | 1.982 G (-68.0%) |
| vlint | 15.867 G | 6.106 G (-61.5%) |
| vtsc | 9.223 G | 3.465 G (-62.4%) |

Wall time is in the same direction: vuc check vuc.vu took 0.19 s before and 0.16 s after, and vlint.vu
0.77 s before and 0.65 s after (single runs on a shared machine).

**Checking that nothing changed.** Each step was compared with a snapshot made by the starting compiler.
The snapshot covers every program in tests/targeted, tests/selfhost, tests/modules, tests/memo,
tests/net and examples, and holds for each:

- `vu check` output and exit status;
- `vu check --json`;
- the release C (`--emit-c`).

For the four big programs, it also holds `vu check --checks` and the debug C. Every step matched
byte for byte. The only differences were the new tests, which the starting snapshot doesn't have.

`--index` was compared separately over the same programs:

- The diagnostics and exit statuses match.
- In 1,296 files, the index matches.
- In 380 files, it differs only by repeated entries.
- The rest differ only by the compiler-made names described above, and by the map-copy and
  `for var` variables the old index missed.
- In 14 tiled programs, the order changed: the tile copies used to be checked first.

**Attack rounds.**
1. `"""` strings:
   - 3950 (several in one file, `"""` in a comment, a string and a Byte before them, text lines that hold
     `"""` but not at their start, blank lines, a raw one, an empty one, one with more after its closing
     line);
   - 3951 (the line numbers of an error after `"""` strings);
   - 400 generated programs with `"""` strings in random places and indentations, which gave the same
     check output and C as the starting compiler.

   Found nothing. While I was writing the lexer change, the snapshot caught one of my own mistakes (a tab
   test that read -1 as "before the indent"). It never reached a commit.
2. Named arguments and defaults:
   - 3952 (named arguments with no default anywhere: out of order, mixed with positional ones, in a nested
     function, a lambda, an impl, struct construction, and a local shadowing a function);
   - 3953 (the first bad named call in the file is still the one reported);
   - 3954 (a program whose only defaults are a nested function's).

   Self-recursion:
   - 3955 (functions that call themselves only inside an interpolation, through a nested lambda, or under
     another name's text, each with a 512-byte stack list).

   Str chains:
   - 3956 (Str `+` chains with interpolations at each end and in the middle, `s = s + ...` that appends and
     that doesn't, and chains inside calls).

   Module scopes:
   - tests/modules/67_res_scopes (locals that shadow a module's own functions in nested blocks, loops, a
     lambda's parameter, a match arm and a while body, with each use after the block naming the function
     again).

   Found nothing.
3. The language server: two new checks in tests/run_tools.py.
   - Hover on a map-copy loop's `k` and `v`.
   - Completion inside a function with a parallel-reduction loop offers its variables and no name
     containing `__`.

   The starting compiler fails the second: it offered 13 `parred__` names. The branch passes both.

tests/run_tools.py: 33 passed, 0 failed. VU_SF_CHECK=1 over every test program: no panic.

The whole targeted suite (tests/run_targeted.sh): 1,780 passed, 0 failed.

tests/run_selfhost.sh:
- the fixed point, the compiler with its loops on threads, the seed alone and 121 of the 122 edge cases pass;
- two checks fail here as before this round:
  - "vuc_seed.c is stale": the script builds without build.sh's VU_MEMO=off;
  - r22_13_chain_20000: Apple clang 21 crashes on it, with the starting compiler too.

The gate wasn't run on this branch.

**Risks.**
- The self-recursion shortcut trusts a token scan. It is used only in lean builds with memoization off,
  where the result only decides whether a function frees itself, and `VU_SF_CHECK` can verify it.
- The named-argument shortcut relies on the parser's counts of default values.
- The `--index` change alters the index's variable entries, as described above; nothing else reads them.
- Instruction counts move by about 1% with how a binary was linked. The numbers above compare two
  build.sh builds.

## Round 13F: short strings (branch vu-r13f)

The goal was to make short strings cheap automatically. Rounds 13A and 13B had measured Str copying
at 5.2% of `vuc check compiler/vuc.vu`, 4.1% of the compiler emitting its C, 2.0% of vgolint and
2.3% of vjq. The compiler makes 1.89 M Str copies, mostly of 16 bytes or less.

**How Str is used.** A Str is `{data, len, cap}`. cap > 0 means an owned buffer of cap bytes, cap 0
static text, and a negative cap a view (or a string built on the stack) that is never freed.
Buffers of up to 256 bytes already come from per-thread free lists by size class, carved from
slabs. So the "per-thread small-block pool" option exists already. `.data` is read directly in
about 210 places in the runtime, the list and map templates, about 110 emitter sites, the FFI glue
(SPEC documents `s->data, s->len` for C), and exported functions. Things that keep a pointer into a
string's bytes beyond one expression: views (slices, chars, split pieces, lent copies), list
builders that take over a Str's buffer, spare buffers, and loops that keep `s.data` in a register.

**Counts.** Measured with instrumented builds of the compiler's C and vgolint's C. To count `.data`
reads, every `X.data` and `X->data` was rewritten into an lvalue that bumps a counter when X is a
`vu_str`, chosen with `_Generic`. The counts are dynamic, before any hoisting.

| | copies | of at most 8 bytes | at most 15 | at most 22 | `.data` reads |
|---|---|---|---|---|---|
| vuc check vuc.vu | 1.69 M | 1.23 M | 1.37 M | 1.42 M | 47.9 M |
| vgolint -j 1 (x/tools) | 1.85 M | 0.96 M | 1.24 M | 1.38 M | 77.8 M |

The hottest reads in vuc check are `vu_str_eq_lit` (14.1 M), byte indexing (10.5 M), `vu_str_eq`
(2.3 M) and appends (2.3 M). In a microbenchmark (one thread, release), a short copy and its free
cost 58 instructions.

**The options.**

- (a) Small-string optimization. To keep `.len` a plain load, the inline bytes can only go in
  `data`, which holds 8 bytes. 15 bytes would need the fields reordered, which breaks positional
  initializers and the documented FFI layout. Every `.data` read becomes a load, a compare and a
  select. The savings are about 94 M instructions in vuc check (5.5%) and 80 M in vgolint (0.8%).
  The read cost is up to 48 M x 2.5 = 120 M in vuc check and 195 M in vgolint, less where the C
  compiler hoists it. That nets to about break-even for vuc check and a loss for vgolint. It would
  also mean changing about 400 C sites and the FFI ABI, and a view of an inline string would dangle
  whenever its header moved: when a list grows, on `VU_MV`, or when the string moves into a list,
  map or task. Not done.
- (c) Copy-on-write. Copies become a count bump and reads don't change. But the count needs an
  8-byte prefix in the buffer, which moves strings of 9 to 16 bytes into the 32-byte class. Every
  in-place append needs a uniqueness check, counts must be atomic with threads, and every path that
  treats a Str buffer as a plain block must learn the prefix: free, grow's realloc, `vu_nl` taking a
  Str's buffer, spare buffers, `take_str`, `vu_lib_out` and FFI's `vu_str_from`. The gross gain is
  at most about 4.5% of vuc check and 0.9% of vgolint, before those costs. Not done.
- (b) Make the existing pool's short path shorter. Done.

**Change: short copies take a 16-byte fast path.** `vu_str_dup` (behind `s + ""` and every copy the
compiler inserts) now has an inline fast path for copies of 1 to 16 bytes from a buffer whose cap is
at least 16. It takes a buffer from the 16-byte free list (`vu_spop16`) and copies all 16 bytes with
one 16-byte load and store. It skips the size-class chain and the length branches of
`vu_copy_small`. The bytes past the length are the source buffer's own (its cap says so), so the
copy never reads outside it. Everything else, including views, static text, buffers under 16 bytes
and lengths over 16, goes through the general copy, now out of line (`vu_str_dup_g`). `vu_str_piece`
(`s[a..b]` kept as its own string) gets the same path when `a + 16 <= cap`. `--malloc` and
sanitizer builds, whose buffers are their exact size, never take it. `--san-pool` builds take it,
with the buffer unpoisoned as before.

In vuc check, the fast path covers 1.20 M of its 1.36 M copies of 1-16 bytes (0.10 M are views,
0.06 M come from buffers under 16 bytes) and 0.51 M of its 0.79 M kept slices. In the
microbenchmark a copy and its free went from 58 to 51 instructions.

**Measured.** Instructions retired, median of 5 alternated runs (7 or 9 where stated), on an M1 Max
shared with another agent. Output md5 was identical everywhere.

The installed compiler (built by build.sh: one thread, no default memoization):

| workload | before | after | |
|---|---|---|---|
| vuc check vuc.vu | 1.7099 G | 1.6798 G | -1.76% (another series: -1.85%) |
| vuc build vuc.vu, emit C only (`CC=true`) | 4.5842 G | 4.5184 G | -1.44% |

Release builds of each workload (`vu build`, as rounds 13A and 13B measured; this vuc has the
multi-threaded runtime):

| workload | change |
|---|---|
| vuc check vuc.vu | -0.65%, -0.57% (7 runs), -0.60% (9 runs), -0.42% |
| vuc --debug --emit-c | -0.44%, -0.34% |
| vtsc | -0.17%, -0.21% |
| vlint 1 thread | -0.08% / +0.01% / -0.14% (7 runs) |
| vlint --type-aware, 1 thread | +0.05%, +0.35% (7), +0.30% (11), -0.03% (9), +0.17%; its runs spread 0.6% |
| vgolint -j 1 | -0.03%, +0.05%, -0.05% (7), +0.03% |
| vjq tests, `-c .`, numbers, group_by, paths | -0.07% to -0.44%; paths +0.16% then -0.02% (7) and -0.06% |
| binarytrees, nbody, fannkuch, nsieve, mandelbrot, spectralnorm, json, render | within ±0.13%; nsieve +0.21% once, then +0.05% (7) and -0.03% |

vlint --type-aware makes only 9 K fast-path copies but 333 K over 16 bytes. Each of those pays a few
instructions more for the out-of-line call, at most about 0.08% of its 4.37 G. Its +0.30% series and
its -0.03% series came from the same two binaries.

The same change gains less in the release build of vuc than in build.sh's. That build runs with
the multi-threaded runtime (thread-local pool lookups, `VU_SEVERAL`), which by itself costs it 8.9%
more instructions than the one-thread build: 1.8832 G against 1.7288 G with `VU_MEMO=off`, and
1.7446 G with `VU_PARMAP=off`.

The binary sizes: vuc 6.04 MB to 6.11 MB, vgolint 8.79 to 8.71 MB.

**Tried and dropped:**

- An inline class-0 fast path in `drop_Str` as well: vuc check -1.51% against -1.71% without it,
  and a 6% bigger binary (as round 13A found for its version).
- Leaving the general copy to the C compiler's inlining instead of out of line: vuc check -1.63%
  (build.sh build) and -0.84% to -1.13% (release build), a 2% bigger binary, and vtsc +0.38% in one
  series.

**Attack rounds.**

1. tests/targeted/4050_short_copy16 covers:
   - copies of owned strings of every length from 0 to 40, with the originals changed afterwards;
   - copies of a buffer shortened by reslicing, so stale bytes sit past its length, then appended to;
   - slices of a 20-byte string at every start with lengths 0, 1, 5, 15, 16 and 17, across the
     `a + 16 <= cap` boundary;
   - zero bytes, and 2-, 3- and 4-byte characters placed across byte 16;
   - copies kept as struct fields and as map keys that are looked up with rebuilt keys;
   - copies made on a task's thread and sent back.

   Expected values come from a Python model. The test passed try.sh (ASan and UBSan, the same
   output, C audit clean), a `--san-pool` build (the fast path under ASan's poisoning) and a TSan
   build. Found nothing.

2. tests/targeted/4051_short_copy_sources covers copies of strings from every kind of source:
   - reserved 100-byte buffers holding short text, `upper` and `lower`, `take_str`;
   - JSON strings (one of exactly 16 bytes, one of 17), split pieces and characters (views), map
     values, and `sorted`;
   - par loop threads making and dropping short copies;
   - 24,000 short copies made on the pool's threads, freed on the main thread (past its free list's
     limit) and made again, three times.

   Same checks as round 1, TSan with the suite's suppressions. Found nothing.

   tests/targeted/4052_short_slice_oob checks that a short slice kept as a copy still checks its
   bounds first: it stops with the same message. Found nothing.

3. Suites:
   - `tests/run_quick.sh` over str, view, slice, map, key, json, copy, piece, dup, utf, chars and
     split: 429 passed, 0 failed.
   - tests/run_ffi.py: 28 passed and 28 failed with the old compiler and with the new one, the same
     tests. They fail because macOS's ASan can't detect leaks. With `detect_leaks=0`: 53 passed and
     3 failed (09_par, 37_header_par, 46_par_braces_in_strings) with both compilers.
   - tests/run_json.sh: 38 passed and 71 failed with both (the same leak-detection failures). With
     `detect_leaks=0`: 109 passed, 0 failed.
   - tests/run_tools.py: 31 passed.
   - run_net.py needs Linux's /proc, and run_h2.py and run_ws.py need Python modules this machine
     lacks, so none of them ran.

   Before the copy path, the hot-path sources were checked for any Str whose cap could be larger
   than its buffer, which would make the 16-byte read unsafe:
   - map keys in key arenas are views (cap -1);
   - strings built on the stack have cap -129;
   - `take_str`, `vu_str_from`, `vu_case`, spare buffers and `reslice` all keep cap equal to the
     buffer's size.

   Found nothing.

The whole targeted suite (tests/run_targeted.sh) passed 1,779 programs with 0 failures. The gate
wasn't run on this branch. Not checked: Linux and x86-64. The fast path is plain C and has no `#if`
for the platform, but it wasn't measured or run there.

## Round 14A: threaded runtime overhead (branch vu-r14a)

`vu build --release` turns on the automatic parallel loops (VU_PARMAP), and with them the
multi-threaded runtime. On sequential code that runtime cost something. The compiler checking itself
(`vuc check` on a frozen copy of vuc.vu, the split release build) ran 1.6957 G instructions. The
same build with `VU_PARMAP=off`, which uses the one-thread runtime, ran 1.5584 G: 8.8% fewer.

**Where it went.** I took the single-file build apart one switch at a time:

| part | instructions (vuc check) |
|---|---|
| automatic par loops (code and tries) | about +64 M |
| pool bookkeeping for several threads (VU_SEVERAL) | about +40 M (strings about 30 M, lists about 7 M, boxes none) |
| thread-local lookups (VU_FTL) | about +30 M |

Most of the par-loop cost came from pipelines that gave up. A pipeline runs chunk 0 timed. When the
rest wouldn't pay for the pool, it throws those calls away and the loop as written makes them again.
The checker's pipelines gave up 67,230 times on every check:
- 52 k at `fn_snapshot` (a scope's few variables through `st_code`)
- 8 k at `restore`
- 3.5 k at `merge`
- 2.1 k at `loop_check`

Every try also set up the chunks' lists and a catcher for a panic.

The bounded free lists themselves (VU_SKEEP, VU_LKEEP) weren't the cost. The cost was the extra
work around them: reloading the count, and going to `vu_srefill` for a carve.

**Changes.**
1. **Par sites remember failed tries.** Each automatic search, sum or pipeline now has a static
   `vu_rsite` (`parred__nch` emits `vu_red_nch_s(&site, a, b)`). It records the last try's time a
   pass and how many tries in a row gave up.
   - After two tries in a row that gave up, a site whose passes at that rate wouldn't reach
     VU_AP_WAKE / 2 runs the loop as written.
   - One call in 32 still tries, which keeps the rate current.
   - A try that used the pool starts the count again.
   - The result never depends on it: the loop as written is what runs whenever the chunks don't.
2. **A recursive site never skips.** A site entered again while one of its tries runs is marked
   recursive (`busy`/`rec`) and always tries. Its passes' cost depends on how deep the data under
   them goes. The first version of change 1 lacked this, and the attack rounds below found what it
   broke.
3. **Freeing strings and lists** (`vu_sfree_`, `vu_lfree`, `vu_lfree_in`) reads a free list's count
   once. With fast thread-locals, `drop_Str` looks up the pool once and passes it in
   (`vu_sfree_sp`).
4. **`vu_salloc` with several threads carves inline.** When there's no spare batch, nothing on the
   shared stack and room in the slab, it carves without calling `vu_srefill`.
5. **Fast thread-locals:** the slot is one `ldr x0, [x17, x16]`. The key is kept as a byte offset,
   which saves an add and an offset load at every lookup.

Tried and dropped: one thread-local for the string and list pools together (`vu_mpool`). vtsc got
0.4% slower and nothing else gained.

**Numbers.** Instructions retired, median of 5 alternated runs, base = the compiler at the start of
the round. Every output's md5 was the same.

| workload | base | after | change |
|---|---|---|---|
| vuc check (vuc.vu) | 1.6935 G | 1.6220 G | -4.22% |
| vuc build --debug --emit-c | 2.0216 G | 1.9471 G | -3.68% |
| vuc build --release --emit-c | 4.8412 G | 4.6815 G | -3.30% |
| vtsc | 3.8675 G | 3.8337 G | -0.87% |
| vlint, 1 thread | 2.0841 G | 2.0791 G | -0.24% |
| vlint, all threads | 2.1612 G | 2.1558 G | -0.25% |
| vlint --type-aware, 1 thread | 4.3630 G | 4.3647 G | +0.04% |
| vgolint -j1 (md5 dbb0d775) | 9.5510 G | 9.4047 G | -1.53% |
| vgolint -j10 | 10.8444 G | 10.7520 G | -0.85% |
| vjq tests | 0.9425 G | 0.9385 G | -0.43% |
| binarytrees 17 | 1.5265 G | 1.4955 G | -2.03% |
| json | 1.5392 G | 1.5353 G | -0.25% |
| nbody, fannkuch, nsieve, mandelbrot, spectralnorm, render | | | within ±0.02% |

The gap between the release build of vuc check and its one-thread build went from 8.8% to 4.25%
(1.5473 G one-thread, 1.6131 G release, measured in the same run). What's left, roughly:
- thread-local lookups: about 25-30 M
- string bookkeeping for several threads: about 12-17 M
- lists: about 5 M
- par-loop code, spread out as code size: about 18 M

**Parallel programs** (wall time, median of 9 alternated runs, base then after):

| workload | base | after |
|---|---|---|
| spectralnorm | 0.161 s | 0.157 s |
| mandelbrot | 0.425 s | 0.423 s |
| render | 0.220 s | 0.219 s |
| binarytrees | 0.186 s | 0.184 s |
| vgolint -j10 | 0.233 s | 0.232 s |
| vlint | 0.083 s | 0.084 s |
| vlint --type-aware | 1.601 s | 1.634 s |

CPU time was the same within 1.3%. For vlint --type-aware, 15 more runs in the other order gave
1.618 s after and 1.641 s base, so the difference is run order, not the change.

A tree walk with a fold pipeline (`x = (x * 3 + weight(k)) % M` over a node's children), trained on
20,000 small trees and then given one big tree (5^9 nodes):

| build | wall | user |
|---|---|---|
| base | 1.15 s | 1.94 s |
| change 1 alone | 1.6-2.0 s | the same as wall |
| with change 2 | 1.15 s | 1.94 s |

**Attack rounds.**
1. tests/targeted/4100–4104:
   - a pipeline that learns to skip and must still give the same result;
   - a panic in a skipped pipeline (same message: index 45 of 45);
   - searches and sums at learning sites;
   - sites shared by tasks on several threads;
   - strings freed across threads through the new free path.

   The expected values came from Python models. The tests passed try.sh (ASan, UBSan, LSan, C audit)
   and release runs. Found nothing.
2. Parallel wall times, programs written to defeat the hint. Found the tree walk above: the site
   learned "cheap" on small trees and skipped the big one. Fixed by change 2;
   tests/targeted/4105_rsite_tree_recursion checks the result.
3. TSan, 3 runs each, for 4100–4105:
   - all clean, same output;
   - 4101 panics with the expected message.

   Found nothing.

**Suites.**
- `tests/run_quick.sh` over 41, pipe, autopar, par_, find, red, parmap, pool, spawn, task, memo,
  shared, carve, free and thread: 336 passed, 0 failed.
- tests/run_lib.sh: 16 passed. This was on the first commit and wasn't rerun after changes 2 and 5.
- tests/run_mt.sh: 113 passed and 1 failed. The failure was 754_http_ssrf, which doesn't build here
  because clang on this Mac has no OpenSSL headers.

build.sh reached a fixed point at every commit.

**Risks.**
- Binaries are 3-4% larger (vuc 10.61 → 11.08 MB, vgolint 8.71 → 9.06 MB, vlint 25.05 → 25.97 MB).
  The likely cause is the inline carve at every allocation site.
- A non-recursive callee whose cost depends on its data (a loop over an argument's elements) can
  learn "cheap" on small data. Then one large call runs in order. Calls after it try again at one in
  32, and a try that uses the pool clears the hint.
- The gate wasn't run on this branch. Not checked: Linux and x86-64. The fast thread-local change
  is macOS arm64 asm, and the rest is plain C.

The whole targeted suite (tests/run_targeted.sh) passed 1,792 programs with 0 failures.
## Round 14C: the IndVarSimplify bug (branch vu-r14c)

Round 14B found vtsc, built as a split release build with `VU_NO_VERSIONING=1`, panicking with "index 2
out of bounds for a list of length 2" in `never_inter` (ts/chk.vu:6501), and traced it to Apple clang
21's IndVarSimplify. The question was whether our C has undefined behavior that the pass exploits, or
whether LLVM is wrong. **It's an LLVM bug**, and it is the same one round 8 hit in vuc's `stmts`.

**Reduction.** Rebuilding the one part and relinking (as 14B did) reproduced it. A hand-written copy of
`never_inter` with its callees stubbed out in another file reproduced it on the first try, and manual
delta took that down to 20 lines. At every step the oracle checked three things: Apple clang -O1 overruns
the loop; -O0 doesn't; and an -O0 build with `-fsanitize=undefined` (which includes `unreachable` and
`builtin`) runs clean and prints the right answer. The minimal reproducer:

```c
/* f.c */                                         /* main.c, built separately */
#include <stdint.h>                               #include <stdint.h>
#include <stdbool.h>                              #include <stdbool.h>
void ext(int64_t *len);                           #include <stdio.h>
__attribute__((noreturn)) void oob(int64_t i);    #include <stdlib.h>
bool f(void) {                                    void ext(int64_t *len) { *len = 2; }
    int64_t len;                                  void oob(int64_t i) { printf("index %lld out of bounds\n", (long long)i); exit(1); }
    ext(&len);                                    bool f(void);
    int64_t n = len;                              int main(void) { printf("%d\n", f()); return 0; }
    __builtin_assume(n >= 0);
    if (n < 2) return false;
    bool r = false;
    for (int64_t i = 0; i < n; i++) {
        if (r) break;
        if (i >= len) oob(i);
        ext(&len);
        r = len > 1000;
    }
    return r;
}
```

- **Apple clang 21** (clang-2100.4.1.1), `clang -O1 -c f.c && clang f.o main.c`, prints "index 2 out
  of bounds". So do -O2, -O3 and -Os, and so do `-fno-builtin`, `-fwrapv` and `-fno-strict-aliasing`.
- **Correct builds.** -O0 prints 0, and so does `-fsanitize=undefined` with no reports. Homebrew clang
  19.1.7 prints 0 at -O1 and -O2. (No gcc on this machine.)
- **The assumption isn't needed for the facts.** `n >= 0` is true, and `n >= 2` follows from the next
  line anyway. Rewritten as `if (n < 0) return false;` it prints 0, and so it does with the assumption
  left out. The facts are the same in all three; only the way LLVM learns them differs.
- **The pass.** IR dumps around IndVarSimplify (`-mllvm -print-before=indvars -print-after=indvars`)
  show it rewriting the latch's `icmp samesign uge i64 %i.next, %n` (the `i + 1 >= n` merged with
  `r` into a `select`) to `false`. In vtsc, where `n` isn't a constant there, it became `icmp uge i64
  1, %len`: the condition's value on the first iteration. None of 14B's `-mllvm` switches turn it off.
- **What it needs.** All three of these must hold; each variant was checked:
  - a loop bound the compiler knows is >= 0. That can come from an assumption, or from bits (`len & 1023`
    or a zero-extended value are bad too). A plain bound is fine.
  - a `break` at the top of the body, which joins the latch's test. A break at the end is fine, and so is
    a `return`.
  - a **signed** `i >= len` exit to a noreturn call, on a length the loop reloads. Unsigned
    `(uint64_t)i >= (uint64_t)len` is fine, and so is `i > len`. So is a check that returns instead of
    stopping, or one against `n`. An exit through inline asm and `__builtin_unreachable()` (our VU_JUMP)
    is bad too.
- **Upstream.** This matches LLVM issue 180870, "[IndVarSimplify][SCEV] IndVarSimplify incorrectly
  hoists loop exit condition due to signed wrap", and was looked up after the reduction. In
  `ScalarEvolution::getLoopInvariantExitCondDuringFirstIterations`, called from IndVarSimplify's
  `optimizeLoopExitWithUnknownExitCount`, a `samesign` compare was checked partly as signed and partly
  as unsigned. The compare gets `samesign` only when both sides are known >= 0, and the signed exit
  supplies the iteration bound that wraps. It was fixed upstream on 2026-02-13 (PR 181171, "[SCEV]
  Discard samesign when analyzing loop invariant exits", which drops the flag there). Whether a later
  Apple clang has the fix wasn't checked. This write-up is meant for a report to Apple (Feedback
  Assistant); nothing was filed.

**Round 8 had the same bug.** Round 8's commit e1a1bfdb said the seed panicked at -O1 on vuc's
`stmts`. That loop is `for i in 0..b.kids.len: let st = b.kids[i]; if div: ... break`, the same shape:
a vu_len bound (then assumed >= 0), a signed vu_atn check, and a break joining the latch. Its seed
(`git show e1a1bfdb^:compiler/vuc_seed.c`), built with Apple clang -O1, still panics rebuilding the
compiler ("index 2 out of bounds for a list of length 2" at vuc.vu:13460, the `let st = b.kids[i]`).
Each half of this round's fix, patched into that seed's C alone, makes the seed rebuild the compiler
byte for byte. The current source with round 8's forced-inline inserts put back doesn't reproduce it
(the code shape moved on), so this is the only direct check. Forcing the inserts inline again, a
measured win in round 8, should now be safe, but it wasn't retried here.

**The fix** removes two of the three ingredients from the C we emit. Either one alone fixes every case
found, but each misses a case the other covers:
- **vu_len's lower bound is -2^56 instead of 0** (rt/runtime.c). The C compiler still knows `|len| <=
  2^56`, so `i + j`, `i + 1` and `len - 1` still need no overflow check. It no longer learns that the
  bound is >= 0, so the latch compare doesn't get `samesign`. This covers loops up to a length whatever
  the index check is, including vu_str_at's signed check for an index not known >= 0.
- **vu_atn_ (lists) and vu_str_atn (strings) check unsigned**, like vu_at_, and so do swap's checks for
  an index known >= 0 (c3b_calls.vu). This covers bounds known >= 0 some other way, such as `m & 1023`,
  which vu_len doesn't touch.
- **vu_str_at stays signed**, `i < 0 || i >= s->len`. One unsigned comparison there cost vjq and json
  0.7% more instructions; `i < 0 || (uint64_t)i >= ...` cost json 1.7%. Its remaining exposure is a
  loop with a bit-derived bound, a top break, a string index not known >= 0, and a string the loop
  reassigns. No such program was found.

Variants measured: instructions retired, median of 5 or 7 alternated runs, against the base compiler
(f77532b3); every output md5 is unchanged.
- **All unsigned, vu_len unchanged.** vjq +0.7%, json +0.7%, the compiler checking itself +0.5..0.8%,
  vtsc and vlint +0.3..0.5%.
- **The same plus a `__builtin_unreachable()` hint that i >= 0.** No better.
- **Only lists unsigned.** Free, but it leaves the string cases (tests 4202, 4204).
- **vu_len's lower bound -1 instead of -2^56.** No difference.

Shipped (base -> new, median of 7):

| program | base | new | |
|---|---|---|---|
| vuc check vuc.vu | 1.7019 G | 1.7088 G | +0.41% (+0.16..0.24% in three other runs) |
| vtsc | 3.877 G | 3.864 G | -0.32% (noise: runs spread 1.3%) |
| vlint, 1 thread | 2.081 G | 2.083 G | +0.07% |
| vlint --type-aware, 1 thread | 4.368 G | 4.380 G | +0.27%, md5 7d55428c unchanged |
| vgolint | 9.514 G | 9.528 G | +0.14% (+0.07..0.17% in other runs), md5 dbb0d775 |
| vjq tests / group_by | 0.9460 / 0.5157 G | 0.9455 / 0.5155 G | -0.05% / -0.04% |
| json | 1.5198 G | 1.5167 G | -0.21% |
| render | 0.7100 G | 0.6908 G | -2.70% |
| binarytrees, n-body, fannkuch, nsieve, mandelbrot, spectral-norm | | | within ±0.05% |

The cost is vu_len's: the compiler checking itself and vgolint run about 0.2% and 0.1% more
instructions without the length's sign. I couldn't find a way around it: the variant with only the
unsigned checks was free, but it leaves test 4204 wrong. Per-function instruction counts of vuc's -O3
assembly with and without the lower bound move 0.16% in total, spread over about 1,100 functions
(inlining shifts), with no single hot spot.

Checked:
- **vtsc.** Built split, release, `VU_NO_VERSIONING=1`. With the base compiler it still panics on
  ts/vtests/predicates; with the new one it doesn't. Its output (md5 c78fdbb7) matches the normal
  builds, old and new.
- **Build and tests.** build.sh reaches a fixed point, and the seed builds with plain `cc -O1` (default
  bracket depth). `tests/run_targeted.sh`: 1788 passed, 0 failed.
- **Tests 4200-4204** (expectations from Python), all through tests/try.sh (ASan/UBSan clean, C audit
  clean). With the base compiler, 4200, 4201, 4202 and 4204 panic in a default or `--release` build;
  4201 panics under `--san` too. run_targeted builds with `--san`, so it catches only 4201 on the old
  compiler, but run_differential.sh runs every output test in a plain build and would catch all four.
  4203 (swap) is an attack test that passed before too.

Attack rounds:
1. **Vu shapes.** The vtsc shape, with `for i in 0..objs.len`, a break first and a reassignment of the
   list in the body (4200). Found the bug on the base compiler.
2. **A bound that isn't a length.** The bound `m & 1023` (4201): **found that vu_len's change alone
   doesn't cover it**, which led to the unsigned list checks.
3. **Strings.** A string with s.len, nn index (4202). Found that the strings' vu_str_atn needed the same
   change. Then an index the compiler doesn't mark >= 0 (with a print in the body, nn_names leaves `i` out), so vu_str_at (4204): covered by
   vu_len. swap (4203) and a string with a start that isn't a literal found nothing.
4. **Round 8's seed** (above): found nothing more. Both halves fix it.

Not done: Linux/gcc (no gcc here, and the bug is Apple clang's), the full gate.

## Round 14D: front end and emit speed (branch vu-r14d)

A second pass on the speed of `vu check` and of `vu build`, after Round 13D. The work is measured on
four programs: the compiler (a frozen copy of vuc.vu), golint/main.vu, ts/vlint.vu and ts/vtsc.vu.
Each number is instructions retired (`/usr/bin/time -l`), the median of 5 runs, with the old and new
compiler alternating. Both compilers were built by `build.sh`. The builds run with `CC=true` and
`VU_MEMO=off`, so they count the compiler's own work and not the C compiler's.

**Profile.** `xctrace` Time Profiler samples resolved to lines with `atos`. The profile of
`vuc check vuc.vu` was flat: no single function took more than 7%.
- the lexer: 6.5%
- `res_expr`: 3.6%
- string concatenation: 3.5%
- `count_names`: 3.3%
- `parse_postfix`: 2.4%
- token-kind tests: 2.2%
- the rest: map lookups for names

The emit half was flat too.
- `s_parmap` took about 20%, inclusive, and `versioned` 12–14%. Both are mostly copies the output needs.
- A dozen whole-program walks took 1–2% each: `len_literals`, `pure_walk`, `jz_lets`,
  `ph_calls`, `rl_calls_self`, `oc_refs`, `wp_walk`, `thr_walk`, `nn_walk`, `hc_count`,
  `unord_decls` and `has_loop`.
- A build without `--emit-c` takes the split-build path: `split_build`, `sp_refs`, `sha256` and
  the file writes. That path is about 20% of a cold build of a big program.

**Changes.**
1. **One lookup per name.**
   - Scopes now keep a single live map from name to slot, plus an undo list per scope. `pop_scope`
     and `take_scope` replay the undo list, restoring shadowed values and removing new ones.
   - `lookup` is a single map get. Before, it walked the scope stack.
   - Lambdas swap the live map along with their scopes. Comprehension variables go through
     `scope_set`.
2. **Binary operators by precedence climbing.** Before, the parser had one recursive level per
   precedence level for every operand. Now `bin_level` and `bin_climb` handle all levels in one loop.
   `parse_postfix` returns at once when the next token isn't an operator.
3. **The lexer.**
   - Keywords and common operators use static texts (`kw_text`, `op_text`), compared as views
     with no allocation.
   - Token kinds are integers while a token is made, and are named only when it is pushed.
   - The token list is reserved up front.
   - Interpolated strings copy each plain run at once. Before, they copied one byte at a time.
4. **Checker details.**
   - `static_type` does one cache lookup.
   - `fp_ok` checks pairs of paths with `path_under`, which builds no strings.
   - `count_names`, `fp_walk` and `pf_count` handle a leaf name inline. `fp_walk` gets only the
     names counted more than once.
   - `write_check` and `call_args` lend the write paths with `swap` and no longer copy them.
   - `soa_analyze` marks a candidate bad from a set of the element types it has seen.
5. **The split build.**
   - `sp_next` skips runs of bytes that can't start a reference, in a loop the C compiler
     vectorizes.
   - `sp_refs` and `c_refs` look names up by view.

Tried and dropped:
- Reordering `Node`'s fields: no change in instructions or cycles.
- A shortcut for `from_json`: every big program uses it.
- A fast path in `res` for plain names: too small to keep.
- `sha256`: it already uses the ARMv8 instructions.

`count_names` is still quadratic (2–3 times the node count). Making it linear would need ids that
change when a copied node's content changes, so it got only constant-factor work.

**Results** (instructions, base = main + Round 14A, median of 5):

| program | check | check --json --index | build --emit-c | build (split) |
|---|---|---|---|---|
| vuc.vu | 1.507 G → 1.430 G (−5.1%) | 1.548 G → 1.473 G (−4.9%) | 4.525 G → 4.339 G (−4.1%) | 5.823 G → 5.567 G (−4.4%) |
| golint | 1.915 G → 1.839 G (−4.0%) | 1.928 G → 1.851 G (−4.0%) | 6.544 G → 6.200 G (−5.3%) | 8.197 G → 7.790 G (−5.0%) |
| vlint | 5.865 G → 5.575 G (−4.9%) | 5.934 G → 5.657 G (−4.7%) | 16.58 G → 15.38 G (−7.2%) | 20.48 G → 18.95 G (−7.5%) |
| vtsc | 3.326 G → 3.158 G (−5.1%) | 3.357 G → 3.195 G (−4.8%) | 16.70 G → 15.03 G (−10.0%) | 18.55 G → 16.90 G (−8.9%) |

The first commit (changes 1–3 except integer token kinds, and part of 4) gave most of the check
saving: −4.6%, −3.8%, −4.4% and −4.7%. Integer token kinds alone gave 0–0.5% on check. Split builds
vary by ±2–3% from run to run (memory and the kernel); checks vary by ±0.2%.

**Verification.** The output had to stay the same byte for byte, compared with a snapshot taken
from the starting compiler. The snapshot covers every program in tests/targeted, selfhost, modules,
memo, net and examples, and the four big programs: 6,853 files in all. For each program it holds:
- the diagnostics of `check` and of `check --json`
- `--checks` for the big programs
- the release C (for the big programs with `VU_PARMAP=off`, plus the `.par.c`) and the debug C
- `check --json --index`

All of them were identical at each step. `build.sh` reached a fixed point.

**Attack rounds.**
- Round 1 wrote targeted tests 4250–4253. Each expected value was computed with Python.
  - 4250: every precedence level, hex, float and tuple-index tokens, `par` and `unordered` used as
    names, raw strings and characters.
  - 4251: text runs in interpolation, escapes, doubled braces, strings inside `{...}`, and
    multi-byte text.
  - 4252: names coming back when their scope ends, closures, and comprehension variables.
  - 4253: a block's name is unknown after the block.
  The compiler had no errors. Three of my own test mistakes are not counted: a `par` loop changing
  a shared variable, an escape Vu doesn't have, and zsh's `echo` turning `\n` into a newline in a
  header.
- The snapshot comparison was the other attack. It found nothing at any step.

**Suites.**
- `tests/run_targeted.sh`: 1796 passed, 0 failed.
- `tests/run_tools.py`: 33 passed, 0 failed.
- `tests/run_selfhost.sh`: 121 of 122 edge cases as expected. The two failures it reports come from
  the setup, not this round:
  - It reports the seed as stale. Its stage-1 build runs without `VU_MEMO=off`, which `build.sh`
    uses, so its C includes the memoization runtime. The same stage built with `VU_MEMO=off`
    matches `vuc_seed.c` byte for byte.
  - `r22_13_chain_20000.vu` fails because Apple clang 21 crashes ("Illegal instruction: 4") on the
    C for the chain. The starting compiler fails the same way, and the emitted C is unchanged
    (it's in the snapshot).
## Round 14E: known-non-negative indexes (branch vu-r14e)

The lead from 14C was that `nn_names` (the Int locals known >= 0) drops a range counter when the body
makes a call. **It doesn't, quite.** The print in test 4204 made the loop a search, a top `if ...:
break` with work after it, and parfind_wrap adds copies of such a loop run in chunks on threads. Those
copies use the same counter name and start at `parred__lo(LO, HI, C, NCH)` and at `ST`, which is set
from `PH[D]`. nn_names judges a name across the whole function, so `i` was dropped in the loop as
written too. The same goes for every sum cut into chunks (parred) and every search (parfind). Its
weight is small, though. Since 14C, `vu_atn_` and `vu_at_` are the same code (one unsigned
comparison), so nn decides only a string's check: `vu_str_atn` (one unsigned comparison) or
`vu_str_at` (`i < 0 || i >= len`, signed).

Index checks in the emitted C (base, from the release builds' C):

| program | vu_str_at | vu_str_atn | vu_at_ | vu_atn_ |
|---|---|---|---|---|
| vgolint | 657 | 525 | 16,324 | 2,562 |
| vlint | 1,750 | 549 | 24,533 | 6,160 |
| vtsc | 1,074 | 133 | 12,114 | 2,821 |
| vuc | 309 | 323 | 3,534 | 5,865 |
| vjq | 262 | 98 | 1,650 | 596 |

Checks left on every pass of a loop (`vu check --checks`, all loops, counted statically) are mostly
lookups by data: `g.pk[pi].t.k[n]` with n a node id read from another list. Only a range loop's
counter plus a constant can be checked once before the loop. In vgolint, 402 of the 5,302 index checks
left are on such indexes, and every one sampled was blocked the same way: the loop also used the list
(or the struct whose field it is) some other way. It passed the list to a function, sliced it, or read
another field of the struct (`resolve_file(p.t, &r, p.roots[fi])`, `out.push(s[start..i])`). Loop
versioning counted any use of the name as a possible resize.

### Changes

- **Lists resized only where they visibly can be** (c4_stmt.vu, `vmut`). For `stable_list`, a list,
  or the struct holding `p.xs`, now changes length only where the loop assigns it, passes it with `&`,
  or calls a method on it. That covers the name itself or a chain of fields of it (`xs = ...`,
  `&p.xs`, `p.xs.push(...)`, `p.drop()` with `var` self). Through an index only an element changes,
  and rows are still handled by `rowuse`. Every other use only reads: an argument (a call can't change
  what it isn't given with `&`; there are no globals; closures can't change what they capture), a
  slice, or another field. Moves can't hide a resize: the checker rejects moving a variable inside a
  loop unless it gets a new value first, and that assignment counts.
  **Strings keep the old rule** (any use other than `s[...]` and `s.len`). Their byte loops gained
  nothing from a hoisted copy, because the checks are cheap and the 16-byte scans skip most passes.
  json's `quote`, called for every string, ran **+0.75%** more instructions with two copies (variant
  v1 against v2s below).
- **nn_expr reads call arguments** (c3_expr.vu). A call's arguments are `arg` nodes, so `max(a, 0)`
  and `min(i, n)` were never judged >= 0, although the comment said they were. A local closure named
  `max` or `min` turns that off (`" shadow"`, test 4310). `parred__lo(LO, ...)` is now >= 0 when LO is,
  and so is a search's `PH[D]` when LO and HI are. A loop's counter stays known >= 0 when the loop
  also has chunk copies.
- **A counter up to its own string's length uses `vu_str_at`** (`nn_lens`). Making 4204's `i` known
  >= 0 sent json's `quote` from `vu_str_at` to `vu_str_atn`, and json ran **+0.6..0.7%** more
  instructions (v3). Since 14C, `vu_len` no longer tells the C compiler that a length is >= 0, so it
  can't drop the unsigned `(uint64_t)i >= (uint64_t)len` under the loop's own `i < s.len`. It can drop
  the signed pair. So for `for i in a..s.len` (no step, s a name, and every loop with that counter
  name running up to the same s), where the function never assigns s, passes it with `&` or calls a
  method on it, `s[i]` keeps `vu_str_at`. That is the shape 14C reasoned about: a bound read through
  `vu_len`, which isn't known >= 0, and a string the loop doesn't reload. Every other index known >= 0
  keeps `vu_str_atn`. Both are complete checks with the same message, so misjudging nn can cost only
  speed, never safety.

Counts (`vu check --checks`, the same sources, base -> new):

| program | index checks on every pass | all checks on every pass | loops with a hoisted copy |
|---|---|---|---|
| vuc | 1,359 -> 1,301 | 2,215 -> 2,159 | 545 -> 570 |
| vlint | 7,525 -> 7,401 | 11,313 -> 11,186 | 1,277 -> 1,329 |
| vgolint | 5,302 -> 5,026 | 6,992 -> 6,710 | 615 -> 691 |
| vtsc | 3,577 -> 3,497 | 5,652 -> 5,571 | 646 -> 679 |
| vjq | 772 -> 755 | 1,772 -> 1,755 | 179 -> 187 |
| json | 5 -> 5 | 32 -> 32 | 1 -> 1 |

String checks in the C, base -> new: vgolint `vu_str_at` 657 -> 691 and `vu_str_atn` 525 -> 493;
vlint 1,750 -> 1,858 and 549 -> 441; vtsc 1,074 -> 1,104 and 133 -> 103; vjq 262 -> 286 and 98 -> 74;
vuc 309 -> 308 and 323 -> 324; json unchanged (6, 0).

### Measured

Instructions retired, median of 7 alternated runs against the base (89db3c71). Every output md5 is
unchanged: vgolint dbb0d775, vlint --type-aware 7d55428c.

| program | base | new | |
|---|---|---|---|
| vuc check vuc.vu | 1.6392 G | 1.6376 G | -0.10% |
| vtsc | 3.8517 G | 3.8506 G | -0.03% (15 runs; the runs spread 1.3%, and earlier medians ranged -0.7..+0.4%) |
| vlint, 1 thread | 2.0838 G | 2.0813 G | -0.12% (15 runs) |
| vlint --type-aware, 1 thread | 4.4314 G | 4.4306 G | -0.02% |
| vgolint | 9.4456 G | 9.4159 G | -0.31% (-0.17..-0.25% in four earlier runs) |
| vjq tests | 0.9436 G | 0.9349 G | -0.92% (-0.48..-0.68% in three earlier runs) |
| vjq group_by | 0.5146 G | 0.5134 G | -0.24% |
| json | 1.5258 G | 1.5246 G | -0.08% (11 runs) |
| binarytrees, n-body, fannkuch, nsieve, mandelbrot, spectral-norm, render | | | within ±0.15% |

Variants (median of 5): v1 (lists and strings relaxed) gave json +0.52..0.75%. v2s (lists only) gave
json +0.06%, vjq -0.48%, vgolint -0.25%. v3 (v2s plus the nn fixes) put json back at +0.62..0.71%,
all from the one `vu_str_atn` in `quote`. v4 (v3 plus nn_lens) is what shipped. The threaded
programs' counts move about ±0.5% from run to run with the same binary, because the automatic par
loops decide by timing. Moves under that are noise.

**Code size, before the follow-up below.** Every loop newly versioned is generated twice. That makes vgolint's C 6% larger (30.0
-> 31.9 MB, mostly large rule functions in sc*.vu that loop over nodes) and its binary 3.4% larger
(9.05 -> 9.36 MB). vlint's binary is 0.3% larger, vtsc's 0.5%, vuc's 0.15%. No limit on that was
added: the body-size cap (`VMAX_NODES`) is the same one the loops versioned before already had.

### Follow-up: sparse versioning (round 14B's s40, tuned)

The newly versioned loops cost clang more than they saved at run time (vgolint's cold build +3.3%).
Round 14B's "s40" had been withdrawn only because it exposed the IndVarSimplify bug, which 14C fixed.
s40 skips a loop's hoisted copy when its body has over 60 nodes and fewer than one hoisted check per
40 nodes. It's back now, tuned to **over 120 nodes and fewer than one per 25** (`VSPARSE_MIN` and
`VSPARSE_PER` in `versioned`, c4_stmt.vu). A tried (vectorizable) copy isn't affected.

Clang's instructions (cc1, G) for a cold split release build (`VU_SPLIT=always`, through 14B's logging
clang wrapper), as the sum over parts with the largest part in parentheses. vuc.vu is the same source
for every compiler.

| build | golint | vuc.vu | vtsc | vlint |
|---|---|---|---|---|
| base (89db3c71) | 789.5 (33.1) | 952.9 (50.7) | 997.1 (86.3) | 1876.6 (85.2) |
| 14E without sparse versioning | 815.5 (33.9) | 953.7 (51.7) | 1004.6 (86.3) | 1886.6 (85.7) |
| s40 (60 nodes, 1 per 40) | 789.0 (33.3) | 926.8 (39.5) | 985.2 (81.5) | 1853.3 (81.7) |
| s25 (60, 1 per 25) | 774.4 (31.3) | | 983.5 (80.9) | |
| 120 nodes, 1 per 40 | 795.3 | | | |
| s40 counting only nodes outside inner loops | 807.4 (33.9) | 937.5 (54.8) | 990.3 (84.5) | 1862.4 (84.6) |
| **shipped: 120 nodes, 1 per 25** | **785.3 (31.5)** | **925.5 (39.5)** | **984.0 (81.4)** | **1855.2 (81.4)** |

Shipped against base: golint -0.5%, vuc.vu -2.9% (largest part -22%), vtsc -1.3%, vlint -1.1%.
Binaries: vgolint 9.05 -> 9.00 MB, vuc 11.04 -> 10.83, vtsc 14.69 -> 14.55, vlint 25.89 -> 25.63, vjq
1.49 -> 1.47. All are smaller than base.

s40 and s25 lost vjq's gain (vjq tests +0.08% / +0.07% against fin's -0.46%, 9 runs). The loop that
matters is the liveness fixpoint in jq/run.vu (`for c in 1..nc`, three hoisted checks, an inner loop
in its body). Requiring 120 nodes before the rule applies keeps that loop.

Runtime with the shipped rule, instructions retired, median of 7 alternated runs against base:
vuc check +0.02%, vtsc -0.73%, vlint -0.09%, vlint --type-aware +0.08% (md5 7d55428c), vgolint
-0.25% (md5 dbb0d775), vjq tests -0.65%, vjq group_by +0.11%. Every output md5 is unchanged. Seven of
the eight example binaries are byte-identical to base, and json's +0.39% in that run is noise.
spectral-norm's binary differs and measured -0.06%.

Checked: vtsc built with `VU_NO_VERSIONING=1` as a split release build doesn't panic on
ts/vtests/predicates, and its output md5 (c78fdbb7) matches the base's normal build. 4200-4204 and
4300-4314 give the base compiler's output in plain release builds. `tests/run_targeted.sh` after the
follow-up: 1812 passed, 0 failed.

### Tests

4300-4314. Expectations came from Python models, and each test ran through tests/try.sh (ASan/UBSan
clean, C audit clean). Each was also compared with the base compiler in a plain `--release` build and
a default build: same output, same panic message and line.
- 4300, 4302, 4304, 4305, 4306, 4314: a list (or string) also passed by value, sliced or read through
  other fields, then resized by `&`, a method with `var` self, assignment, `swap`, a row's pop, or an
  `own fn` closure called with `&` from an inner loop. The read past the new end still stops.
- 4301: four ways of changing `p.xs` (method, `pop`, assignment, `&p.xs`), with the results from a
  Python model.
- 4303: byte loops that slice and pass their string. Same results.
- 4307, 4308, 4309: off by one at both ends in newly hoisted loops (`xs[i + 1]` on the last pass,
  `xs[i - 1]` from 0, a bound of `xs.len + 1`, a start of -1). The check before the loop fails, and the
  checked copy stops on the right pass.
- 4310: `max`/`min` indexes, and a local closure named `max` returning -1.
- 4311, 4313: searches and chunked sums over a string's bytes. A search over a string the body
  shortens (the 14C shape: break first, reassigned string) still stops. 4313 also has a loop up to
  `s.len` that reads a shorter `t`.
- 4312: 4204's shape with the counter starting at a parameter, so `s[i]` keeps `vu_str_at`. Since this
  round, 4204's own counter is known >= 0 and uses `vu_str_atn`, so 4204's header now says so.
- 4200-4204 pass in plain release and default builds as well as with `--san`.
- `tests/run_targeted.sh`: 1812 passed, 0 failed. build.sh reaches a fixed point, and the seed builds
  with plain `cc -O1` (default bracket depth).
- Every targeted test whose C changed (143 of them, base against new, `--emit-c`) prints the same
  output in a release build with both compilers.

### Attack rounds

1. **Mutation through other routes** (4300, 4302, 4304, 4305, 4306). Found nothing: each resize is
   seen, and the loop keeps its checks. I also tried `f(&xs, xs)`, moving `xs` to an `own` parameter
   inside the loop, and moving a field out. The checker rejects all three, so none can hide a resize.
2. **Ends and negative indexes** (4307-4309). Found nothing.
3. **Strings.** Found the json cost of hoisting string loops (+0.75%), which led to strings keeping
   the old rule. Then found the cost of `vu_str_atn` under a length bound after 14C (+0.6..0.7%),
   which led to nn_lens.
4. **nn.** Found that `max`/`min` were never judged (the `arg` wrapper), and that a closure named
   `max` would be judged once they were (4310, guarded). The parfind and parred copies (4311, 4313)
   found nothing more.
5. **Inner loops and closures** (4314). Found nothing.

Not done: the full gate (left to the coordinator), Linux/gcc. The `while` loop shapes the lead listed
(`while i < n` with `i += 1`, `i + 1 < xs.len` guards, indexes from `find`/enumerate, nested loops over
one list) weren't changed. In a sample of 25 checks left in vgolint, the `while` loops' indexes were
mostly read from data (`b.gotos[i]`), counted down (`while k >= 0`), or were string scans already
skipped 16 bytes at a time.

## Round 15A: parallel emit (branch vu-r15a)

The goal was the wall time of `vu build`, `vu build --release` and `vu run` on big programs, by doing
independent per-function work in parallel. The first step was to list the state that `gen_fn` and the
analyses change, because that decides what can run on the pool at all.

### What gen_fn shares

`gen_fn` can't run on the pool without changing the output. The checker's state `G` (c2_types.vu)
holds things that depend on the order functions are generated in:

- the order of `types`/`typeset`, which is the order of the typedefs in the C;
- the numbering of closures (`lam_ids`, `vu_lam<n>`) and the counters `npar`, `ncold`, `nvf`,
  `split_tabs` and `nl_n`;
- the work queue and generic instances: `fn_queue`, `fn_inst`, `inst_nodes`, `gcache`;
- what generation asks for later: `kspecs`, `rs_want`, `vr_want`, `vl_want`, `vf_fns`, `nc_fns`;
- the caches keyed by node id (`tcache`, `scache`, `ecache`) and the synthesized nodes, which take
  negative ids in order.

On top of that, `report()` exits at the first error, so the first error printed would depend on the
threads. Only `tmpn` is per function. Parsing modules in parallel is blocked the same way: the lexer
and the parser report errors with `report()`. Making any of this parallel and byte-identical means
generating into per-function buffers and renumbering afterwards. That is a large change with a large
risk, so this round leaves it alone and takes what runs after `build()`, where the work is pure.

The profile pointed the same way. The split build's preparation (finding the functions, grouping them
into parts, copying small functions into the parts that call them, hashing and writing each part) took
about 0.48 s for vlint, plus 0.14 s to write the whole C file, which a split build never reads. The
precompiled header (0.3–0.45 s) was built before any part started. Part 0 (the runtime, 5.7 s in a
cold release build of vuc.vu) started last, at 12.8 s.

### Changes (c5_build.vu)

- **Part 0 starts first.** Part 0 includes `head.h` itself, so it doesn't wait for the precompiled
  header: the driver starts it in the background, then builds the pch, then runs the other parts through
  `xargs -P`. When there is no pch to build, job 0 is first in the order. The pch command is a script
  of its own (`pch.sh`). If it fails it removes its output, and each part's script checks for the pch
  and falls back to `-include head.h`. That fallback was tested with a wrapper compiler that fails the
  pch, and a failing part still fails the build (tested the same way).
- **The parts are scanned, linked, hashed and written on the par pool.**
  - `split_link` scans each function's references (`sp_scan`, one `par for` over the functions).
  - It builds each part's text (`sp_part`, one `par for` over the parts). Each part gets the slices
    `starts`/`ends`, because a par loop body can't read `xs[i + 1]`.
  - `sp_job` hashes, checks the cache, and writes `p<i>.c` and `job<i>.sh` for each part, again in one
    `par for`. A write error comes back in the result and is reported after the loop.
  - Texts are moved, not copied, through `split_parts` and `split_link`.
- **The whole C isn't written for a split build.** `main` now decides on splitting before the write.
  `build()` returns the lines, and `compile_source` joins them once.
- **The seed and one-thread builds still work.** A program with `par for` loops whose C is built
  without `-DVU_PAR` (the seed, built with plain `cc` and no pthread) gets a small sequential
  `vu_par_run`. It is emitted after the runtime, under `#if !defined(VU_PAR) && !defined(_OPENMP)`.
  So the seed builds, and gives the same parts, as the release compiler. `VU_THREADS=1` runs every par
  loop on one thread (the sequential mode), and its output is identical too.

### Cost

A `par for` in the compiler means the compiler itself is built with `-DVU_PAR` and loses
`VU_ONE_THREAD`. Its per-thread state is thread-local again, which on arm64 macOS is the inline TSD
read (VU_FTL), not plain statics. That costs instructions everywhere (minimum of 3 runs, instructions
retired):

| run | before | after | change |
|---|---|---|---|
| `check vuc.vu` | 1,439M | 1,489M | +3.4% |
| C of vuc.vu (`build --emit-c`, CC=true) | 4,333M | 4,409M | +1.7% |
| `check nbody.vu` | 19.1M | 19.7M | +3.2% |
| C of nbody.vu | 39.26M | 39.30M | +0.1% |
| `check json.vu` | 24.9M | 25.7M | +3.1% |

About 15 ms on a check of vuc.vu, and well under a millisecond for a small program. Small programs
start no threads: they don't split, and the par loops run only in a split build.

### Measured

The machine was shared with other sessions all round (load 5 to 90), so cold-build wall times are
noisy. These are the cleanest runs (3 rounds, before and after alternated, load 5–20 for most rows),
medians:

| cold build | before (s) | after (s) |
|---|---|---|
| vuc.vu release | 15.28 | 14.85 |
| vtsc release | 19.54 | 16.90 |
| vlint release | 30.58 | 30.62 |
| vuc.vu debug | 2.68 | 2.52 |
| vgolint debug | 3.13 | 3.14 |
| vtsc debug | 4.42 | 4.25 |
| vlint debug | 8.76 | 8.47 |

The vgolint release build ran 12.7 s before and 12.4–13.5 s after, too noisy to call. Total CPU didn't
change. A second set of 3 rounds at load 20–90 was dominated by noise: single builds swung from 3 to
5 s, and from 19 to 91 s, for the same compiler.

Two measurements that don't depend on the load as much:

- **The compiler's own share of a split build** (`--time`'s "C compiler" line, with a fake `cc` that
  only writes its output): vuc.vu 0.265 → 0.178 s, vlint 0.856 → 0.59 s. For vlint, the preparation
  is 335 ms with the par loops on one thread and 148 ms on the pool.
- **A rebuild with nothing changed** (every part cached; median of 5, alternated, load around 25):

  | build | before (s) | after (s) |
  |---|---|---|
  | vlint debug | 1.23 | 1.05 |
  | vuc.vu debug | 0.36 | 0.30 |
  | vlint release | 2.63 | 2.36 |

### Verification

- **Same output.** Check output and release C were snapshotted for every program in tests/targeted,
  selfhost, modules, memo, net and examples: 5,505 files. The only difference is the fallback
  `vu_par_run` block, in the C of the 522 programs that use par loops. The split parts for vuc.vu,
  vgolint, vtsc and vlint, release and debug, have the same contents with the seed, with
  `VU_THREADS=1` and with the default. Their cache keys differ from the old compiler's only in the par
  programs, because the block is in the header. `check`, `--checks` and `--json --index` give the same
  output for the four programs.
- **TSan.** The compiler built with `CC=clang ./vu build --tsan`, run on vgolint (3 times, release and
  debug), vlint and vuc.vu: no reports. TSan was active: a wrong suppressions path made it exit
  before running.
- build.sh reached its fixed point. Bracket nesting in vuc_seed.c is 253 (it was 257).
- New tests:
  - 4350: strings that look like the split markers (`/* vu-parts */`, `#line`, `VU_FNI`) in a program.
  - 4351: a generated program cut into many parts, with chains of calls across parts, a par loop and a
    closure. Both run the same with `VU_SPLIT=always VU_SPLIT_LINES=40` (11 parts) and `VU_SPLIT=off`,
    in debug and release.

- **Suites.**
  - run_targeted.sh: 1818 passed, 0 failed.
  - run_selfhost.sh: fixed point, threaded compiler, seed up to date, seed rebuild all ok; 121 of 122
    edge cases. The one that isn't is r22_13_chain_20000: this machine's Apple clang crashes on it,
    with the old compiler too.
  - run_split.sh: 21 passed, 1 failed. The failure is "no static state in the header the parts
    include": vgolint's `fn_sc_g1__lookup_name__rs` is a tried copy (VU_FNI) in the header, and has a
    static `vu_rsite`, the par site's record of its tries from round 14A. The old compiler's C has the
    same static and fails the same way, so it isn't from this round. Each part keeping its own record
    only changes the par site's guesses, not results. But split_state.py's list should allow it, or the
    tried copies should take the site from part 0.

### Attack rounds

1. The seed didn't compile: `vu_par_run` was undeclared without `-DVU_PAR`. Fixed with the fallback
   block above.
2. The first part-cache comparison said "same" while comparing 0 files. The script now requires at
   least one file. Then the cache keys of par-using programs differed. The cause was the fallback
   block; the contents, compared with the block removed, are identical.
3. Marker-like strings, many tiny parts, a failing pch, a failing part, one thread, the seed, TSan:
   nothing found.

Not done:

- `gen_fn` and the per-function analyses on the pool. The shared state above makes them a renumbering
  project.
- `soa_check`'s walk over functions could run in batches, about 3% of vlint's front end.
- Linux/gcc wasn't measured. The full gate was left to the coordinator.

## Round 15C: functions' analyses on the pool (branch vu-r15c)

The goal was the wall time of the emit phase (`build()`: about 4.1 G instructions for vuc.vu, 6.1 G for
vgolint, 15 G for vlint and vtsc, all on one thread) by generating functions' C on the par pool, with
output byte-identical to the one-thread compiler. The design pass concluded that `gen_fn` itself can't
go on the pool in this round; what did go is everything per-function that runs before or around it.

### Why gen_fn stays on one thread (measured)

A compiler instrumented to fingerprint every field of `G` (a list's or map's length, a scalar's value)
before and after each entry of build's queue found 95 fields that change across function boundaries
in vtsc (2,803 entries). Besides the scratch fields reset at a function's start, they are:

- output: `sigs`, `bodies`, and the closures' `lam_*` tables;
- caches keyed by node id, written by almost every function: `tcache` (2,655 of 2,803), `ecache`,
  `scache`, `ety`, `pm_pick`, `rgn_ok`, `cond_drops`, `nl_ok`, `vl_lets`, `spare_of`, `slice_views`,
  `plain_idx`, `gpf_pre`, `stack_vars`, `stack_lets`, `hoisted`;
- counters that name C: `npar`, `ncold`, `nvf`, `nl_n`, `split_tabs`, `ntry`, closure numbers,
  `kspecs` (`__K<n>`), `nc_fns` (`__nc<k>`), and `synth`, the negative node ids that key the caches;
- decisions that depend on what earlier functions did: the program-wide budget of 64 narrow-list loop
  copies (`nl_prog_copies`), `g.nl_n > 0` in `call_user` (a call is generated differently once any
  `[Int]` was kept narrow anywhere earlier), the lazy `vf_state`, the first requester naming and
  queueing a copy (`kspecs`, `nc_keys`, `rs_done`, `vr_done`, `vl_done`), copies reusing closure
  numbers, `types`/`typeset`/`struct_order` order, `fn_queue`/`fn_inst`/`inst_nodes` (an instance's
  `FnInfo.item` is its index), `fread`, `jset`, `spawned`, `uses_*`, `ffi_marks`;
- map values changed in place (`g.fns[...]`), which the fingerprint doesn't even see.

Copies of `G` per worker with an ordered merge would need a merge rule for each of these, a log of
every map write (Vu maps can't be iterated "since"), renumbering of every counter-made name wherever it
lands with no decision taken on the text in between, and a check-and-redo for the order-dependent
decisions, which needs the main `G` in the exact sequential state at the redo. Copying `G` per worker
and merging the caches alone would cost much of what the pool saves on vuc.vu (0.56 s of emit).

### Changes (c5_build.vu, c4_stmt.vu, c2_types.vu)

Work that reads only a function's body and what build's preparations left in `g` now runs in `par for`
loops, each result in its own list element, put together in the original order afterwards, so the
output doesn't depend on the threads. A pass over fewer than 48 functions (`PAR_MIN`) runs on the
calling thread: small programs start no threads. Lean builds (`vu check`, debug builds) run none of
these analyses, so they are unchanged.

- **pre_scan.** Before build's queue is generated, the facts `gen_fn_node` works out from each plain
  function's body (not instances, externs or copies) are found on the pool: whether a let reads
  from_json (`jz_any`, `jview_scan`'s first walk), whether the body names the function (its stack
  budget), map keys looked up twice (`hc_names_of`), element ranges and lets (`elem_facts`, now
  `ef_compute` into locals), and never-negative Ints (`nn_names`, `nn_lens`). `gen_fn_node` takes them
  (moved, not copied) when build's queue generates that function; copies and instances work them out in
  place as before.
  - `elem_facts`' range proofs run at depth 0 and look names up, which at a function's start find only
    the aggregate consts its body names: a body that names one works its facts out in place.
  - `nn_expr` reads `g.len_field`, which `gen_fn_node` computes lazily: pre_scan sets it from the
    same data (`len_field_of`) and keeps the value with the facts; if it differs when the function is
    generated, nn is worked out in place. The same for the unordered loops' lane flag.
  - `VU_PRE_CHECK=1` works every fact out in place too and panics on any difference (for tests).
- **The whole-program passes' walks:** `wp_prepare`'s per-function walk, cut and dedupe (`wp_one`; its
  rounds stay sequential), `thread_scan`'s `thr_walk`, `len_prepare`'s `len_literals`,
  `onecall_prepare`'s `oc_refs` (per item, counts added: only counts and membership are read),
  `ph_eprint`'s `ph_calls`, `pure_scan`'s `pure_one` and `ffi_reach`'s scan of each body
  (`ffi_scan`; the roots and values concatenated in body order).

### Measured

Instructions retired and CPU include the pool's threads. The machine was shared all round (load 3–15,
and up to 47 during the cold builds). Median of 7 alternated runs (5 for the rebuilds and lean runs),
`VU_MEMO=off`, `CC=true` where the C compiler isn't measured; the base is Round 15A's source built
the same way.

| emit (`build --release --emit-c`) | base real | new real | base CPU | new CPU | instructions |
|---|---|---|---|---|---|
| vuc.vu | 0.60 s | 0.50 s (−17%) | 0.58 s | 0.62 s | 4.145 → 4.169 G |
| vgolint | 0.84 s | 0.73 s (−13%) | 0.83 s | 0.89 s | 6.117 → 6.173 G |
| vlint | 2.11 s | 1.81 s (−14%) | 2.10 s | 2.26 s | 14.87 → 14.98 G |
| vtsc | 2.11 s | 1.73 s (−18%) | 2.09 s | 2.28 s | 14.98 → 15.05 G |

| rebuild, every part cached (real C compiler) | base | new |
|---|---|---|
| vuc.vu release | 0.73 s | 0.64 s |
| vlint release | 2.37 s | 2.06 s |
| vtsc release | 2.27 s | 1.88 s |

- Cold release builds (fresh part cache, 3 alternated runs): vuc.vu 18.9–19.7 s before, 19.2–19.9 s
  after; vtsc 26.2–30.0 s before, 23.4–28.4 s after. The saving (0.1–0.4 s) is inside the noise of a
  clang-bound build on a loaded machine: not measurable here.
- Unchanged, as expected for lean runs: `check vuc.vu` 1.499 → 1.495 G (0.17 s both), `check vlint`
  5.749 → 5.744 G, debug emit of vlint 7.078 → 7.077 G and vgolint 2.362 → 2.365 G; nbody's check
  and release emit run no par loop.
- The CPU cost is 0.04–0.19 s per big emit: the pool's threads waiting for work.

What's left on the main thread for vtsc (sampled): `gen_fn_node` about two thirds of the emit,
`soa_rewrite` 8%, `wp_prepare`'s rounds 6%, `load_program` 3%, `autopar_info` 3%.

### Verification

- **Same output, four ways.** For every program in tests/targeted, selfhost, modules, memo, net and
  examples (2,047 programs): the md5 of `check`'s output and exit code, of the release and debug C,
  and of both builds' messages. The same with the Round 15A compiler (built from its seed), the new
  compiler, the new compiler with `VU_THREADS=1`, the new seed built with plain `cc` (no `-DVU_PAR`:
  the par loops run in order through the fallback `vu_par_run`) and the new compiler with
  `VU_PRE_CHECK=1`: identical, all 2,047. For vuc.vu, vgolint, vlint and vtsc: release C, debug C,
  `check`, `check --checks` and `check --json --index`, identical in the same five ways.
- **Nondeterminism.** Each big program's release C built 10 times with the default thread count and
  `VU_THREADS` 2, 3 and 16 mixed: one md5 each, equal to the base's.
- **TSan.** The compiler built with `CC=clang ./vu build --tsan compiler/vuc.vu`, run on vuc.vu,
  vgolint, vlint and vtsc (release twice, debug once each): no reports, and the same C. TSan was
  active: a missing suppressions file made it abort before running.
- build.sh reached its fixed point; the seed compiles with `-fbracket-depth=254`.
- New tests:
  - 4450: 70 functions of the kinds pre_scan works on (element ranges, never-negative Ints on
    strings, map keys looked up twice, from_json lets, self-calls with stack lists, an aggregate const).
  - 4451: the same with a struct field named len.
  - 4452: 60 functions for the whole-program walks (var parameters passing parts on, par loops
    reached through calls, list literals of structs, a function called once from main, eprint).
  Expected outputs computed by a Python model of each generated program.

- **Suites.**
  - run_targeted.sh: 1821 passed, 0 failed.
  - run_selfhost.sh: fixed point, threaded compiler, seed up to date, seed rebuild all ok; 121 of 122
    edge cases. The one that isn't is r22_13_chain_20000, which this machine's Apple clang crashes on
    with the old compiler too (Rounds 14D and 15A).

### Attack rounds

1. The first build gave different C for vgolint, vlint and vtsc (`vu_atn_` for `vu_at_`), and
   `VU_PRE_CHECK=1` panicked ("nn wrong for scan__scanner"): `nn_expr` read `g.len_field`, which isn't
   computed until the first function is generated, so pre_scan judged `.len` with it false. Fixed by
   setting it from `len_field_of` before the scan and checking it at use.
2. The five-way snapshot of 2,047 programs and the big four, the repeated runs, mixed thread counts and
   TSan: nothing found.
3. My own mistake, not counted: 4452's first generator recursed forever (in its Python model too).

Not done:

- `gen_fn` on the pool (above). A smaller step that might pay: `vu check` alone, whose output for a
  correct program is empty, so a parallel run over copies of `G` would need only the verdict, with a
  sequential rerun when any worker finds an error.
- `soa_analyze`/`soa_check` (6–8% of vlint's and vtsc's emit): `soa_check` mutates the whole `Soa`,
  including the expression-type map, so it needs a read-only part split out first.
- `wp_prepare`'s rounds: each round's later functions see the round's earlier updates.
- Parsing modules in parallel: the lexer and parser stop the process at the first error (`report`).
- Linux/gcc wasn't measured. The full gate was left to the coordinator.
