"""vuredis (redis/main.vu) against Redis's protocol, over raw sockets.

Fixed checks (replies as Redis's documentation gives them) always run. When `redis-server` is on
PATH, every command in CASES also runs against a real Redis and the replies must be the same bytes
(the order of set and hash members aside). Usage: python3 tests/run_redis.py [--san|--tsan ...]
(extra arguments go to `vu build`; set CC=clang for --tsan)."""
import os
import shutil
import socket
import subprocess
import sys
import tempfile
import threading
import time

HERE = os.path.dirname(os.path.abspath(__file__))
VU = os.environ.get('VU', f'{HERE}/../vu').split()
work = tempfile.mkdtemp()
counts = {'passed': 0, 'failed': 0}


def check(name, ok, detail=''):
    if ok:
        counts['passed'] += 1
        print(f'ok    {name}')
    else:
        counts['failed'] += 1
        print(f'FAIL  {name}\n      {str(detail)[:800]}')


def free_port():
    s = socket.socket()
    s.bind(('127.0.0.1', 0))
    p = s.getsockname()[1]
    s.close()
    return p


def wait_port(port, proc):
    for _ in range(1000):
        if proc.poll() is not None:
            return False
        try:
            socket.create_connection(('127.0.0.1', port), timeout=1).close()
            return True
        except OSError:
            time.sleep(0.01)
    return False


class Srv:
    def __init__(self, argv, port):
        self.port = port
        self.err = open(os.path.join(work, f'err{port}.txt'), 'w+')
        self.p = subprocess.Popen(argv, stdout=subprocess.DEVNULL, stderr=self.err)
        if not wait_port(port, self.p):
            self.err.seek(0)
            raise SystemExit(f'server did not start: {argv}\n{self.err.read()}')

    def stop(self):
        self.p.terminate()
        try:
            self.p.wait(10)
        except subprocess.TimeoutExpired:
            self.p.kill()
            self.p.wait()
        self.err.seek(0)
        return self.err.read()


class Client:
    def __init__(self, port):
        self.s = socket.create_connection(('127.0.0.1', port), timeout=10)
        self.s.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
        self.buf = b''

    def fill(self):
        d = self.s.recv(1 << 20)
        if not d:
            raise EOFError('connection closed')
        self.buf += d

    def line(self):
        while b'\r\n' not in self.buf:
            self.fill()
        i = self.buf.index(b'\r\n')
        l, self.buf = self.buf[:i], self.buf[i + 2:]
        return l

    # One reply as raw bytes, and as a value: bytes, int, None, list, or ('err', text).
    def reply(self):
        l = self.line()
        t, rest = l[:1], l[1:]
        if t == b'+':
            return l + b'\r\n', rest.decode()
        if t == b'-':
            return l + b'\r\n', ('err', rest.decode())
        if t == b':':
            return l + b'\r\n', int(rest)
        if t == b'$':
            n = int(rest)
            if n < 0:
                return l + b'\r\n', None
            while len(self.buf) < n + 2:
                self.fill()
            v, self.buf = self.buf[:n], self.buf[n + 2:]
            return l + b'\r\n' + v + b'\r\n', v
        if t == b'*':
            n = int(rest)
            if n < 0:
                return l + b'\r\n', None
            raw, vals = l + b'\r\n', []
            for _ in range(n):
                r, v = self.reply()
                raw += r
                vals.append(v)
            return raw, vals
        raise ValueError(f'bad reply line {l!r}')

    def send(self, *args):
        self.s.sendall(enc(args))

    def cmd(self, *args):
        self.send(*args)
        return self.reply()[1]

    def raw(self, data):
        self.s.sendall(data)

    def close(self):
        self.s.close()


def enc(args):
    out = b'*%d\r\n' % len(args)
    for a in args:
        a = a if isinstance(a, bytes) else str(a).encode()
        out += b'$%d\r\n%s\r\n' % (len(a), a)
    return out


# ---- build and start
exe = os.path.join(work, 'vuredis')
r = subprocess.run(VU + ['build', f'{HERE}/../redis/main.vu', '-o', exe] + sys.argv[1:], capture_output=True, text=True)
if r.returncode:
    print(f'FAIL  build\n{r.stdout}{r.stderr}')
    sys.exit(1)
