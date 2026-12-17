"""Compare release builds on service kernels. Optionally set BEFORE to a prior compiler."""
import os
from pathlib import Path
import statistics
import subprocess
import tempfile
import time

here = Path(__file__).resolve().parent
vu = os.environ.get('VU', str(here.parents[1] / 'vu'))
before = os.environ.get('BEFORE')
rounds = int(os.environ.get('ROUNDS', '15'))
cases = [('headers', 3_000_000), ('log fields', 1_500_000), ('keywords', 24_000_000),
         ('pure key', 1_500_000), ('scratch', 150_000), ('page', 50),
         ('paths', 1_500_000)]


def measure(programs):
    print(f'{rounds} measured rounds, including process startup. '
          + ('BEFORE compiler' if before else 'VU_WORKLOAD=off') + ' as baseline.')
    print('case          baseline ms     Vu ms   Rust ms    vs base   vs Rust')
    for i, (name, n) in enumerate(cases, 1):
        samples = {exe: [] for exe in programs}
        expected = None
        for r in range(rounds + 1):
            start = r % len(programs)
            for exe in programs[start:] + programs[:start]:
                t = time.perf_counter_ns()
                got = subprocess.check_output([exe, str(i), str(n), 'Mosaic-View'], timeout=60)
                elapsed = (time.perf_counter_ns() - t) / 1e6
                if expected is None:
                    expected = got
                if got != expected:
                    raise SystemExit(f'{name} mismatch in {exe}: {got!r} vs {expected!r}')
                if r:
                    samples[exe].append(elapsed)
        a, b, c = [statistics.median(samples[p]) for p in programs]
        print(f'{name:12} {a:12.2f} {b:9.2f} {c:9.2f} {a/b:9.2f}x {c/b:8.2f}x', flush=True)


if __name__ == '__main__':
    with tempfile.TemporaryDirectory() as temp:
        programs = [Path(temp) / name for name in ('base', 'vu', 'rust')]
        env = {k: v for k, v in os.environ.items() if k not in ('VU_WORKLOAD', 'VU_BULK')}
        for compiler, target in zip([before or vu, vu], programs):
            opts = dict(env, VU_WORKLOAD='off') if not before and target == programs[0] else env
            subprocess.run([compiler, 'build', here / 'services.vu', '-o', target], env=opts, check=True)
        subprocess.run(['rustc', '-O', '-C', 'target-cpu=native', '-C', 'codegen-units=1',
                        here / 'services.rs', '-o', programs[2]], check=True)
        measure(programs)
