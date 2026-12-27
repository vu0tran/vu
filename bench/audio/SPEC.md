# Audio benchmark specification

Render a three-minute electronic instrumental as a stereo master. A project has eight mono
tracks, a pattern sequencer at 120 BPM, independent envelopes and filters, a stereo delay
send and a linked master compressor. The project travels with the benchmark so each
implementation renders identical material without loading files or audio libraries.

## Contract

Render N frames at 48,000 Hz in blocks of B frames, shortening the last block. N ranges
from 1 through 28,800,000. B ranges from 1 through 65,536. The default N is 8,640,000.
The short fixture uses 96,013. B defaults to 511, deliberately out of phase with the
sequencer and delay buffers. A block boundary never resets any state or changes any
sample. Use bounded buffers, independent of N. No prerendered samples, repeated sections
copied from prior output, skipped processing, or discarded channels. Use sequential source
code with no explicit threads. Normal compiler optimizations are allowed.

Both programs take `[N [B [--wav]]]` in that order. Without the last switch, write exactly
one line `audio frames=N checksum=H` to stdout, substituting the decimal frame count and a
signed decimal 64-bit checksum. With it, send that line to stderr and stream a standard
44-byte RIFF/WAVE header followed by all PCM bytes to stdout. The format is PCM 1, two
channels, 48,000 Hz, signed 16-bit little-endian samples in left, right order. Both modes
produce the same interleaved PCM bytes and compute the same checksum. No extra tail.

Use binary64, rounding each operation to nearest, ties to even. No fused operations or
reassociation. Evaluate expressions as written, left to right at equal precedence. All
initial numeric state and buffers are zero, except the hi-hat generator starts at 7.

## Score

Step t starts on frame 6000 × t (sixteenth notes). Set s = t mod 16. Select chord
floor(t / 16) mod 4 from these frequency triples in Hz.

| Chord | Root | Third | Fifth |
|---|---:|---:|---:|
| A minor | 220 | 261.63 | 329.63 |
| F | 174.61 | 220 | 261.63 |
| C | 130.81 | 164.81 | 196 |
| G | 196 | 246.94 | 293.66 |

Within the step, the gate target is 1 when the zero-based frame offset is below the given
duration, 0 otherwise. A dash means that the frequency is unused. Arp selects chord
members by zero-based index from [0, 1, 2, 1, 0, 2, 1, 2] at s mod 8. The pluck picks
[2, 1, 0, 1] at floor(s / 4).

| Track | Frequency | Gate (frames) | Gain | Right pan | Low-pass | Attack | Release | Send |
|---|---|---|---:|---:|---:|---:|---:|---:|
| 0 bass | root / 2 | 5,200 on even s, else 0 | .68 | .50 | .045 | .008 | .001 | .02 |
| 1 pad | root | 6,000 unless s = 15, then 0 | .30 | .20 | .09 | .0005 | .0006 | .25 |
| 2 pad | third | same as 1 | .28 | .80 | .08 | .0005 | .0006 | .25 |
| 3 pad | fifth | same as 1 | .25 | .42 | .10 | .0005 | .0006 | .25 |
| 4 arp | 2 × arp | 3,000 | .23 | .27 | .19 | .01 | .0012 | .50 |
| 5 pluck | 4 × pluck | 1,500 if s mod 4 = 2, else 0 | .24 | .78 | .23 | .02 | .001 | .55 |
| 6 kick | see below | 950 if s mod 4 = 0, else 0 | .95 | .50 | .14 | .04 | .001 | 0 |
| 7 hi-hat | — | 800 if s mod 4 = 2, else 160 | .31 | .62 | .86 | .08 | .004 | .10 |

## Signal path

For each frame, independently per track, update the envelope with
`env += (target - env) * rate` using attack while gated and release otherwise.

- For tracks 0–6, advance phase by frequency / 48000 and subtract 1 if phase reaches 1.
  Kick frequency is `46 + 110 * env * env`. Its phase resets to zero at the start of each
  gated step. Other phases run continuously even through rests. Raw tone is the triangle
  `1 - 4 * abs(phase - 0.5)`. For the three pads only, blend in a sawtooth using
  `0.6 * triangle + 0.4 * (2 * phase - 1)`.
- The hi-hat advances once per frame, including rests. Its generator is
  `seed = (1664525 * seed + 1013904223) mod 2^32`. Set noise to the high 16 bits divided
  by 32768, minus 1. Raw signal is noise minus the previous noise. Save this noise.
- Filter with two cascaded poles at the track's low-pass coefficient a.
  `p += (raw * env - p) * a`, then `q += (p - q) * a`. Set level to `q * gain`.
  Left contribution is `level * (1 - pan)`, right is `level * pan`. In increasing track
  order add each contribution to its dry channel and its product with send to the
  corresponding effects bus. Begin each frame with four zero sums.

Read delayed left and right values L, R from independent circular buffers of 18000 and
12000 frames respectively. Store `sendL + 0.38 * R` in the left buffer and
`sendR + 0.38 * L` in the right before advancing both cursors. Add `0.65 * L` and
`0.65 * R` to the respective dry channels to get the stereo mix.

Let peak be the larger absolute mixed sample. Update one detector as
`det += (peak - det) * rate` with rate 0.012 if peak > det, else 0.0004.
Use gain 1 below or at threshold 0.28 and `(0.28 + (det - 0.28) * 0.25) / det` above.
For each channel multiply the mixed sample by gain, then by 1.7. Clamp to [-1, 1],
multiply by 32767 and truncate toward zero.

Pack the two 16-bit sample bit patterns into one unsigned 32-bit word per frame, left
low, right high. Start H at zero and update `H = H * 1000003 + word` modulo 2^64 in
frame order. Interpret the result as a two's complement signed integer for printing.

## Expected lines

```text
audio frames=96013 checksum=3378539741299686753
audio frames=8640000 checksum=-8743669769244080087
```

The short render spans a full bar and 13 frames of the first chord change. The long render
spans 90 bars. Both checksums are invariant under changes to block size.
