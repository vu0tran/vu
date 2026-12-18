"""Time a file-based line-length check. BEFORE optionally points to a previous vu."""
import os
from pathlib import Path
import statistics
import subprocess
import tempfile
import time

here = Path(__file__).resolve().parent
root = here.parents[1]


def measure(work):
    doc = work / 'text.md'
    data = (root / 'CHANGELOG.md').read_bytes() + (root / 'SPEC.md').read_bytes()
    doc.write_bytes(data)
    lines = data.decode('utf-8').split('\n')
    lengths = [len(x) for x in lines if len(x) > 100 and 'http' not in x]
    want = f'{len(lengths)} {sum(lengths)}\n'.encode()
    print(f'{len(lines)} lines, {len(lengths)} long lines, {sum(lengths)} characters')
    programs = []
    for label, compiler in [('before', os.getenv('BEFORE')), ('vu', os.getenv('VU', root / 'vu'))]:
        if compiler:
            out = work / label
            subprocess.run([compiler, 'build', here / 'text_lines.vu', '-o', out], check=True)
            programs.append(out)
    rust = work / 'rust'
    subprocess.run(['rustc', '-O', '-C', 'target-cpu=native', '-C', 'codegen-units=1',
                    here / 'text_lines.rs', '-o', rust], check=True)
    programs.append(rust)
    samples = {exe: [] for exe in programs}
    for i in range(22):
        start = i % len(programs)
        for exe in programs[start:] + programs[:start]:
            t = time.perf_counter_ns()
            got = subprocess.check_output([exe, doc])
            ms = (time.perf_counter_ns() - t) / 1e6
            if got != want:
                raise SystemExit(f'{exe.name} returned {got!r}, expected {want!r}')
            if i:
                samples[exe].append(ms)
    for exe, values in samples.items():
        median = statistics.median(values)
        mad = statistics.median(abs(t - median) for t in values)
        print(f'{exe.name:8} {median:.3f} ms, MAD {mad:.3f} ms')


if __name__ == '__main__':
    with tempfile.TemporaryDirectory() as tmp:
        measure(Path(tmp))
