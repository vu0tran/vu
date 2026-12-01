# Compares typed_part.vu and typed_part2.vu output with typed.vu's on the same input:
#   typed_part_check.py TYPED_OUT PART_OUT PART2_OUT
# An error must be the same message, byte for byte; a value must be the fields each part reads.
import json, sys
full = open(sys.argv[1], encoding='utf-8').read().split('\n')[:-1]
p1 = open(sys.argv[2], encoding='utf-8').read().split('\n')[:-1]
p2 = open(sys.argv[3], encoding='utf-8').read().split('\n')[:-1]
assert len(full) == len(p1) == len(p2), (len(full), len(p1), len(p2))
bad = 0
for i, (f, a, b) in enumerate(zip(full, p1, p2)):
    if f.startswith('ERR '):
        ok = a == f and b == f
    else:
        o = json.loads(f)
        ok = a == ' '.join([str(o['id'])] + [str(it['qty']) for it in o['items']])
        if ok:
            del o['id']
            for it in o['items']: del it['qty']
            ok = b.startswith('{') and json.loads(b) == o
    if not ok:
        bad += 1
        if bad <= 6: print('MISMATCH line', i + 1, '\n  full: ', f[:200], '\n  part: ', a[:200], '\n  part2:', b[:200])
print(f'{len(full)} cases, {bad} mismatches')
