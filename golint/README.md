# vgolint: golangci-lint in Vu

Native `vgolint` accepts the command line and configuration of
`golangci-lint run` v2.14.0 for the linters listed under Coverage.
Unsupported linters and rules can leave gaps. Set `VGOLINT_REQUIRE_ALL=1`
to reject known gaps. `CI=true` and `CI=1` also enable strict checks.

Every run with a linter that loads types (golangci-lint's `WithLoadForGoAnalysis` ones; not the
formatters, revive, misspell and the other syntax-only linters) has the go command build the selected
packages (`go list -e -export`, with the build tags and test setting), as golangci-lint's loader
always does. A package the compiler or the go command rejects (an undefined name, a wrong return
type, a parse error, files of two packages, an import cycle, a missing module, cgo's errors, an
embedded file that's gone) is reported as golangci-lint reports it: `typecheck` issues (the compiler's
errors as one issue at line 1 of the package's first file, positioned load errors at their position,
go/types' `could not import` for a dependency outside the patterns, nested as go/types nests them when
the failing package is further down), and no other linter's issues; no fixes are applied. Strict runs
(`CI`, `VGOLINT_REQUIRE_ALL`) wait for the build before linting; the others lint meanwhile and act on
its answer at the end. With the result cache, a run builds only the packages whose sources,
in-module dependencies or build setup changed since they last built (a marker per folder in the cache
folder, keyed by the result cache's keys, the go command's environment and go env file, the folder's
other files' names, its assembly and what its `//go:embed` patterns match; one marker for the whole
run first): when nothing changed it asks the go command nothing more than before. Nor when what
changed since the last successful build is only function bodies (or new unexported functions, or
comments) that vgolint's own type checker finds certain to compile (`golint/vfy.vu`: a strict
checker that answers "certain" only for what it checks as the compiler does, and declines generics,
cgo, assembly, `//go:embed`, `//go:linkname`, directives and anything else it doesn't model): then
nothing is built (strict runs always build; `VGOLINT_FAST=0` turns this off). It also reads
the linted files' imports and builds the packages with cgo files (`go list -export`, every run: the C
toolchain's answers aren't kept), checks for import cycles and imports no module provides, and lists
other modules' packages' dependencies (`go list -deps`, kept on disk while the imports, go.mod and
go.sum stay the same). Without the result cache (`--no-cache`, `--new*`, no go.mod in the working
folder) and in a workspace (go.work), every package is built each run. Linters that only parse (and
formatters alone) get what golangci-lint's loader gets there: `go list -compiled`'s errors of the
linted packages themselves (cgo's, import cycles, patterns outside every module).

The go command failing before it lists anything (go.mod or go.work that doesn't parse, a bad
`GOFLAGS`, `GOTOOLCHAIN`, `GOEXPERIMENT` or `GO111MODULE`, a go.mod asking for a newer Go than the
toolchain, no go command, an architecture go/types has no sizes for) ends the run as golangci-lint
ends it: its `Running error: context loading failed: ...` line with the go command's message, exit
code 3 (and `go env`'s failure warnings first when that fails too). A Go version above 1.27 in
`run.go`, go.mod's `toolchain` or `go` line is golangci-lint's config error (exit 3). Outside a
module (no go.mod, or a go.work that doesn't list the folder's module) the patterns get go list's
`typechecking error` (`directory prefix . does not contain main module ...`) and exit code 7, or
for a single folder `no go files to analyze` (exit 5; go list's error, exit 3, when the linters only
parse); in GOPATH mode (`GO111MODULE=off`, or `auto`
without a go.mod) the packages are linted and golangci-lint's two go.mod warnings are printed. Scoped cache keys
include local dependency sources. The default worker count honors
`GOMAXPROCS` or the Linux cgroup v2 CPU quota.

Native checks follow printf wrappers, purity, nilness, even-length arguments
and non-returning functions across packages in the main module.
Body analysis outside that module is limited to known standard library facts.

Native `--fix` works as golangci-lint's fixer: the SuggestedFixes of
spelling, printf, whitespace (blank lines removed or added), nolintlint (an
unused directive naming at most one linter removed, a leading space dropped)
and selected Staticcheck edits (QF1011/ST1023 included) are applied, a linter
whose edits overlap in a file is skipped there with golangci-lint's warning,
and each changed file is formatted (with the enabled gofmt and goimports
settings, gofmt alone when no formatter is on). What it prints is the first
pass's issues without the fixed ones, with the source as it was. It checks
source hashes before replacing files. Checked against golangci-lint v2.14.0 by
`tools/fixtest.sh` (the files, stdout, stderr and status of each case).

Set `VGOLINT_GOLANGCI_LINT` to an absolute path to a separate pinned
golangci-lint executable for upstream analysis and fixes in strict runs.
Set `VU_REQUIRE_UPSTREAM=1` to fail if the pinned linter path is missing.

```
vu build --release golint/main.vu -o vgolint
vgolint run                      # as golangci-lint run: finds .golangci.yml, lints ./...
vgolint run -E misspell --output.json.path report.json ./pkg/...
vgolint linters | help linters | version | config path | cache clean
```

Its own Go front end (scanner, parser, a type checker that loads dependencies from GOROOT and
the module cache lazily) feeds ports of the linters. Packages are found as `go list` finds them
for the go command's build context (its GOOS, GOARCH, cgo, tool and release tags; build tags from
`run.build-tags` included) and linted on all cores; results are
cached per run, keyed by every linted file, go.mod/go.sum, the Go version, the effective config
and the binary (`--no-cache` turns that off).

## Install

Releases are tagged `vgolint-vX.Y.Z` and have archives named as golangci-lint's
(`vgolint-0.1.0-linux-amd64.tar.gz`, `-linux-arm64`, `-darwin-amd64`, `-darwin-arm64`) with
`SHA256SUMS`. Each archive holds one binary, `vgolint`. Linux binaries are static (any glibc or
musl); macOS binaries need macOS 12 or later. There is no Windows build (Vu doesn't target Windows).

**The installer** has golangci-lint's interface, so switching is one line:

```sh
# golangci-lint:
curl -sSfL https://golangci-lint.run/install.sh | sh -s -- -b $(go env GOPATH)/bin v2.14.0
# vgolint:
curl -sSfL https://raw.githubusercontent.com/vu0tran/vu/main/golint/install.sh | sh -s -- -b $(go env GOPATH)/bin v0.1.0
```

It checks the archive against `SHA256SUMS` and installs `vgolint` and `golangci-lint`, a link to it,
so Makefiles and scripts that call `golangci-lint run` keep working. A `golangci-lint` that is
already in the folder and isn't vgolint's is left alone unless `-f` is given; `-n` installs
`vgolint` only. With no version it installs the newest vgolint release. The version is vgolint's own
(`v0.1.0`), not golangci-lint's: `golangci-lint version` says which golangci-lint it mirrors
(`golangci-lint has version 2.14.0 built with vgolint (Vu) ...`).

**What it needs where it runs** (as golangci-lint does): the Go toolchain's standard library
source and the module cache, because it type-checks against them. It reads source files and never
runs the Go compiler (the only `go` command it runs is `go env`). It finds them as golangci-lint does: `GOROOT` and
`GOMODCACHE` if set, else from `go env GOROOT GOMODCACHE` (the `go` on `PATH`), else
`/usr/local/go` and `$GOPATH/pkg/mod` (`~/go/pkg/mod`). Unlike golangci-lint, it never downloads
modules: run `go mod download` first where the cache may be empty (a fresh CI runner without a
module cache). A dependency missing from the cache isn't reported: vgolint lints without its types
(checked: an import of an absent module gave the other findings and no error, where golangci-lint
reports a typecheck error), so findings that need them can be missed. It also uses `git` for `--new`, `--new-from-rev` and the other diff modes.

**GitHub Actions**: golangci-lint-action downloads golangci-lint's own releases, so use the
composite action in this repository instead, with the same common inputs (`version`, `args`,
`working-directory`, `only-new-issues`, `install-only`, `problem-matchers`, `github-token`):

```diff
   - uses: actions/setup-go@v6
     with:
       go-version: stable
-  - uses: golangci/golangci-lint-action@v8
+  - uses: vu0tran/vu/golint/action@vgolint-v0.1.0
     with:
-      version: v2.5
+      version: v0.1.0
       args: --timeout=5m
```

It installs the release on `PATH` (`vgolint` and `golangci-lint`), runs `go mod download`
(`go-mod-download: false` skips it), and runs `vgolint run ARGS`. `only-new-issues` takes the pull
request's diff (or a push's) from the GitHub API and passes it as `--new-from-patch`, as
golangci-lint-action does. Not supported: golangci-lint-action's caching inputs (`skip-cache`,
`skip-save-cache`, `cache-invalidation-interval`), `install-mode`, `verify` (vgolint doesn't check
configs against golangci-lint's JSON schema) and Windows runners.

**Homebrew**: each release carries `vgolint.rb`, a formula for it (`packaging/homebrew/vgolint_formula.sh`
writes it); it isn't published. It installs `vgolint` only, since a `golangci-lint` command would
clash with Homebrew's golangci-lint.

Releasing: `RELEASING.md`.

Platform notes: packages are matched for the build context `go list` reports (GOOS and GOARCH from
the environment, as for go), so a Mac lints `_darwin.go` files as golangci-lint there does. The result cache works on macOS too (it was off there until 2026-11-20: its key
read `/proc/self/exe`).

The cache and local replaces: a module replaced with a local folder (`replace example.com/x =>
./x`) is no longer a reason to turn the cache off; the files of its packages that a linted package
imports, and those they import, go into that package's key. On a 2,981-package monorepo with two
such modules (2,900 files in them) a run whose results all come from the cache takes 1.76 s against
13.8 to 15.0 s without (it was 12.7 s on every run before: the cache was off there for both reasons).
The files are read and hashed on all cores, each once (they were read one after another and each
hashed twice). Checked on a module with a local replace: a changed signature in the replaced
module, imported directly and through another of its packages, reaches the next cached run, as
without the cache.

**Patterns and the uncached run (2026-11-20).** A package path given without `/...` (`vgolint run
./a ./b`) is now that one package, as `go list` reads it; it used to take every package under it
too, so on that monorepo, named as 2,981 folders, many packages were linted several times and their
issues printed up to 3 times. A package named twice, or under two patterns, is linted once. The
same run (2,981 packages, the repo's own config, 10 cores, macOS) without the cache now takes 5.5 to
6.3 s (it was 13.8 to 15.0) and with it 0.75 s (1.76): besides the patterns, gocyclo looked for
`//gocyclo:ignore` above every function by scanning the file's comments from the end (now only over
the limit), SA1019 found each declaration's doc comment by a scan from the file's start and copied
the declaring file per object, the deprecation table and the misspell and exclusion patterns were
built for each package or worker (now on first use), misspell lowered every word of every line (a
filter of the typos' hashes skips files with none), the package order read every file again, and
the workers read the module's files again. Packages go to the workers in runs of neighbouring
folders (which import mostly the same packages: each worker loads its own copy of what they import),
the largest first. Output is byte for byte what it was, with the repeated issues gone (16 issues,
the same set). `VGOLINT_T=1` prints each phase's time and each package over 0.3 s on stderr. What's
left is mostly type-checking the imported packages, which each of the 10 workers does for itself
(11,274 loads of 3,734 packages there).

**Later the same day: 4.8 to 5.4 s uncached, 0.6 s cached.** Each worker allocated its rule patterns
and staticcheck's standard library tables again (now once per worker, on first use, and a rule's
patterns only when an issue of one of its linters meets it); the module's files are read on 4 threads
(macOS opens files more slowly from more at once: 0.45 s against 0.22 for these 16,445); most of
staticcheck's checks get only the nodes of the kind they look at, from one pass, instead of each
walking all of them; children are walked without building a list per node; unused's edges are keyed
by Int; a linted package's tables are dropped once it's done. Measured: user time 37.7 to 35.5 s,
system 6.5 to 4.6 s. What doesn't pay here: workers by region of the tree (each still loads 1,200 to
1,500 imported packages, most of them imported all over the repo), and parsing a big imported file a
declaration at a time (496 to 304 MB parsed, 6.5 to 5.5 GB of memory, the same time). What's left
is mostly the imported packages each worker loads, parses and type-checks for itself (about a
quarter of the time): sharing them would take one type-checked copy built before the workers start,
which this design can't build in parallel.

