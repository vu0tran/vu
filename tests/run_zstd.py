"""std/zstd (zstd/vuzstd.vu) against the reference zstd command: files of many kinds compressed by
zstd at levels 1, 3, 19, --long, --ultra -22 and with options that change the frame (no checksum, no
content size, several frames, skippable frames) must decode byte for byte; vuzstd's own output must
decode with zstd -d; damaged frames must fail cleanly (never crash), and the release build runs
under the sanitizers too. Skips (exit 0, saying so) when zstd isn't installed.
  python3 tests/run_zstd.py"""
import os
import random
import shutil
import struct
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
VU = os.environ.get('VU', f'{ROOT}/vu').split()
ZSTD = shutil.which('zstd')
if not ZSTD:
    print('skip: zstd is not installed')
    print('0 passed, 0 failed')
    sys.exit(0)
work = tempfile.mkdtemp()
rng = random.Random(8878)


def corpus():
    yield 'empty', b''
    yield 'one', b'a'
    yield 'small', b'hello, hello, hello world\n'
    yield 'zeros', b'\0' * 400000
    yield 'random', bytes(rng.getrandbits(8) for _ in range(300000))
    yield 'aaab', (b'a' * 300 + b'b') * 2000
    words = [b'the', b'quick', b'brown', b'fox', b'vu', b'compiler', b'\n', b' ', b'lorem', b'ipsum']
    yield 'words', b' '.join(rng.choice(words) for _ in range(200000))
    yield 'mixed', bytes(rng.choice(b'ab') if rng.random() < 0.9 else rng.randrange(256) for _ in range(200000))
    src = b''.join(open(os.path.join(ROOT, 'compiler', f), 'rb').read() for f in sorted(os.listdir(os.path.join(ROOT, 'compiler'))) if f.endswith('.vu') and f != 'vuc.vu')
    yield 'src', src
    yield 'seed', open(os.path.join(ROOT, 'compiler', 'vuc_seed.c'), 'rb').read()[:4000000]
    vuc = os.path.join(ROOT, 'compiler', 'vuc')
    if os.path.exists(vuc):
        yield 'vuc', open(vuc, 'rb').read()
    # literal-heavy text with few matches, and short pieces of everything
    yield 'letters', bytes(rng.choice(b'etaoinshrdlu \n') for _ in range(150000))
    for n in (2, 7, 31, 32, 33, 100, 1000, 4096):
        yield f'src{n}', src[:n]


VARIANTS = [
    ('1', ['-1']), ('3', ['-3']), ('19', ['-19']), ('long', ['--long=27', '-3']),
    ('22', ['--ultra', '-22']), ('nocheck', ['-3', '--no-check']), ('nosize', ['-3', '--no-content-size']),
    ('neg', ['--fast=5']), ('9', ['-9']),
]


def zstd(args, data):
    return subprocess.run([ZSTD, '-q', '-c'] + args, input=data, capture_output=True, check=True).stdout


