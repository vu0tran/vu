"""The network capability: real servers (tests/net/*.vu and bench/http/server.vu) driven by Python
clients over TCP. Runs against the compiler named by VU (default: ../vu, the compiler)."""
import os
import socket
import struct
import subprocess
import sys
import threading
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from nettest import *  # noqa: E402,F401,F403
from nettest import counts  # noqa: E402

echo = build(f'{HERE}/net/echo.vu')

# ---- many clients at once, each gets its own bytes back
srv = Server(echo)
socks = [srv.conn() for _ in range(3000)]
for i, s in enumerate(socks):
    s.sendall(f'hello {i}'.encode())
got = [recv_exactly(s, len(f'hello {i}')) for i, s in enumerate(socks)]
check('echo: 3000 connections each get their own bytes', all(g == f'hello {i}'.encode() for i, g in enumerate(got)),
      got[:3])
for s in socks:
    s.close()
# (until the server has closed its side of every one: a socket the client closed and the server hasn't
# yet is in CLOSE_WAIT. A fixed 0.3 s was too short on a loaded runner: STOP came before every close was
# seen, and fewer than 3000 "closed" were printed.)
for _ in range(400):
    if srv.sockets('08') == 0:
        break
    time.sleep(0.05)
s = srv.conn()
s.sendall(b'STOP')
rc, out, err = srv.finish()
check('echo: closes are seen (recv returns ""), then the server stops', rc == 0 and out.count('closed') == 3000 and 'stopping' in out,
      (rc, out.count('closed'), out[:80], out[-80:], err[-300:]))

# ---- large transfers: recv/send in pieces
srv = Server(echo)
s = srv.conn()
blob = os.urandom(3 << 20)
t = threading.Thread(target=s.sendall, args=(blob,))
t.start()
back = recv_exactly(s, len(blob))
t.join()
check('echo: 3 MB in and out arrives intact', back == blob, len(back))
# a client that resets the connection doesn't disturb the others
r = srv.conn()
r.sendall(b'x')
recv_exactly(r, 1)
reset(r)
s.sendall(b'still here')
check('echo: a reset connection is closed, others keep working', recv_exactly(s, 10) == b'still here')
s.close()
time.sleep(0.2)
s = srv.conn()
s.sendall(b'STOP')
rc, out, err = srv.finish()
check('echo: the reset was reported as a close', rc == 0 and out.count('closed') == 2 and 'stopping' in out, (rc, out, err))

# ---- out of file descriptors: the server keeps serving, doesn't spin, and accepts again after closes
srv = Server(echo, nofile=40)
socks = [srv.conn() for _ in range(60)]
for s in socks:
    s.settimeout(3)


def served(group, msg):
    n = 0
    for s in group:
        try:
            s.sendall(msg)
            n += recv_exactly(s, len(msg)) == msg
        except OSError:
            pass
    return n


first = served(socks[:20], b'x')
stat = lambda: sum(int(x) for x in open(f'/proc/{srv.p.pid}/stat').read().rsplit(')', 1)[1].split()[11:13])
t0 = stat()
time.sleep(1)
spin = stat() - t0
for s in socks[:20]:
    s.close()
time.sleep(0.3)
# (all 40 others, not the last 20: the server accepted 40 - B before the closes, B being the descriptors
# its runtime holds, more on a machine with more cores (its event loops), so which of them it reaches
# afterwards depended on B; it failed with 8 of the last 20 on a 4-core runner. Served now: the 20 - B
# already open and the 20 accepted after the closes, so 20 or more only if accepting resumed.)
for s in socks[20:]:
    s.settimeout(1)
late = served(socks[20:], b'y')
srv.kill()
check('fd limit: connections are served, no busy loop, accepting resumes after closes',
      first == 20 and spin < 20 and late >= 20, (first, spin, late))
for s in socks:
    s.close()