**Imported packages once for all workers (Memo, 2026-11-20): about 4.1 s uncached.** With Vu's
`Memo` (SPEC.md), an imported package's files are read and indexed once for the run, by whichever
worker needs the package first (`tc.read_dep`, keyed by folder), and each of its files parsed once
(`tc.parse_dep`); a worker copies a parsed file into its own package (`ast.append`: nodes renumbered,
names appended, not interned again). The exclusion rules' patterns are compiled once for the run the
same way. On the 2,981 packages: 4.06 to 4.11 s (4.8 to 5.4 before), system time 4.6 to 2.8 s; byte
for byte the same output, cached and uncached. One worker takes 24.3 s of user time and ten 32.7 s:
what the ten still do each for themselves is mostly type-checking the imported declarations they use
(shared, it would need their objects and types numbered apart from each worker's, and types compared
by structure rather than by number), and copying the parsed files.

**3.4 s uncached (later on 2026-11-20).** Median 3.44 s, best 3.40, over 8 runs on the 2,981
packages (end to end, output checked each time; Spotlight and media analysis used about half a core
to a core meanwhile). Without the cache the workers start right after the folder walk (0.04 s, on 4
threads): each builds its folders' packages itself, reading their files through a Memo the imported
packages' loader shares, and the results go into go list's order afterwards, from the imports the
workers report (`stream_lint`; `VGOLINT_STREAM=0` reads everything first, as the cache does). The
scanner tells keywords apart in place and the parser interns names from the source bytes; vet and
gocyclo walk without a list per node, and the other linters reuse vet's walk; staticcheck compares
callee names in place and builds doc comments only when they hold a deprecation; printf keeps each
function's print kind. Nothing is freed before the run's exit (the Memos live in `run_lint`, and
workers park their state in a channel): freeing kept main, which shares a thread with a worker,
waiting up to half a second. Vu's runtime now finds its string pool with one thread-local lookup
instead of two (macOS makes each a call). User time 32.7 -> 28.0 s; exit, unmapping about 6 GB,
takes 0.10 to 0.14 s of the run.

**Imported packages cached on disk (2026-11-22): 3.9 to 3.2 s uncached on the corpus.** A folder of
the standard library or the module cache doesn't change between runs, so what a run reads and parses
there (the files that build, what each declares, each file's tree with function bodies skipped) is
kept in `~/.cache/vgolint/deps` (`$XDG_CACHE_HOME`), keyed by the folder, the Go installation and
the build tags, and used with `--no-cache` too, which is about the linted packages' results
(`VGOLINT_DEP_CACHE=0` turns it off; `cache clean` empties it). A folder's entry holds its files'
indexes; each file has its own entry, read only when a declaration in it is needed (gin's run reads
138 files from the 59 folders it takes a declaration from, which hold 1,465 non-test Go files). A cached tree goes straight into the worker's package, renumbered
as it's read. Literals are no longer looked up in the parser's name table (most are different):
x/text's CPU time 1.62 to 1.36 s. On the 21 corpus modules and x/text, net, crypto and mod
(`--no-cache`, best of 3, 2 cores, both binaries measured in the same session): 3,895 to 3,222 ms
wall, 6,144 to 5,012 ms CPU, byte for byte the same output under the default config and the three
`tools/opt_*.yml` (66 runs), cold or warm, and with entries truncated, deleted or overwritten with
noise, or two runs filling an empty cache at once. The cache takes about 31 MB for x/text's
imports, and the run that fills it costs about 0.1 s more (x/text: 0.89 s against 0.69 to 0.85).
What's left is flat: type-checking the linted packages and the imported declarations they use (each
worker for itself) about a third, staticcheck a quarter (its IR 9%), parsing the linted files 14%,
vet 9%, ineffassign 7%, unused 6%.

**go.mod read once, the walk's lists lent (2026-11-29): 2.3 to 2.5% fewer instructions.** A profile
(`vu build --profile`, x/text v0.16.0 and x/tools v0.24.0, standard linters, `--no-cache`, 7,916
samples) put 3.4% of CPU in stdversion reading the module's go.mod for every package (it now keeps
the text `read_gomod` read once per worker), and 1.1% in sc_g1's and sc_g4's copies of the
package's preorder; their parent arrays were the same push_kids over the same nodes as
`vet.walk_pkg`'s, so both now borrow the Walk's lists and give them back (recomputed only if the
tree grew after the walk). The checks that loop over the whole preorder skipping other kinds,
which `docs/fusion.md` on idea-pure-fusion estimated at 650 instructions per node, took about 1%
there (the loop line and the kind test after it), so they were left as they are. Median of 9
alternating runs, instructions retired: x/text 14.63 G to 14.30 G, x/tools 9.75 G to 9.51 G; wall
time the same within noise (0.30/0.29 s, 0.23/0.23 s, a shared machine). Output byte for byte the
same on those two, `tools/synth`, `tools/fmtcases`, `tools/impcases` (the default, `opt_a`..`opt_c`,
gofmt+goimports and `default: all` configs, text and JSON: 60 runs) and a go 1.21 module stdversion
reports on.

## revive's 82 other rules (2026-12-11)

Every rule of revive v1.17.0 now runs (`revive_d.vu` .. `revive_g.vu`, 82 rules beside the 23 default
ones), with each rule's arguments decoded as golangci-lint hands them over (YAML into Go values, then
TOML: a quoted number is a string, a single value is a list of it, a nil list element fails setup),
and its Configure errors as golangci-lint's setup error (`[linters_context] setup revive: ...` on
stderr, revive reporting nothing, exit 7 when nothing else is found, JSON `Report.Error`). Also:
`enable-all-rules` takes every rule, an unknown rule name fails setup, `imports-blacklist` is
`imports-blocklist`, rules' `exclude` file filters (matched against the absolute path, as revive gets
it), the `specify-disable-reason`/`specify-disable-rule` directives, issues placed by line only
(line-length-limit and others: column 0, no offset) and file-length-limit's empty LineRange.

revive's own type check is what its typed rules see, and it differs from vgolint's: it imports with
`importer.Default()`, which in golangci-lint's release binaries (built with -trimpath) finds the
standard library only when `GOROOT` is set; with it unset no import succeeds. vgolint follows
`GOROOT` (`VGOLINT_REVIVE_STD=1` or `0` overrides, for a golangci-lint built with `go install`).
revive also leaves generated files out of its package, so what they declare is undefined to it.
Both change default rules' results too (var-declaration, context-keys-type): fixed.

Checked against golangci-lint 2.14.0 (text and JSON, stderr, exit code; `--max-issues-per-linter=0
--max-same-issues=0`, `uniq-by-line: false`), with `GOROOT` unset and set: eight modules (x/text,
x/tools, x/net, x/mod, x/crypto, x/sync, x/oauth2 and a 37-package copy of the standard library),
all 105 rules on: 81,506 and 84,762 issues, the same but for golangci-lint's own random choices
above; the default rules: 4,211, the same; a config with arguments for 35 rules on six of them:
66,132 and 68,208, the same but for one string-format issue revive attaches to a random file. Each
rule alone with its argument variants on x/text, x/tools and x/net, about 45 fixture modules of
hand-written cases, and every configurable rule's bad arguments (over 100 setup-error cases): the same. revive's
testdata isn't in the module cache (its own module), so its fixtures weren't run.

Speed on x/tools (`run --no-cache`, revive only, instructions retired): the default rules 4.11 G
before and 4.14 G after; all 105 rules 12.8 G and 0.22 s, golangci-lint 35.1 G and 2.71 s with its
cache empty.

## ruleguard with rules files (2026-12-18)

gocritic's ruleguard checker with `rules` set runs go-ruleguard v0.4.5 on gogrep v0.5.0, as
golangci-lint 2.14.0 wires it (go-critic v0.15.0): the rules files (comma-separated globs, with
`${base-path}` and `${config-path}`) are loaded before the run with ruleguard's own load errors
and `failOn` (`dsl`, `import`, `all`, or the older `failOnError`); a file that fails without being
fatal is left out, and with none loaded every file gets ruleguard's "empty rule set" warning, as
upstream. `enable`/`disable` take group names and `#tags` (experimental groups only when asked
for). Matching is gogrep's (`rg_gogrep.vu`), the filters and type patterns run on vgolint's own
types (`rg_filter.vu`), and the walk, the per-tag rule order, message rendering and `Suggest` fixes
follow ruleguard's runner (`rg_run.vu`); reports are sorted by message with Go's pdqsort as
go-critic does.