vport = free_port()
vu = Srv([exe, str(vport)], vport)
real = None
if shutil.which('redis-server'):
    rport = free_port()
    real = Srv(['redis-server', '--port', str(rport), '--save', '', '--appendonly', 'no', '--bind', '127.0.0.1',
                '--protected-mode', 'no', '--dir', work], rport)

# ---- fixed checks: what the Redis documentation says each reply is
c = Client(vport)
E_WT = ('err', 'WRONGTYPE Operation against a key holding the wrong kind of value')
fixed = [
    (['PING'], 'PONG'),
    (['PING', 'hi'], b'hi'),
    (['ECHO', 'x y'], b'x y'),
    (['SET', 'k', 'v'], 'OK'),
    (['GET', 'k'], b'v'),
    (['GET', 'nope'], None),
    (['SET', 'k', 'w', 'NX'], None),
    (['SET', 'k', 'w', 'XX', 'GET'], b'v'),
    (['SET', 'new', 'w', 'XX'], None),
    (['SET', 'k', 'v', 'EX', '0'], ('err', "ERR invalid expire time in 'set' command")),
    (['SET', 'k', 'v', 'NX', 'XX'], ('err', 'ERR syntax error')),
    (['SET', 'k', 'v', 'EX', 'x'], ('err', 'ERR value is not an integer or out of range')),
    (['INCR', 'n'], 1),
    (['INCRBY', 'n', '41'], 42),
    (['DECR', 'n'], 41),
    (['INCR', 'k'], ('err', 'ERR value is not an integer or out of range')),
    (['SET', 'big', '9223372036854775807'], 'OK'),
    (['INCR', 'big'], ('err', 'ERR increment or decrement would overflow')),
    (['MSET', 'a', '1', 'b', '2'], 'OK'),
    (['MGET', 'a', 'b', 'zz'], [b'1', b'2', None]),
    (['EXISTS', 'a', 'a', 'zz'], 2),
    (['DEL', 'a', 'zz'], 1),
    (['TTL', 'b'], -1),
    (['TTL', 'zz'], -2),
    (['EXPIRE', 'b', '100'], 1),
    (['TTL', 'b'], 100),
    (['PERSIST', 'b'], 1),
    (['TTL', 'b'], -1),
    (['EXPIRE', 'zz', '100'], 0),
    (['TYPE', 'b'], 'string'),
    (['TYPE', 'zz'], 'none'),
    (['LPUSH', 'l', 'a', 'b'], 2),
    (['RPUSH', 'l', 'c'], 3),
    (['LRANGE', 'l', '0', '-1'], [b'b', b'a', b'c']),
    (['LLEN', 'l'], 3),
    (['LPOP', 'l'], b'b'),
    (['RPOP', 'l'], b'c'),
    (['GET', 'l'], E_WT),
    (['TYPE', 'l'], 'list'),
    (['HSET', 'h', 'f', '1', 'g', '2'], 2),
    (['HGET', 'h', 'f'], b'1'),
    (['HGETALL', 'h'], [b'f', b'1', b'g', b'2']),
    (['HDEL', 'h', 'f', 'x'], 1),
    (['HLEN', 'h'], 1),
    (['LPUSH', 'h', 'x'], E_WT),
    (['SADD', 's', 'a', 'b', 'a'], 2),
    (['SISMEMBER', 's', 'a'], 1),
    (['SCARD', 's'], 2),
    (['SREM', 's', 'a'], 1),
    (['SMEMBERS', 's'], [b'b']),
    (['ZADD', 'z', '1', 'a', '2.5', 'b'], 2),
    (['ZSCORE', 'z', 'b'], b'2.5'),
    (['ZRANGE', 'z', '0', '-1', 'WITHSCORES'], [b'a', b'1', b'b', b'2.5']),
    (['ZADD', 'z', 'x', 'a'], ('err', 'ERR value is not a valid float')),
    (['GET'], ('err', "ERR wrong number of arguments for 'get' command")),
    (['NOSUCH', 'a'], ('err', "ERR unknown command 'NOSUCH', with args beginning with: 'a' ")),
    (['CLIENT', 'SETNAME', 'me'], 'OK'),
    (['CONFIG', 'GET', 'save'], [b'save', b'']),
    (['FLUSHDB'], 'OK'),
    (['DBSIZE'], 0),
]
for args, want in fixed:
    got = c.cmd(*args)
    check(f'fixed: {" ".join(args)}', got == want, (got, want))

