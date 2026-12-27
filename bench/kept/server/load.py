#!/usr/bin/env python3
"""server.vu built with and without scans kept between calls, under wrk, taking turns:
load.py OFF ON [ORDERS...]. The server on cores 0 to 3, wrk on others. Requests a second and latency."""
import re, statistics as st, subprocess, sys, tempfile, time, http.client
off, on = sys.argv[1:3]; sizes = [int(x) for x in sys.argv[3:]] or [1000, 10000, 100000]
MIX = '''local n, t = %d, 0
math.randomseed(7)
request = function()
  t = t + 1
  local r = math.random(100)
  if r <= %d then return wrk.format("POST", "/pay?id=" .. math.random(0, n - 1)) end
  %s
end'''
ALL = '''if r <= 40 then return wrk.format("GET", "/order?id=" .. math.random(0, n - 1)) end
  if r <= 70 then return wrk.format("GET", "/dashboard") end
  if r <= 85 then return wrk.format("GET", "/late") end
  if r <= 95 then return wrk.format("GET", "/customer?name=customer" .. math.random(0, 4999)) end
  return wrk.format("GET", "/regions")'''
CASES = [('health', 0, 'return wrk.format("GET", "/health")'), ('order', 0, 'return wrk.format("GET", "/order?id=" .. math.random(0, n - 1))'),
         ('pay (writes)', 100, ''), ('dashboard, 10% writes', 10, 'return wrk.format("GET", "/dashboard")'), ('dashboard, 50% writes', 50, 'return wrk.format("GET", "/dashboard")'),
         ('late, 10% writes', 10, 'return wrk.format("GET", "/late")'), ('customer, 10% writes', 10, 'return wrk.format("GET", "/customer?name=customer" .. math.random(0, 4999))'),
         ('regions, 10% writes', 10, 'return wrk.format("GET", "/regions")'), ('everything', 10, ALL)]


def one(prog, n, case):
    p = subprocess.Popen(['taskset', '-c', '0-3', prog, '18300', str(n)], env={'VU_THREADS': '4', 'PATH': '/usr/bin'})
    try:
        for _ in range(200):
            try: c = http.client.HTTPConnection('127.0.0.1', 18300); c.request('GET', '/order?id=1'); c.getresponse().read(); c.close(); break
            except OSError: time.sleep(.05)
        with tempfile.NamedTemporaryFile('w', suffix='.lua') as f:
            f.write(MIX % (n, case[1], case[2])); f.flush()
            cmd = ['taskset', '-c', '8-11', 'wrk', '-t4', '-c32', '--latency', '-s', f.name, 'http://127.0.0.1:18300/']
            subprocess.run(cmd[:3] + ['wrk', '-t4', '-c32', '-d1s', *cmd[-3:]], capture_output=True)
            o = subprocess.run(cmd[:4] + ['-d4s', *cmd[4:]], capture_output=True, text=True).stdout
        if 'Non-2xx' in o or 'Socket errors' in o: print('ERRORS', o)
        rss = int(re.search(r'VmHWM:\s+(\d+)', open(f'/proc/{p.pid}/status').read())[1])
        ms = lambda q: (lambda m: float(m[1]) * {'us': .001, 'ms': 1, 's': 1000}[m[2]])(re.search(q + r'%\s+([\d.]+)(us|ms|s)', o))
        return float(re.search(r'Requests/sec:\s+([\d.]+)', o)[1]), ms('50'), ms('99'), rss
    finally: p.kill(); p.wait()


print(f'{"orders":>8} {"requests":24}{"off req/s":>11}{"on req/s":>11}{"change":>8}{"p50 off/on ms":>17}{"p99 off/on ms":>17}{"memory":>8}')
for n in sizes:
    for case in CASES:
        a, b = [], []
        for r in range(4):
            for which, prog in (((a, off), (b, on)) if r % 2 else ((b, on), (a, off))): which.append(one(prog, n, case))
        m = lambda xs, i: st.median(x[i] for x in xs)
        print(f'{n:8} {case[0]:24}{m(a,0):11.0f}{m(b,0):11.0f}{m(b,0)/m(a,0):7.2f}x{m(a,1):9.2f}/{m(b,1):7.2f}{m(a,2):9.2f}/{m(b,2):7.2f}{m(b,3)/m(a,3):7.2f}x', flush=True)
