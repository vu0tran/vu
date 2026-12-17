"""Compare the same Vu program with its five rewrites disabled and with Rust."""
import os
from pathlib import Path
import statistics
import subprocess
import tempfile
import time

here = Path(__file__).resolve().parent
vu = os.environ.get('VU', str(here.parents[1] / 'vu'))
cases = [('group', 100000, 80), ('parse', 100000, 40), ('products', 512, 600),
         ('build', 400000, 1), ('translate', 100003, 2001), ('orders', 100000, 20)]
with tempfile.TemporaryDirectory() as temp:
    folder = Path(temp)
    env = os.environ.copy()
    for key in ('VU_BULK', 'VU_WORKLOAD'):
        env.pop(key, None)
    subprocess.run(['cargo', 'build', '--locked', '--release', '--target-dir', temp],
                   check=True, cwd=here, env=dict(env, RUSTFLAGS='-C target-cpu=native'))
    programs = [folder / 'baseline', folder / 'vu', folder / 'release' / 'rows']
    for path in programs[:2]:
        opts = dict(env, VU_BULK='off') if path == programs[0] else env
        subprocess.run([vu, 'build', str(here / 'rows.vu'), '-o', path], check=True, env=opts)
    print('case          baseline ms   Vu ms   Rust ms    vs base   vs Rust')
    for i, (name, size, passes) in enumerate(cases, 1):
        args = [str(i), str(size), str(passes)]
        outputs = [subprocess.check_output([exe, *args]) for exe in programs]
        if len(set(outputs)) != 1:
            raise SystemExit(f'{name} outputs differ: {outputs}')
        times = {p: [] for p in programs}
        for r in range(9):
            start = r % 3
            for exe in programs[start:] + programs[:start]:
                t = time.perf_counter()
                out = subprocess.check_output([exe, *args])
                times[exe].append(1000 * (time.perf_counter() - t))
                if out != outputs[0]:
                    raise SystemExit(f'{name} output changed: {out}')
        a, b, c = [statistics.median(times[p]) for p in programs]
        print(f'{name:12} {a:12.2f} {b:7.2f} {c:9.2f} {a / b:9.2f}x {c / b:8.2f}x', flush=True)