# ---- the same commands against both servers
CASES = [
    ['SET', 'k', 'v'], ['SET', 'k', 'v2', 'GET'], ['SET', 'k', 'v3', 'NX', 'GET'], ['SET', 'k', 'v', 'KEEPTTL', 'EX', '1'],
    ['SET', 'k', 'v', 'PX', '-1'], ['SET', 'k', 'v', 'EX', '9999999999999999'], ['SET', 'k', 'v', 'FOO'],
    ['SET', 'k'], ['SET', 'k', 'v', 'EX'], ['SETNX', 'k', 'x'], ['SETNX', 'k2', 'x'], ['GETSET', 'k2', 'y'],
    ['GETDEL', 'k2'], ['GETDEL', 'k2'], ['STRLEN', 'k'], ['APPEND', 'k', 'abc'], ['APPEND', 'nk', 'abc'],
    ['INCR', 'i'], ['INCRBY', 'i', '-5'], ['DECRBY', 'i', '3'], ['INCRBY', 'i', 'x'], ['INCRBY', 'i', '1.5'],
    ['INCRBY', 'i', '09'], ['INCRBY', 'i', '+1'], ['INCRBY', 'i', ' 1'], ['INCRBY', 'i', '-9223372036854775808'],
    ['INCRBY', 'i', '-9223372036854775808'], ['INCRBY', 'i', '9223372036854775808'], ['DECRBY', 'i', '-9223372036854775808'],
    ['SET', 'sp', ' 1'], ['INCR', 'sp'], ['SET', 'f', '1.5'], ['INCRBYFLOAT', 'f', '0.1'], ['INCRBYFLOAT', 'f', 'x'],
    ['INCRBYFLOAT', 'f', '1e3'], ['INCR', 'f'],
    ['MSET', 'a'], ['MSET', 'a', '1', 'b'], ['MSET', 'a', '1', 'b', '2'], ['MGET', 'a', 'b', 'c'], ['MSETNX', 'a', '3', 'c', '4'],
    ['MSETNX', 'c', '3', 'd', '4'], ['MGET', 'c', 'd'],
    ['DEL'], ['DEL', 'a', 'a', 'b'], ['EXISTS', 'c', 'c', 'nope'], ['EXISTS'],
    ['EXPIRE', 'c', '100'], ['TTL', 'c'], ['PTTL', 'nope'], ['EXPIRE', 'c', 'x'], ['EXPIRE', 'c', '100', 'NX'],
    ['EXPIRE', 'c', '200', 'XX'], ['EXPIRE', 'c', '50', 'GT'], ['EXPIRE', 'c', '50', 'LT'], ['TTL', 'c'],
    ['EXPIRE', 'c', '1', 'NX', 'XX'], ['EXPIRE', 'c', '1', 'GT', 'LT'], ['EXPIRE', 'c', '1', 'ZZ'],
    ['EXPIRE', 'c', '9223372036854775807'], ['PEXPIRE', 'c', '9223372036854775807'],
    ['PERSIST', 'c'], ['PERSIST', 'c'], ['PERSIST', 'nope'], ['EXPIRE', 'd', '-1'], ['EXISTS', 'd'],
    ['TYPE', 'c'], ['TYPE', 'nope'],
    ['LPUSH', 'l', 'a', 'b', 'c'], ['RPUSH', 'l', 'd', 'e'], ['LRANGE', 'l', '0', '-1'], ['LRANGE', 'l', '-2', '100'],
    ['LRANGE', 'l', '3', '1'], ['LRANGE', 'l', 'a', '1'], ['LRANGE', 'nope', '0', '-1'], ['LLEN', 'l'], ['LINDEX', 'l', '-1'],
    ['LINDEX', 'l', '99'], ['LPOP', 'l'], ['RPOP', 'l'], ['LPOP', 'l', '2'], ['RPOP', 'l', '0'], ['LPOP', 'nope'],
    ['LPOP', 'nope', '1'], ['LPOP', 'l', '-1'], ['LPOP', 'l', '5'], ['EXISTS', 'l'], ['LPUSHX', 'l', 'a'], ['RPUSHX', 'l', 'a'],
    ['LPUSH', 'k', 'x'], ['LRANGE', 'k', '0', '1'], ['LLEN', 'k'], ['LPOP', 'k'],
    ['HSET', 'h', 'a', '1'], ['HSET', 'h', 'a', '2', 'b', '3'], ['HSET', 'h', 'a'], ['HGET', 'h', 'a'], ['HGET', 'h', 'z'],
    ['HGET', 'nope', 'a'], ['HMGET', 'h', 'a', 'z'], ['HMGET', 'nope', 'a'], ['HEXISTS', 'h', 'b'], ['HLEN', 'h'],
    ['HINCRBY', 'h', 'a', '5'], ['HINCRBY', 'h', 'a', 'x'], ['HSETNX', 'h', 'a', '9'], ['HSETNX', 'h', 'n', '9'],
    ['HDEL', 'h', 'a', 'b', 'n', 'q'], ['EXISTS', 'h'], ['HGETALL', 'nope'], ['HGET', 'k', 'a'], ['HMSET', 'h2', 'a', '1'],
    ['SADD', 's', 'a', 'b', 'c', 'a'], ['SADD', 's', 'a'], ['SISMEMBER', 's', 'b'], ['SISMEMBER', 's', 'z'], ['SCARD', 's'],
    ['SREM', 's', 'a', 'z'], ['SREM', 'nope', 'a'], ['SREM', 's', 'b', 'c'], ['EXISTS', 's'], ['SMEMBERS', 'nope'],
    ['SADD', 'k', 'x'], ['SCARD', 'k'],
    ['ZADD', 'z', '1', 'a', '2', 'b', '3', 'c'], ['ZADD', 'z', 'CH', '5', 'a', '9', 'new'], ['ZADD', 'z', 'NX', '7', 'a'],
    ['ZADD', 'z', 'XX', '7', 'zz'], ['ZADD', 'z', 'INCR', '2', 'a'], ['ZADD', 'z', 'INCR', '1', 'a', '2', 'b'],
    ['ZADD', 'z', 'NX', 'XX', '1', 'a'], ['ZADD', 'z', 'GT', 'LT', '1', 'a'], ['ZADD', 'z', 'GT', '1', 'a'],
    ['ZADD', 'z', '1'], ['ZADD', 'z', 'inf', 'i', '-inf', 'ni', '1e30', 'e', '0.1', 'p'],
    ['ZRANGE', 'z', '0', '-1', 'WITHSCORES'], ['ZRANGE', 'z', '0', '1'], ['ZRANGE', 'z', '-2', '-1', 'WITHSCORES'],
    ['ZREVRANGE', 'z', '0', '2'], ['ZRANGE', 'z', '0', '-1', 'REV'], ['ZSCORE', 'z', 'a'], ['ZSCORE', 'z', 'i'], ['ZSCORE', 'z', 'q'],
    ['ZCARD', 'z'], ['ZRANK', 'z', 'b'], ['ZREVRANK', 'z', 'b'], ['ZRANK', 'z', 'zz'], ['ZREM', 'z', 'a', 'zz'],
    ['ZRANGE', 'nope', '0', '-1'], ['ZSCORE', 'k', 'a'], ['ZADD', 'k', '1', 'a'],
    ['ECHO'], ['ECHO', 'a', 'b'], ['PING', 'a', 'b'], ['GET', 'a', 'b'], ['nosuch'], ['NoSuch', 'a', 'b c'],
    ['ZADD', 'z2', '-0', 'a'], ['ZSCORE', 'z2', 'a'], ['ZADD', 'z2', 'nan', 'b'], ['ZADD', 'z2', '1e400', 'c'],
    ['ZADD', 'z2', '.5', 'd'], ['ZADD', 'z2', '5.', 'e'], ['ZADD', 'z2', ' 1', 'f'], ['ZADD', 'z2', '0x10', 'g'],
    ['ZADD', 'z2', '1.5e-7', 'h'], ['ZADD', 'z2', '123456789012345678', 'j'], ['ZADD', 'z2', '-1e-300', 'k'],
    ['ZADD', 'z2', '+inf', 'l'], ['ZADD', 'z2', 'Infinity', 'm'], ['ZRANGE', 'z2', '0', '-1', 'WITHSCORES'],
    ['INCRBYFLOAT', 'f2', '-0'], ['INCRBYFLOAT', 'f2', '1e308'], ['INCRBYFLOAT', 'f2', '1e308'], ['INCRBYFLOAT', 'f3', '3.0e-5'],
    ['SETEX', 'k', '0', 'v'], ['SETEX', 'k', '-5', 'v'], ['SETEX', 'k', '9223372036854775807', 'v'],
    ['PSETEX', 'k', '9223372036854775807', 'v'], ['PSETEX', 'k', '100000', 'v'], ['SETEX', 'k', 'x', 'v'],
    ['RPUSH', 'r', '1', '2', '3'], ['LRANGE', 'r', '-9223372036854775808', '9223372036854775807'], ['LPOP', 'r', 'x'],
    ['LINDEX', 'r', '-9223372036854775808'], ['SET', 'k', 'v', 'PX', '9223372036854775807'],
    ['SET', 'k', 'v', 'EXAT', '1'], ['EXISTS', 'k'], ['SET', 'k', 'v', 'EX', '1', 'PX', '1'], ['SET', 'k', 'v', 'GET', 'GET'],
    ['EXPIREAT', 'r', '1'], ['EXISTS', 'r'], ['HINCRBY', 'hh', 'f', '9223372036854775807'], ['HINCRBY', 'hh', 'f', '1'],
    ['ZADD', 'z3', '1e10', 'a', '1e17', 'b', '1e20', 'c', '1.25e-6', 'd', '0.000001', 'e', '0.00001234', 'f', '-2.5e25', 'g',
     '1234.5678', 'h', '1.7976931348623157e308', 'i', '-0x1F', 'j', '0.1', 'k', '1e-7', 'l', '123.456e-3', 'm'],
    ['ZRANGE', 'z3', '0', '-1', 'WITHSCORES'],
    ['TTL'], ['SELECT', '0'], ['SELECT', 'x'], ['DBSIZE'], ['FLUSHALL'], ['DBSIZE'],
]
ORDERLESS = {'SMEMBERS', 'HGETALL', 'KEYS'}
if real:
    rc = Client(real.port)
    c.cmd('FLUSHALL')
    for args in CASES:
        got, want = c.cmd(*args), rc.cmd(*args)
        if args[0].upper() in ORDERLESS and isinstance(got, list) and isinstance(want, list):
            got, want = sorted(got), sorted(want)
        check(f'same as redis: {" ".join(args)}', got == want, (got, want))
    # KEYS and SCAN with patterns
    for cl in (c, rc):
        cl.cmd('FLUSHALL')
        for k in ['hello', 'hallo', 'hxllo', 'hllo', 'heeeello', 'a*b', 'a?b', 'h[a]llo', 'x']:
            cl.cmd('SET', k, '1')
        cl.cmd('RPUSH', 'lst', 'a')
    for pat in ['*', 'h?llo', 'h*llo', 'h[ae]llo', 'h[^e]llo', 'h[a-b]llo', 'a\\*b', 'a\\?b', '*[', 'h[a', 'x', '']:
        got, want = sorted(c.cmd('KEYS', pat)), sorted(rc.cmd('KEYS', pat))
        check(f'same as redis: KEYS {pat}', got == want, (got, want))
    def scan_all(cl, *extra):
        cur, seen = b'0', []
        while True:
            cur, ks = cl.cmd('SCAN', cur, *extra)
            seen += ks
            if cur == b'0':
                return sorted(set(seen))
    for extra in [(), ('MATCH', 'h*'), ('COUNT', '2'), ('TYPE', 'list'), ('TYPE', 'string', 'MATCH', 'a*')]:
        got, want = scan_all(c, *extra), scan_all(rc, *extra)
        check(f'same as redis: SCAN {" ".join(extra)}', got == want, (got, want))
    for args in (['SCAN', 'x'], ['SCAN', '0', 'COUNT', '0'], ['SCAN', '0', 'BOGUS', 'x']):
        got, want = c.cmd(*args), rc.cmd(*args)
        check(f'same as redis: {" ".join(args)}', got == want, (got, want))
    # inline commands
    for line in [b'SET il "a b\\x41"\r\n', b'GET il\r\n', b"ECHO 'x y'\r\n", b'  PING  \n', b'\r\n', b'ECHO "unbalanced\r\n']:
        a, b = Client(vport), Client(real.port)
        a.raw(line + b'PING\r\n')
        b.raw(line + b'PING\r\n')
        ga, gb = a.reply()[0], b.reply()[0]
        check(f'same as redis: inline {line!r}', ga == gb, (ga, gb))
        a.close()
        b.close()
    # protocol errors: the reply, then the connection is closed
    for bad in [b'*0\r\n*-1\r\nPING\r\n', b'*x\r\n', b'*1\r\n$x\r\n', b'*1\r\n+foo\r\n', b'*2\r\n$-5\r\n']:
        out = []
        for port in (vport, real.port):
            cl = Client(port)
            cl.raw(bad)
            got = cl.reply()[0]
            try:
                cl.s.settimeout(2)
                cl.fill()
                closed = False
            except EOFError:
                closed = True
            except socket.timeout:
                closed = False
            out.append((got, closed))
            cl.close()
        check(f'same as redis: protocol error {bad!r}', out[0] == out[1], out)
    rc.close()

