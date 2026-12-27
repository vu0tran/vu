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
    for name, call in [('topk', 'vu_pick_slot(&'), ('distinct', 'VU_COUNT_ROW(_'),
                       ('groupsum', 'VU_FOLD_ROW(_')]:
        path = src.parents[1] / 'bench' / 'intent' / (name + '.vu')
        emitted = Path(work) / (name + '.c')
        subprocess.run(VU + ['build', str(path), '--emit-c', str(emitted), '-o', str(emitted) + '.bin'],
                       env=dict(env, CC='true'), check=True)
        code = emitted.read_text()
        assert (call in code) == (mode == 'default'), (name, mode)
        if name == 'distinct':
            # The ordinary build folds keys as rows arrive. With that
            # pass off, main's set-size pass counts the materialized list.
            assert ('vu_count_distinct((' in code) == (mode == 'off')
        if mode == 'default' and name in ('distinct', 'groupsum'):
            # A folded list has no remaining rows to fetch ahead.
            assert '(ins_prefetch) */' not in code, name

# A plain check skips the set-size pass. Compare its diagnostics with
# the optimizing front end before the C compiler can run.
for number in (7375, 7376, 7377):
    path, = (src.parent / 'targeted').glob(f'{number}_auto_*.vu')
    message = path.read_text().splitlines()[1].split('reject ', 1)[1]
    for args in (['check', str(path)], ['build', str(path), '-o', os.path.join(work, 'invalid')]):
        r = subprocess.run(VU + args, env=dict(os.environ, CC='true', VU_CACHE=''),
                           capture_output=True, text=True)
        assert r.returncode == 1 and message in r.stderr, (path, args, r.stderr)