Checked against golangci-lint 2.14.0 (text, JSON, stderr, exit status; `--fix` as changed files and
warnings):

- go-ruleguard's analyzer testdata, each folder as a module with its own rules file (20 folders; do
  and quasigo use Do, which isn't run): all 20 identical (883 gocritic issues, ruleguard's and the
  default checkers'). Three folders
  were edited so golangci-lint type-checks them (comments' misplaced `//go:` directives, stdlib's
  `myio` import, dgryski's malformed `+build` line); filtertest and imports were given their
  upstream module paths so their `Import` and `Implements` calls resolve. `--fix` on all 20: the same
  files and warnings.
- 18 hand-written configs on hand-written rules (`$$`, captures, At, Suggest, comment rules,
  Contains, Type.Is patterns, sizes, Const, Addressable, PkgPath and enable/disable/tag choices;
  load errors: a bad pattern, an unknown capture, a redefinition across files, an unimportable
  package for `Implements`, a bad regexp, a file that doesn't parse, a glob that matches nothing,
  a bad `failOn` value): identical but the `failOn` message's value list, which golangci-lint
  prints in map order (different between its own runs).
- Eight rules files from the testdata (gocritic, dgryski, uber, govet, revive, golint, extra,
  stdlib: 353 rules) on copies of chi, pflag and testify with every other gocritic checker
  off and `uniq-by-line: false`: identical (65, 110 and 200 issues), and with `--fix` the same
  files. On x/net (all but quic and internal) identical, 652 issues; on quic golangci-lint panics
  (go/types' Sizeof assertion on a generic struct, reached from a `Type.Size` filter), which vgolint
  doesn't reproduce.

gocritic alone now sorts its issues with golangci-lint's pdqsort (proc.vu): ties at one position
between two checkers came out in checker order before; with every checker on, chi now matches
golangci-lint where it differed by 4 lines, and x/net's remaining difference is two missing
unnamedResult issues, not order.

## gocritic (2026-12-11)

gocritic as golangci-lint 2.14.0 runs it (go-critic v0.15.0): `gocritic.vu` (the checker list with
tags, golangci-lint's choice of checkers from `enabled-checks`, `disabled-checks`, `enabled-tags`,
`disabled-tags`, `enable-all`, `disable-all` with its warnings and invalid-settings errors, the
per-checker `settings` with their run-time errors, one issue per warning as "name: text") and
`gc_*.vu` (the checkers). 106 of the 108 checkers: all 34 that golangci-lint enables by default and
72 of the others, including the 41 embedded ruleguard rule groups (matched by hand, reports sorted
by message as ruleguard sorts them, `Suggest` edits as fixes). ruleguard itself runs without a rules
file (it does nothing then, as in go-critic); with one, see the section above. Not yet then: badRegexp and regexpSimplify (added
since: identical on 13 patterns, text and JSON).

Checked against golangci-lint 2.14.0 (`CI=true`, `--enable-only gocritic`, text, JSON issues,
stderr and exit status):

- go-critic's own testdata (its checker folders as one module), each checker alone: 105 of 105
  identical; with the default checkers 432 issues, `enable-all` (but the two regexp checkers) 1,143.
- A copy of x/tools v0.24.0 (126 packages) and of 46 standard library packages: identical with the
  default checkers (74, 46 issues), five configs enabling the others in groups, and `enable-all`
  (432, 242). With `uniq-by-line: false` the standard library copy is identical (284) and the
  others differ only in the order of two issues at one position from two checkers (golangci-lint's
  final sort isn't stable, see Output).
- 34 settings configs (tags, names in any case, unknown names, conflicting options, params of
  enabled and disabled checkers, unknown params): identical but the three that enable badRegexp,
  regexpSimplify or a ruleguard rules file, which vgolint names as skipped. Six files of
  hand-written cases, 206 issues: identical.
- `--fix` (`tools/fixcases/gocritic`): the same files, output and warnings as golangci-lint,
  including a checker's own overlapping edits (the file skipped, with upstream's warning naming the
  same two edits).

Speed, instructions retired (median of 5, `--no-cache`, `VGOLINT_DEP_CACHE=0`, M1), golangci-lint
with an empty cache:

| | x/tools copy | std copy |
|---|---:|---:|
| vgolint, standard linters | 2.93 G | 2.96 G |
| vgolint, standard + gocritic | 3.41 G | 3.56 G |
| golangci-lint, standard + gocritic | 62.6 G | 57.1 G |
| vgolint, gocritic only (default checkers) | 1.80 G | 1.70 G |
| golangci-lint, the same | 14.6 G | 14.6 G |
| vgolint, gocritic `enable-all` | 2.53 G | 2.68 G |
| golangci-lint, the same | 24.5 G | 24.9 G |

## goimports, ST1000 and ST1003, a whole monorepo (2026-11-24)

goimports (`goimports.vu`), on the printer: x/tools' own import sorting (not go/ast's: grouping by
`local-prefixes`, comments attached to the spec before them, merged lines, Go's pdqsort so that ties
land where sort.Sort puts them), the blank lines between groups, and on code that compiles the one
change goimports makes there, naming an import whose package name isn't the one its path suggests.
Files that import "C" are skipped by both formatters, as in golangci-lint. Identical text and JSON
(SuggestedFixes included) on 33 hand-made cases, a 884-file library scrambled seven ways with seven
`local-prefixes` settings (478 to 589 issues each), and scrambled copies of x/tools v0.50.0 (709
issues) and x/net v0.59.0 (354).

staticcheck's ST1000 and ST1003 (`sc_g7.vu`: lintName, `initialisms` or v0.8.1's default list, its
exceptions), so all 161 of v0.8.1's checks are in: 162 of the 173 testdata suites now identical.

The whole 105-pattern monorepo, golangci-lint 2.14.0 (empty cache, 4 cores) against vgolint:

| config | issues | |
|---|---:|---|
| its own (gofmt and goimports on) | 5 | byte-identical |
| strict: staticcheck `all` but ST1000/ST1003, govet, lll, revive, depguard, misspell, gocyclo, no limits | 187,963 | all the same; only the order of issues at one position differs, which golangci-lint's unstable sort doesn't fix |
| ST1000 and ST1003 with initialisms | 8,687 | byte-identical (golangci-lint 98 s, vgolint 17 s) |

