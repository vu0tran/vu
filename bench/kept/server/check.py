#!/usr/bin/env python3
"""The same random requests to two builds of server.vu: every reply must be the same.
check.py SERVER_A SERVER_B [ORDERS [REQUESTS]]"""
import http.client, random, subprocess, sys, time
a, b = sys.argv[1:3]; n = int((sys.argv + ['', ''])[3] or 20000); count = int((sys.argv + ['', '', ''])[4] or 4000)
ps = [subprocess.Popen([p, str(18200 + i), str(n)]) for i, p in enumerate((a, b))]
try:
    cs = []
    for i in range(2):
        for _ in range(100):
            try: c = http.client.HTTPConnection('127.0.0.1', 18200 + i); c.connect(); break
            except OSError: time.sleep(.05)
        cs.append(c)
    r = random.Random(1); kinds = {}
    for k in range(count):
        p = r.choice(['/dashboard', '/dashboard', '/late', f'/customer?name=customer{r.randrange(6000)}', '/regions', f'/order?id={r.randrange(-5, n + 5)}'] + [f'/pay?id={r.randrange(-2, n + 2)}'] * 3)
        got = []
        for c in cs: c.request('POST' if p.startswith('/pay') else 'GET', p); x = c.getresponse(); got.append((x.status, x.read()))
        if got[0] != got[1]: sys.exit(f'DIFFERENT after {k}: {p}: {got[0][1][:200]} {got[1][1][:200]}')
        kinds[p.split('?')[0]] = got[0][1][:90]
    print(f'{count} replies the same'); [print(' ', k, v) for k, v in kinds.items()]
finally:
    for p in ps: p.kill()