# Also check that ordinary service and tool code actually takes the
# intended path. A retained list or changed input must keep the full work.
for number, call, note in [
        (7307, 'vu_case_pair(&', 'compare mapped case'),
        (7308, 'switch (vu_word_bucket(', 'dispatch 20 literal strings'),
        (7309, 'v_fields.len < 4 && vu_split_view', 'read at most 4 split fields'),
        (7310, 'vu_page_end(v_offset, 25)', 'sort a bounded page'),
        (7311, 'vu_page_end(v_offset,', None),
        (7313, '__attribute__((cleanup(drop_Str)))', 'normalize(...) is pure'),
        (7314, '__attribute__((cleanup(drop_Str)))', None),
        (7316, '= vu_refill_L_Float', 'refill a scratch list'),
        (7317, '= vu_refill_L_Int', None),
        (7321, '.len < 8 && vu_split_view', 'read at most 1 split field'),
        (7323, '.len < 24 && vu_ws_next', 'read at most 3 split fields'),
        (7327, 'VU_FN VU_WORD_INLINE int64_t fn_classify', 'dispatch 12 literal strings'),
        (7331, 'vu_sum_read(&_t', 'keep private group sums compact'),
        (7333, 'vu_sum_read(&_t', 'keep private group sums compact'),
        (7336, 'vu_sum_read(&_t', 'keep private group sums compact'),
        (7337, 'VU_FOLD_ROW(_', None),
        (7338, ' = vu_own_result(', '.lower(...) is pure: computed on first use inside each worker chunk'),
        (7339, ' = vu_own_result(', None),
        (7340, ' = vu_own_result(', '.upper(...) is pure: computed once'),
        (7341, ' = vu_own_result(', None),
        (7342, '[64] = {0}; (void)', 'cost(...) is pure: reuse results by unchanged list index'),
        (7343, '[64] = {0}; (void)', None),
        (7344, '[64] = {0}; (void)', 'has_a(...) is pure: reuse results by unchanged list index'),
        (7346, '[64] = {0}; (void)', 'score(...) is pure: reuse results by unchanged list index'),
        (7347, '[64] = {0}; (void)', 'find(...) is pure: reuse results by unchanged list index'),
        (7348, 'vu_case_take(VU_MV(v_input), 1)', 'reuse an owned string at its last case conversion'),
        (7349, 'vu_case_take(VU_MV(', None),
        (7350, '[64] = {0}; (void)', 'lead(...) is pure: reuse results by unchanged list index'),
        (7351, '[64] = {0}; (void)', None),
        (7354, 'vu_b16_offset(vu_sl', 'passes that do nothing skipped 16 at a time'),
        (7355, 'vu_sl0 >= vu_b16_splat(65)', 'passes that do nothing skipped 16 at a time'),
        (7356, 'vu_b16_offset(vu_sl', None),
        (7357, 'vu_b16_offset(vu_sl', None),
        (7359, 'vu_b16_offset(vu_sl', None),
        (7362, 'vu_b16_member(vu_sl', 'evaluate the pure Byte predicate with a 16-byte table'),
        (7363, 'vu_byte_member(v_z, vu_bt)', 'test the Byte with a 16-byte table'),
        (7364, 'vu_byte_member(v_x, vu_bt)', 'test the Byte with a 16-byte table'),
        (7365, 'vu_byte_member(v_b, vu_bt)', 'evaluate the pure Byte predicate with a 16-byte table'),
        (7366, 'vu_b16_member(vu_sl', 'evaluate the pure Byte predicate with a 16-byte table'),
        (7367, 'static const uint8_t vu_bt[16]', None),
        (7368, 'static const uint8_t vu_bt[16]', None),
        (7369, 'vu_b16_member(vu_sl', 'test the Byte with a 16-byte table'),
        (7370, 'static const uint8_t vu_bt[16]', None),
        (7371, 'vu_b16_member(vu_sl', None),
        (7372, 'vu_b16_member(vu_sl', 'use a 16-byte table for the prefix, then test blocks'),
        (7378, 'vu_char_count(&(', 'count characters without building the chars list'),
        (7379, 'vu_char_count(&(', None),
        (7380, 'vu_mul(vu_len(', 'measure hex output without encoding it'),
        (7381, 'vu_str_find(&(', 'stop counting at the first match')]:
    path, = (src.parent / 'targeted').glob(f'{number}_auto_*.vu')
    for mode in ['off', 'on']:
        out = Path(work) / f'{number}-{mode}.c'
        result = subprocess.run(VU + ['build', str(path), '--explain', '--emit-c', str(out),
                                     '-o', str(out) + '.bin'],
                                env=dict(os.environ, VU_WORKLOAD=mode, CC='true', VU_CACHE=''),
                                capture_output=True, text=True, check=True)
        code = out.read_text()
        assert (call in code) == (mode == 'on' and note is not None), (path, mode, call)
        if number == 7378:
            assert code.count('vu_char_count(&(') == (4 if mode == 'on' else 0)
            assert code.count('vu_hex(&(') == (0 if mode == 'on' else 2)
        if number == 7381:
            assert code.count('vu_str_find(&(') == (12 if mode == 'on' else 0)
            assert code.count('vu_str_count(&(') == (4 if mode == 'on' else 16)
        if number == 7354:
            assert ('VU_WORD_INLINE bool fn_agrees' in code) == (mode == 'on')
            if mode == 'on':
                assert 'vu_b16_offset(vu_sl0, 128, 255, -96)' in code
        if number == 7355:
            assert ('fn_vu_par_part_' in code) == (mode == 'off')
            assert ('passes that only add 1 to i skipped 16 at a time' in result.stderr) == (mode == 'on')
        if number == 7362 and mode == 'on':
            assert 'vu_byte_member(v_x, vu_bt)' in code
            assert 'vu_byte_member(v_y, vu_bt)' in code
            assert 'vu_byte_member(vu_sc0, vu_bt)' in code
        if number in (7366, 7369, 7372):
            # The third loop in 7369 must execute the mismatch body.
            assert ('= vu_si + 15; break;' in code) == (mode == 'on')
            if number == 7369 and mode == 'on':
                assert code.count('v_i = vu_si + 15; break;') == 2
        if number in (7363, 7364):
            # Only the inner expression qualifies. The high-byte guard
            # or the update through the second parameter still runs.
            assert 'evaluate the pure Byte predicate' not in result.stderr
            if number == 7363 and mode == 'on':
                assert 'vu_sl0 == vu_b16_splat(131)' in code
        if number == 7342 and mode == 'on':
            assert '.len <= 128' in code and 'fn_vu_par_sum_tags_' in code
        if number == 7347 and mode == 'on':
            assert 'line 14: find(...) is pure:' in result.stderr
            assert 'line 13: find(...) is pure:' not in result.stderr
        if number == 7338 and mode == 'on':
            assert 'check_path(...) is pure: computed on first use inside each worker chunk' in result.stderr
            assert 'fn_vu_par_paths_' in code and '.find(...) is pure:' in result.stderr
        if number == 7333 and mode == 'on':
            # All four producers fold. Only the two read-only traversals of
            # the same map qualify for direct reads of the compact entries.
            assert code.count('VU_FOLD_ROW(_') == 4 and code.count(call) == 2
        if note is not None:
            assert (note in result.stderr) == (mode == 'on'), (path, mode, result.stderr)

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
print('27 passed, 0 failed')
