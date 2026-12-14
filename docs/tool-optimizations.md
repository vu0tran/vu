# Automatic optimizations for repository tools

Use the normal build command. No source annotations or application-specific
paths are required. Use `vu build --explain app.vu` for loop decisions and
`VU_MEMO_REPORT=auto` at build time for cache eligibility.

## String and map operations

- Repeated copies of identifier-shaped strings from 17 to 32 bytes can share
  immutable bytes. The process has 1024 slots. A repeated fingerprint admits
  a candidate, full byte comparison determines equality, and collisions fall
  back to a copy. Admitted bytes remain until process exit. Appending to
  shared text obtains writable storage as for static text.
- First-match searches over a stable list of strings can index startswith
  and endswith by the first or last byte. Separate tables preserve source
  order. Each is built after four list lengths of comparisons. Identical
  leading bytes limit the benefit. Empty needles match the first element.
- A read-only map probe with two concatenated string variables uses up to
  128 bytes of scratch storage. For an interpolated key followed immediately
  by a membership check that returns on a hit, the key can stay in the
  current block's buffer through that check. The miss path promotes it to
  owned storage. Long keys still use the heap.
- Left whitespace stripping uses the vector scanner already used by split.
  Whitespace remains ASCII. Linux gives the kernel a sequential access hint
  on whole-file reads of regular files of at least 1 MiB where supported.

## Repeated work and graph data

Pure functions taking a short string and returning Int or Bool can join the
existing adaptive memoization pass when their nested loops meet its work
threshold. Keys over 64 bytes bypass this cache. It is local to a process.

An indirect gather such as `out.push(values[edges[i]])` qualifies for the
existing parallel cost test if it passes dependence and effect analysis.
The runtime times the first chunk. Traversals with shared mutable visited
sets keep their original ordering. Eligible integer lists of at least 262144
elements whose endpoints look like node indices are considered for packing
at loop exit. Vu checks the entire range of values first and widens on demand.

## Repeated compiler checks

Plain `vu check` on programs with at least 12 modules automatically uses
the incremental checker when an absolute user cache directory and a readable
compiler binary are available. The cache under `$XDG_CACHE_HOME/vu/checks`
(or `~/.cache/vu/checks`) stores file paths, grants and hashes. Compiler
changes invalidate it. Only a successful check publishes a new state. A
repeat with identical paths, grants and content hashes skips function bodies. A
single changed file with stable declarations can be checked in isolation.
Changes to multiple files, file order, signatures or grants require a full
check. Explicit state, focus, editor buffers and report requests are separate.
Use `VU_INC_TRACE=1` for decisions and `VU_AUTO_CHECK=off` for a comparison.

This persistence is specific to compiler checks. It does not cache the
external inputs of applications or assume a stable filesystem during a run.

## Validation

Run `tests/run_tool_speed.sh` to compare normal and debug output on one
and four threads and check generated code, key length boundaries and
cross-process invalidation. Use `VKNIP_PHASES=1` for separate measurements
of an installed vknip on a representative checkout.

For a synthetic, mixed hit/miss path benchmark, emit C from
`bench/tool_speed/paths.vu` and build it twice with the same flags.
Setting `VU_LIX_MINS` to `2147483647` at C compile time disables the
adaptive string index. Both executables should print 486057 with the
default 8192 paths and 2048 queries.
