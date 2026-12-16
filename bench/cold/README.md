# First-run benchmarks

Compile the same sources with two compiler binaries and the same C compiler
and standard library. From the checkout root, set BEFORE to the absolute
path of the baseline compiler/vuc. Use the rebuilt ./vu for the candidate.

```sh
export VU_STD="$PWD/std"
d=$(mktemp -d)
"$BEFORE" build bench/cold/join.vu -o "$d/old"
./vu build bench/cold/join.vu -o "$d/new"
python3 bench/cold/compare.py "$d/old" "$d/new" 20000
"$BEFORE" build knip/vknip.vu -o "$d/old-knip"
./vu build knip/vknip.vu -o "$d/new-knip"
python3 bench/cold/repository.py "$d/repo"
python3 bench/cold/compare.py "$d/old-knip" "$d/new-knip" --directory "$d/repo" --reporter json
```

Each sample starts a process and includes initialization, data generation
inside the executable, and any index construction. The driver alternates
order, requires exit status zero and compares stdout and stderr. It does
not warm up either executable or clear the operating system page cache.
The repository fixture is a synthetic import chain, with no external
dependencies, dynamic plugin configs or persistent analysis cache.

## Automatic choices

- Repeated first-match equality scans of a stable record list can index
  direct Int or Str fields. At 48 rows by default, Vu starts counting actual
  comparisons. After four list lengths of work it projects one column into
  contiguous storage and builds a bounded-probe hash table. Duplicate keys
  retain the earliest row. Other fields still scan. The column borrows text
  for the loop lifetime. Mutation, unsupported field representations, small
  inputs or an abandoned build leave the ordinary search available.
- Independent loop iterations doing enough arithmetic inside sqrt or fma
  can use the existing worker pool after effect checks and a timed chunk.
- Copying a string call result with an empty concatenation reuses owned
  storage. A borrowed result still requires a copy.
- Whole-file Linux reads under 1 MiB request room for one extra byte so a
  short read at the expected file size can also indicate end of file.
  Streams, files growing past that size and shorter reads keep looping.
- Default right whitespace trimming checks 16-byte blocks, then scans
  the boundary using the existing ASCII predicate.
- Eligible repeated Int lists of at least 65,536 elements can start packed
  at the known width of the initial value and widen on subsequent writes.
- Single-consumer immutable chars() and codes() bindings followed by an
  immediate loop can stream directly from the string, like split().

Run tests/run_cold.sh for differential checks and generated code checks.
