# Automatic compiler optimizations

Run from the repository root. To compare compilers, build the same sources
with each compiler and alternate runs of the binaries. Compare stdout first.

```sh
mkdir -p out
./vu build tests/targeted/6501_record_dependency.vu -o out/record
for case in join stream read; do
  ./vu build bench/automatic/pipeline/"$case".vu -o out/"$case"
done
time out/record
time out/join
time out/stream
time out/read path/to/a/16MiB/file
```

The read case prints the number of bytes read across eight attempts. For a
16 MiB file expect 134217728. A missing input gives zero. The join and string
cases include construction of the inputs.

To exercise cross-run reuse, run the following command several times from
the same directory. It prints 765354. If an ordinary cached run takes at
least one second, the launcher promotes subsequent runs to optimized builds.
The optimized run can then save the result of the pure loop for the next run.

```sh
time ./vu run bench/automatic/pipeline/repeat.vu
```
