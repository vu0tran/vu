# Vu

Vu is an experimental, statically typed language for backend services and command-line tools.
It uses indentation-based syntax and checks ownership at compile time. The compiler is written
in Vu and emits C, which GCC or Clang compiles to a native executable.

[Getting started](#getting-started) · [Language examples](#what-it-looks-like) ·
[Performance](#performance) · [Token counts](#token-counts) · [Limits](#limits)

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
./vu build app.vu --san                  # with AddressSanitizer, UBSan and LeakSanitizer
./vu fmt app.vu                          # format in place
./vu test app_test.vu                    # run each fn test_... in its own process
./vu run --profile app.vu                # optimized, then where the CPU time went
./vu build --wasm app.vu                 # a WebAssembly (WASI) module, with zig
./vu help                                # every command and flag
```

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
[The backend guide](docs/backends.md) covers deployment on Railway.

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
let add_n = own fn(x) => x + n              # owns a copy of n, an ordinary value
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
scheduler and epoll loop; a thread with nothing to do takes new tasks from a busy one. Network calls and channel operations suspend only the task that makes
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
  connections), and `sqlite` (through libsqlite3);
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
- `path` and `cli`: file paths as Python's `os.path` gives them, and command-line arguments;
- `time`: UTC dates, ISO 8601 and HTTP dates, RFC 3339 parsing, and time zones from the system's tz
  database (the same answers as Python's zoneinfo for all 498 zones, 1800 to 2200);
- `log`: timestamped or JSON log lines;
- `heap`: a priority queue in a list, ordered by any comparison;
- `dir`: a folder as a capability (paths resolved inside it by the kernel); `stdio`: standard input
  by lines; `json`: JSON of any shape as a tree of values, written as JavaScript writes it; `mcp`: a
  Model Context Protocol server over stdio.

## Performance

The fastest implementation varies by workload and CPU. For example, on x86-64 Vu finished
n-body in 2.30 seconds versus 2.72 for Rust and 3.08 for GCC. GCC finished fannkuch-redux
in 2.15 seconds versus 2.48 for Vu. Allocator choice also matters. Using Vu's allocator
reduced the C binary-trees time from 7.20 to 2.02 seconds.

Measured with `bench/compare.sh` on GitHub's Linux runners (`.github/workflows/bench-compare.yml`,
[run 49193851489](https://github.com/vu0tran/vu/actions/runs/49193851489), 2026-12-14): x86-64 on an AMD EPYC 7763 and ARM64 on a Neoverse N2, 4 vCPUs each.
Median of 5, `-O3 -march=native`, each program's output checked against Vu's before it's timed. The
single-threaded ones run with `OMP_NUM_THREADS=1` (Vu's own parallel loops honor it); the 2-thread ones
are pinned to two cores with `taskset`. Seconds, lower is better. Runners are shared machines: compare
within a column, not with other runs.

| x86-64 | binary-trees 20 | n-body 50M | fannkuch-redux 11 | nsieve 13 | mandelbrot 8000 (2 threads) | spectral-norm 8000 (2 threads) |
|---|---|---|---|---|---|---|
| C (gcc 13) | 7.20 s, 130 MB | 3.08 s | **2.15 s** | 1.05 s | 2.38 s | 3.81 s |
| C (clang) | 7.82 s | 3.08 s | 2.53 s | 1.04 s | | |
| C, Vu's allocator | 2.02 s, 66 MB | | | | | |
| C++ | 6.67 s, 132 MB | 4.13 s | 2.90 s | 0.99 s | 2.38 s | 3.66 s |
| Rust | 7.27 s, 130 MB | 2.72 s | 2.56 s | 1.03 s | 2.40 s | 3.70 s |
| Go | 17.43 s, 187 MB | 3.57 s | 2.56 s | 1.03 s | 2.41 s | 3.87 s |
| **Vu** | **1.33 s, 66 MB** | **2.30 s** | 2.48 s | **0.60 s** | **2.32 s** | **2.90 s** |

| ARM64 | binary-trees 20 | n-body 50M | fannkuch-redux 11 | nsieve 13 | mandelbrot 8000 (2 threads) | spectral-norm 8000 (2 threads) |
|---|---|---|---|---|---|---|
| C (gcc 13) | 5.98 s, 129 MB | 3.15 s | **1.80 s** | 1.17 s | **1.74 s** | **1.89 s** |
| C (clang) | 6.42 s | 2.85 s | 1.89 s | 1.17 s | | |
| C, Vu's allocator | 1.65 s, 66 MB | | | | | |
| C++ | 7.04 s, 131 MB | 2.83 s | 2.16 s | 1.16 s | 1.75 s | 1.90 s |
| Rust | 6.64 s, 130 MB | 3.46 s | 1.83 s | 1.27 s | 1.75 s | 1.99 s |
| Go | 15.96 s, 189 MB | 3.25 s | 1.84 s | 1.16 s | | 1.89 s |
| **Vu** | **1.04 s, 66 MB** | **2.45 s** | 1.81 s | **0.80 s** | 1.76 s | 2.00 s |

(Go's mandelbrot on ARM printed a different image hash, so it wasn't timed.)

- **binary-trees is an allocator result.** Vu is 5x faster than C that calls `malloc` and `free` per
  node, in half the memory, because the compiler knows when each node dies: freed nodes go on a free
  list for their type and new ones are carved from big chunks, with no runtime checks. C written with
  a similar allocator by hand (`bench/bt_pool.c`) closes most of the gap (2.02 s). On one core of an
  M1 Max, Vu ran 12.6 G instructions against that C's 13.7 G. Without `OMP_NUM_THREADS=1` Vu also
  runs it on every core by itself (`total += check(make(d))` is an Int sum).
- **Every check stays on**, and Vu is fastest or within 1-6% of the fastest everywhere except
  fannkuch-redux on x86, where gcc's C is 15% ahead. That one is gcc against clang, not the
  language: Vu builds its C with clang where it's installed, and C built with clang takes 2.53 s
  there, behind Vu. Vu checks every index and every Int operation, and in hot loops it makes those
  checks cheap instead of dropping them: a loop's indexes that the loop bounds (`xs[i]`, `xs[i + 1]`,
  `xs[0]`) are checked once before it starts, and a loop that only computes numbers runs first with
  its checks recorded instead of stopping it, which lets the C compiler vectorize it, and again
  checked only if one failed (details in CHANGELOG.md, round 11). n-body asks for fused
  multiply-add: `fma(a, b, c)` gives the same result on every machine, which leaving the choice to
  the C compiler doesn't.
- **spectral-norm on ARM** (Vu 5% behind C on one thread and on two) is the program, not the compiler:
  the C version divides `v[j]` by a 32-bit index expression, Vu's example multiplies by `1.0 / a(i, j)`
  on 64-bit Ints. The compiler can't make that change itself: the two round differently, and 32 bits
  would need `n`, read from the command line, to be known small.
- **nsieve**: Vu 1.5-1.7x faster than the others, in 12 MB where C, Rust and Go take 79-139 MB.
  (Why Vu is ahead here hasn't been measured.) mandelbrot uses 22 MB in Vu against 11-15 MB in the
  others; not looked into either.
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
- **`let` of a string doesn't copy it** (2026-11-08). `let name = p.name` (a field, an element, a
  borrowed or still-used variable) used to copy the text; now the variable points at it, and the
  compiler adds a copy only just before something that could change what it points into (a write
  to `p`, `&p` given to a function, a move of `p`, a closure borrowing `name`), guarded so it happens
  once. The program sees the same values either way. In vlint on AFFiNE (built-in rules, one
  thread) the string copies made at run time went from 3.5 million to 1.6 million (107 MB to
  86 MB); the time gained is small: on n8n, vlint with oxlint's default rules 2.13-2.16 s before,
  2.03-2.07 s after (three runs each, 2 cores), vknip 7.5-7.7 s before, 7.3-7.8 s after (within
  noise). The compiler's own C has 90 such views. Attack rounds: (1) writes, list growth, map
  rehash, branches, loops, moves, `var` parameters, returns and stores of the view: nothing found;
  (2) closures, `swap`, `for var`, early exits, generics, tasks: a closure that borrowed the view
  kept a pointer into the field and saw its later value (fixed: a borrowing closure makes the view
  take its copy first); (3) a key taken from the same map, self-assignment, `?`, own closures,
  nested functions, `par for`, index loops: nothing found. Tests 756-758.
- **Rebuilds.** On a generated 20,000-line program (`bench/rebuild`, 2 cores, median of 3), an
  edit and `vu run` takes 0.64 s against 0.70 s for `cargo run`, a first `vu run` 4.36 s against
  5.19 s, and `vu check` 0.33 s against 0.53 s for `cargo check`. Builds are compiled in parts, in
  parallel, and each part is kept, so an optimized rebuild after an edit takes 2.4 s against 14.0 s
  for `cargo build --release`. Vu still loses the first optimized build, 21.2 s against 13.8 s
  (gcc does 1.8 times the CPU work on Vu's C as rustc does on the Rust; Vu's checks on every Int
  operation, which Rust's release builds leave out, are about a fifth of it), and a first build for
  a debugger, 5.9 s against 5.2 s.

## A TypeScript type checker in Vu

`ts/` holds vtsc, a TypeScript type checker written in Vu that prints the same errors as
`tsc --noEmit --strict`. On date-fns (1334 files) on a 2-core VM it checks every file in 305 ms,
with the same result as tsc, where tsc 7 (Go) takes 1009 ms and tsc 6 takes 5.1 s (2026-11-09).
On other code it lists what it doesn't model yet as not checked rather than guessing (most of
zod, remeda and jotai still are). Its parser handles the same 2.0 MB in 23 ms. Details, caveats
and how it's tested against tsc: `ts/README.md`.

The same directory holds vlint, a linter that prints exactly what oxlint prints for its 96
default rules (every warning matched on date-fns, zod, vscode, preact, excalidraw and more), and
on n8n, vitest and tldraw with their own configurations (3688, 1377 and 82 diagnostics identical;
`ts/README.md` has which rules it still lacks, such as the React Compiler's). It
takes about as much CPU as oxlint (Rust), 13 times less than Biome and 130 times less than ESLint
(measured on a loaded 2-core VM; `ts/README.md`). It's on npm as `@vu0tran/vlint`, laid out as
oxlint is, with an `oxlint` command too (`"oxlint": "npm:@vu0tran/vlint@^0.1.0"`). With
`VLINT_VTSC=1`, `--type-aware --type-check` needs no tsgolint on n8n's 33 core packages: vtsc
checks every file, every line equal to oxlint's, 1.8 to 3.8 times as fast as
oxlint (best of 3, 2026-11-18; `ts/README.md`).

## A golangci-lint replacement in Vu

`golint/` holds vgolint, a drop-in replacement for `golangci-lint run` 2.5.0: it finds and reads
the same `.golangci.yml/.yaml/.toml/.json` (v2 schema: linter sets and settings, exclusions and
presets, `//nolint`, limits, severities, diffs against git), takes the same flags and prints the
same nine output formats byte for byte, with the same exit codes. It implements the five default
linters (68 of staticcheck's checks, the IR-based ones included: 1793 of golangci-lint's 1796
findings on 21 modules, and 3151 of 3151 on six golang.org/x modules for the implemented checks,
none extra) and ten of the most enabled optional ones (misspell, unconvert, whitespace,
nolintlint, copyloopvar, nakedret, asciicheck, dogsled, predeclared, gocyclo: 1860 of 1861
findings over three configs). It's 13-43x faster than golangci-lint with both caches warm,
18-88x cold, and 15-22x in the edit loop (2-core VM, 2026-11-09). What it does and doesn't do yet: `golint/README.md`. It installs
as golangci-lint does, from release archives through an `install.sh` with the same interface or a
GitHub Action (`golint/README.md`, Install).

## A ShellCheck-compatible linter in Vu

`shellcheck/` holds vsc, a port of ShellCheck 0.11.0 (parser, variable flow, control flow and
data flow analysis, 315 of its codes) that prints the same `-f gcc` lines. On 5353 scripts from 19
repositories it prints every line ShellCheck prints for those codes, with nothing extra (41,608
of ShellCheck's 41,717 lines; the rest are 39 codes it doesn't implement yet), and it uses 31
times less CPU (14.8 s against 463 s on a loaded 2-core VM; 17 times fewer instructions under
callgrind on a sample). Details, method and what's missing: `shellcheck/README.md`.

## jq in Vu

`jq/` holds vjq, a jq 1.7.1-compatible JSON processor written in Vu (8,800 lines). It passes all
721 cases of jq's own test files (jq.test 447/447, man, onig, base64, optional) and gives
byte-identical stdout, stderr and exit status on 2980 of 3000 random filter/document pairs
fuzzed against jq. On 100 MB of JSON it pretty-prints in 1.7 s of CPU where jq takes 7.5 s, gojq
4.7 s and jaq 4.0 s, and runs `map(select(.x > 5))` in 1.4 s (jq 4.5 s, jaq 1.9 s), measured on a
loaded 2-core VM. Details and what's not done: `jq/README.md`.

## Installing the drop-in tools

Each tool installs the way the original does, under the original's command name too, so switching
is one line (`RELEASING.md` has how they are released; Linux x86-64 and ARM64 static binaries, macOS
12 or later):

| tool | replaces | npm (one line in package.json) | elsewhere |
|---|---|---|---|
| vlint | oxlint 1.90.0 | `"oxlint": "npm:@vu0tran/vlint@^0.1.0"` | release archives |
| vgolint | golangci-lint 2.5.0 | | `golint/install.sh` (golangci-lint's installer's interface), `golint/action` |
| vsc | ShellCheck 0.11.0 | `"shellcheck": "npm:@vu0tran/vsc@^0.1.0"` | archives named as ShellCheck's, `install.sh`, `shellcheck/action` (ludeeus/action-shellcheck's inputs), pre-commit hook |
| vjq | jq 1.7.1 | `@vu0tran/vjq` (`jq` and `vjq`) | binaries named as jq's (`jq-linux-amd64`, ...), `install.sh`, `jq/action` |
| vknip | knip 6.44.1 | `"knip": "npm:@vu0tran/vknip@^0.1.0"` | release archives, `install.sh` |

```sh
curl -fsSL https://raw.githubusercontent.com/vu0tran/vu/main/packaging/tools/install.sh | sh -s -- vsc   # or vjq, vknip, vlint
```

Each tool's README has an Install section: `shellcheck/README.md`, `jq/README.md`, `knip/README.md`,
`golint/README.md`, `packaging/npm/vlint/README.md`.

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

The experiment reused the first round's Rust solutions.
It measured source text with the GPT-4o tokenizer after stripping comments. The
[counting script](tools/count_tokens.py) also runs rustfmt on Rust and keeps Vu's layout.
It excludes prompts, the language spec, retries and test output. These results don't
establish a general cost advantage for writing applications with a model.

## Working with the compiler

- **One way to write things.** The syntax is indentation-based, names are ASCII only, there is no
  inheritance (`x.f(y)` is just `f(x, y)`), and there is no global mutable state.
- **Diagnostics.** Use `vu check FILE.vu` for front-end errors without a native build.
  Quick builds print the call chain on panic.
- **Navigation.** `vu def NAME FILE.vu` finds definitions across the modules a program loads.
  `vu check --dups FILE.vu` lists names defined in more than one module.
- **Checks in one command.** `tests/try.sh file.vu` checks a program, runs it, runs it again under
  the sanitizers and compares the output, and audits the generated C.

## How it's tested

[The test gate](tests/gate.sh) includes [targeted programs](tests/targeted), differential
tests against Python, sanitizer runs and integration tests for databases and network protocols.
[CI](.github/workflows/ci.yml) selects jobs based on the change and platform. The
[gate workflow](.github/workflows/gate.yml) splits the selected suites across runners.

To check a compiler change, run `./compiler/build.sh`. The rebuilt compiler must generate
byte-identical C in stages two and three before the script installs it and updates the seed.

## Limits

- CI covers Linux x86-64, Linux ARM64 and Apple silicon macOS. The suite selection varies
  by platform. Intel macOS is outside this matrix.
- The WebAssembly compiler in the playground checks and formats programs. To build a WASI
  program locally, use `vu build --wasm` with Zig. Tasks, sockets, processes and C interop
  are unavailable for that target.

- Strings are bytes. Text functions (`chars()`, `upper()`, `normalize()`, `is_alpha()`...) read them
  as UTF-8, with Python's Unicode tables (15.1); `\w` in `re` is ASCII.
- Only new tasks move between threads: two tasks that have started on the same thread and never
  wait take turns only when one of them waits.
- The safety rules are conservative, and some correct programs need rewriting to pass.
- The [model-writing experiment](bench/llm/README.md) covers ten small tasks. It does
  not measure maintenance or debugging in large applications.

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
| `tests/` | the test suites; `tests/gate.sh` runs them all |
| `bench/` | performance comparisons, model-written programs and measurement scripts |
| `ts/` | vtsc, a TypeScript type checker written in Vu (3.3x faster than tsc 7 on date-fns, all of it checked; see `ts/README.md`) |
| `golint/` | vgolint, a drop-in replacement for golangci-lint (see `golint/README.md`) |
| [`mosaic/`](mosaic/README.md) | Mosaic, a local disk inventory and interactive treemap for macOS and Linux |
| `grep/` | vugrep, a ripgrep-style recursive search (respects .gitignore, rg's options and output; see CHANGELOG) |
| `packaging/` | release scripts: Vu's archives, Homebrew, and the drop-in tools' builds and npm packages (`RELEASING.md`) |
| `SPEC.md` | the language |
| `CHANGELOG.md` | how it was built, round by round, with measurements |
| `attic/` | the retired Python compiler |

## License

MIT ([LICENSE](LICENSE)). A few example and benchmark files carry code from other projects under
their own licenses; [NOTICE](NOTICE) lists them.
