"""Run the same source with and without workload rewrites. Check wire effects separately."""
import contextlib
import os
import socket
import struct
import subprocess
from pathlib import Path

from nettest import VU, build, work

src = Path(__file__).parent / 'auto_workloads'
folds = []
for mode in ['off', 'on']:
    exe = os.path.join(work, mode)
    result = subprocess.run(VU + ['build', str(src / 'folds.vu'), '--explain', '-o', exe],
                            env=dict(os.environ, VU_WORKLOAD=mode), stderr=subprocess.PIPE,
                            text=True, check=True)
    for note in ['append-only Int list', 'one consumer of split']:
        # Each positive pattern appears once. A mutated list and a split with
        # another reader in the same program must both stay unfused.
        assert result.stderr.count(note) == int(mode == 'on'), result.stderr
    folds.append(exe)

for n, text in [(0, ''), (1, 'a,'), (256, ',,a,é'), (10000, 'a,b,c')]:
    expected = f'{n * (n - 1) * (n + 1) // 6 + len(text.replace(",", "").encode())}\n'
    expected += f'{210 + len(text.replace(",", "").encode())} {text.count(",") + 1}\n'
    for exe in folds:
        got = subprocess.check_output([exe, str(n), text], text=True, timeout=30)
        assert got == expected, (got, expected)

stop = build(str(src / 'stop.vu'))
for threads in ['1', '4']:
    got = subprocess.check_output([stop], timeout=10, env=dict(os.environ, VU_THREADS=threads))
    assert got == b'4\n'

pool = build(str(src / 'pool.vu'))


def packet(c):
    n, = struct.unpack('>I', c.recv(4, socket.MSG_WAITALL))
    return c.recv(n - 4, socket.MSG_WAITALL) if n > 4 else b''


def send(c, kind, payload):
    c.sendall(kind + struct.pack('>I', 4 + len(payload)) + payload)


def check_pool(fail):
    with contextlib.ExitStack() as stack:
        pg = stack.enter_context(socket.socket())
        pg.bind(('127.0.0.1', 0))
        pg.listen()
        pg.settimeout(8)
        proc = stack.enter_context(subprocess.Popen([pool, str(pg.getsockname()[1])],
                                   stdout=subprocess.PIPE, stderr=subprocess.PIPE))
        stack.callback(lambda: proc.kill() if proc.poll() is None else None)
        # First authenticate one session. Withhold replies for the next
        # four until every handshake arrives, proving they overlap.
        first = None
        for width in ([1, 4] if fail else [1, 4, 1]):
            wave = []
            for _ in range(width):
                c = stack.enter_context(pg.accept()[0])
                c.settimeout(6)
                packet(c)
                wave.append(c)
            if first is None:
                first = wave[0]
            for i, c in enumerate(wave):
                if fail and width == 4 and i == 1:
                    send(c, b'E', b'C28000\0Mpool denied\0\0')
                else:
                    send(c, b'R', bytes(4))
                    send(c, b'Z', b'I')
        if not fail:
            assert first.recv(1) == b'Q'
            assert packet(first) == b'copy test from stdin\0'
            send(first, b'G', b'\0\0\0')
            assert first.recv(1) == b'd'
            assert packet(first) == b'a\t\\N\nc\td\n'
            assert first.recv(1) == b'c' and packet(first) == b''
            send(first, b'C', b'COPY 2\0')
            send(first, b'Z', b'I')
        out, err = proc.communicate(timeout=10)
        if fail:
            assert proc.returncode and b'pool denied' in err, (out, err)
        else:
            assert proc.returncode == 0 and out == b'2\n', (out, err)


check_pool(False)
check_pool(True)
print('5 passed, 0 failed')
