# Compiler optimization probes

Build the same source with a baseline and a candidate compiler. Each program prints a deterministic checksum or count. Check that both outputs agree before comparing times. Use a release build, since debug builds omit several compiler passes.

```sh
compiler/build.sh
for name in join delta intern schema gpu; do
  ./vu build "bench/next/$name.vu" -o "/tmp/$name" --emit-c "/tmp/$name.c"
  "/tmp/$name"
done
```

| Probe | Eligible code | Fallback |
| --- | --- | --- |
| join | Repeated integer equality joins over a stable list with an immutable named probe. The index links matching positions in input order. | Small inputs, mutable probes, nonmatching loop shapes and abandoned hash builds use scans. |
| delta | A local string grows by appending, and a range loop reads the count of one literal byte. State records a length and a count, so reallocations are safe. | Other uses or writes disable the rewrite. |
| intern | An unescaped ASCII JSON string exactly matches a short literal used in a comparison. Up to 256 program literals of 1–32 bytes are candidates. | No input is retained in the dictionary. A miss follows normal decoding. |
| schema | A typed JSON object with 3–64 fields. Per-thread predictions remember which field followed each previously decoded field. | Punctuation and the entire key have to match. On a miss, the ordinary decoder reads the same bytes. |
| gpu | Independent full-list loops on an ordinary local list of Int, with a private accumulator updated for 32–4096 constant iterations using wrapping arithmetic and bitwise operators. | Ordinary builds use the CPU. A target build also uses the CPU below 65,536 entries or with no OpenMP device. |

## Testing an accelerator

Use a compiler with OpenMP target support and its GPU offload toolchain installed. The runtime and driver must expose the device to OpenMP. This is experimental and opt-in. The compiler recognizes the loop from the source. No annotation is needed.

```sh
CC=gcc VU_GPU=1 ./vu build bench/next/gpu.vu -o /tmp/device
OMP_TARGET_OFFLOAD=MANDATORY /tmp/device
```

Check the runtime's device trace or a GPU profiler to verify offload. The device-count guard can still select the CPU before entering an OpenMP region. The test below forces the outlined target loop on the host and checks the reference calculation on both sides of the cutoff. This only tests semantics.

```sh
CC=gcc VU_GPU=1 VU_CDEFS=VU_GPU_TEST_HOST ./vu build tests/targeted/5826_gpu.vu -o /tmp/outlined
OMP_NUM_THREADS=4 OMP_TARGET_OFFLOAD=DISABLED /tmp/outlined
```
