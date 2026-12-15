"""Run two freshly built executables in alternating order, checking every result."""
import argparse
import statistics
import subprocess
import time


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--pairs', type=int, default=9)
    parser.add_argument('before')
    parser.add_argument('after')
    parser.add_argument('args', nargs=argparse.REMAINDER)
    args = parser.parse_args()
    if args.pairs < 1:
        parser.error('need at least one pair')
    elapsed = [[], []]
    expected = None
    for i in range(args.pairs):
        for j in (i % 2, 1 - i % 2):
            command = [[args.before, args.after][j], *args.args]
            start = time.perf_counter_ns()
            result = subprocess.run(command, check=True, capture_output=True)
            elapsed[j].append((time.perf_counter_ns() - start) / 1e6)
            output = result.stdout, result.stderr
            if expected is None:
                expected = output
            if output != expected:
                raise SystemExit(f'output differs on {command}')
    a, b = map(statistics.median, elapsed)
    print(f'{args.pairs} fresh processes each, identical output')
    print(f'before {a:.3f} ms, after {b:.3f} ms, ratio {a/b:.2f}x')


if __name__ == '__main__':
    main()