# ---- pipelining: many commands in one write, replies in order
c.cmd('FLUSHALL')
N = 5000
c.raw(b''.join(enc(['INCR', 'p']) for _ in range(N)) + enc(['GET', 'p']))
got = [c.reply()[1] for _ in range(N + 1)]
check('pipeline: 5000 INCRs in one write answer 1..5000 in order', got == list(range(1, N + 1)) + [b'5000'], got[-3:])
# a request split into single bytes
data = enc(['SET', 'frag', 'x' * 100]) + enc(['GET', 'frag'])
for i in range(len(data)):
    c.raw(data[i:i + 1])
check('fragments: a request sent byte by byte', c.reply()[1] == 'OK' and c.reply()[1] == b'x' * 100)
big = os.urandom(3 << 20)
c.send('SET', 'big', big)
c.reply()
check('large values: 3 MB round-trips', c.cmd('GET', 'big') == big)

# ---- expiry: lazy and periodic
c.cmd('FLUSHALL')
c.cmd('SET', 'e1', 'v', 'PX', '100')
c.cmd('SET', 'e2', 'v', 'PX', '100')
c.cmd('SET', 'keep', 'v')
time.sleep(0.35)
check('expiry: an expired key reads as missing', c.cmd('GET', 'e1') is None)
check('expiry: the periodic sweep removed the other', c.cmd('DBSIZE') == 1)

