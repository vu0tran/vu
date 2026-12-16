"""Compare first-run rewrites with ordinary execution and verify code selection."""
import os
from pathlib import Path
import subprocess
import tempfile

from nettest import VU

here = Path(__file__).resolve().parent
with tempfile.TemporaryDirectory() as work:
    d = Path(work)
    for src in [here / 'cold/patterns.vu', here.parent / 'bench/cold/join.vu']:
        plain, opt, c = d / 'plain', d / 'opt', d / 'out.c'
        subprocess.run(VU + ['build', str(src), '--debug', '-o', str(plain)], check=True)
        report = subprocess.run(VU + ['build', str(src), '--explain', '--emit-c', str(c),
                                     '-o', str(opt)], capture_output=True, text=True, check=True)
        code = c.read_text()
        assert 'vu_lix_i64_field(&' in code
        if src.stem == 'patterns':
            for marker in ['vu_lix_str_field(&', 'vu_own_result(fn_make(', 'vu_nrep(&']:
                assert marker in code, marker
            for marker in ['one consumer of chars', 'one consumer of codes']:
                assert marker in report.stderr
            line = next(i for i, s in enumerate(src.read_text().splitlines(), 1) if 'xs.push(sqrt' in s)
            roots = report.stderr.split(f'patterns.vu:{line}:')[1].split('patterns.vu:')[0]
            assert 'chunks go to the pool' in roots, roots
        data = d / 'input'
        cases = [(0, b''), (1, b'\t'*16), (47, b'A'+b' '*15), (48, b'B'+b' '*16),
                 (49, b'C'+b' '*17), (512, 'hé🚀'.encode()+b'\r\n'*128),
                 (1000, b'a\0z'+b' '*4093), (1001, b'X'+b'\t'*65535)]
        for size, payload in cases:
            data.write_bytes(payload)
            args = [str(size), str(data)]
            expected = subprocess.check_output([plain, *args], timeout=30)
            if src.stem == 'join':
                result = sum(len(f'user-{i}') for i in range(1, size))
                if size == 1:
                    result = len('duplicate')
                assert expected == f'{result}\n'.encode()
            else:
                text = payload.rstrip(b' \t\r\n\v\f').decode()
                consumed = 2 * len(text.encode()) + sum(map(ord, text)) + len('value:!')
                rows = sum((i % 101 if i % 101 < min(size, 53) else 0)
                           + (len(f'tag-{i % 53}') if i < size else 0) for i in range(500))
                fields = expected.split()
                assert list(map(int, fields[:3])) == [rows, 624750, consumed]
                assert list(map(int, fields[-2:])) == [9000490000, len(payload)]
            for threads in ['1', '4']:
                actual = subprocess.check_output([opt, *args], timeout=30,
                                                 env=dict(os.environ, VU_THREADS=threads))
                assert actual == expected, (src, size, threads, expected, actual)
print('2 passed, 0 failed')
