"""Validate PCM at three block sizes, then time the two renderers without file I/O."""
import argparse
import io
from pathlib import Path
import re
import statistics
import struct
import subprocess
import sys
import time
import wave

GOLDEN = {96013: 3378539741299686753, 8640000: -8743669769244080087}
DARWIN = sys.platform == "darwin"


def expected(n):
    return f"audio frames={n} checksum={GOLDEN[n]}\n".encode()


def verify_audio(work):
    n = 96013
    reference = None
    for engine in ("vu", "rust"):
        for size in (1, 511, 65536):
            p = subprocess.run([work / engine, str(n), str(size), "--wav"],
                               capture_output=True, check=True)
            if p.stderr != expected(n):
                sys.exit(f"{engine} block {size} failed checksum: {p.stderr!r}")
            if reference is None:
                reference = p.stdout
                with wave.open(io.BytesIO(reference)) as w:
                    if (w.getnchannels(), w.getsampwidth(), w.getframerate(),
                        w.getnframes()) != (2, 2, 48000, n) or len(reference) != 44 + 4 * n:
                        sys.exit("Unexpected WAV format")
                    h = 0
                    for (word,) in struct.iter_unpack("<I", w.readframes(n)):
                        h = (h * 1000003 + word) & 0xffffffffffffffff
                    if h != GOLDEN[n]:
                        sys.exit("WAV samples disagree with the printed checksum")
            elif p.stdout != reference:
                sys.exit(f"{engine} block {size} produced different WAV bytes")
    print("PCM and WAV checks passed at block sizes 1, 511 and 65536.")


def measure(binary, n, size):
    cmd = [binary, str(n), str(size)]
    if DARWIN:
        cmd = ["/usr/bin/time", "-l", *cmd]
    start = time.perf_counter()
    p = subprocess.run(cmd, capture_output=True)
    wall = time.perf_counter() - start
    if p.returncode:
        sys.exit(f"{binary.name} exited with {p.returncode}: {p.stderr.decode()}")
    if not re.fullmatch(rb"audio frames=" + str(n).encode() + rb" checksum=-?[0-9]+\n", p.stdout):
        sys.exit(f"Unexpected output from {binary.name}: {p.stdout!r}")
    instructions = None
    if DARWIN:
        m = re.search(rb"(\d+)\s+instructions retired", p.stderr)
        if not m or int(m[1]) == 0:
            sys.exit(f"macOS did not report retired instructions: {p.stderr.decode()}")
        instructions = int(m[1])
    return p.stdout, wall, instructions


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("work", type=Path)
    parser.add_argument("frames", nargs="?", type=int, default=8640000)
    parser.add_argument("runs", nargs="?", type=int, default=3)
    parser.add_argument("block_size", nargs="?", type=int, default=511)
    args = parser.parse_args()
    if not (1 <= args.frames <= 28800000 and 1 <= args.block_size <= 65536 and args.runs >= 1):
        parser.error("Use 1–28800000 frames, 1–65536 frames per block and at least one run")
    verify_audio(args.work)
    want = expected(args.frames) if args.frames in GOLDEN else None
    results = {"vu": [], "rust": []}
    for trial in range(args.runs):
        order = ("vu", "rust") if trial % 2 == 0 else ("rust", "vu")
        for engine in order:
            line, wall, instructions = measure(args.work / engine, args.frames, args.block_size)
            if want is None:
                want = line
            elif line != want:
                sys.exit(f"{engine} checksum mismatch, wanted {want!r}, got {line!r}")
            results[engine].append((wall, instructions))
    print(want.decode().strip(), f"block={args.block_size} runs={args.runs}")
    for engine, samples in results.items():
        seconds = statistics.median(t for t, _ in samples)
        score = "unavailable"
        if DARWIN:
            score = f"{statistics.median(i for _, i in samples) / 1e9:.4f} G"
        print(f"{engine:<5} median instructions {score:>12}   median wall {seconds:.4f} s")


if __name__ == "__main__":
    main()