def main():
    passed = failed = 0
    builds = [('release', []), ('sanitizers', ['--san'])]
    if os.environ.get('SUITE_QUICK'):   # (a pull request; tests/quick.py)
        builds = builds[1:]
    for bname, flags in builds:
        exe = os.path.join(work, 'vuzstd-' + bname)
        b = subprocess.run(VU + ['build', f'{ROOT}/zstd/vuzstd.vu', '-o', exe] + flags, capture_output=True, text=True)
        if b.returncode:
            print('FAIL  vuzstd does not build:', b.stderr[:500])
            sys.exit(1)

        def run(*args):
            return subprocess.run([exe] + list(args), capture_output=True)

        def check(name, blob, want):
            nonlocal passed, failed
            src = os.path.join(work, 'in.zst')
            dst = os.path.join(work, 'out')
            open(src, 'wb').write(blob)
            p = run('-d', src, dst)
            got = open(dst, 'rb').read() if p.returncode == 0 and os.path.exists(dst) else None
            if os.path.exists(dst):
                os.remove(dst)
            if got == want:
                passed += 1
            else:
                failed += 1
                print(f'FAIL  {bname} {name}: exit {p.returncode} {p.stderr[-300:]!r}')

        for name, data in corpus():
            variants = VARIANTS if bname == 'release' else VARIANTS[:2]
            for vname, args in variants:
                check(f'{name} zstd {vname}', zstd(args, data), data)
            if bname != 'release':
                continue
            # several frames and skippable frames in a row
            skip = struct.pack('<II', 0x184D2A53, 5) + b'12345'
            check(f'{name} frames', zstd(['-1'], data) + skip + zstd(['-19'], data[:1000]), data + data[:1000])
            # vuzstd's output must read back with zstd -d, at every level it has
            for level in (0, 1, 3):
                src = os.path.join(work, 'plain')
                out = os.path.join(work, 'packed.zst')
                open(src, 'wb').write(data)
                p = run('-z', src, out, str(level))
                back = subprocess.run([ZSTD, '-q', '-d', '-c', out], capture_output=True) if p.returncode == 0 else None
                if back is not None and back.returncode == 0 and back.stdout == data:
                    passed += 1
                    check(f'{name} vuzstd -{level} | vuzstd -d', open(out, 'rb').read(), data)
                    if level == 1 and len(data) > 100000:
                        print(f'ok    {name:8} {len(data):8} bytes: vuzstd -{level} {os.path.getsize(out):8}, zstd -1 {len(zstd(["-1"], data)):8}')
                else:
                    failed += 1
                    print(f'FAIL  {name} vuzstd -{level} | zstd -d: {p.stderr[-300:]!r} {back.stderr[-300:] if back else b""!r}')
        if bname == 'release':
            # matches just under, at and past the 2 MB window vuzstd declares for large inputs
            for gap in ((2 << 20) - 100, 2 << 20, (2 << 20) + 50):
                block = bytes(rng.getrandbits(8) for _ in range(300000))
                filler = bytes(rng.getrandbits(8) for _ in range(gap - 300000))
                data = block + filler + block + filler[:1000] + block
                src = os.path.join(work, 'plain')
                out = os.path.join(work, 'packed.zst')
                open(src, 'wb').write(data)
                run('-z', src, out, '1')
                back = subprocess.run([ZSTD, '-q', '-d', '-c', out], capture_output=True)
                if back.returncode == 0 and back.stdout == data:
                    passed += 1
                else:
                    failed += 1
                    print(f'FAIL  window gap {gap}: {back.stderr[-300:]!r}')
            # a bomb: 1 GB of zeros, with and without the content size, stopped at a 1 MB limit
            for args in (['-19'], ['-1', '--no-content-size']):
                bomb = subprocess.run([ZSTD, '-q', '-c'] + args, input=b'\0' * (1 << 30), capture_output=True).stdout
                src = os.path.join(work, 'bomb.zst')
                open(src, 'wb').write(bomb)
                p = run('-d', src, os.path.join(work, 'bomb.out'), str(1 << 20))
                if p.returncode == 1 and b'longer than 1048576' in p.stderr:
                    passed += 1
                else:
                    failed += 1
                    print(f'FAIL  bomb {args}: exit {p.returncode} {p.stderr[-200:]!r}')
        # damaged frames: any answer but a crash (a wrong result needs no checksum: --no-check)
        crashes = 0
        r = random.Random(bname)
        cases = 300 if bname == 'release' else 100
        datas = [d for _, d in corpus() if 0 < len(d) < 500000]
        for i in range(cases):
            data = r.choice(datas)
            blob = bytearray(zstd([r.choice(['-1', '-3', '-19', '--no-check'])], data))
            k = r.random()
            if k < 0.6:
                for _ in range(r.randint(1, 6)):
                    j = r.randrange(len(blob))
                    blob[j] ^= 1 << r.randrange(8)
            elif k < 0.8:
                del blob[r.randrange(len(blob)):]
            else:
                j = r.randrange(len(blob))
                blob[j:j + 8] = bytes(r.getrandbits(8) for _ in range(8))
            src = os.path.join(work, 'bad.zst')
            open(src, 'wb').write(blob)
            p = run('-d', src, os.path.join(work, 'bad.out'))
            if p.returncode not in (0, 1) or b'Sanitizer' in p.stderr or b'panic' in p.stderr.lower():
                crashes += 1
                if crashes <= 5:
                    print(f'FAIL  {bname} damaged case {i}: exit {p.returncode} {p.stderr[-400:]!r}')
        if crashes:
            failed += crashes
        else:
            passed += 1
            print(f'ok    {bname}: {cases} damaged frames failed cleanly or decoded')
    print(f'{passed} passed, {failed} failed')
    sys.exit(1 if failed else 0)


main()