# ---- a slow reader receives a large reply in full (send waits while the connection is full)
big = build(f'{HERE}/net/big.vu')
for as_bytes in (0, 1):
    srv = Server(big, 8 << 20, as_bytes)
    s = srv.conn()
    s.sendall(b'go')
    time.sleep(0.5)
    data = recv_all(s)
    want = (b'abcdefghijklmnopqrstuvwxyz' * ((8 << 20) // 26 + 1))[:8 << 20]
    rc, out, err = srv.finish()
    check(f'big: 8 MB to a slow reader ({"[Byte]" if as_bytes else "Str"})', data == want and 'sent true' in out,
          (len(data), out, err))

# ---- sending to a client that left returns false instead of killing the program
srv = Server(build(f'{HERE}/net/broken.vu'))
s = srv.conn()
s.sendall(b'x')
time.sleep(0.2)
reset(s)
rc, out, err = srv.finish(timeout=20)
check('broken: send fails once the client is gone (no SIGPIPE)',
      rc == 0 and 'send failed after the client left: the connection is closed' in out, (rc, out, err))

# ---- a port in use is an error the program sees
busy = build(f'{HERE}/net/busy.vu')
port = free_port()
r = subprocess.run([busy, str(port)], capture_output=True, text=True, timeout=10)
check('busy: listening on a taken port fails with the reason',
      r.returncode == 0 and r.stdout.strip() == f"can't listen on port {port}: Address already in use", r.stdout)

# ---- send evaluates its arguments left to right
srv = Server(build(f'{HERE}/net/order.vu'))
s = srv.conn()
s.sendall(b'x')
reply = recv_exactly(s, 2)
rc, out, err = srv.finish()
check('order: send(c, body(), timeout: secs()) runs body, then secs', out == 'ready\nb\nt\ndone\n' and reply == b'hi', (out, err))

# ---- timeouts: a silent client, and nobody else connecting
srv = Server(build(f'{HERE}/net/timeouts.vu'))
s = srv.conn()
rc, out, err = srv.finish()
check('timeouts: recv and accept give up after their timeout', rc == 0 and 'recv: timed out' in out
      and 'accept: timed out' in out, (rc, out, err))
s.close()

# ---- connecting out: a name, a closed port, a name that doesn't exist
lsock = socket.socket()
lsock.bind(('127.0.0.1', 0))
lsock.listen(1)


def pong():
    c, _ = lsock.accept()
    c.recv(10)
    c.sendall(b'pong')
    c.close()


th = threading.Thread(target=pong)
th.start()
closed_port = free_port()
r = subprocess.run([build(f'{HERE}/net/client.vu'), str(lsock.getsockname()[1]), str(closed_port)],
                   capture_output=True, text=True, timeout=60)
th.join()
lsock.close()
check('client: connect by name, round trip, a refused port, an unknown name',
      r.returncode == 0 and 'reply pong' in r.stdout and 'closed port: can\'t connect to 127.0.0.1:' in r.stdout
      and 'Connection refused' in r.stdout and 'bad name: true' in r.stdout, r.stdout + r.stderr)

# ---- the HTTP benchmark server
http = build(f'{HERE}/../bench/http/server.vu')
REQ = b'GET / HTTP/1.1\r\nHost: localhost\r\n\r\n'
RESP = b'HTTP/1.1 200 OK\r\nContent-Type: text/plain\r\nContent-Length: 13\r\n\r\nHello, World!'
srv = Server(http)
s = srv.conn()
s.sendall(REQ)
check('http: one request, one response', recv_exactly(s, len(RESP)) == RESP)
s.sendall(REQ * 3)
check('http: three pipelined requests, three responses in order', recv_exactly(s, 3 * len(RESP)) == RESP * 3)
for b in REQ:
    s.sendall(bytes([b]))
    time.sleep(0.002)
check('http: a request sent one byte at a time', recv_exactly(s, len(RESP)) == RESP)
s.sendall(REQ + REQ[:10])
time.sleep(0.05)
s.sendall(REQ[10:] + REQ)
check('http: requests split across reads', recv_exactly(s, 3 * len(RESP)) == RESP * 3)
s.close()
s = srv.conn()
s.sendall(REQ)
s.shutdown(socket.SHUT_WR)              # half-close: the reply must still arrive, then the server closes
check('http: a client that half-closes still gets its reply', recv_all(s) == RESP)
s.close()
r = subprocess.run([sys.executable, f'{HERE}/../bench/http/check.py', str(srv.port)], capture_output=True, text=True)
check('http: POST /order answers exactly as the reference (bench/http/check.py)', r.stdout.strip() == 'ok', r.stdout + r.stderr)
ORDER = open(f'{HERE}/../bench/http/order.json', 'rb').read()
WANT = open(f'{HERE}/../bench/http/expected.json', 'rb').read()
post = b'POST /order HTTP/1.1\r\ncOnTeNt-LeNgTh:  %d \r\n\r\n' % len(ORDER) + ORDER
s = srv.conn()
for i in range(0, len(post), 997):
    s.sendall(post[i:i + 997])
    time.sleep(0.001)
head = recv_exactly(s, 200)
check('http: a POST in many pieces, header name in mixed case', head.startswith(b'HTTP/1.1 200 OK') and
      head.endswith(WANT[:200 - head.index(b'\r\n\r\n') - 4]), head)
s.close()
s = srv.conn()
s.sendall(b'POST /order HTTP/1.1\r\nContent-Length: 12x\r\n\r\n')
check('http: a malformed Content-Length gets 400 and the connection closes', recv_all(s).startswith(b'HTTP/1.1 400'))
s.close()
s = srv.conn()
s.sendall(b'POST /order HTTP/1.1\r\nContent-Length: 99999999\r\n\r\n')
check('http: a body over 1 MB is refused', recv_all(s).startswith(b'HTTP/1.1 400'))
s.close()
s = srv.conn()
s.sendall(b'POST /order HTTP/1.1\r\nContent-Length: 2\r\n\r\n[]' + REQ)
got = b''
while RESP not in got:
    d = s.recv(65536)
    if not d:
        break
    got += d
check('http: a JSON error (400) then the next pipelined request', got.startswith(b'HTTP/1.1 400') and RESP in got, got)
s.close()
results = []


def client():
    c = srv.conn()
    n = 0
    for _ in range(100):
        c.sendall(REQ)
        if recv_exactly(c, len(RESP)) == RESP:
            n += 1
    c.close()
    results.append(n)


ts = [threading.Thread(target=client) for _ in range(50)]
for t in ts:
    t.start()
for t in ts:
    t.join()
check('http: 50 keep-alive clients x 100 requests', sum(results) == 5000, sum(results))
rc, out, err = srv.kill()
check('http: no errors on stderr', err == '', err)


# ---- after a read that emptied the socket, the next recv waits for the poller without reading first
# (vu_net_recv): whatever comes next (bytes, a close with or without bytes, a reset, nothing until the
# timeout) must still be seen. Each connection's first byte picks the task; "k" comes back once the
# server has read it, so the socket is empty and the connection is in that state.
quiet = build(f'{HERE}/net/quiet.vu')


def begin(srv, kind):
    s = srv.conn()
    s.sendall(kind)
    return s if recv_exactly(s, 1) == b'k' else None


for threads in ('1', '4'):
    os.environ['VU_THREADS'] = threads
    srv = Server(quiet)
    tag = f'quiet ({threads} thread{"s" if threads != "1" else ""})'
    # bytes and the close together, the close alone, the close a little after the bytes, a reset
    want = []
    socks = [begin(srv, b'C') for _ in range(300)]
    for i, s in enumerate(socks):
        kind = i % 5
        if kind == 0:
            s.sendall(b'x' * (i + 1)); s.close(); want.append(i + 1)
        elif kind == 1:
            s.close(); want.append(0)
        elif kind == 2:
            s.sendall(b'y' * 7); time.sleep(0.002); s.close(); want.append(7)
        elif kind == 3:
            s.sendall(b'z' * 70000); s.close(); want.append(70000)
        else:
            reset(s); want.append(0)
    # exactly one buffer (65,536 bytes: a full read, then nothing), and a megabyte and a bit
    for n in (65536, 65536 * 2, (1 << 20) + 5, 1):
        s = begin(srv, b'C')
        time.sleep(0.05)
        s.sendall(b'q' * n)
        time.sleep(0.05)
        s.close()
        want.append(n)
    # the other side stops sending but keeps reading
    s = begin(srv, b'H')
    s.sendall(b'abc')
    got = recv_exactly(s, 3)
    time.sleep(0.05)
    s.shutdown(socket.SHUT_WR)
    got += recv_all(s)
    check(f'{tag}: a half-closed connection still gets its last reply', got == b'abcbye 3', got)
    s.close()
    s = begin(srv, b'H')
    s.sendall(b'abcd')
    s.shutdown(socket.SHUT_WR)
    got = recv_all(s)
    check(f'{tag}: bytes and the half-close together', got == b'abcdbye 4', got)
    s.close()
    # nothing arrives: the timeout still fires, and later bytes are still read
    for kind in (b'T', b'L'):
        s = begin(srv, kind)
        s.sendall(b'one')
        got = recv_exactly(s, 3)
        t0 = time.time()
        got += recv_exactly(s, 1)
        waited = time.time() - t0
        s.sendall(b'two')
        got += recv_exactly(s, 3)
        s.sendall(b'3')
        got += recv_exactly(s, 1)
        check(f'{tag}: {"recv" if kind == b"T" else "select"} times out with nothing to read, then reads again',
              got == b'oneTtwo3' and 0.2 < waited < 5, (got, waited))
        got = recv_all(s)   # two more timeouts, then the server closes
        check(f'{tag}: ... and gives up after three timeouts', got == b'TT', got)
        s.close()
    # bytes that arrive while the task is busy (no task waiting), one byte at a time, and many requests
    s = begin(srv, b'S')
    s.sendall(b'first')
    time.sleep(0.03)
    s.sendall(b'second')
    got = recv_exactly(s, 11)
    s.sendall(b'third')
    got += recv_exactly(s, 5)
    check(f'{tag}: bytes that arrived while the task was busy', got == b'firstsecondthird', got)
    s.close()
    # megabytes waiting in the socket: a recv returns its 1 MB limit with more behind it, and the
    # sender has nothing left to send that would tell the poller
    s = begin(srv, b'B')
    blob = os.urandom(12 << 20)
    s.setsockopt(socket.SOL_SOCKET, socket.SO_SNDBUF, 8 << 20)
    t = threading.Thread(target=s.sendall, args=(blob,))
    t.start()
    back = recv_exactly(s, len(blob))
    t.join()
    check(f'{tag}: 12 MB through a task that reads slowly', back == blob, len(back))
    s.close()
    s = begin(srv, b'P')
    ok = True
    for i in range(300):
        m = f'm{i};'.encode()
        if i % 3 == 0:
            for b in m:
                s.sendall(bytes([b]))
        else:
            s.sendall(m)
        ok = ok and recv_exactly(s, len(m)) == m
    check(f'{tag}: 300 requests on a connection handed to another task', ok)
    s.close()
    # a connection handed over, its next bytes sent at once (the other task may not be waiting yet)
    # or a little later (it is)
    ok = True
    for i in range(60):
        s = begin(srv, b'P')
        if i % 2:
            time.sleep(0.01)
        s.sendall(b'hello')
        ok = ok and recv_exactly(s, 5) == b'hello'
        s.close()
    check(f'{tag}: bytes sent just after the hand-over, and a little later', ok)
    results = []

    def pinger():
        c = begin(srv, b'P')
        n = 0
        for i in range(200):
            m = f'ping {i}'.encode()
            c.sendall(m)
            if recv_exactly(c, len(m)) == m:
                n += 1
        c.close()
        results.append(n)

    ts = [threading.Thread(target=pinger) for _ in range(40)]
    for t in ts:
        t.start()
    for t in ts:
        t.join()
    check(f'{tag}: 40 clients x 200 requests, one at a time each', sum(results) == 8000, sum(results))
    for _ in range(400):
        if srv.sockets('08') == 0:
            break
        time.sleep(0.05)
    s = srv.conn()
    s.sendall(b'X')
    rc, out, err = srv.finish()
    seen = sorted(int(l.split()[1]) for l in out.splitlines() if l.startswith('count '))
    check(f'{tag}: 304 closes seen, with every byte sent before them', rc == 0 and seen == sorted(want) and err == '',
          (rc, len(seen), len(want), [x for x in seen if x not in want][:5], err[-300:]))
del os.environ['VU_THREADS']

print(f"{counts['passed']} passed, {counts['failed']} failed")
sys.exit(1 if counts['failed'] else 0)
