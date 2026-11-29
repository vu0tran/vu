import re, sys, time
# Python's re (re.ASCII) on the text in argv[1] and the pattern in argv[2]: the match count and their
# total length in bytes, or with --time the best of 5 finditer runs.
t = open(sys.argv[1]).read()
r = re.compile(sys.argv[2], re.A)
if sys.argv[3:] == ['--time']:
    b = 9.0
    for _ in range(5):
        s = time.perf_counter(); sum(1 for _ in r.finditer(t)); b = min(b, time.perf_counter() - s)
    print(f'{b * 1000:.1f}ms')
else:
    ms = list(r.finditer(t))
    print(len(ms), sum(len(m.group().encode()) for m in ms))
