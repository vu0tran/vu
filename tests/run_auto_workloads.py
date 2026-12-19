"""Run the same source with and without workload rewrites. Check wire effects separately."""
import contextlib
import os
import socket
import struct
import subprocess
from pathlib import Path

from nettest import VU, build, work

src = Path(__file__).parent / 'auto_workloads'
# Exercise all five guards with plain source, on both sides of their size
# cutoffs. Compare exact bits for floating point and preserve compiler notes
# so a silently disabled optimization cannot make the tests pass.
bulk = []
for mode in ['off', 'default']:
    env = os.environ.copy()
    env.pop('VU_BULK', None)
    env.pop('VU_WORKLOAD', None)
    if mode == 'off':
        env['VU_BULK'] = 'off'
    exe = os.path.join(work, 'bulk-' + mode)
    rows = src.parents[1] / 'bench' / 'automatic' / 'rows.vu'
    result = subprocess.run(VU + ['build', str(rows), '--explain', '-o', exe], env=env,
                            stderr=subprocess.PIPE, text=True, check=True)
    for note in ['shuffle byte table', 'compact edge buffer', 'reuse verified string',
                 'stream JSON into', 'batch independent row']:
        assert (note in result.stderr) == (mode == 'default'), result.stderr
    bulk.append(exe)
    # Existing programs exercise both struct layouts and the heap without
    # any use of the data module. Check actual call sites, not definitions.
    # (distinct's set, used only for its size, is counted without being made, which VU_BULK
    # doesn't switch: faster than the dense bins on every key layout of bench/intent/distinct)
    for name, call in [('topk', '; vu_sort_prefix(('), ('distinct', 'vu_count_distinct(('),
                       ('groupsum', 'if (!(VU_BULK_DENSE(')]:
        path = src.parents[1] / 'bench' / 'intent' / (name + '.vu')
        emitted = Path(work) / (name + '.c')
        subprocess.run(VU + ['build', str(path), '--emit-c', str(emitted), '-o', str(emitted) + '.bin'],
                       env=dict(env, CC='true'), check=True)
        want = True if name == 'distinct' else mode == 'default'
        assert (call in emitted.read_text()) == want, (name, mode)

for test, sizes in [(1, [77, 5001]), (2, [1, 4001]), (3, [3, 16, 67]),
                    (4, [64, 1201]), (5, [16, 127, 128, 145, 10277]), (6, [1, 257])]:
    for size in sizes:
        outputs = [subprocess.check_output([exe, str(test), str(size), '7'], timeout=30)
                   for exe in bulk]
        assert outputs[0] == outputs[1], (test, size, outputs)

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


# Check actual call sites. A fallback to the original loops also produces
# the right output, so the targeted fixtures alone cannot show activation.
def generated(name):
    fixture = src.parent / 'targeted' / (name + '.vu')
    emitted = Path(work) / (name + '.c')
    subprocess.run(VU + ['build', str(fixture), '--emit-c', str(emitted), '-o', str(emitted) + '.bin'],
                   env=dict(os.environ, CC='true', VU_CACHE=''), check=True)
    return emitted.read_text()


rollup = generated('6530_json_rollup')
assert rollup.count(' = (VU_BULK_JSON(') == 1
assert rollup.count(' = (VU_BULK_JSON_GROUP(') == 1
assert ' = (VU_BULK_JSON' not in generated('6531_json_rollup_guards')
cost = generated('6501_record_dependency')
mix = [line for line in cost.splitlines() if 'vu_am_mix(vu_h,' in line and 'v_r->' in line]
assert mix and all('f_id' in line and 'f_stamp' not in line for line in mix), mix
assert 'vu_join_field(&' in generated('6503_record_join')
assert 'vu_join_field(&' not in generated('6506_join_changes')
stream = generated('6504_stream_helpers')
for helper in ['words', 'fields', 'letters', 'codes_of']:
    assert ' = fn_' + helper + '(' not in stream, helper
for op in ['vu_ws_next', 'vu_split_view', 'vu_char_view', 'vu_code_next']:
    assert 'if (!' + op + '(&' in stream, op


# One slow literal call and one dynamic input. The second run reuses
# the literal result. The dynamic argument never becomes a disk key.
def check_values():
    folder = Path(work) / 'values'
    folder.mkdir()
    env = dict(os.environ, XDG_CACHE_HOME=str(folder), VU_CACHE='', VU_RUN_CACHE='',
               VU_SPLIT='off', VU_MEMO='')
    script = folder / 'loop.vu'
    code = """fn calc(k: Int) -> Int:
  var h = k
  for i in 0..20000000: h = (h * 31 + i) % 1000003
  return h
fn main():
  let n = arg(1, 17)
  print("{calc(n)} {calc(19)}")
"""
    script.write_text(code)

    def run(n, expected):
        out = subprocess.check_output(VU + ['run', '--release', str(script), str(n)], env=env, timeout=90)
        assert out.strip() == expected, out

    run(17, b'917133 856080')
    entry, = (folder / 'vu/run').glob('*.values')
    assert not (entry.stat().st_mode & 0o077)
    data = entry.read_bytes()
    before = entry.stat().st_ino
    run(21, b'795027 856080')
    assert entry.stat().st_ino == before and entry.read_bytes() == data
    entry.write_bytes(data[:-1])
    run(17, b'917133 856080')
    assert entry.read_bytes() == data
    entry.write_bytes(data[:-1] + bytes([data[-1] ^ 1]))
    run(21, b'795027 856080')
    assert entry.read_bytes() == data
    script.write_text(code.replace('return h', 'return h + 1'))
    run(17, b'917134 856081')
    assert entry.read_bytes() != data


check_values()
print('15 passed, 0 failed')