On the way: the build context now comes from `go list` rather than being linux/amd64 (the standard
library lints as the `std` and `cmd` modules: 20,463 of golangci-lint's 20,514 issues on darwin, the
rest vendored packages and checks that skip their own package); govet's buildtag and directive read
the files build constraints leave out; patterns load as go list loads them (no package at all, a
named folder with no Go file or whose files are all left out: golangci-lint's errors and exit codes);
cached issues keep their extra source lines; and the type checker types imported generic fields and
methods in time, scopes local aliases, and keys parsed dependency files by path (a panic before).

`VGOLINT_REQUIRE_ALL=1` turns the "not implemented, skipped" warning into an error (exit 3), so a CI
job can't pass on a linter, govet analyzer or revive rule that never ran. `tools/shadow.sh` runs
vgolint beside golangci-lint in CI: golangci-lint's exit code is the job's, and the two tools' issues
(limits off) are compared and reported without failing it unless `SHADOW_STRICT=1`.

## gofmt (2026-11-24)

The gofmt formatter, as golangci-lint 2.14.0 runs it (github.com/golangci/gofmt, which is Go
1.27.3's cmd/gofmt): each file is parsed (`fparse.vu`, go/parser with every position go/ast keeps
and its comment groups), the rewrite rules applied (with go/ast's comment map, so comments attached
to a replaced node go, as in gofmt), its imports sorted (ast.SortImports), simplified (`-s`, the
default), and printed by a port of go/printer (`printer.vu`: printer.go and nodes.go function for
function, nodeSize's second printer, the //go:build fixing, text/tabwriter and the trimmer; doc
comments reformatted by go/doc/comment's parser and printer, `doccmt.vu`). A file that comes out
different gives golangci-lint's "File is not properly formatted" issues: the unified diff of
rogpeppe/go-internal, its hunks read as sourcegraph/go-diff reads them and turned into changes as
golangci-lint does, one issue per change (golangci-lint keeps a file's first), with its
`SuggestedFixes` in JSON. `vgolint fmt-debug [-s] [-r RULE] [-d] FILE` prints a file as it formats it.

Checked against Go 1.27.3's gofmt byte for byte, every file the same:

| corpus | files | `gofmt` | `gofmt -s` | `gofmt -r 'interface{} -> any'` |
|---|---:|---:|---:|---:|
| Go 1.27.3's src (testdata left out) | 6,827 | 6,827 | 6,827 | |
| the monorepo | 20,362 | 20,362 | 20,362 (`-s -r`, its settings) | |
| the module cache: every .go file but the toolchains' (13 GB) that gofmt accepts | 137,304 | 137,304 | 29,978 of a 30,000-file sample | the same 29,978 |
| Go's src, mangled | 6,827 | 6,827 | 6,827 | |
| the monorepo, mangled | 20,362 | 20,362 | 20,362 (`-s -r`) | |
| the module-cache sample, mangled | 29,978 | 29,978 | 29,978 | |
| Go's src, mangled with comments | 6,827 | 6,827 | 6,827 | |
| the monorepo, mangled with comments | 20,362 | | 20,362 (`-s -r`) | |
| 20,454 files of the module-cache sample, mangled with comments | 20,454 | 20,454 | | |

The mangled copies change what gofmt fixes: spacing between tokens, line breaks after `( [ { ,` and
operators (added and removed), indentation, blank lines, the space before trailing comments, a
missing final newline; the second set also puts `/* */` comments between tokens, `//` comments at
line ends, multi-line comments on their own lines and generated doc comments (paragraphs, lists,
code, headings, link definitions, `` and '') above declarations. Also identical: gofmt's own
testdata (cmd/gofmt's 24 cases with their flags, go/printer's 39 inputs and goldens, each also with
`-s` and two rewrite rules), go/doc/comment's 53 test inputs as `//` and `/* */` doc comments, the
1,215 files under Go's testdata folders that gofmt accepts, and about 23,000 generated files (random
programs, with and without `-s`) that aim at one part each (doc comments, import blocks with
duplicates and comments, `interface{}` in every position with comments around it, struct and const
alignment, line breaks in expressions, calls and signatures, statements with comments, block
comments, build lines, simplify's cases, number literals, CRLF and BOM, one-line function bodies
near the 100-column limit, key-value columns, selector chains, type parameters, statement sequences
with empty statements and labels, expressions of every kind, declarations, closures; 1,499 of them
module-cache files mangled with comments). Those found two differences, both fixed: a label last in
a block after an empty statement, and `2.5.F` (a selector on a float literal), which the scanner
read as one number.

The issues, golangci-lint 2.14.0 against vgolint, text and JSON (SuggestedFixes included)
identical:

- the monorepo with its own gofmt settings (rewrite `interface{}` -> `any`): 55 issues (all in
  folders its own config excludes, so with the whole config: none, as golangci-lint).
- A copy of the monorepo with 568 files mangled (spacing, or spacing and comments), its own
  config, twelve folders holding most of them: 252 gofmt issues (and every other linter's issues as
  before).
- 40 hand-made files of what the diff-to-issue path has to handle (`tools/fmtcases`: a deletion
  first, additions only, no final newline, CRLF, a BOM, build lines, generated files,
  `//nolint:gofmt`, duplicate and unsorted imports, doc comments).
- Standard-library packages copied into modules (18, and 37 others that build outside std), as
  they are and each set mangled with three seeds, under four configs (defaults, `simplify: false`, two rewrite
  rules with exclusion paths, generated files linted): 28 to 93 issues each.

With nothing unformatted, `0 issues.` as before; the other linters' output on the monorepo with
its own config is the same as before, byte for byte.

The cost, the monorepo with its own config (gofmt on), `--no-cache`, three
runs each on a loaded 10-core Mac: 43.4 s of CPU before, 49.2 s with gofmt (+13%); wall 6.1 s and
6.7 s. Formatting all 20,362 files on their own (`fmttest bench`, `-s` and the rewrite rule, one
thread) takes 10.8 s; vgolint formats only the files whose issues it can report (generated files
are skipped under `generated: lax`). The printer stops a nodeSize print once it can't fit, looks
lines up in a table, and the tabwriter keeps cells as stretches of its input.

## The rest of staticcheck and govet, as golangci-lint 2.14.0 (2026-11-24)

The 87 staticcheck checks vgolint didn't have are ported from v0.8.1 (`sc_g1.vu` to `sc_g5.vu`),
and the 25 it had that differed from v0.8.1 (they came from v0.6.1, golangci-lint 2.5.0's) are
updated; govet gains asmdecl, buildtag, cgocall, directive, framepointer, hostport, ifaceassert,
lostcancel, slog, stdversion, unsafeptr and waitgroup (`vet_g6.vu`). Several are modelled on
staticcheck's IR: block graphs with dominators and reaching definitions, lifting, nilness. Also: a
type declaration `type S[P *C, Q any]` parses as a type parameter list; related-information issues
follow their check's setting; SA1019's deprecation data is v0.8.1's; SA9007 reads the environment.

Each check's own testdata (staticcheck v0.8.1's, x/tools v0.50.0's for govet), each package a
module linted with only that check by golangci-lint 2.14.0 and by vgolint, text compared exactly:
158 of 173 identical. The 15 others: six whose testdata imports other testdata packages or
missing modules (identical once made loadable), two where golangci-lint's unstable sort orders
issues at one position differently, one that differs because golangci-lint loads darwin files on
a Mac, one `//line` case, ST1000 and ST1003 (not ported), and buildtag/directive's excluded files.
On the 2,981-package monorepo: its own config identical on three folders (`0 issues.`), the strict
config and revive's defaults identical but for which of two revive rules on one line golangci-lint
keeps (it changes between its runs).

golangci-lint isn't deterministic where limits cut: with the default max-same-issues 3 and
max-issues-per-linter 50, which of several identical messages it shows changes from run to run
(three runs, two different selections). vgolint finds the same issues and always shows the same ones.

## lll, depguard, revive and four staticcheck checks (2026-11-23)

Ported from the versions golangci-lint 2.14.0 pins (lll from golangci-lint itself, depguard v2.2.1,
revive v1.17.0, staticcheck v0.8.1); the rest of vgolint followed 2.5.0 until 0.6.0, which is
compared against 2.14.0 throughout.

- **lll**: line-length, tab-width; //go: lines and import blocks skipped.
- **depguard**: rule lists, files globs (gobwas/glob), allow/deny with `$gostd`, the three list
  modes, descriptions as suggestions; with no rules, list Main (the standard library only).
- **revive**: the 23 default rules and their arguments, golangci-lint's way of choosing rules (no
  settings: the defaults; settings: the listed rules, plus enable-default-rules or enable-all-rules),
  the confidence cutoff, `//revive:disable` directives, issues with a line range (all their source
  lines printed, `LineRange` in JSON).
- **staticcheck**: SA1000 (invalid regular expressions: `resyntax.vu`, Go 1.27.3's regexp/syntax
  parse checks with its messages, the same answer as regexp.Compile on 23,105 patterns), ST1020,
  ST1021, ST1022, and `dot-import-whitelist` for ST1001.
- Folders whose files are all `package x_test` were never linted; they are now.

Checked against golangci-lint 2.14.0 on the 2,981-package monorepo above:

- its lib/ folder with its own config: `0 issues.`, as golangci-lint (gofmt and goimports, which
  that config enables, are named on stderr as skipped).
- lib/ with a strict variant (lll at 100, no exclusion presets, depguard denying fmt, testify and
  uuid, revive's defaults, staticcheck all): byte-identical output, 5,445 issues (revive 2,224, lll
  2,680, depguard 337, errcheck 199, staticcheck 5).
- revive's defaults on lib/ and two large services: byte-identical, 6,886 issues
  over 14 rules; the rules that don't fire there (and arguments) on hand-written cases, 11 configs,
  1,284 issues, identical in text and JSON. vgolint takes 0.15 to 0.42 s on each folder, golangci-lint
  2.76 s on the larger service with its cache empty.
- SA1000 on staticcheck's own testdata and 16 more cases; depguard on three configs over its modes
  and globs: identical.

Where golangci-lint itself isn't deterministic, vgolint can't match it run for run: revive runs its
rules in Go map order, so when two rules report on one line, which one uniq-by-line keeps (and the
order of issues at one position) changes between runs; vgolint keeps the one listed first. And
golangci-lint 2.14.0's cache doesn't notice a change of revive's settings: after editing them, clear
it (`golangci-lint cache clean`) before comparing.

## Drop-in status

### Commands

| command | status |
|---|---|
| `run` | supported (see flags) |
| `linters` | supported (same listing; vgolint warns on stderr about enabled linters it skips) |
| `help`, `help linters`, `help formatters` | supported (golangci-lint's own text) |
| `version`, `--version` | prints `golangci-lint has version 2.14.0 built with vgolint (Vu) ...` |
| `config path`, `config verify` | path: supported; verify: loads and validates the config (no JSON-schema check) |
| `cache clean`, `cache status` | vgolint's own cache |
| `fmt` | supported (below): gofmt, gofumpt, goimports, swaggo, gci and golines |
| `formatters [-E x,y] [--json]` | the formatters your config enables and disables (golangci-lint's text and JSON) |
| `migrate [-c FILE] [--format yaml\|toml\|json] [--skip-validation]` | v1 config to v2: same output file, `.bck` backup, warnings, schema check and messages as golangci-lint 2.14.0 |
| `custom` | reads and checks `.custom-gcl.yml` like golangci-lint, then stops: building a custom binary needs downloads (use golangci-lint custom) |
| `completion bash\|zsh\|fish\|powershell` | golangci-lint's completion scripts |
| `help`, `-h` on any command | golangci-lint's help text and cobra's flag/argument errors |

### `fmt`

`-c/--config`, `--no-config`, `-E/--enable` (replaces `formatters.enable`), `-d/--diff`,
`--diff-colored`, `--stdin`, file and folder arguments; `formatters.settings` and
`formatters.exclusions` (`paths`, `warn-unused`, `generated: lax|strict|disable`). Files are walked,
written, diffed (`--diff-colored` with chroma's escapes) and reported as golangci-lint 2.14.0 does:
the same messages for bad flags and configs, warnings for files that don't parse
(`(NAME) formatting file PATH: ERR`, go/parser's error list with its "(and N more errors)"), exit
code 1 when `--diff` found something. The formatters run in golangci-lint's order (gofmt, gofumpt,
goimports, swaggo, gci, golines) and the same chain formats the files `run --fix` changes.
goimports (and swaggo, which ends with it) fixes imports as x/tools v0.50.0's imports.Process does
with golangci-lint's settings: unused imports removed, missing ones added from the standard library,
the package's other files and the module resolver's scan (GOROOT, the main modules, their
dependencies, then the whole module cache, nearest first), `local-prefixes` grouping. Where two
standard packages export every name a file uses from one (text/template and html/template, go/scanner
and text/scanner), golangci-lint picks by iterating a Go map, differently from run to run; vgolint
takes the first in x/tools' manifest order.

### `run` flags

| flag | status |
|---|---|
| `-c/--config`, `--no-config` | supported (`~/` expanded; both together give golangci-lint's error) |
| `--default`, `-E/--enable`, `-D/--disable`, `--enable-only`, `--fast-only` | supported (unknown names, formatters and `typecheck` give golangci-lint's errors) |
| `-j/--concurrency` | supported |
| `--issues-exit-code` | supported |
| `--build-tags` | supported |
| `--tests` | supported |
| `--timeout` | parsed and validated; not enforced |
| `--modules-download-mode` | validated; vgolint never downloads |
| `--allow-parallel-runners`, `--allow-serial-runners` | accepted (vgolint takes no lock) |
| `--path-prefix`, `--path-mode` | supported |
| `--show-stats` | supported |
| `--output.{text,json,tab,html,checkstyle,code-climate,junit-xml,teamcity,sarif}.path` | supported (stdout, stderr or a file relative to the base path) |
| `--output.text.{print-linter-name,print-issued-lines,colors}`, `--output.tab.{print-linter-name,colors}`, `--output.junit-xml.extended` | supported |
| `--max-issues-per-linter`, `--max-same-issues`, `--uniq-by-line` | supported, in golangci-lint's warm-cache order (below) |
| `-n/--new`, `--new-from-rev`, `--new-from-merge-base`, `--new-from-patch`, `--whole-files` | supported (git diff, untracked files count as new) |
| `--fix` | native formatter and selected analyzer fixes, or delegates when configured |
| `--cpu-profile-path`, `--mem-profile-path`, `--trace-path` | accepted, ignored |
| `--color`, `-v`, `-h` | `--color` supported (colors as fatih/color decides: a terminal, `TERM` not `dumb`, no `NO_COLOR`); `-v` accepted |

Bad usage gives golangci-lint's messages and exit code 3 (`unknown flag`, `invalid argument ... for
"--max-same-issues" flag`, `unknown command`).

### Config

- Discovery as viper does it for golangci-lint: `.golangci.json`, `.toml`, `.yaml`, `.yml` (that
  order) in the working directory, then from the first argument's folder up to `/`, then `$HOME`.
- YAML (block and flow collections, quoting, block scalars, anchors and merge keys), TOML and JSON,
  read into one tree with viper's case-insensitive keys and mapstructure's weak typing (a scalar
  where a list is expected is split at commas). The YAML reader gives the same tree as PyYAML on
  256 real configs (the 248 below plus the corpus').
- The v2 schema: `version` (anything but "2" is golangci-lint's migration error), `run.*`,
  `output.formats.*`, `output.sort-order|show-stats|path-prefix|path-mode`, `linters.default|enable|
  disable|settings|exclusions` (`generated: strict|lax|disable`, `presets`, `rules` with
  `path/path-except/text/source/linters`, `paths`, `paths-except`, `warn-unused`),
  `issues.max-*|uniq-by-line|new*|whole-files|fix`, `severity.default|rules`, `formatters.enable|
  settings|exclusions` (gofmt's `simplify` and `rewrite-rules`; goimports' `local-prefixes`;
  gofumpt's `module-path`, `extra-rules` with its deprecation warning, `extra.*`, the language
  version from `run.go` or go.mod; gci's `sections` with golangci-lint's default tail, `custom-order`,
  `no-lex-order` (`no-inline-comments` and `no-prefix-comments` are read but, as in gci v0.13.7,
  change nothing); golines' `max-len`, `tab-len`,
  `shorten-comments`, `reformat-tags`, `chain-split-dots`). Flags override the file; `-E/-D/--build-tags` append, as in golangci-lint.
- Validation with golangci-lint's messages: exclusion rules (two conditions, path vs path-except,
  regexps), presets, sort-order, path-mode, relative-path-mode, modules-download-mode, durations,
  severity rules, unknown linters and groups.
- `run.relative-path-mode` (cfg, the default; wd; gomod; gitroot) decides what printed paths and
  `path` rules are relative to, as in golangci-lint.
- Regexps are Go's syntax rewritten for std's `re` (`(?i)` and the other flags, `(?P<n>...)`, `\z`,
  `\Q..\E`, `[[:class:]]`).
- `//nolint` as golangci-lint 2.5.0 reads it: v2 names only (`//nolint:gosimple` no longer covers
  staticcheck), ranges widened to the next declaration or statement, unknown names reported as a
  warning, and nolintlint's unused-directive findings.

### Output

Each format byte-identical to golangci-lint's on the same issues: text (colors, source lines and
carets, the summary), tab (tabwriter alignment), json (report with the linters list and warnings),
html, checkstyle, code-climate (MD5 fingerprints), junit-xml (plain and extended), teamcity and
sarif. Checked on uuid with all nine at once (`--output.*.path`): eight identical, json identical
except some `SuggestedFixes`. Warnings go to stderr as
`level=warning msg="[runner/...] ..."`.

The per-linter and same-text limits keep the first issues in golangci-lint's processing order,
which vgolint reproduces as golangci-lint has it with a warm cache: packages in `go list -deps
-test` order (untested packages by dependencies, then each tested package's test variant and
external test package), then linter by linter (those with their own reporters first), each in its
report order (errcheck's sorted by file name). golangci-lint itself isn't deterministic here:
a cold run orders packages by which finishes first, a warm one by iterating a Go map of packages
(`loadIssuesFromCache`), and some analyzers (staticcheck's ST1006, unconvert) report in map order,
so where the limits cut across packages its own output changes from run to run. Without limits
(or where they don't cut) the output is the same.

## Coverage

What golangci-lint enables by default (`linters.default: standard`), and the optional linters by
how often the 248 configs of the 500 most-starred Go repositories on GitHub (stars > 1500, fetched
2026-11-01) enable them:

| linter | configs enabling it | vgolint |
|---|---:|---|
| govet | 216 | all of golangci-lint 2.14.0's analyzers: the defaults (inline among them; `loopclosure` fires only before Go 1.22) and the non-default atomicalign, deepequalerrors, fieldalignment, findcall, httpmux, nilness and unusedwrite (on the SSA), reflectvaluecompare, shadow, sortslice; `enable/disable/enable-all/disable-all`, `settings` (shadow's strict, findcall's name, inline's allow_binding_decl); their suggested fixes |
| ineffassign | 210 | yes (check-escaping-errors) |
| staticcheck | 206 | all 161 of v0.8.1's checks, as staticcheck v0.8.1 has them; `checks` (globs, `-X`, golangci-lint's defaults), `dot-import-whitelist`, `initialisms` |
| unused | 196 | yes: staticcheck v0.8.1's unused, its six settings (field-writes-are-uses, post-statements-are-reads, exported-fields-are-used, parameters-are-used, local-variables-are-used, generated-is-used), `//lint:ignore U1000` and `//lint:file-ignore U1000` |
| errcheck | 168 | yes; `exclude-functions`, `disable-default-exclusions`, `check-type-assertions`, `check-blank`, `verbose` |
| misspell | 145 | yes (locale US/UK, ignore-rules, extra-words, mode) |
| goimports | 132 | yes (`local-prefixes`), x/tools v0.50.0's imports.Process: imports removed and added (standard library, sibling files, the module cache) |
| unconvert | 132 | yes (fast-math) |
| revive | 115 | all 105 rules of revive v1.17.0 with their arguments, `exclude` filters, `directives`, severity and confidence (golangci-lint 2.14.0's revive) |
| gofmt | 114 | yes (simplify, rewrite-rules), byte for byte as Go 1.27.3's gofmt |
| bodyclose | 94 | yes (check-consumption), on an SSA port of x/tools v0.50.0's go/ssa; a `//bodyclose:handled` directive is read only on the linted package's functions |
| gocritic | 90 | all 108 of go-critic v0.15.0's checkers (the 34 default ones and 74 more), settings (checks, tags, enable-all/disable-all, per-checker params, golangci-lint's warnings and errors), `//nolint:gocritic`, `--fix`; ruleguard with rules files (go-ruleguard v0.4.5 and gogrep v0.5.0: `rules` globs, `failOn`/`failOnError`, `enable`/`disable` with tags, load errors, `Suggest` fixes) |
| gosec | 86 | its AST rules G101-G601 (gosec v2.29.0, all 39), `#nosec`/`//gosec:disable` as golangci-lint configures them, `includes`, `excludes`, `severity`, `confidence`, `config` (G101, G104, G111, G117, the G30x modes, `global`); and its 22 SSA analyzers (G113, G115, G118-G124, G407, G408, G602, G701-G710: the range and taint engines on the SSA, built as gosec builds it) |
| whitespace | 81 | yes (multi-if, multi-func) |
| nolintlint | 80 | yes (allow-unused, require-explanation, require-specific, allow-no-explanation) |
| unparam | 77 | yes (check-exported), on the same SSA; see Not done for its nondeterminism |
| gofumpt | 74 | yes (v0.12.0: `module-path`, `extra-rules`, `extra`, the Go version) |
| copyloopvar | 68 | yes (check-alias; off below Go 1.22) |
| nakedret | 66 | yes (max-func-lines) |
| asciicheck | 57 | yes |
| dogsled | 42 | yes (max-blank-identifiers) |
| predeclared | 35 | yes (ignore, qualified-name) |
| gocyclo | 31 | yes (min-complexity, `//gocyclo:ignore`) |

Also: lll and depguard (as golangci-lint 2.14.0 runs them), and the formatters gci (v0.13.7),
golines (v0.15.0) and swaggo (swaggo/swag v2.0.0-rc5's comment formatting, then imports.Process) in
`run`, `run --fix` and `fmt`. Formatters report in cgo files too (with cgo on), as golangci-lint does:
positions in cgo's output, no fixes.

The long tail from nestif to
zerologlint, with all their settings unless Not done says otherwise: nestif, nilerr, nilnesserr,
nilnil, nlreturn, noctx, noinlineerr, nonamedreturns, nosprintfhostport, paralleltest, perfsprint,
prealloc, promlinter, protogetter, reassign, recvcheck, rowserrcheck, sloglint, spancheck,
sqlclosecheck, tagalign, tagliatelle, testableexamples, testifylint, testpackage, thelper,
tparallel, unqueryvet, usestdlibvars, usetesting, varnamelen, wastedassign, wrapcheck, wsl_v5,
wsl (the deprecated v4, with golangci-lint's deprecation warnings and suggested wsl_v5 settings),
zerologlint (nilerr, noctx, tparallel, rowserrcheck, sqlclosecheck, nilnesserr and zerologlint on
the same SSA, wastedassign on its own naive build of it).

And 56 more of the optional
linters with their settings and fixes: arangolint, asasalint, bidichk, canonicalheader,
clickhouselint, containedctx, cyclop, decorder, dupl, dupword, durationcheck,
embeddedstructfieldcheck, err113, errchkjson, errname, errorlint, exhaustive, exhaustruct (the
deprecated v4, dev.gaijin.team/go/exhaustruct v4.0.0, with its configuration errors at start),
exhaustruct_v5, exptostd, fatcontext, forbidigo, forcetypeassert, funcorder, funlen, ginkgolinter,
gocheckcompilerdirectives, gochecknoglobals, gochecknoinits, gochecksumtype, gocognit, goconst,
godoclint, godot, godox, goheader, gomoddirectives, gomodguard (the deprecated v1, ryancurrah/gomodguard
v1.4.1), gomodguard_v2, goprintffuncname, gosmopolitan,
grouper, iface, importas, inamedparam, interfacebloat, intrange, iotamixing, ireturn, loggercheck,
maintidx, makezero, mirror, mnd, modernize (all 26 analyzers, embedlit included), musttag.

contextcheck (kkHAIKE/contextcheck v1.1.6) on the same SSA, with its facts across packages: an
imported package's are worked out from its bodies when golangci-lint would compute them (its
path's root, getPkgRoot, is one of the linted packages' roots) and it is in the main module (see Not
done).

That is every linter golangci-lint 2.14.0 lists (`help linters`, 115). Enabled linters (or
settings) that vgolint doesn't implement are skipped with one stderr warning
(`VGOLINT_QUIET=1` silences it); nolintlint then doesn't judge directives naming them.

## Parity

- Formatters (2026-12-11), `fmt -d` over copies of x/tools v0.50.0, x/net v0.59.0, x/crypto
  v0.57.0 and x/mod v0.41.0 (2370 files), byte for byte (stdout, stderr, exit code) under each
  config: gofmt, goimports, gofumpt (plain, all extras, Go 1.12), gci (default; custom order with
  three sections; seven with localmodule outside a module: the same error), the four together, golines (default; max-len 80 with
  tab-len 8 and shorten-comments; 120 with reformat-tags and chain-split-dots off; 60 with
  shorten-comments; 60 after all four other formatters), and no formatter. `run` (text and JSON)
  and `run --fix` identical on each module with gofumpt, gci, golines and all of them. Also
  identical: gofumpt's 100 testdata files, gci's 19 cases, golines' 25 testdata files and 15
  hand-written ones under seven golines settings, and `tools/fixcases` (gofumpt, gci, golines).

- Default linters (`default: standard`), no limits, against golangci-lint 2.5.0 (2026-11-09):
  - golang.org/x/{tools (go, internal, refactor), net, text, crypto, mod, sync}: 3151 of the 3151
    findings of the implemented checks, none extra. The one finding of an unported check is
    SA4020's. These six modules ranked which staticcheck checks to port next: the 21-module corpus
    below never triggered 17 of them.
  - the 21-module corpus (blackfriday ... zap, plus `synth`): 1793 of 1796, none extra. The three
    misses are synthetic cases of aliasing the IR resolves: `p := &x; *p`, `ok := p != nil; if ok`,
    `q := p`.
- staticcheck's IR checks (SA4006, SA4009, SA4017, SA5011) run on a model of its IR rather than
  the IR (`ssa.vu`): which locals it lifts to registers (partly, before their address is taken),
  liveness, the exit block reading named results, NoReturn and purity facts (the standard
  library's dumped from staticcheck itself: `tools/dumpfacts`, `tools/gen_ssadata.py`), and for
  SA5011 and `x = y` the IR's values: phis, sigmas at the post-dominance frontier, renaming.
- The optional linters above, same 21 modules, all enabled with gocyclo at 10: 900 of 900
  findings, none extra (gocyclo 563, whitespace 204, nakedret 79, predeclared 41, misspell 9,
  dogsled 4; `tools/opt_a.yml`). A second config with every setting changed (`tools/opt_b.yml`:
  gocyclo 20, dogsled 1, nakedret 5, predeclared qualified, whitespace multi-if/multi-func,
  misspell US, copyloopvar check-alias): 936 of 936, none extra. unconvert and nolintlint
  (`tools/opt_c.yml`): 24 of 25, none extra (the miss: a conversion of an index into a generic
  `~[]byte | ~string` value, whose element type vgolint's checker doesn't derive). asciicheck,
  copyloopvar, unconvert and nolintlint, which the corpus barely exercises, also on a synthetic
  module: 26 of 26.
- Each corpus repo with its own config and golangci-lint's default flags (limits on), comparing
  the printed blocks of implemented linters (`tools/own_cmp.py`): identical on 12 of 21 repos
  (279 of 732 blocks are in those repos); the three v1 configs (gin, goleveldb, otto) give the same
  error on stderr and exit code 3; bolt, gopher-lua and synth differ by SA4006/SA4009/SA5011/SA4017,
  testify and websocket by which errcheck issues the 50-per-linter limit keeps; the rest differ only by the unimplemented SSA checks,
  by which issues the limits keep where golangci-lint's own order isn't stable (above), and on
  cobra by a `//nolint:gosec` that golangci-lint reports as unused and vgolint, which didn't run
  gosec when this was measured, left alone (not measured again since gosec's AST rules came).
- bodyclose and unparam (2026-12-11), against golangci-lint 2.14.0, text, JSON, stderr and exit
  code: 42 modules (30 http-heavy ones and Go's standard library copied as modules, 12 more from the
  module cache), with no config and with `check-consumption` and `check-exported` on: bodyclose
  306 of 306 issues by default, 345 of 345 with check-consumption; unparam 52 of 52 and 239 of 239,
  none extra. The standard library's default run is left out: golangci-lint reports a typecheck
  error there, from a different package from run to run. Ten hand-made modules of edge cases
  (124 unparam and 41 bodyclose issues with the settings on): the same, but for unparam's own
  nondeterminism (Not done).
  vgolint's SSA itself, against x/tools v0.50.0's `ssadump` on the 30 modules: 20,683 functions the
  same, 295 different, none of which changes an issue.
- The long tail, nestif .. zerologlint (2026-12-11), against golangci-lint 2.14.0, each linter
  alone (`--enable-only`, limits off), text, JSON with SuggestedFixes, stderr and exit code: its
  upstream testdata as a module, hand-made adversarial modules, and real code (x/tools, Go's
  standard library and its tests as modules, the http corpus, and modules the linter is about:
  protobuf and grpc for protogetter, client_golang for promlinter, pq/sqlx/go-sqlmock/pgx for the
  SQL ones, the OpenTelemetry SDK for spancheck, zerolog, stripe-go/echo/kin-openapi for the test
  linters), by default and with settings changed: the same, but for what Not done lists. The 34
  other than varnamelen at once: x/tools 5,447 issues, the standard library 6,888, redis 1,460, the
  same.
- exhaustruct v4, gomodguard v1, ineffassign's check-escaping-errors and unused's settings
  (2026-12-18), against golangci-lint 2.14.0, text and JSON, limits off: exhaustruct on
  golangci-lint's and the analyzer's testdata (three configs), hand-made cases (aliases, generics,
  test packages, directives, elided literals) and its configuration errors (six bad patterns, two
  keys); gomodguard on four configs (allowed modules and domains, blocked modules with
  recommendations, versions with valid and invalid constraints, local replacements); ineffassign
  on its testdata; unused on staticcheck v0.8.1's unused testdata under seven configs (each
  setting flipped, and the defaults). Then chi, jwt, uuid, mux, pflag, testify, x/net and oauth2:
  exhaustruct with gomodguard (x/net 2,606 issues), ineffassign with the setting on, unused with
  the defaults and with every setting flipped (x/net 672 issues): the same. With golangci-lint's
  default limits, which issues it keeps across packages changes between its own runs.
- 16 command-line scenarios (subfolders, path prefix/abs, stats, json/checkstyle/sarif with
  severities, exit code, enable-only, groups, limits, `linters`, tests off, tab) and the diff modes
  (`--new`, `--new-from-rev`, `--whole-files`) against golangci-lint: identical but json's
  `SuggestedFixes`.

- goimports' import fixing (2026-12-11), byte for byte against golangci-lint 2.14.0: `fmt -d`
  on the 150 Go sources of x/tools' own imports tests (882 diff lines), on 20 hand-written cases
  (comments, named and dot imports, several declarations, cgo, generics, predeclared names, siblings'
  globals, external tests, internal packages, module deps, outside any module) and on 360 package
  folders copied from the module cache with their imports dropped, thinned or padded (3 seeds,
  953 files): identical but for the map-order ties above. `fmt -d` on a copy of x/tools
  v0.50.0 with 136 files' imports dropped or thinned: 2,410 diff lines identical but one tie. `run`
  text and JSON and `run --fix` (files written) identical on these and on `tools/impcases` and
  `tools/fmtcases`.
- typecheck (2026-12-11): parse errors, mismatched package names, import cycles, missing modules,
  build constraints, broken dependencies inside and outside the patterns, test files that don't
  parse, under revive alone, misspell alone, the standard set and a formatter alone, strict
  (`CI=true`) and not: 125 of 144 cases identical; the rest are the compile errors and go list
  errors a run didn't ask the go command for then (it does since 2026-12-18; these 144 cases weren't run again) and a `//line` directive in a broken file. With several broken
  packages golangci-lint reports a different subset on each run (its runner cancels the other
  packages when the first fails); vgolint reports them all.
- The go command's errors (2026-12-17): `tools/gocases.sh` runs 18 hand-written modules (a
  `#cgo pkg-config` library missing, a C name cgo can't resolve, each in the patterns and through a
  dependency chain outside them, nested two deep, in another module (a replace), imported by a test
  and by an external test, `--tests=false`, `CGO_ENABLED=0`, an import cycle and one in tests, an
  import no module or folder provides, a cgo package that builds, a syntax-only linter and a
  formatter alone) plain and with `CI=true`: 36 of 36 identical to golangci-lint 2.14.0 (stdout,
  stderr, status; 9 of 36 before), each case answered the same by golangci-lint on 3 runs. A
  private module where two cgo libraries are missing: stdout and status identical (golangci-lint
  the same on 3 runs). Which packages golangci-lint reports when several fail follows its runner
  (pkg/goanalysis/runner.go: a package is analyzed once its imports are done; the first failure
  cancels the rest, so an importer of a failing package of the patterns is never reported) and
  then timing; vgolint keeps the packages it estimates fail first: those with no package of the
  patterns under them, a dependency loaded from export data costing about 8 KB of source, a failing
  one (type-checked from source) its size; within 8 KB of the first. On small cases with two
  packages failing together golangci-lint itself varies from run to run (and more on a loaded
  machine). Not reported outside strict runs: compile errors (synth's).
  Cost when nothing fails (x/tools v0.50.0 copy, warm caches): the probe answers in 3 ms after main
  has read the files, off the critical path (instructions within the run-to-run noise); a module
  with a cgo package that builds pays its `go list -export`, about 0.1 s a run (0.04 -> 0.14 s);
  `go list -deps` over the other modules' imports runs only when they, go.mod or go.sum change.
- Compile errors in every run, the go command's setup failures, no module (2026-12-18):
  `tools/gocases.sh` has 51 modules now, each run plain, with `CI=true` and with the result cache
  (cold, then warm). The 33 new ones: a compile error in the patterns, in an imported package, in a
  test, with `--tests=false`, outside the patterns, with a syntax-only linter, and three edits after
  a clean cached run (a dependency broken, an embedded file and an assembly file removed); go.mod
  and go.work that don't parse, a bad `GOFLAGS`, `GOTOOLCHAIN`, `GOEXPERIMENT`, `GO111MODULE` or
  `GOARCH`, `-mod=mod` in a workspace, a missing `GOWORK` file, `go 1.99`; no module with `./...`,
  `./sub/...` and `.`, GOPATH mode (`GO111MODULE=off` and `auto`), a go.work not listing the folder,
  `GOWORK=off`, a workspace module as the pattern; five of these with a syntax-only linter. 204 of
  204 runs identical to golangci-lint 2.14.0 (stdout, stderr, status; 24 of the 132 new ones
  before), golangci-lint answering each new case the same on 2 runs. By hand, identical too: no go
  command on PATH, go.mod asking for go 1.27.99 or `toolchain go1.28.1` above the local Go 1.27.3,
  `run.go` 1.28rc1, 1.27.9, 1.27-beta1 and go1.22 (malformed); `tc_cmp.sh` (four linter sets,
  strict and not) on six of the new cases: 48 of 48. Unchanged output (stdout, stderr, status)
  against the build before on 20 modules (x/tools, x/net, x/sync, uuid and 16 from the module
  cache), `--no-cache` text and JSON, cached cold and warm, `CI=true`, misspell+godot alone,
  revive+gosec: 137 of 137 runs.
  Cost (vgolint's own instructions, best of 3; CPU is user+sys of the whole process tree, the go
  command included; wall; load average 30-55, so wall and CPU are rough):

  | module | warm cache, nothing changed | `--no-cache` | one file edited |
  |---|---|---|---|
  | uuid | 0.125 -> 0.127 G, 0.05 -> 0.07 s CPU | CPU 0.07 -> 0.32 s, wall 0.06 -> 0.27 s | CPU 0.08 -> 0.57 s, wall 0.09 -> 0.32 s |
  | x/sync | 0.123 -> 0.126 G, 0.04 -> 0.05 s | CPU 0.06 -> 0.45 s, wall 0.04 -> 0.17 s | CPU 0.06 -> 0.47 s, wall 0.05 -> 0.17 s |
  | x/net | 0.293 -> 0.292 G, 0.07 -> 0.09 s | CPU 1.08 -> 1.67 s, wall 0.25 -> 0.97 s | CPU 0.23 -> 1.45 s, wall 0.11 -> 0.63 s |
  | x/tools | 0.484 -> 0.472 G (best of 7), 0.11 -> 0.12 s | CPU 1.66 -> 2.97 s, wall 0.36 -> 0.62 s | CPU 0.57 -> 2.64 s, wall 0.18 -> 0.79 s |

  When nothing changed the build check is one marker read (0.3 ms in go_probe, off the critical
  path): vgolint's instructions are within run-to-run noise. Without the cache the go command's
  `go list -export` of every package is the cost (x/tools: 6.5 G instructions of its own, 0.45-0.65
  s alone with Go's build cache warm), overlapped with linting. An edit pays for building the edited
  package and the markers of its importers (`go/ssa/func.go`: ssa itself is compiled, tests
  included), as golangci-lint's own run does.

## Speed

### 2026-12-18: against golangci-lint 2.14.0 on an M1 Max (10 cores)

Default linters (`tools/golangci.yml`), no limits, offline module copies of x/mod, cobra, x/crypto,
x/net, x/tools and x/text; Go 1.27.3. The machine was shared with other sessions (load average 11
to 100), so each number is the best wall time of 3 (hook: 5) and the fewest instructions retired
(`/usr/bin/time -l`, the whole process tree), both tools measured one after the other. This includes
the go command building the linted packages in every run with a types linter (branch
vgolint-drop-in, merged), which golangci-lint's loader does too.

| situation | vgolint | golangci-lint | vgolint faster by (wall) |
|---|---:|---:|---:|
| both caches warm (nothing changed) | under 10 to 100 ms, 0.04-0.38 G | 300-870 ms, 3.5-16.2 G | 43x-63x and more; x/text 7.9x (the go command builds its cgo package every run) |
| cold (vgolint `--no-cache` with an empty cache folder; golangci-lint after `cache clean`)* | 220-1120 ms, 2.7-10.5 G | 1630-8119 ms, 26-98 G | 5.5x-7.9x (instructions 7.7x-13.7x) |
| vgolint `--no-cache` against golangci-lint warm | 110-510 ms, 0.9-12.2 G | 300-870 ms, 3.5-16.2 G | 1.7x-3.2x |
| edit loop: x/net http2/frame.go, html/parse.go; x/text language/language.go | 60, 40, 210 ms | 960, 880, 2460 ms | 16x, 22x, 11.7x |
| pre-commit hook: `run --fix --new-from-patch=P --whole-files ./http2 ./html` on x/net, 2 files edited (`tools/bench_hook.sh`) | 50-60 ms, 1.63 G | 810-880 ms, 10.8-11.2 G | 14.7x-16x |

\* cold: x/mod, cobra, x/crypto, x/net, measured before the merge of vgolint-drop-in. The 2026-11-09 table's 18x-88x was measured on a 2-core VM (not measured again there).

The edit loop and hook rows are with the fast path (vfy.vu, below): the edits are a comment and a
new unexported function, which it finds certain, so the go command builds nothing; x/text's 210 ms
is its cgo package, built every run. Without the fast path they were 290-500 ms (3.5x-4.4x) and
390 ms (1.9x), waiting for `go list -export` to compile the edited packages (the hook's: 0.45 s,
2.0 G, most of it one compile of http2's test variant). An edit it isn't sure of still waits for
that compile. Its soundness was checked with `tools/fast_harness.py`: 7860 seeded mutations of function
bodies and new functions in copies of eight modules, the go command asked about every "certain"
answer: one miss in the first round (a pointer to an interface taken as having its methods), fixed;
none in the 5739 after. Over the module cache's 1079 modules, no package whose bodies it calls
certain fails to build for a reason in a body. An independent attack then found 7 kinds of edit it
wrongly called certain, all where cmd/compile rejects what go/types accepts or where vgolint's parser
was lenient (the language version, print of a struct, size limits, directives before a new function,
Unicode exported names, `a, b++`, `go 1`): each is refused now, with a gocase, and 6646 more
mutations including those classes found no miss.

Where the time goes now: a warm run is reading the sources, hashing them and reading one entry per
package (x/net: 10 ms, 0.20 G). An edit or hook run lints the edited packages again (x/net's
http2: about 50 ms). An uncached run is bound by the linting itself (x/net: 7.3 G, of which imported packages'
loading is about 12%, the target's type check 18%, parsing 8%, staticcheck 36%, govet 12%): its
instructions are about golangci-lint's warm run's, so `--no-cache` can't be 10x faster than
golangci-lint's cache.

What changed (2026-12-18):
- the result cache hits: its keys held the config tree, which held the run's time in seconds
  (goheader's year), so no run read another's entry (x/net warm: 7.4 G to 0.20 G);
- diff runs (`--new`, `--new-from-rev`, `--new-from-patch`, `--whole-files`) and `--fix` use the
  result cache too: an entry holds a package's issues before the diff filter, applied as they're
  gathered, and the diff options and `--fix` are left out of the keys (a hook run with nothing new:
  0.02 G);
- the go command's build context and `go env` answers are kept between runs (`b<key>`, `e<key>`,
  keyed by the go binary's identity, the environment, the go env file, go.mod and go.work): 30 ms
  and 0.25 G less per run; vgolint's own digest for the keys is kept by the binary's identity (13 ms
  of hashing 24 MB);
- a large package (256 KB of source) is linted on two threads when the run has cores to spare
  (twice as many as packages): staticcheck and the linters after it on a helper thread with its own
  type checker (the hook's lint phase 58 to 50 ms, +0.18 G);
- the imported packages' cache entries are read once per run for all workers (they were read by
  each: x/net uncached 7.48 to 7.30 G, x/crypto 6.01 to 5.69 G).

Output is the same byte for byte (stdout, stderr, exit code, the files after `--fix`) as before
these changes, uncached, with a cold cache and with a warm one, text and JSON: 8 modules with the
default linters, 8 with every linter (`default: all`), opt_a and opt_c; and the hook's commands
(patch with `--whole-files`, `--new`, `--new-from-rev`, each with and without `--fix`, with gofmt,
whitespace and godot fixes) on x/net; every package also split on two threads (`VGOLINT_SPLIT=1`).
`tools/gocases.sh`: 204/204.

### 2026-11-09

Wall clock, ms, default linters, no limits, 2-core VM, 2026-11-09 (`tools/bench2.sh`,
`tools/bench_edit.sh`; best of 3, cold runs once). Over the 21 corpus modules and x/net, text,
crypto and mod:

| | vgolint | golangci-lint | vgolint faster by |
|---|---:|---:|---:|
| both caches warm (nothing changed) | 9-99 | 292-1261 | 13x-43x (median 35x) |
| cold (golangci-lint after `cache clean`; vgolint `--no-cache`) | 60-1259 | 2373-26762 | 18x-88x (median 39x) |
| vgolint `--no-cache` against golangci-lint warm | 60-1259 | 292-1261 | 1.0x-5.7x (median 2.7x) |

The edit loop: one file changed, then the module linted again, both caches otherwise warm
(vgolint's cache is per package since 2026-11-09: the edited package and those that import it
are linted again, the rest read):

| module | file | vgolint | golangci-lint |
|---|---|---:|---:|
| dns | msg.go | 313 | 6871 |
| gin | context.go | 194 | 3313 |
| x/text | language/language.go | 786 | 12615 |
| x/text | unicode/norm/normalize.go | 776 | 11679 |
| x/net | http2/frame.go | 295 | 4480 |
| x/net | html/parse.go | 100 | 1544 |

dns and gin are one package each, so an edit there lints it all again. With the whole-run cache
before, x/text took 1261 and 1224 ms and x/net 639 and 652; reading a cache entry per package
costs the no-change run of x/text 99 ms where one entry took 54. Cached and uncached output are
the same byte for byte (stdout, stderr, exit code) on the 21 corpus modules under the four
configs, cold and warm (168 runs), and on x/text, net and dns.

Instructions retired (the measure that holds up on a loaded machine), `--no-cache` against
golangci-lint with an empty cache, 2026-12-11: the long tail (all 35 linters) on x/tools 11.9G against
47.1G, on the standard library 7.3G against 42.3G. The default set's cost didn't change with them
(x/tools 2.97G, std 2.90G, before and after).

Formatters, `fmt -d` over the 2370 files above (instructions retired by the whole process, one
run each; wall times on a loaded machine):

| formatters | golangci-lint | vgolint |
|---|---:|---:|
| gofmt | 10.9 G | 5.4 G |
| goimports | 69.5 G | 11.7 G |
| gofumpt | 23.4 G | 11.7 G |
| gci | 22.5 G | 6.5 G |
| golines | 91.4 G (6.0 s) | 24.4 G (2.0 s) |
| golines, max-len 80, tab-len 8, shorten-comments | 170.6 G (11.3 s) | 40.5 G (3.4 s) |
| gofmt, gofumpt, goimports, gci, golines (max-len 60) | 313.7 G (34.3 s) | 77.0 G (6.4 s) |

goimports with import fixing (2026-12-11): `fmt -d` on the copy of x/tools v0.50.0 with 136 files'
imports dropped or thinned, golangci-lint 2,351.6 G (109.4 s: it scans the module cache again for
every file that misses an import), vgolint 57.8 G (4.7 s: one scan per run, kept). `run` with
goimports alone on x/tools as published: 6.41-6.69 G before, 6.83 G after (+3-6%); the standard set
unchanged (9.85 G).

## Tools

`tools/gd.py` (default linters vs saved golangci-lint findings), `tools/cmp_cfg.py` (any config),
`tools/own_cmp.py` (each repo's own config, default flags, printed blocks), `tools/scen.sh` (one
command line, both tools, stdout/stderr/exit code), `tools/freq_fetch.sh` + `tools/freq_count.py`
(the GitHub config survey), `tools/doccmp.py` (the YAML/TOML/JSON reader against Python's),
`tools/gen_lintersdb.py` and `tools/gen_misspell.py` (generated tables).

## Not done

- A package with a file whose expressions nest over 3000 levels deep (brackets, or about 60000
  operators in one statement) isn't linted: a warning says so, and the go command still builds it
  (golangci-lint lints it). Scopes nested over 1000 deep (blocks, func literals, else-if chains,
  cases) are go/parser's own limit, and vgolint reports them as golangci-lint does ("exceeded max
  scope depth during object resolution", a typecheck issue). Packages nested over 120 levels are
  linted on the main thread, whose stack is 256 MB.
- The long tail (nestif .. zerologlint), where it differs from golangci-lint 2.14.0:
  - Where golangci-lint itself varies from run to run, vgolint picks one answer: varnamelen's,
    tagliatelle's, wsl_v5's and wsl's issues on one line (map order, so which one uniq-by-line keeps), promlinter's order across packages with
    `uniq-by-line: false`, spancheck's two spans in one function, and the order of issues at one
    position when spancheck or promlinter runs together with other linters.
  - golangci-lint's crashes aren't reproduced: varnamelen's `ignore-decls` panic (the warning and
    error lines are, the stack trace line isn't), tagalign on a tag made only of spaces (vgolint
    accepts it), testifylint's go-require on mutually recursive helpers (vgolint stops at depth 50).
  - tagliatelle's "unable to get field name" text where golangci-lint embeds the node's JSON.
  - spancheck: the `[WARN]` lines for invalid signature settings; interface type strings for
    custom regexes leave out parameter names.
  - A bad setting (nilnil, reassign) is reported before loading, golangci-lint reports it after:
    with a load error too, the order differs.
  - wsl_v5's empty removal prints `"NewText":""`, as golangci-lint does without its cache (with
    it, `null`).
  - In files that import "C", JSON `Offset` (golangci-lint counts in cgo's generated file; this is
    vgolint-wide).
- goimports: x/tools' module index (modindex) isn't read; golangci-lint 2.14.0 neither created nor
  read one in these runs (its cache folder stayed empty). GOPATH mode and vendored modules follow x/tools' code but were
  checked on few cases. golangci-lint's map-order ties between standard packages (above).
- `fmt --stdin` (or `generated: disable`) on a file without a package clause: go/format formats it
  as a list of declarations or statements; vgolint warns that it doesn't parse.
- cgo files' formatter issues: the JSON offset (in cgo's output) counts cgo's header and its
  `import "C"` rewrite, not its rewrites of `C.x` references before the issue.
- The build markers (compile errors with the result cache) don't see a change to only the non-Go
  files of an in-module package outside the patterns that a linted package imports (a scoped run,
  `./sub/...`). Runs without the result cache build every package: on x/tools v0.50.0 that is the
  go command's 6.5 G instructions and about 0.45 s of wall time a run (Parity, the go command's
  errors). A `//line` directive in a file that doesn't parse: golangci-lint warns that it can't read
  the named file.
- `config path` and `config verify` with a config error: golangci-lint prints cobra's usage text too,
  vgolint doesn't.
- With several packages failing at once, golangci-lint reports a subset that depends on its
  goroutines' timing (the first failure cancels the packages not yet analyzed); vgolint picks the
  packages it estimates fail first (below), which can differ.
- gocritic's ruleguard with a rules file: files that use `Do` (quasigo), bundles
  (`ImportRules`) or helper functions and imports of fmt/strings/strconv in the rules file aren't
  run (the skipped-linter warning names ruleguard). The filters see vgolint's types: assignability,
  convertibility and Comparable follow the spec's rules without generic type sets, and
  golangci-lint's panic on `Type.Size` of some generic structs isn't reproduced. The `failOn` list's message names the values in Go map order (random in
  golangci-lint). badRegexp on patterns of 64 KiB or more (golangci-lint crashes there).
- `custom` doesn't build (it checks `.custom-gcl.yml`, then stops before the clone and `go build`);
  help colours on a terminal, the hidden `__complete` command, `version --json/--debug` and
  `help linters/formatters --json`; with several schema errors `migrate` lists them in document
  order (golangci-lint's order is random).
- revive: where golangci-lint itself isn't repeatable vgolint picks one outcome (confusing-naming's
  file of a pair, package-naming's file, the file losing type-checking rules' reports to revive's
  first-caller type error, string-format's shared callback, the order of issues at one position);
  `//line` directives (golangci-lint moves revive's issues there); a line comment inside a function
  literal that a message prints (go/printer puts it at a position-dependent place); string-format's
  `"!/"` argument, which panics in revive (golangci-lint exits 3 with a stack trace; vgolint reports a
  setup error); in syntax-only runs (every enabled linter syntax-only, as revive alone), `go list`'s
  load errors (a forbidden internal import) and parse errors aren't golangci-lint's `typecheck`
  issues.
- contextcheck: facts of a package outside the main module that shares the linted packages' root
  (another module under the same `github.com/org/repo` prefix) aren't computed (vgolint has bodies
  only for the main module's packages), so calls into it aren't followed.
- Where golangci-lint's own output varies from run to run, vgolint gives one of its answers:
  bidichk's pick among several characters on one line, and canonicalheader in a package that uses
  both `http.Header` and a method named `Header` (both depend on a Go map's order). err113's
  suggestions for an operand it can't print show `?` where golangci-lint prints pointer values.
- When every enabled linter only needs syntax (funlen, godot, ...), golangci-lint doesn't
  type-check, while vgolint's strict runs still report compile errors as `typecheck` issues.
- govet's non-default analyzers listed under Coverage.
- unparam: where golangci-lint itself varies from run to run, vgolint picks one answer. Two issues
  at one position (a result that is "always X" and "never used") come out of unparam's unstable
  sort in either order, so uniq-by-line keeps either; vgolint keeps "always X". A file in the
  folder that doesn't parse is skipped silently where unparam prints the parse error.
- gosec: rules that depend on the Go version take it from go.mod; gosec's `GOSECGOVERSION`
  variable isn't read. Where gosec keeps issues or `#nosec` ranges in a map (G602, G124, G123, the
  order between two analyzers or two rules on one line, overlapping `#nosec` ranges), golangci-lint
  picks a different issue of a line from run to run; vgolint picks one. Type aliases: go/types
  keeps them and gosec's type checks don't see through them; vgolint's checker resolves them, so
  G119, G121, G123 and G124 read the syntax for the common cases (a parameter or allocation
  written with the alias), not for an alias reached only through other values.
- govet: `loopclosure` before Go 1.22. inline's conversion of a call's result to a qualified type
  (`hash.Hash(x)`) breaks the line after the dot the way go/printer does with positions from the
  callee's compacted file read in the caller's file set; which file golangci-lint's file set
  starts with can change that (seen once, with several golangci-lint runs at once), vgolint
  always breaks. stringintconv names an alias's target where go/types names the alias.
  fieldalignment's fix for a struct with a nested struct whose fields carry line comments: go/printer
  prints those comments in odd places (the node is printed with positions from another file set)
  and vgolint drops them (1 of about 1,100 fieldalignment issues in x/net, x/crypto and x/tools).
- Body-derived analyzer facts from third-party modules.
- `//line` directives aren't followed (one S1006 case).
- Full suggested-fix coverage. Some native fixes combine upstream edits into one replacement.
- exhaustruct and gomodguard (both deprecated): golangci-lint prints its deprecation warnings in
  map order, which changes from run to run; vgolint prints them in one order.