# ---- QUIT answers OK and closes; what came before it in the batch runs
q = Client(vport)
q.raw(enc(['SET', 'beforequit', '1']) + enc(['QUIT']) + enc(['SET', 'afterquit', '1']))
r1, r2 = q.reply()[1], q.reply()[1]
try:
    q.fill()
    closed = False
except EOFError:
    closed = True
check('quit: +OK then the connection closes', r1 == 'OK' and r2 == 'OK' and closed)
time.sleep(0.05)
check('quit: commands after QUIT are not run', c.cmd('EXISTS', 'beforequit', 'afterquit') == 1)

# ---- pub/sub
sub = Client(vport)
check('pubsub: SUBSCRIBE replies per channel', sub.cmd('SUBSCRIBE', 'news', 'misc') == [b'subscribe', b'news', 1]
      and sub.reply()[1] == [b'subscribe', b'misc', 2])
psub = Client(vport)
check('pubsub: PSUBSCRIBE', psub.cmd('PSUBSCRIBE', 'n*') == [b'psubscribe', b'n*', 1])
check('pubsub: PUBLISH counts receivers', c.cmd('PUBLISH', 'news', 'hi') == 2)
check('pubsub: the subscriber gets the message', sub.reply()[1] == [b'message', b'news', b'hi'])
check('pubsub: the pattern subscriber gets a pmessage', psub.reply()[1] == [b'pmessage', b'n*', b'news', b'hi'])
check('pubsub: other commands are refused while subscribed', sub.cmd('GET', 'x') == (
    'err', "ERR Can't execute 'get': only (P|S)SUBSCRIBE / (P|S)UNSUBSCRIBE / PING / QUIT / RESET are allowed in this context"))
