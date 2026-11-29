# Idea: `@cache` for pure functions, results kept across runs

Status: design note plus a hand-written prototype (`memo_proto.vu`). Nothing in the compiler.
Written in a 10-minute time box. Numbers below that weren't measured say so.

## Syntax

```
@cache
fn lint_file(text: Str, cfg: Cfg) -> [Diag]:
  ...
```

The checker accepts `@cache` only when the function is pure in the sense Vu already checks:
no capability parameters (`Fs`, `Os`, `Net`, `Ffi`...), no `var` parameters, no channels or
tasks, and every function it calls is pure by the same rule. Argument and result types must be
serializable (what `to_json`/`from_json` accept: Int, Float, Bool, Str, lists, maps, optionals,
structs and enums of those). A failing function (`!T`) caches its error too; a panic caches
nothing. The cached call needs somewhere to keep results, so the caller passes the store
explicitly, which keeps capabilities visible: `lint_file(text, cfg, cache: mc)` where
`mc = memo_store(fs, "vlint")`. Without `cache:` the call is an ordinary call.

## Key

`sha256` of, length-prefixed so different inputs can't concatenate to the same bytes:

1. `vu-memo1` and the compiler's own identity (the seed's hash, or `vuc --version` plus build hash);
2. the function's body hash: the hash of its generated C and, transitively, of every function it
   calls (call graph SCCs hashed together), plus the runtime templates it uses and the consts it
   reads. The compiler knows all of this at `gen_fn` time; it emits the result as a string
   constant beside the function. Editing an unrelated function doesn't change the key; editing
   a helper `lint_file` calls does;
3. the C compiler and flags only if they can change results (floats under `-ffast-math`); by
   default left out, since Vu's generated C is meant to mean one thing;
4. each argument's canonical serialization: a binary form (tag, length, bytes; maps in key order)
   rather than `to_json`, because JSON's float printing and map order would need pinning anyway.
   For a big `Str` argument the bytes are hashed, not stored.

## Store

- Location: `$XDG_CACHE_HOME/vu-memo/<name>/<k[0..2]>/<k>` (`~/.cache/...`), overridable per
  store; `VU_MEMO=0` turns every store off (as `VLINT_VTSC_CACHE=0` does now).
- Record: `vumemo1 KEY LEN\n` + the result's serialization; a load checks the header and length,
  anything else is a miss. A result decoded with a type mismatch is a miss (can't happen unless
  the key's body hash is wrong).
- Concurrency: write to a temp file beside it and rename (as `lcache.save` does). Two processes
  computing the same key write identical bytes, so the race is harmless; no locks. Workers forked
  by vlint share the folder with no coordination.
- Eviction: none during a run. `vu memo gc NAME --max 500MB` (or on every Nth store) deletes by
  atime/mtime oldest first; records from old body hashes are never read again and age out. CI
  restores and saves the folder like any other cache (actions/cache keyed by branch).

## What vlint already does by hand (ts/NOTES.md, "Warm runs")

- `--cache` (`ts/lcache.vu`, 397 lines plus C glue): per file, keyed by the file's stat (size,
  times, inode) and a content hash, with a config key from the executable's bytes + VERSION +
  options. This is close to `@cache fn lint_file(text, cfg)`: the build key and config key become
  the body hash and `cfg`; the encode/load/checksum/rename code (about 100 lines) goes away.
- vtsc file cache (`$XDG_CACHE_HOME/vlint/vtsc-files`, `tsprog.check_conf`): keyed by the stat of
  every path the check read or looked for. A pure memo does not replace this: a type-aware check
  of one file depends on its imports' declarations, so its key must include those (what
  `tsprog.file_keys` computes). With `@cache` the result store simplifies, but the dependency key
  stays hand-written: `@cache fn check_file(text: Str, deps_key: Str, cfg: Cfg)`.
- tsconfig cache (`tsprog.read_tsconfig`, `lprobe`): it caches *file system questions* (folder
  listings, paths looked for). Those aren't pure inputs; `@cache` can't express it at all.

So: roughly one of three caches is a natural fit, one becomes simpler, one is out of reach.
The stat shortcut also matters: stat-checked caches answer without reading files; a
content-addressed key must read and hash every input. That costs little next to linting (sha256
in C runs at hundreds of MB/s, not measured here) but is not free; the existing code notes that
hashing a 16 MB executable cost 7-11 ms per invocation, which is why `exe_hash` uses the linker's
build UUID.

## CI win (estimate, not measured)

The useful property in CI is that content keys survive a fresh checkout: new inodes and times
make stat-keyed records miss. (Whether lcache's content-hash fallback already covers this was not
checked.) From ts/NOTES.md's measurement of one repository: cold about 280 cpu-s / 32 s wall, warm
(all three caches) 2.6 s / 7.6 cpu-s. For a PR touching 1-2% of files, a content-keyed run would
do the warm path plus the changed files plus, for type-aware rules, their importers; my guess is
5-10 s wall against 32 s, i.e. most of the warm win, provided the cache folder is restored. That
is no better than vlint's hand-built caches when they hit; the gain is that any Vu program gets
it by adding one annotation, and that correctness rests on the purity check plus the body hash
instead of each tool's own invalidation code.

## Risks

- The body hash must include everything that can change the result: transitive callees, consts,
  runtime templates, the compiler version. Missing one gives silently stale results, the worst
  failure for a linter. Including the whole compiler identity is the safe default (every
  compiler rebuild invalidates all records).
- Floats: results must serialize exactly (hex floats or raw bits, not shortest decimal).
- Small functions: a store read costs a syscall or three; `@cache` on anything under about
  100 microseconds of work loses. The compiler can't know that, so it's the author's call.
- Disk growth without `gc`.

## Prototype

`memo_proto.vu`: the code the compiler would emit for `@cache fn slow_upper(text: Str) -> Str`,
written by hand (key = sha256 of version, name, a placeholder body hash and the argument; record
with header and length check; temp file and rename). Measured on this machine (macOS, 50 calls
of about 3.6 KB each, `XDG_CACHE_HOME` in scratch): `VU_MEMO=0` 40 ms; first run 53 ms (computes
and stores 50 records, 200 KB); later runs 1-2 ms, same output (`148200`). Not run under
`tests/try.sh` (sanitizers), no targeted tests.
