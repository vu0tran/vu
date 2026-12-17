"""Time the complete intent programs on Linux or macOS, with no counter tools."""
import os
from pathlib import Path
import platform
import statistics
import subprocess
import tempfile
import time

here = Path(__file__).resolve().parent
src = here.parent / 'intent'
vu = os.environ.get('VU', str(here.parents[1] / 'vu'))
rounds = int(os.environ.get('ROUNDS', 21))
native = '-mcpu=native' if platform.machine() in ('arm64', 'aarch64') else '-march=native'
variants = {'groupsum': ('fx',), 'distinct': ('fx',), 'topk': ('heap', 'select')}


def build(folder, name):
    programs = {}

    def add(label, command, **overrides):
        exe = folder / f'{name}-{label}'
        env = os.environ.copy()
        env.pop('VU_BULK', None)
        env.update(overrides)
        subprocess.run([*command, '-o', exe], check=True, env=env)
        programs[label] = exe

    add('Vu', [vu, 'build', src / f'{name}.vu'])
    add('off', [vu, 'build', src / f'{name}.vu'], VU_BULK='off')
    add('C', [os.environ.get('CC', 'cc'), '-O3', native, src / f'{name}_best.c'])
    for suffix in ('', *variants[name]):
        stem = f'{name}_{suffix}' if suffix else name
        add(suffix or 'Rust', ['rustc', '--edition', '2021', '-O', '-C', 'target-cpu=native',
                               '-C', 'codegen-units=1', src / f'{stem}.rs'])
    return programs


def measure(programs, name, count, mode):
    labels = list(programs)
    samples = {k: [] for k in labels}
    reference = None
    for i in range(rounds + 1):
        shift = i % len(labels)
        for label in labels[shift:] + labels[:shift]:
            start = time.perf_counter_ns()
            out = subprocess.check_output([programs[label], str(count), str(mode)])
            ms = (time.perf_counter_ns() - start) / 1e6
            if reference is None:
                reference = out
            if out != reference:
                raise ValueError((name, count, mode, label, out, reference))
            if i:
                samples[label].append(ms)

    def summary(k):
        median = statistics.median(samples[k])
        mad = statistics.median(abs(x - median) for x in samples[k])
        return f'{k} {median:.2f} ±{mad:.2f}'

    print(name, count, mode, ' | '.join(map(summary, labels)), flush=True)


if __name__ == '__main__':
    print(f'{rounds} rounds after one warm-up, median and median absolute deviation in ms')
    with tempfile.TemporaryDirectory() as tmp:
        for name in variants:
            binaries = build(Path(tmp), name)
            cases = [(3_000_000, mode) for mode in range(3)]
            if name == 'groupsum':
                cases.extend([(1_000_000, 1), (4_000_000, 2), (10_000_000, 1), (10_000_000, 2)])
            for count, mode in cases:
                measure(binaries, name, count, mode)