check('pubsub: PING while subscribed', sub.cmd('PING') == [b'pong', b''])
check('pubsub: UNSUBSCRIBE one', sub.cmd('UNSUBSCRIBE', 'news') == [b'unsubscribe', b'news', 1])
check('pubsub: PUBLISH to nobody', c.cmd('PUBLISH', 'zzz', 'x') == 0)
check('pubsub: UNSUBSCRIBE all leaves pub/sub mode', sub.cmd('UNSUBSCRIBE') == [b'unsubscribe', b'misc', 0]
      and sub.cmd('PING') == 'PONG')
psub.close()
time.sleep(0.1)
check('pubsub: a closed subscriber is forgotten', c.cmd('PUBLISH', 'news', 'x') == 0)
sub.close()

# ---- a subscriber that stops reading is dropped; everyone else keeps being served
slow = Client(vport)
slow.s.setsockopt(socket.SOL_SOCKET, socket.SO_RCVBUF, 4096)
slow.cmd('SUBSCRIBE', 'flood')
fast = Client(vport)
fast.cmd('SUBSCRIBE', 'flood')
payload = 'x' * 2000
pub = Client(vport)
t0 = time.time()
got_fast = [0]


def drain():
    try:
        while got_fast[0] < 20000:
            fast.reply()
            got_fast[0] += 1
    except Exception:
        pass


