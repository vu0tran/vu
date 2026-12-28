# Vu

Vu is an experimental, statically typed language for backend services and command-line tools.
It uses indentation-based syntax and checks ownership at compile time. The compiler is written
in Vu and emits C, which GCC or Clang compiles to a native executable.

Programs keep every index and integer-overflow check, and plain `vu build` is the optimized
build: the measurements in [Performance](#performance) use no hints in the source and no
tuning flags. The current release is 0.5.0.

[Getting started](#getting-started) · [Language examples](#what-it-looks-like) ·
[Standard library](#the-standard-library) · [Performance](#performance) ·
[Tools written in Vu](#tools-written-in-vu) · [Token counts](#token-counts) · [Limits](#limits)

For a first project, [install Vu](#getting-started) and run the following commands in a
writable directory. The check runs without a PostgreSQL server.

```sh
vu new app notes
cd notes
vu check main.vu
```

## Security in a Vu backend

Vu checks calls to the standard library at compile time. The application still decides who
can read or change each record. For example, `web.SignedIn(...)` can require a session, but a
query for a private note still needs to check that the note belongs to the current user.

| Area | What Vu checks | What to review |
|---|---|---|
| SQL | PostgreSQL and SQLite `query` and `exec` require constant SQL. Values travel separately. | Both libraries also expose `run_sql` for raw SQL. Keep untrusted input out of it. |
| HTML | `web.render` requires a constant template and escapes text values. `web.html` requires `web.Html`. | `web.trust` accepts raw markup. Check URL schemes separately and keep untrusted text out of script and style contexts. |
| Routes | `web.get` and `web.post` require an explicit policy such as `web.Anyone`, `web.SignedIn(...)` or `web.Only(...)`. | The compiler accepts `web.Anyone` even on an administrative route. Test denied requests and access across accounts. |
| Dependencies | Package declarations restrict access to capabilities such as files, network, environment and C interoperability. | Audit the capabilities granted and any sensitive data passed directly to dependencies. |

Try checking the [route with no access policy](tests/targeted/752_web_who_missing.vu) or the
[template built from runtime text](tests/targeted/643_web_template_const.vu). Both examples
should fail `vu check`. For the runtime checks, review the [web tests](tests/run_web.py).

Use `vu check main.vu --caps` to inspect a program's capabilities. For outbound requests to
user-supplied URLs, see `http.get_public`. See [the backend guide](docs/backends.md) for
examples and [BREAK_IT.md](BREAK_IT.md) for reporting security issues.

![A dependency asks for access to the environment and the Vu build rejects it](examples/supply-chain/demo.gif)

## Speed up slow Python

**Make slow Python fast, and check that nothing changed.** `vu speedup` takes a slow Python function, gets
a version of it in Vu (written by a model, your coding agent, or you), checks that it gives exactly
the same answers as your Python on thousands of inputs, and swaps it in only if it's faster. Anything
the Vu version can't handle runs your Python instead.

![vu speedup: did_you_mean goes from 15.5 ms to 2.1 ms, same answers on all 3000 inputs](examples/speedup/demo/demo.gif)

Ports of real, widely used pure-Python code, each checked on thousands of inputs (floats to the last
bit) and measured on realistic data ([examples/speedup](examples/speedup)):

| | Python | Vu | |
|---|---|---|---|
| `difflib.get_close_matches` (the standard library's "did you mean?"), 10,000 words | 16.5 ms | 2.07 ms | 8.0x |
| jellyfish `jaro_winkler_similarity`, a pair of names | 3.72 us | 0.55 us | 6.7x |
| jellyfish `damerau_levenshtein_distance`, a pair | 15.9 us | 1.21 us | 13.2x |
| the closest of 5,000 names | 22.6 ms | 2.37 ms | 9.6x |
| a GPS track's length, 100,000 points | 77.4 ms | 12.8 ms | 6.1x |

jellyfish ships a hand-written Rust extension for those two functions too: on the same machine it
takes 0.74 and 1.84 us a pair, so the Vu ports are faster per call. It helps functions that do their
own work in Python loops (string algorithms, parsing, scoring, numeric loops). Where Python's own C
code already does the work (`re`, `Counter`, `sorted`), the Vu version isn't faster, and `vu speedup`
measures that and leaves the function alone. How it works, and how to write a port:
[examples/speedup](examples/speedup).

## The language

Functions borrow non-copyable arguments by default. Values that need to outlive the call can be
moved into an owning parameter. The compiler inserts cleanup code without a tracing garbage
collector. This example builds a tree and counts its nodes.

```
type Tree:
  left, right: Tree?

fn make(d: Int) -> Tree:
  if d == 0: return Tree(nil, nil)
  return Tree(make(d - 1), make(d - 1))

fn check(t: Tree) -> Int:
  var n = 1
  if l = t.left: n += check(l)
  if r = t.right: n += check(r)
  return n

fn main():
  print("nodes: {check(make(arg(1, 10)))}")
```

## Getting started

Install a release (Linux x86-64 or ARM64 with glibc 2.34 or later, or macOS on Apple silicon):

```
curl -fsSL https://vulang.org/install | sh           # into ~/.vu, with the command in ~/.local/bin
brew tap vu0tran/vu https://github.com/vu0tran/vu && brew install vu0tran/vu/vu     # or Homebrew
```

The installer checks the archive against the release's SHA-256 sums. Set `VU_VERSION` to
select a [published release](https://github.com/vu0tran/vu/releases). Run `vu version` to
check the installed version.

You need GCC or Clang on Linux, or the Command Line Tools on macOS (`xcode-select --install`).
Packages use Git. To build from source, clone the repository and run `./vu version` from
its root. The first invocation builds the compiler from the checked-in C seed and its header.
The examples below use the repository launcher. For an installed compiler, use `vu` and
adjust the paths to your project.

```
./vu run examples/binarytrees.vu 16      # quick build and run, cached by default
./vu check examples/json.vu              # check without generating a binary
./vu build examples/nbody.vu -o nbody    # build an optimized binary
./vu run --release app.vu                # build optimized first, then run
./vu build app.vu --san                  # with AddressSanitizer and UBSan
./vu fmt app.vu                          # format in place
./vu test app_test.vu                    # run each fn test_... in its own process
./vu run --profile app.vu                # optimized, then where the CPU time went
./vu check --checks app.vu               # the index and arithmetic checks each loop still makes
./vu check --caps app.vu                 # what the program can reach: files, programs, network, C
./vu build --static app.vu               # every library linked in
./vu build --lib app.vu                  # a shared library and C header of its `export fn`s
./vu build --wasm app.vu                 # a WebAssembly (WASI) module, with zig
./vu help                                # usage for check, run, build, packages, new and speedup
```

A script can start with `#!/usr/bin/env -S vu run`. With `--json`, compile errors and panics
are printed as one JSON object per line.

To create a PostgreSQL backend from the repository root, choose one generator. The first serves HTML.
The second serves a JSON API. Follow the generated README for database setup.

```sh
./vu new app notes
# Alternatively, run ./vu new api notes in a fresh directory.
cd notes
# Set DATABASE_URL as described in the generated README, then run
../vu run main.vu
```

Both starters include a Dockerfile and `railway.json`. Review the generated authorization
rules before adding routes. [examples/saas](examples/saas) adds Stripe, email and S3.
[The backend guide](docs/backends.md) walks from an empty folder to an app with accounts on
Railway. Its Docker image and Railway steps haven't been run end to end yet. `vu new web NAME`
makes a plain web app to start from.

`vu lsp` gives editors the compiler's errors as you type, formatting, hover, go to definition and
completion.

See [SPEC.md](SPEC.md) for language rules and examples. The [release notes](CHANGELOG.md#releases)
track changes to the compiler and standard library.

## What it looks like

### Ownership without annotations

Every value has one owner and is freed when its owner goes out of scope. Parameters are read-only
borrows by default. A function that changes an argument declares it `var`, and the caller marks
it with `&`, so every mutation is visible where it happens. A function that keeps its argument
declares it `own`, and the argument is moved.

```
fn advance(var bodies: [Body], dt: Float): ...
advance(&bodies, 0.01)

fn add(var lexer: Lexer, own tok: Token):
  lexer.toks.push(tok)          # stored, not copied
add(&lx, t)                     # t is moved; using it again is a compile error
```

There are no lifetime annotations, no reference types and no `unsafe`. The rules are stricter than
Rust's in places: for example, a `var` argument blocks every other use of the same variable in that
call. In return, they fit in a few pages of SPEC.md. Use after move, iterator invalidation,
aliased mutation, dangling borrows and data races in parallel loops are all compile errors.
Indexing is bounds-checked, and integer overflow stops the program.

### Errors are values you must handle

```
fn parse_digit(b: Byte) -> Int throws:
  if b < '0' or b > '9': fail "not a digit: {b}"
  return int(b) - 48

let d = parse_digit(b)?              # pass it on
let d = parse_digit(b) else 0        # or use a fallback
match parse_digit(b):                # or inspect it
  ok(d): print("{d}")
  err(msg): print(msg)

let name = user.nickname else "anon" # an optional (Str?) works the same way
```

A call that can fail must be handled, or the program doesn't compile. `throws E` with an enum `E`
gives typed errors that callers can match on.

### Enums, generics, interfaces and closures

```
type Shape:
  Circle(r: Float)
  Rect(w, h: Float)

fn area(s: Shape) -> Float:
  match s:
    Circle(r): return 3.14159 * r * r
    Rect(w, h): return w * h

fn largest[T](xs: [T], better: fn(T, T) -> Bool) -> T?: ...

let k = 3
let scaled = map_all(xs, fn(x) => x * k)    # borrows k; can't outlive it
let add_n = own fn(x: Int) => x + n         # owns a copy of n, an ordinary value
```

```
interface Shape:
  fn area(s: Self) -> Float

impl Shape for Rect:
  fn area(r: Rect) -> Float:
    return r.w * r.h

fn total[T: Shape](xs: [T]) -> Float: ...      # statically dispatched, like a direct call
let shapes: [Shape] = [Circle(1), Rect(2, 3)]  # interface values: dispatched through a table
```

`match` must cover every variant. Generic functions and types are specialized for each use and
checked separately. A borrowing closure is free to create and can't escape, and an `own` closure
can be stored, sent over a channel or run in a task.

### JSON without a tree

```
type Item:
  sku: Str
  qty: Int
  gift: Bool?

let order = from_json(body, Order)?     # checked against the type
print(to_json(order.items[0]))          # {"sku":"A-1","qty":2,"gift":null}
```

The parser and printer for each type are generated at compile time. Errors say where they occur:
`items[0].qty: expected a number at byte 49`.

### Capabilities

A program can touch files, processes, the network or C code only if `main` asks for that
capability and passes it to the code that needs it:

```
fn main(fs: Fs, net: Net) throws:
  let conf = fs.read("app.json")?
  ...
```

Direct file operations use `Fs`. Other capabilities include `Os` (processes, environment, time, signals), `Net` (TCP, TLS, DNS) and `Ffi`
(calling C). To give a helper access to one folder, pass the `Dir` returned by
`dir.open(fs, path)`. Review other capabilities separately, especially access to processes
and native code.

### An MCP server in Vu

`mcp/filesystem` is the Model Context Protocol filesystem server as one Vu program: the same 14 tools,
arguments, results and messages as the reference server (`@modelcontextprotocol/server-filesystem`
2.0.1, in Node), for clients of the 2026-07-28 protocol and the earlier ones.

It starts in 1.7 ms instead of 203, uses 2 MB instead of 72, and searches 2,000 files in 2.6 ms
instead of 149. The server's `main` opens each allowed folder as a `Dir`. The tools receive
these directory handles and have no general file, network or process capability.
The [filesystem benchmark](mcp/filesystem/README.md) compared the server with the
Node 22 reference implementation on a 2-vCPU Linux VM.

| | Vu | Node reference |
|---|---|---|
| install | one 352 KB binary (libc only) | Node (125 MB) + 25 MB of node_modules |
| start to the `initialize` answer | 1.7 ms | 203 ms |
| memory (RSS), idle / after the runs below | 2.1 / 4.5 MB | 72 / 113 MB |
| `read_text_file`, calls per second | 15,740 | 1,811 |
| `search_files` over 2,000 files | 2.6 ms | 149 ms |
| `directory_tree` of 2,000 files | 4.2 ms | 16.2 ms |

`tests/run_mcp.sh` sends both servers the same requests (every tool, errors, bad arguments, both
protocol eras, random edits, names and glob patterns) and checks every answer is the same JSON:
12,600 answers on nine seeds, plain and under AddressSanitizer.

Four more of the reference servers are rewritten the same way, each checked against its Python
original (`mcp-server-time`, `mcp-server-fetch` and `mcp-server-git` 2026.10.28, `mcp-server-sqlite`
2025.4.25) and measured the same way:

| | Vu | Python reference |
|---|---|---|
| `mcp/time`: start / memory / `convert_time` calls per second | 1.8 ms / 1.9 MB / 12,212 | 683 ms / 69 MB / 773 |
| `mcp/fetch`: start / memory | 3.6 ms / 5.0 MB | 730 ms / 83 MB |
| `mcp/fetch`: an HTML page, local server | 107 calls/s | 8 calls/s (pure Python), 881 ms a call (Readability.js) |
| `mcp/sqlite`: start / memory / `read_query` calls per second | 2.1 ms / 3.4 MB / 15,683 | 443 ms / 57 MB / 457 |
| `mcp/git`: start / memory / `git_status` calls per second | 2.7 ms / 2.2 MB / 157 | 649 ms / 73 MB / 123 |

The fetch server answers as the reference does down to its argument errors (pydantic's messages),
its URL rewriting, its robots.txt reading (Protego), its refusal of private addresses, its
redirects and its text decoding; each of those parts is compared with the library the reference
uses on thousands of generated inputs. The Markdown of an HTML page is its own: on the 130 pages of
Readability's test suite its words agree with the reference's at a median F1 of 0.98. Its `main`
takes only `Net`, so it can't touch a file, and it connects to the addresses it checked (the
reference looks names up twice). `mcp/fetch/README.md` lists every difference.

### Tasks on every core

```
fn worker(own jobs: Chan[Int], own results: Chan[Int]):
  while true:
    let n = jobs.recv() else return
    results.send(n * n)

fn main() throws:
  let jobs: Chan[Int] = chan(16)
  let results: Chan[Int] = chan(16)
  for i in 0..4:
    spawn worker(jobs, results)
  ...
```

`spawn` starts a lightweight task. Tasks run on one thread per core, and each thread has its own
scheduler and event loop (epoll on Linux, kqueue on macOS); a thread with nothing to do takes new tasks from a busy one. Network calls and channel operations suspend only the task that makes
them. Tasks share nothing but channels and `Shared[T]` values. A `Shared[T]` is read-only, so any
number of threads can read it without locks. If every task is waiting and nothing can wake them,
the program reports a deadlock instead of hanging. For data parallelism, `par for` splits a loop
across cores, and the compiler refuses loops whose iterations would race.

### A web server

```
import http

fn main(net: Net, os: Os) throws:
  let greeting = "hello"
  own fn route(req: http.Request) -> http.Response:
    if req.path == "/": return http.text(200, greeting)
    return http.text(404, "not found")
  http.serve(net, os, 8080, route, 5.0)?      # stops gracefully on SIGTERM or SIGINT
```

`http.serve` runs one task per connection on every core. On SIGTERM or SIGINT it stops accepting,
lets requests already in progress finish (giving up after the 5-second grace period), closes idle
connections and returns.

For an app, the `web` module adds routes with parameters, middleware, forms, cookies (signed ones
too), static files and HTML templates that escape whatever they insert:

```
import http
import web

fn user(req: http.Request, c: web.Ctx) -> http.Response:
  return web.html(200, web.render("<h1>{{name}}</h1>", [web.v("name", web.param(c, "name"))]))

fn main(net: Net, os: Os, fs: Fs) throws:
  var app = web.app()
  web.use(&app, web.logger(os))
  web.use(&app, web.same_origin)                          # refuses cross-site form posts
  web.get(&app, "/users/:name", web.Anyone, user)
  web.get(&app, "/static/*file", web.Anyone, web.files(fs, "public"))
  web.serve(net, os, app, 8080)?
```

The template is a `const` parameter. Pass request data as text values for escaping. `vu new web NAME` writes a starter app with a Dockerfile, a `fly.toml`, a `railway.json` and
a README that says how to deploy it. `vu new api NAME` writes a JSON API on PostgreSQL with accounts:
sign-up and sign-in (passwords hashed as Django hashes them), sessions by cookie or Bearer token, and
data that belongs to each user, ready to deploy on Railway. `examples/saas` goes further: a paid plan
through Stripe Checkout and signed webhooks, a welcome email through Resend, and avatars uploaded
straight to S3 with presigned URLs, and a question for Claude that only paying users can ask, in about 320 lines. `vu build --static` makes a binary that needs no
shared libraries.

### Calling C

```
extern "sqlite_glue.c":
  link "sqlite3"
  type Db drop db_close
  fn db_open(ffi: Ffi, path: Str) -> Db throws
  fn db_exec(ffi: Ffi, db: Db, sql: Str) throws
```

C handles are owned like any other value and freed exactly once, by their drop function.

### Parameterized SQL

```
import pg
var db = pg.connect(net, pg.config("localhost", 5432, "app", password, "appdb"))?
let rows = pg.query(net, &db, "select name from users where id = $1", [id])?
pg.query(net, &db, "select name from users where id = " + id, [])?   # compile error
```

The SQL parameter of `pg.query` is `const`. Bind values with placeholders. If you need to
choose a table or column at runtime, select from known queries. The separate `run_sql`
API takes SQL text directly and is intended for trusted scripts such as migrations.

### Package capabilities

```
# vu.pkg
need github.com/someone/pg-pool v1.2.0 net
need github.com/someone/slugify v0.3.1
```

`vu get` fetches packages with git and records each one's commit and a hash of its files in
`vu.lock`, which every build checks. A package gets only the capabilities its line grants: if a
new version of `slugify` starts reading files or calling C, the build stops until you allow it.
Packages in the registry go by name (`vu add clock` writes `need clock v1.2.0 os`), and `vu get`
refuses one whose commit or files aren't what was published.

## The standard library

Built in: strings (with Unicode case, characters and search), lists, maps, files (`Fs`), processes,
environment and signals (`Os`), TCP, TLS (OpenSSL) and DNS (`Net`), channels and timers, JSON,
hashing (SHA-256, HMAC, PBKDF2) and base64, and formatting with Python's names (`split`, `join`,
`strip`, `"{x:.3f}"`). Written in Vu, in `std/`:

- `http`: an HTTP/1.1 and HTTP/2 server (HTTP/2 by prior knowledge or ALPN over TLS) and a client that
  keeps connections open and speaks HTTP/2 to servers that offer it;
- `web`: routes, middleware, forms, file uploads, cookies, static files and escaping HTML templates, on `http`;
- `ws`: WebSockets, server and client (and WebSocket routes in `web`);
- `pg`: a PostgreSQL client (SCRAM-SHA-256, TLS, parameters only, `DATABASE_URL`s and a pool of
  connections), and `sqlite` (through libsqlite3); `migrate`: `.sql` migration files applied in
  name order, each once, each in a transaction;
- `auth`: password hashes compatible with Django's, sessions stored as hashes of their tokens, and
  CSRF tokens; `jobs`: background jobs in PostgreSQL, retried, shared by any number of workers; `stripe`: Checkout, API calls and webhook signatures; `s3`: objects and presigned
  URLs on S3, R2 and the others that speak its API; `mail`: email over SMTP or Resend; `ai`:
  Anthropic's and OpenAI's chat APIs, with retries;
- `re`: regular expressions with Python's syntax, in time linear in the text, and as fast as
  Python's on most patterns (faster on many: CHANGELOG.md, round 10);
- `zlib`: zlib, gzip and raw DEFLATE decompression, the same results as Python's `zlib` (and zlib's
  error messages), 1.2–1.3x C zlib's time on compressible data (as fast as Python's, which is C zlib,
  and twice as fast as Go's), with no capability at all and a size limit for zip bombs
  (CHANGELOG.md, rounds 12 and 13); and compression to the same formats, within 1% of C zlib's
  size at levels 6 and 9 in 1.6x its time (round 19);
- `zstd`: Zstandard in Vu alone, no C library and no capability: it reads every frame the
  reference zstd makes and compresses at about level 1's speed, without dictionaries or streaming.
  Decoding 80 MB took 0.71 to 0.80 of the reference's speed, and compressing took twice its time
  for output 5.7% larger (a loaded M1 Max; CHANGELOG.md, "zstd");
- `path` and `cli`: file paths as Python's `os.path` gives them, and command-line arguments;
- `time`: UTC dates, ISO 8601 and HTTP dates, RFC 3339 parsing, and time zones from the system's tz
  database (the same answers as Python's zoneinfo for all 498 zones, 1800 to 2200);
- `log`: timestamped or JSON log lines;
- `heap`: a priority queue in a list, ordered by any comparison; `vec`: 2D and 3D vectors of
  Floats with operators and the usual geometry;
- `data`: grouping and other operations on rows that pick their algorithm from the rows they
  find (SPEC.md calls it a prototype);
- `scan`: standard input as whitespace-separated integers; `lines`: a file read line by line
  through a callback, for logs and NDJSON; `stdio`: standard input by lines;
- `metrics`: counters that each task keeps for itself and sends in batches to a collector;
- `dir`: a folder as a capability (paths resolved inside it by the kernel); `json`: JSON of any
  shape as a tree of values, written as JavaScript writes it; `mcp`: a Model Context Protocol
  server over stdio.

## Performance

Every optimization is the compiler's own decision. The numbers in this section come from plain
`vu build` on unchanged source, with every index and integer-overflow check on: a check the
compiler can't prove away is moved, merged or made cheap, not dropped. `vu check --checks`
shows what each loop still checks.

### Fifteen applications against Rust

`bench/field/cases` holds fifteen command-line applications, each written once in Vu and once
in Rust (`rustc --edition=2021 -O`, Rust 1.85) and fed the same input. They read stdin, do the
work and print a result, so the times include parsing and output. Each timed run's output is
checked against the expected result.

The table is Vu's CPU time over Rust's, so below 1 means Vu was faster. Medians of 15 trials on
GitHub's runners ([run 51673358335](https://github.com/vu0tran/vu/actions/runs/51673358335),
2026-12-24): an Apple M1, a Neoverse N2 and a Xeon 6975P-C.

| application | what it does | macOS ARM64 | Linux ARM64 | Linux x86-64 |
|---|---|---:|---:|---:|
| arena | moves players on a map and targets the closest opponent | 0.78 | 0.80 | 0.81 |
| billiards | advances squares, bins them into cells and resolves collisions | 0.93 | 0.96 | 0.98 |
| buildplan | reports what each edit to a build graph invalidates, its cost and critical path | 0.68 | 0.74 | 0.93 |
| classify | runs a two-layer integer classifier | 0.41 | 0.55 | 0.43 |
| dispatch | assigns each ride request to the vehicle that can reach it soonest | 0.81 | **1.04** | 0.89 |
| edgecache | serves reads and writes from a cache with sizes and expiry | 0.77 | 0.70 | 0.73 |
| editor | applies cursor moves, inserts and deletes to a document | 0.36 | 0.31 | 0.33 |
| inventory | sums file sizes and counts at every ancestor folder | 0.81 | 0.78 | 0.93 |
| motion | filters grayscale frames and tracks a background estimate | 0.81 | 0.79 | 0.63 |
| pack | compresses a log stream with LZW | 0.62 | 0.73 | 0.79 |
| picker | routes a warehouse picker between bins on a grid | 0.94 | 0.95 | 0.94 |
| segments | merges a journal of writes into a sorted table | 0.66 | 0.69 | 0.68 |
| sheet | recomputes the affected cells of a spreadsheet after edits | 0.86 | 0.84 | 0.94 |
| track | decodes a path through candidate positions (Viterbi) | 0.61 | 0.61 | 0.58 |
| transit | answers earliest-arrival queries over a timetable | 0.79 | 0.87 | **1.05** |
| **geometric mean** | | **0.70** | **0.73** | **0.74** |

- **Vu is not ahead in every cell.** dispatch took 1.04 of Rust's time on the Neoverse N2 and
  transit 1.05 on the Xeon. On other processors the same two were ahead (dispatch 0.91 on a
  Neoverse V3, transit 0.57 on an EPYC 7763), so a ratio belongs to the processor it was
  measured on. By instructions on Linux ARM64, Vu ran fewer than Rust on all fifteen (0.43 to
  0.98 of Rust's).
- **These are the programs the compiler was tuned on.** Twenty applications were written and
  their sources fixed before any tuning, and five were drawn at random and set aside. Those
  five haven't been measured, so these ratios are the tuned set's, not an estimate for new
  programs. The applications use synthetic data, and the short ones are partly startup.
- **How the rounds went**, with each one's measurements, costs and attack rounds:
  [docs/field-v1](docs/field-v1). The latest is [docs/field-v1/narrow](docs/field-v1/narrow/README.md).

A longer program, [`bench/pipeline`](bench/pipeline/README.md), is an order-processing batch job
in ten stages whose Vu version was written from its spec by an agent that saw only Vu's public
docs. It first ran 1.68 times Rust's instructions (45.4 G against 27.0 G), then 1.04 times
(27.85 G against 26.85 G) after work on the regex library and the code `from_json` generates. Later rounds lowered
Vu's count further, but Rust wasn't counted beside them, so no newer ratio is given here.

### Six benchmarks against C, C++, Rust and Go

The fastest implementation varies by workload and CPU. On the x86-64 runner Vu finished
n-body in 1.48 seconds against 1.99 for GCC's C and 2.76 for Rust, while GCC finished
fannkuch-redux in 1.89 seconds against 2.03 for Vu. On the ARM64 runner Vu took 1.76 seconds for
spectral-norm where Go took 0.94. Allocator choice also matters: with Vu's allocator the C
binary-trees time goes from 4.71 to 1.99 seconds.

Measured with `bench/compare.sh` on GitHub's Linux runners (`.github/workflows/bench-compare.yml`,
[run 51701581655](https://github.com/vu0tran/vu/actions/runs/51701581655), 2026-12-25): x86-64 on
an Intel Xeon 6975P-C and ARM64 on a Neoverse V3, 4 vCPUs each, with gcc 13.3, Rust 1.100.1 and
Go 1.22.12. Median of 5, `-O3 -march=native`, each program's output checked against Vu's before
it's timed. The single-threaded ones run with `OMP_NUM_THREADS=1` (Vu's own parallel loops honor
it); the 2-thread ones are pinned to two cores with `taskset`. Seconds, lower is better. Runners
are shared machines, and the processor is whichever one the run drew: compare within a column,
not with other runs.

| x86-64 | binary-trees 20 | n-body 50M | fannkuch-redux 11 | nsieve 13 | mandelbrot 8000 (2 threads) | spectral-norm 8000 (2 threads) |
|---|---|---|---|---|---|---|
| C (gcc 13) | 4.71 s, 130 MB | 1.99 s | **1.89 s** | 1.03 s | 1.41 s | 1.35 s |
| C (clang) | 5.05 s | 1.98 s | 2.03 s | 1.02 s | | |
| C, Vu's allocator | 1.99 s, 66 MB | | | | | |
| C++ | 5.67 s, 132 MB | 2.25 s | 2.39 s | 0.94 s | 1.41 s | 1.35 s |
| Rust | 5.67 s, 130 MB | 2.76 s | 2.21 s | 1.06 s | **1.40 s** | 1.34 s |
| Go | 12.67 s, 192 MB | 2.24 s | 2.31 s | 1.03 s | 1.48 s | 1.34 s |
| **Vu** | **1.03 s, 67 MB** | **1.48 s** | 2.03 s | **0.67 s** | 1.43 s | **0.82 s** |

| ARM64 | binary-trees 20 | n-body 50M | fannkuch-redux 11 | nsieve 13 | mandelbrot 8000 (2 threads) | spectral-norm 8000 (2 threads) |
|---|---|---|---|---|---|---|
| C (gcc 13) | 4.50 s, 129 MB | 2.72 s | 1.80 s | 1.04 s | **1.76 s** | 1.05 s |
| C (clang) | 4.82 s | 2.60 s | 1.84 s | 1.04 s | | |
| C, Vu's allocator | 1.44 s, 66 MB | | | | | |
| C++ | 4.87 s, 131 MB | 2.61 s | 2.10 s | 0.77 s | **1.76 s** | 0.95 s |
| Rust | 4.79 s, 130 MB | 2.71 s | 1.83 s | 1.08 s | 1.78 s | 1.38 s |
| Go | 14.86 s, 199 MB | 2.75 s | **1.71 s** | 1.05 s | | **0.94 s** |
| **Vu** | **0.92 s, 67 MB** | **2.04 s** | 1.81 s | **0.55 s** | 1.84 s | 1.76 s |

(Go's mandelbrot on ARM printed a different image hash, so it wasn't timed.)

- **binary-trees is an allocator result.** Vu is 4.6 to 4.9 times faster than C that calls `malloc`
  and `free` per node, in half the memory, because the compiler knows when each node dies: freed
  nodes go on a free list for their type and new ones are carved from big chunks, with no runtime
  checks. C written with a similar allocator by hand (`bench/bt_pool.c`) closes most of the gap
  (1.99 s and 1.44 s). Without `OMP_NUM_THREADS=1` Vu also runs it on every core by itself
  (`total += check(make(d))` is an Int sum).
- **Every check stays on.** Vu checks every index and every Int operation, and in hot loops it
  makes those checks cheap instead of dropping them: a loop's indexes that the loop bounds
  (`xs[i]`, `xs[i + 1]`, `xs[0]`) are checked once before it starts, and a loop that only computes
  numbers runs first with its checks recorded instead of stopping it, which lets the C compiler
  vectorize it, and again checked only if one failed (details in CHANGELOG.md, round 11). n-body
  asks for fused multiply-add: `fma(a, b, c)` gives the same result on every machine, which
  leaving the choice to the C compiler doesn't.
- **Where Vu is behind.** fannkuch-redux: 7% behind gcc's C on x86-64 and level with clang's,
  which is what Vu builds its own C with where clang is installed; 6% behind Go on ARM64.
  mandelbrot: 2% and 5% behind the fastest, in 22 MB where the others use 11 to 15 MB (not looked
  into). spectral-norm on ARM64 is the large one, below.
- **spectral-norm depends on the processor.** On this run's Xeon Vu took 0.61 of C's time. On the
  Neoverse V3 it took 1.68 times C's, and on a Neoverse N2 in another run the same day 1.06 times
  (2.01 s against 1.89 s). The programs differ: the C version divides `v[j]` by a 32-bit index expression, Vu's
  example multiplies by `1.0 / a(i, j)` on 64-bit Ints, and the compiler can't make that change
  itself because the two round differently. Why the V3 favors the C version this much hasn't
  been looked into.
- **nsieve**: Vu is 1.4 to 2.0 times faster than the others, in 12 MB where C, Rust and Go take
  79 to 139 MB. (Why Vu is ahead here hasn't been measured.)
- **These six didn't move in the latest optimization rounds**, which worked on application loops.
  Built by the compiler of 2026-12-20 and by today's, each runs the same instructions within 0.4%
  (one thread, Apple M1 Max).
- **Layout and copies the compiler chooses** (2026-11-29, on an Apple M1 Max, `bench/design/run.sh`,
  not on the runners above). Nothing in Vu points into a list or a string, so a list of a plain struct
  can be kept as a list per field, and a split loop can read its pieces where they are. Particles
  updated a few fields at a time (`soa2`, 1M of them): Vu 0.25 s, Rust with a `Vec` of structs 0.49 s,
  Rust with a `Vec` per field written by hand 0.25 s. A 16-field record moved 2 fields at a time and
  read whole now and then (`soa_hc`, hot/cold split: the 2 hot fields' lists and one of the rest):
  Vu 0.12 s, Rust `Vec<Rec>` 0.66 s, Rust split the same way by hand 0.12 s. Parsing CSV lines (`csv`, per pass): Vu 48 ms,
  Rust collecting each line's fields 91 ms, Rust taking them from the split iterator 54 ms. A loop
  that reads every field is kept as one list (it is faster that way).
- Against Python 3.13 and JavaScript on Node 22 (`bench/dyn/compare.sh`: every language pinned to one
  core, the same size for all, median of 3, outputs checked): Vu is 4.3–140x faster than Python
  (binary-trees 15x, n-body 81x, spectral-norm 140x, nsieve 4.3x, fannkuch-redux 31x, mandelbrot 32x)
  and 1.1–5.2x faster than Node (binary-trees 5.2x, the rest 1.1–1.9x). Sizes are smaller than the
  table above's for n-body (5M steps), spectral-norm (2000) and mandelbrot (4000), where Python would
  take minutes per run.
- On HTTP, a Vu server on one core handled 121k requests/s for a minimal reply and 25.5k for a
  5.8 KB JSON order parsed and answered, against 112k and 9.5k for a raw-TCP Go server (details and
  memory in CHANGELOG.md, round 7).
- **`let` of a string doesn't copy it.** `let name = p.name` points at the text, and the compiler
  adds a copy only just before something that could change what it points into. The program sees
  the same values either way. In vlint on AFFiNE the string copies made at run time went from
  3.5 million to 1.6 million (2026-11-08; CHANGELOG.md has the attack rounds).
- **Rebuilds.** On a generated 20,000-line program (`bench/rebuild`, 2 cores, median of 3), an
  edit and `vu run` takes 0.64 s against 0.70 s for `cargo run`, a first `vu run` 4.36 s against
  5.19 s, and `vu check` 0.33 s against 0.53 s for `cargo check`. Builds are compiled in parts, in
  parallel, and each part is kept, so an optimized rebuild after an edit takes 2.4 s against 14.0 s
  for `cargo build --release`. Vu still loses the first optimized build, 21.2 s against 13.8 s
  (gcc does 1.8 times the CPU work on Vu's C as rustc does on the Rust; Vu's checks on every Int
  operation, which Rust's release builds leave out, are about a fifth of it), and a first build for
  a debugger, 5.9 s against 5.2 s.

## Tools written in Vu

Six of these are rewrites of an existing tool that aim to be dropped in under the original's
command line, configuration and output. Each one's README has the method, the full results and
what it doesn't do. The numbers here are quoted from those READMEs with their dates; none was
measured again for this page.

### vtsc: a TypeScript type checker

[`ts/`](ts/README.md) holds vtsc, about 17,000 lines of Vu that check TypeScript the way
`tsc --noEmit --strict` does and print the same errors (each error's first line). On date-fns
(1334 files, 2.0 MB) on a 2-core VM it checks every file in 305 ms with tsc's result, where
tsc 7 (Go) takes 1009 ms and tsc 6 takes 5.1 s (2026-11-09). Its parser reads the same files
in 52 ms. It covers strict no-emit checks only. A file or compiler option it doesn't support
makes the check fail instead of being guessed at, and `VTSC_TSC` can hand such a check to an
installed tsc.

### vlint: oxlint

The same directory holds vlint, meant as a drop-in for oxlint 1.94.0: the same command line,
configuration files, output bytes and exit codes. `--type-aware` and `--type-check` run inside
vlint on vtsc's types, so neither tsgolint nor TypeScript needs to be installed, and every
type-aware rule of tsgolint 7.0.2008 is ported.

- **Default rules.** Against oxlint 1.90.0, every warning matched on date-fns, zod, preact,
  excalidraw, vscode and others, apart from parse errors in a few vscode test fixtures. On n8n
  with the defaults, 3688 of 3688 diagnostics were identical (2026-11-09).
- **Type-aware rules.** On the React monorepo with its own configuration, 207,757 of tsgolint's
  207,907 diagnostics are the same (99.93%). A cold run took 33.6 to 37.1 s against oxlint's
  57.2 to 63.1 s on a 10-core Mac (2026-11-23). On n8n's 33 core packages every line equalled
  oxlint's, at 2.1 to 4.6 times its speed (2-core VM, 2026-11-18).
- **Without types** it takes about as much CPU as oxlint, 13 times less than Biome and 130 times
  less than ESLint. That was measured on a heavily loaded 2-core VM (2026-11-01), and its README
  says it needs repeating on an idle machine.
- **Not done.** Many of oxlint's non-default rules are missing: counted on 1,830 real
  `.oxlintrc.json` files, vlint has 74% of the rules they turn on by name and 85% counting what
  their categories turn on. Files vtsc can't fully type are named on stderr and skipped by the
  type-aware rules. There is no `--lsp`, no JavaScript config files and no Windows build.

### vgolint: golangci-lint

[`golint/`](golint/README.md) holds vgolint, which accepts the command line and configuration
of `golangci-lint run` v2.14.0 and implements every linter that version lists (115), among them
all 161 checks of staticcheck v0.8.1. It reads the same `.golangci.yml/.yaml/.toml/.json`
(v2 schema, exclusions and presets, `//nolint`, limits, severities, diffs against git) and
prints the same nine output formats with the same exit codes.

Against golangci-lint 2.14.0 on an M1 Max shared with other work (best wall time of 3,
2026-12-18), on six modules (cobra and five of golang.org/x):

| situation | vgolint faster by |
|---|---|
| both caches warm, nothing changed | 43x to 63x and more (x/text 7.9x) |
| cold, no caches | 5.5x to 7.9x |
| vgolint with no cache against golangci-lint warm | 1.7x to 3.2x |
| after editing one file (three files tried) | 16x, 22x, 11.7x |
| pre-commit hook on two edited files | 14.7x to 16x |

The matching counts in its README (1793 of golangci-lint's 1796 findings on 21 modules, 3151
of 3151 on six golang.org/x modules) date from 2026-11-09, against golangci-lint 2.5.0. It
needs Go's standard library source and the module cache and never downloads modules. The
`custom` linter doesn't build, ruleguard's `Do` functions and bundles aren't run, and there is
no Windows build.

### vsc: ShellCheck

[`shellcheck/`](shellcheck/README.md) holds vsc, ShellCheck 0.11.0 rewritten in about 16,500
lines of Vu: all 511 codes and the 11 optional checks, in every output format, fixes included.
On 7,601 scripts from 45 repositories it gives 81,887 of ShellCheck's 81,887 comments, field
for field, 34,879 of them with fixes. On the same scripts it used 24.7 times less CPU (28.8 s
against 711.4 s) and 226 MB against 3,316 MB, and with `--jobs 2` it finished 45 times sooner
(an idle 2-core machine, 2026-11-02). It also checks the 9 files ShellCheck runs out of memory
on, one of them a 1.6 MB configure script that takes vsc 3.7 GB.

### vjq: jq

[`jq/`](jq/README.md) holds vjq, a jq 1.7.1-compatible JSON processor in about 13,900 lines of
Vu. It passes all 721 cases of jq's own test files (jq.test 447/447, man, onig, base64,
optional) and gives the same output as jq on 500 of 500 random filter and document pairs per
fuzz seed. On 100 MB of JSON it pretty-prints in 1.80 s of CPU against jq's 6.76 s and runs
`map(select(.x > 5)) | length` in 1.29 s against 3.76 s; over ten filters it takes 2.7 to 4.2
times less CPU (a shared 2-core VM; undated in its README). `--debug-dump-disasm` and
`--debug-trace` print nothing, a few regex constructs need Oniguruma, and jq 1.8's additions
are left out.

### vknip: knip

[`knip/`](knip/README.md) holds vknip, a rewrite of knip 6.44.1 with all 202 plugins. It gives
identical results on 957 of 957 of knip's own test fixtures and on 23 of 23 real projects for
the default report. On n8n it took 7.14 s against knip's 114.2 s (16.0x), and across the 23
projects it used 2 to 107 times less CPU (a shared 2-core machine; undated in its README).
`--debug` output isn't printed and `--watch` reruns everything.

### Installing them

Each tool installs the way the original does, under the original's command name too, so switching
is one line (`RELEASING.md` has how they are released; Linux x86-64 and ARM64 static binaries, macOS
12 or later):

| tool | replaces | npm (one line in package.json) | elsewhere |
|---|---|---|---|
| vlint | oxlint 1.94.0 | `"oxlint": "npm:@vu0tran/vlint@^0.5.0"` | release archives |
| vgolint | golangci-lint 2.14.0 | | `golint/install.sh` (golangci-lint's installer's interface), `golint/action` |
| vsc | ShellCheck 0.11.0 | `"shellcheck": "npm:@vu0tran/vsc@^0.1.0"` | archives named as ShellCheck's, `install.sh`, `shellcheck/action` (ludeeus/action-shellcheck's inputs), pre-commit hook |
| vjq | jq 1.7.1 | `@vu0tran/vjq` (`jq` and `vjq`) | binaries named as jq's (`jq-linux-amd64`, ...), `install.sh`, `jq/action` |
| vknip | knip 6.44.1 | `"knip": "npm:@vu0tran/vknip@^0.1.0"` | release archives, `install.sh` |

```sh
curl -fsSL https://raw.githubusercontent.com/vu0tran/vu/main/packaging/tools/install.sh | sh -s -- vsc   # or vjq, vknip, vlint
```

Each tool's README has an Install section: `shellcheck/README.md`, `jq/README.md`, `knip/README.md`,
`golint/README.md`, `packaging/npm/vlint/README.md`.

### Other programs in the repository

| | what it is | measured |
|---|---|---|
| [`mosaic/`](mosaic/README.md) | a local disk inventory with an interactive treemap, for macOS and Linux | nothing published |
| `grep/` | vugrep, a ripgrep-style recursive search in about 1,700 lines | 319 of 320 comparisons with rg 14.1.1 identical (the other is a `.gitignore` re-include that rg skips); on this checkout 0.100 s against rg's 0.112 s, and rg is faster on a single big file (loaded M1 Max) |
| [`tree/`](tree/README.md) | tree: git worktrees that are ready at once and share their space, for any repository (macOS; Linux with btrfs or XFS, so far tried only by its tests) | to the first finished build, on a busy Mac: 30,000 small files as npm leaves them 1.6 s and 10 MB against 18.1 s and 159 MB with `git worktree add`, a Rust project 0.6 s and 0.8 MB against 6.2 s and 135 MB, a Go one 1.1 s against 1.0 s |
| [`char/`](char/README.md) | vchar: a character written as shapes on a skeleton becomes a turnaround sheet and a rigged, textured `.glb` | preview 0.24 to 0.55 s, export 1.2 to 1.6 s (M1 Max); thin, sharp features come out jagged |
| [`proto/`](proto/README.md) | vuproto: Vu encoders and decoders generated from `.proto` files | 1,000 of 1,000 encodings byte-identical to protoc's; encoding 1.92 G instructions against protobuf C++'s 1.89 G, decoding 6.39 G against 10.45 G (200,000 messages, M1 Max) |
| [`vips/`](vips/README.md) | vuvips: a libvips binding modelled on govips | a 200-image pipeline in 5.62 s, C 4.89 s, govips 7.12 s (loaded Apple silicon); its tests haven't been run on Linux |
| `redis/` | vuredis: an in-memory server that speaks RESP2 | slower than Redis 7.2.4: 1.23 M SETs a second against 1.53 M pipelined, 77 k against 131 k unpipelined (loaded M1 Max); no persistence, transactions or replication |
| `zstd/` | vuzstd, a command line over `std/zstd` | see `zstd` under [the standard library](#the-standard-library) |

## Token counts

How much shorter is Vu? That depends on the task. In the [early benchmark comparison](CHANGELOG.md#llm-tokens),
Vu used 21–42% fewer source tokens than C, C++, Rust or Go on **two programs**, binary trees
and n-body. Those counts describe the source at the time of that experiment.

The [ten-task comparison](bench/llm/README.md) included CSV processing, a cache, graph
algorithms and a calculator. Three models each produced a Vu and a Rust solution for each
task. In the second round, the totals were nearly equal.

| Round 22 results | Vu tokens | Rust tokens | Tasks with fewer Vu tokens |
|---|---:|---:|---:|
| [Opus](bench/llm/results_v2_opus.json) | 5,668 | 5,614 | 6 of 10 |
| [Sonnet](bench/llm/results_v2_sonnet.json) | 5,261 | 5,284 | 6 of 10 |
| [Haiku](bench/llm/results_v2_haiku.json) | 5,139 | 5,333 | 7 of 10 |
| **Total** | **16,068** | **16,231** | **19 of 30** |

That is **1.0% fewer tokens overall**. The task made a bigger difference than the average
suggests. Across the three models, Vu used 24% fewer tokens for bracket matching and 40%
more for topological sorting.

Three of Sonnet's ten Vu programs in that round failed their tests, each on something the
compiler has accepted since, and their tokens are still in the totals. Opus's and Haiku's
passed 10 of 10. The experiment reused the first round's Rust solutions.
It measured source text with the GPT-4o tokenizer after stripping comments. The
[counting script](tools/count_tokens.py) also runs rustfmt on Rust and keeps Vu's layout.
It excludes prompts, the language spec, retries and test output. These results don't
establish a general cost advantage for writing applications with a model.

[`eval/`](eval/README.md) is a larger harness for the same question: 100 tasks and 624 tests,
each asked of a model in Vu, Rust, Go and Python. No results from it are published yet.

## Working with the compiler

- **One way to write things.** The syntax is indentation-based, names are ASCII only, there is no
  inheritance (`x.f(y)` is just `f(x, y)`, and interfaces cover shared behavior), and there is no
  global mutable state.
- **Diagnostics.** Use `vu check FILE.vu` for front-end errors without a native build.
  Quick builds print the call chain on panic.
- **Navigation.** `vu def NAME FILE.vu` finds definitions across the modules a program loads.
  `vu check --dups FILE.vu` lists functions defined in more than one module.
- **What the optimizer left.** `vu check --checks FILE.vu` lists, for each loop, the index and
  arithmetic checks it still makes on every pass.
- **For models.** [llms.txt](llms.txt) is the language in brief, and `mcp/vu` is an MCP server
  that gives a model `vu_check` and `vu_docs`.
- **Checks in one command.** `tests/try.sh file.vu` checks a program, runs it, runs it again under
  the sanitizers and compares the output, and audits the generated C.

## How it's tested

[The test gate](tests/gate.sh) includes [targeted programs](tests/targeted), differential
tests against Python, sanitizer runs and integration tests for databases and network protocols.
[CI](.github/workflows/ci.yml) runs on Linux ARM64 and macOS and selects jobs based on the
change. The [gate workflow](.github/workflows/gate.yml) runs on Linux x86-64 and splits the
selected suites across 16 runners. Separate workflows time the benchmarks on CI's machines
(`bench-compare`, `bench-field`, `bench-http` and others).

To check a compiler change, run `./compiler/build.sh`. The rebuilt compiler must generate
byte-identical C in stages two and three before the script installs it and updates the seed.

## Limits

- CI covers Linux x86-64, Linux ARM64 and Apple silicon macOS. The suite selection varies
  by platform. Intel macOS is outside this matrix, and Vu doesn't target Windows.
- The WebAssembly compiler in the playground checks and formats programs. To build a WASI
  program locally, use `vu build --wasm` with Zig. Tasks, channels, sockets, processes and C
  interop are unavailable for that target.
- Strings are bytes. Text functions (`chars()`, `upper()`, `normalize()`, `is_alpha()`...) read them
  as UTF-8, with Python's Unicode tables (15.1); `\w` in `re` is ASCII.
- Only new tasks move between threads: two tasks that have started on the same thread and never
  wait take turns only when one of them waits.
- The safety rules are conservative, and some correct programs need rewriting to pass.
- The [model-writing experiment](bench/llm/README.md) covers ten small tasks. It does
  not measure maintenance or debugging in large applications.
- The application benchmarks against Rust are the fifteen programs the compiler was tuned on.
  Five more, set aside before the tuning began, haven't been measured.

## Repository

| Path | What's there |
|---|---|
| `vu` | the command: builds the compiler on first use, then runs it |
| `compiler/*.vu` | the compiler, in Vu (front end, checker, C code generator, build driver) |
| `compiler/rt/` | the C runtime: memory, strings, tasks and the scheduler, JSON, TLS |
| `compiler/vuc_seed.c` and `compiler/vuc_seed_tail.h` | the compiler compiled to C, to bootstrap from |
| `compiler/build.sh` | rebuilds the compiler and checks the fixed point |
| `std/` | the standard library modules written in Vu |
| `examples/` | sample programs, backend applications and benchmarks |
| `mcp/filesystem/`, `mcp/time/`, `mcp/fetch/`, `mcp/sqlite/`, `mcp/git/`, `mcp/vu/` | MCP servers: filesystem, time, fetch, SQLite, git, and Vu's checker for models |
| `tests/` | the test suites; `tests/gate.sh` runs the gate |
| `bench/` | performance comparisons, model-written programs and measurement scripts; `bench/field/` is the fifteen applications measured against Rust |
| `eval/` | a harness that asks models for 100 tasks in Vu, Rust, Go and Python (no results published yet) |
| `ts/`, `golint/`, `shellcheck/`, `jq/`, `knip/` | the drop-in tools: vtsc and vlint, vgolint, vsc, vjq, vknip ([above](#tools-written-in-vu)) |
| `mosaic/`, `tree/`, `grep/`, `char/`, `proto/`, `vips/`, `redis/`, `zstd/` | other programs and libraries written in Vu ([above](#other-programs-in-the-repository)) |
| `packaging/`, `Formula/`, `install.sh` | release scripts, the Homebrew formula and the installer (`RELEASING.md`) |
| `tools/` | generators and scripts the build and the tests use (the runtime generator, the token counter, the WebAssembly build) |
| `docs/` | the backend guide, CI runners, and the measurements of each optimization round (`docs/field-v1/`) |
| `SPEC.md` | the language |
| `llms.txt` | the language in brief, for models |
| `CHANGELOG.md` | how it was built, round by round, with measurements |
| `CONTRIBUTING.md`, `BREAK_IT.md` | how to contribute, and the promises Vu makes with how to report a break |
| `attic/` | the retired Python compiler |

## License

MIT ([LICENSE](LICENSE)). A few example and benchmark files carry code from other projects under
their own licenses; [NOTICE](NOTICE) lists them.
