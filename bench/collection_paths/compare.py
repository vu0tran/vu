"""Compare two Vu checkouts on the collection demonstrations, on macOS."""
import argparse
import json
from pathlib import Path
from time import perf_counter_ns
import subprocess
import tempfile

HERE = Path(__file__).resolve().parent


def measure(command):
    start = perf_counter_ns()
    proc = subprocess.run(['/usr/bin/time', '-l', *command], capture_output=True, check=True)
    elapsed = perf_counter_ns() - start
    lines = proc.stderr.decode().splitlines()

    def metric(label):
        return int(next(line.split()[0] for line in lines if line.endswith(label)))

    return proc.stdout, dict(instructions=metric('instructions retired'),
                             wall_ns=elapsed, rss_bytes=metric('maximum resident set size'))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('before', type=Path)
    parser.add_argument('--runs', type=int, default=9)
    parser.add_argument('--scale', type=int, default=1)
    opts = parser.parse_args()
    if opts.scale < 1:
        parser.error('scale must be positive')
    workloads = dict(join=[120000, 3000 * opts.scale], layout=[400000, 150 * opts.scale],
                     reduction=[400000, 150 * opts.scale], rank=[500000 * opts.scale])
    if opts.runs < 1:
        parser.error('runs must be positive')
    results = {}
    with tempfile.TemporaryDirectory() as temp:
        for name, args in workloads.items():
            samples = {'before': [], 'after': []}
            expected = None
            bins = {}
            for label, root in zip(samples, (opts.before.resolve(), HERE.parents[1])):
                source = 'rank_base' if label == 'before' and name == 'rank' else name
                exe = Path(temp) / label
                bins[label] = [exe, *map(str, args)]
                subprocess.run([root / 'vu', 'build', HERE / (source + '.vu'), '-o', exe],
                               cwd=root, check=True)
                actual = subprocess.check_output(bins[label])
                if expected is None:
                    expected = actual
                elif expected != actual:
                    raise ValueError(f'{name} warmup output mismatch')
            for trial in range(opts.runs):
                for label in list(samples)[::1 if trial % 2 == 0 else -1]:
                    actual, sample = measure(bins[label])
                    if actual != expected:
                        raise ValueError(f'{name} timed output mismatch')
                    samples[label].append(sample)
            results[name] = samples
    print(json.dumps(results, indent=2))


if __name__ == '__main__':
    main()
