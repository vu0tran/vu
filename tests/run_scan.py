"""std/scan: whitespace-separated Int input, including boundaries, malformed fields, random
spacing, and a larger batch. Extra arguments (--san) go to the build."""
import os
import random
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from nettest import build, check, counts  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
exe = build(os.path.join(HERE, 'scan', 'ints.vu'))


def run(data):
    return subprocess.run([exe], input=data, capture_output=True, timeout=60)


r = run(b'')
check('empty input gives an empty list', r.returncode == 0 and r.stdout == b'\n',
      f'exit {r.returncode}, output {r.stdout!r}, error {r.stderr[:300]!r}')

edges = ['-9223372036854775808', '9223372036854775807', '0', '-0', '+7', '00012']
r = run((' \t\n\r\v\f'.join(edges) + '\n').encode())
check('Int boundaries, signs, leading zeroes, and every ASCII whitespace separator',
      r.returncode == 0 and r.stdout == b'-9223372036854775808 9223372036854775807 0 0 7 12\n',
      f'exit {r.returncode}, output {r.stdout!r}, error {r.stderr[:300]!r}')

rng = random.Random(17)
spaces = [' ', '\t', '\n', '\r', '\v', '\f', ' \t\n']
random_bad = []
for case in range(80):
    values = [rng.randint(-(1 << 63), (1 << 63) - 1) for _ in range(rng.randint(1, 80))]
    fields = [str(value) for value in values]
    data = rng.choice(spaces) + ''.join(field + rng.choice(spaces) for field in fields)
    r = run(data.encode())
    want = (' '.join(fields) + '\n').encode()
    if r.returncode != 0 or r.stdout != want or b'ERROR' in r.stderr or b'runtime error' in r.stderr:
        random_bad.append((case + 1, r.returncode, r.stdout[:100], r.stderr[:200]))
check('80 deterministic random lists with mixed whitespace', not random_bad, random_bad[:3])

values = list(range(-10000, 10000))
r = run(('\n'.join(str(value) for value in values) + '\n').encode())
want = (' '.join(str(value) for value in values) + '\n').encode()
check('20,000 integers in one batch', r.returncode == 0 and r.stdout == want,
      f'exit {r.returncode}, {len(r.stdout)} output bytes, error {r.stderr[:300]!r}')

for bad in [b'x', b'1 2x 3', b'9223372036854775808', b'-9223372036854775809', b'1_000']:
    r = run(bad)
    conversion_error = b'error: not an Int:' in r.stderr or b'is too large for an Int' in r.stderr
    check(f'invalid field {bad!r} fails', r.returncode == 1 and conversion_error
          and b'ERROR' not in r.stderr and b'runtime error' not in r.stderr,
          f'exit {r.returncode}, error {r.stderr[:300]!r}')

print(f'{counts["passed"]} passed, {counts["failed"]} failed')
sys.exit(1 if counts['failed'] else 0)
