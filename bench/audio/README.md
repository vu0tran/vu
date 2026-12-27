# Audio · offline stereo rendering

Render a three-minute electronic track from a built-in score. The result can go straight
to a WAV player. The same code in benchmark mode renders every sample into a reusable PCM
buffer and sends only the checksum to stdout.

This tests sustained floating-point work with state carried from sample to sample. Eight
mono voices drive a stereo mixer, a pair of cross-fed delay lines and a linked compressor.
Odd block sizes make oscillator, gate and feedback boundaries land inside buffers.
[The specification](SPEC.md) includes the project, signal path and expected checksums.

## Run

Use the normal Vu compiler, rustc with the 2021 edition, Bash and Python 3.8 or later.
Neither renderer needs external libraries. From the repository root run

```sh
bench/audio/run.sh                  # 8,640,000 frames, three trials, 511 frames per block
bench/audio/run.sh 96013 1          # short fixture
bench/audio/run.sh 8640000 5 256    # five trials at another block size
```

The runner compiles [Vu](vu/audio.vu) with `vu build` and [Rust](rust/audio.rs) with
`rustc -O`. Set `VU` to an alternate compiler path to compare compiler revisions.
Before timing, it compares complete WAV files for 96,013 frames at three block sizes,
validates the header and recomputes the checksum from the sample bytes. Trials alternate
which language runs first. Every timed run must match the expected checksum for a standard
fixture. At other lengths the first run establishes a reference and every other run must
match it.

The score is median instructions retired, measured by macOS `/usr/bin/time -l`.
Other systems report wall time only. The wall clock includes process startup and the
timer wrapper where used. Compilation, validation and WAV file output are outside timing.
Treat wall times on a busy system as approximate.

## Listen

```sh
./vu build bench/audio/vu/audio.vu -o /tmp/vu-audio
/tmp/vu-audio 8640000 511 --wav > studio.wav
```

This creates a 48 kHz, 16-bit stereo WAV and prints the checksum to stderr.
Use 384000 frames for a short preview of the four chords.

## Keep the workload fixed

The spec was written first, then the Vu program, then the Rust reference. Keep the two
renderers and the fixture unchanged when comparing compiler improvements. A change to the
workload or arithmetic needs a new baseline. In particular, reassociating operations or
fusing multiply-adds can change the sample stream even when the result sounds identical.

## Initial measurement

On an Apple M1 Max, with the Vu compiler from `836fc60fc`, the default three-minute render
and five alternating trials, Vu retired 5.5742 G instructions and Rust retired 5.0390 G
(medians). The corresponding median wall times were 0.7812 s and 0.4348 s on a busy host.
The complete WAV files matched byte for byte with 511-frame blocks in Vu and 512 in Rust.
Keep both renderers and the score fixed when evaluating compiler changes.
