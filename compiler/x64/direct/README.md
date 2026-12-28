# Direct Vu backend

To compile a program of your own (Linux on x86-64 or ARM64, or a Mac):

    sh compiler/x64/direct/compile.sh hello.vu        # makes ./hello

Experimental build of vknip for x86-64 Linux, ARM64 Linux and ARM64 macOS (arm64.vu lowers the
x86-64 text this backend writes: see [HANDOFF.md](HANDOFF.md)). The compiler and application source
revision is vu0tran/vu at 9490781726d809729b27436195c01710c3909f66. Start with [HANDOFF.md](HANDOFF.md) for the active performance targets.
The normal Vu driver is unchanged.

## Implementation

* front.sh builds a private copy of the Vu checker with expression type
  retention enabled. front.vu calls the stock checker with C output off and
  writes a checked tree in preorder. The normal checker still contains logic
  shared with the stock C generator.
* emit.vu reads those trees. It builds function, field and enum tables and emits
  GNU x86-64 assembly directly. It implements the calling convention, control
  flow, closures, worker thunks, record layout, inlining of small functions,
  the allocator, string comparisons and hashing.
* emit.vu relies on Vu's rules instead of alias analysis. A loaded path such as
  a.b[i].c is kept until this function assigns to it, passes it with & or calls
  a method that changes it (path, kill). A list, map or struct held by a local
  nothing takes from is freed when its scope ends (escapes, dropvalue).
* regalloc.vu parses each function's assembly, computes liveness, colors the
  stack slots into registers, removes redundant moves and unreachable code, and
  turns runs of tests against constants into jump tables.
* A function named on emit's command line runs in a scratch region: everything
  it allocates goes when it returns, but for its result, which is copied out.
  build.sh does this for extract.analyze_tc and says why it is safe. The region
  also takes the C runtime's allocations (--wrap=malloc).
* support.vu implements ordered hash tables, lists, stable sorting and typed
  JSON conversions. The direct emitter recognizes its word operations as
  intrinsics. Their declarations in support.vu are for the checker.
* build.sh compiles both Vu inputs from source on every invocation and runs
  GNU as. In parallel, runtime.sh builds the existing handwritten runtime and
  FFI sources with GCC and exports local symbols with GNU objcopy. GCC drives
  the final system link. There is no generated application C, LLVM IR, bitcode,
  C++ reader or LLVM fallback. The compiler bootstrap still uses stock vuc,
  which normally relies on a C compiler.
* The experiment
  uses the System V ABI, GNU binutils, Linux TLS and non-PIE linking.

## Reproduce

Use a clean checkout of the revision above on Linux x86-64 with GCC, GNU
binutils and Python 3. Run the first shell script below once to build the compiler tools. The script bootstraps
compiler/vuc from the checkout if needed.

```sh
d=compiler/x64/direct
sh "$d/front.sh"
sh "$d/smoke.sh"
sh "$d/build.sh" /tmp/vknip-native
/tmp/vknip-native --version
```

For the LLVM comparison, use stock vuc with Clang 19 on PATH and provide
the unpacked npm package pdf-lib 1.17.1 including its published sources,
declarations and JavaScript. Omit the last option to run just the generated
projects. Use disposable output paths.

```sh
d=compiler/x64/direct
CC=clang-19 python3 "$d/measure.py" llvm -o /tmp/vknip-llvm
python3 "$d/measure.py" native --runs 5 -o /tmp/vknip-native
python3 "$d/check.py" /tmp/vknip-native /tmp/vknip-llvm
python3 "$d/bench.py" /tmp/vknip-native /tmp/vknip-llvm --runs 21 --pdf-lib /path/to/pdf-lib
python3 "$d/paired.py" /path/to/pdf-lib /tmp/vknip-llvm /tmp/vknip-native
python3 "$d/stress.py" /tmp/vknip-native /tmp/vknip-llvm
python3 "$d/stress.py" /tmp/vknip-native /tmp/vknip-llvm --memory 200,1000,4000
python3 "$d/fuzz.py" --seed 1 --batches 12 --cases 25 --known
```

## Limits

Use trusted inputs and disposable projects for testing. This is a prototype
for this source tree. It is not a general-purpose replacement for vuc.
build.sh lists vknip's three C dependencies explicitly; compile.sh takes a program's own from its extern
blocks. The emitter has its own pointer-based value representation.

`python3 sweep.py tests` runs the repository's own tests (tests/targeted and tests/modules) through it: on 2026-12-27, of 2,296 programs, 2,269 were right, 27
were refused and none was compiled wrongly (ARM64 macOS; x86-64 not run since this grew).
A refusal names what it can't do and stops the build. That sweep is only as good as the tests: a program can
still be compiled wrongly.

Integer overflow, shifts past 63, a Byte or Int32 that doesn't fit, a Float too large for an Int, missing
keys and indexes stop the program, as in vuc's builds, but the message doesn't say which it was or where.
Among what's refused: Shared's unique() (handles aren't counted here), TLS, a connection where nothing would close it
(in a list, a map, a channel, an enum, a closure or a generic type; std's http needs both), `if` with several bindings, and unordered loops' packed spans. C that gets a Str it
keeps (`own Str`), a list it changes other than numbers' and bytes', or more than eight Floats is refused too.
A handle of C's (a type in an extern block) isn't freed when its variable ends, so what its drop function does
doesn't happen. par loops run on one thread.

Values that closures hold are never freed (bench/design/hof2 runs out of memory).
A text stored in more than one place is never freed, so watch mode and very
large workspaces still accumulate memory. Avoid
file-changing modes such as --fix, which are untested.
See RESULTS.md and measurements for timing details.
