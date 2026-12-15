"""Run python3 bench/text_scan/compare.py /path/to/old/vuc ./vu from repo root.
Linux/glibc, fresh processes with a warm filesystem cache. Includes file I/O.
"""
import os
from pathlib import Path
import statistics
import subprocess
import sys
import tempfile
import time

here = Path(__file__).resolve().parent
os.environ['VU_STD'] = str(here.parents[1] / 'std')
cases = [
    ('CSV rows', 'count', '\r\n', b'123,2026-01-05,bellevue,42.50\r\n'),
    ('HTTP fields', 'count', ': ', b'Host: example.org\r\nAccept: */*\r\nConnection: keep-alive\r\n'),
    ('URL schemes', 'count', '://', b'https://example.org/api/v1/health\n'),
    ('HTML comments', 'count', '<!--', b'<div><!-- heading --><h1>title</h1></div>'),
    ('HTTP boundaries', 'count', '\r\n\r\n', b'GET / HTTP/1.1\r\nHost: example.org\r\n\r\n'),
    ('missing marker', 'rfind', '::', b'user=demo level=info location=/home/vu\n'),
    ('last slash', 'rfind', '/', b'user=demo level=info location=/home/vu\n'),
    ('XML entries', 'split', '</entry>', b'<entry>' + b'<key>x</key><value>y</value>' * 8 + b'</entry>'),
    ('CSV split', 'split', '\r\n', b'123,2026-01-05,bellevue,42.50\r\n'),
]

with tempfile.TemporaryDirectory() as tmp:
    data = Path(tmp) / 'input'
    binaries = [Path(tmp) / x for x in ('old', 'new', 'C')]
    old, new = sys.argv[1:]
    for compiler, binary in zip((old, new), binaries):
        subprocess.run([compiler, 'build', here / 'scan.vu', '-o', binary], check=True)
    subprocess.run(['cc', '-O3', '-march=native', here / 'scan.c', '-o', binaries[2]], check=True)
    print('median ms             old        new          C')
    for name, op, sep, row in cases:
        raw = row * (8 * 1024 * 1024 // len(row))
        data.write_bytes(raw)
        needle = sep.encode()
        expected = raw.rfind(needle) if op == 'rfind' else raw.count(needle)
        if op == 'split':
            expected = len(raw) - expected * len(needle)
        samples = {b: [] for b in binaries}
        for i in range(12):
            k = i % 3
            for b in binaries[k:] + binaries[:k]:
                start = time.perf_counter()
                out = subprocess.check_output([b, data, sep, op])
                elapsed = time.perf_counter() - start
                if int(out) != expected:
                    raise ValueError((name, b, out, expected))
                samples[b].append(elapsed * 1000)
        print(f'{name:18}', *(f'{statistics.median(v):10.3f}' for v in samples.values()), flush=True)