dt = threading.Thread(target=drain)
dt.start()
receivers = []
for i in range(20000):
    pub.send('PUBLISH', 'flood', payload)
    receivers.append(pub.reply()[1])
    if i % 2000 == 0:
        time.sleep(0.01)
dt.join(30)
check('slow subscriber: publishing never stalls the server', time.time() - t0 < 30, time.time() - t0)
check('slow subscriber: it is dropped, so later messages reach one receiver', receivers[0] == 2 and receivers[-1] == 1, (receivers[0], receivers[-1]))
check('slow subscriber: the reading subscriber got all 20000', got_fast[0] == 20000, got_fast[0])
check('slow subscriber: the server still answers', pub.cmd('PING') == 'PONG')
slow.close()
fast.close()
pub.close()

# ---- 2000 connections open at once, each with its own key
conns = [Client(vport) for _ in range(2000)]
for i, cl in enumerate(conns):
    cl.send('SET', f'conn{i}', i)
ok_all = all(cl.reply()[1] == 'OK' for cl in conns)
for i, cl in enumerate(conns):
    cl.send('GET', f'conn{i}')
ok_all = ok_all and all(cl.reply()[1] == str(i).encode() for i, cl in enumerate(conns))
for cl in conns[::2]:
    cl.s.close()
ok_all = ok_all and all(cl.cmd('PING') == 'PONG' for cl in conns[1::2])
check('2000 connections at once each read their own key, closes in between', ok_all)
for cl in conns[1::2]:
    cl.close()

# ---- many clients at once against the shared keyspace
c.cmd('DEL', 'ctr')
errs = []


def worker(i):
    try:
        w = Client(vport)
        for j in range(500):
            if w.cmd('INCR', 'ctr') is None:
                errs.append('nil')
            w.cmd('SET', f'w{i}', j)
        w.close()
    except Exception as e:
        errs.append(repr(e))


ts = [threading.Thread(target=worker, args=(i,)) for i in range(40)]
for t in ts:
    t.start()
for t in ts:
    t.join()
check('concurrency: 40 clients x 500 INCRs count 20000', not errs and c.cmd('GET', 'ctr') == b'20000', (errs[:3], c.cmd('GET', 'ctr')))
check('concurrency: every client\'s last SET is there', c.cmd('MGET', *[f'w{i}' for i in range(40)]) == [b'499'] * 40)
c.close()

err = vu.stop()
check('no sanitizer or runtime reports on stderr', 'WARNING' not in err and 'ERROR' not in err and 'panic' not in err, err[-2000:])
if real:
    real.stop()
print(f"{counts['passed']} passed, {counts['failed']} failed")
sys.exit(1 if counts['failed'] else 0)
