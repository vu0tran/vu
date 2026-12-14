"""Exercise bounded HTTP fanout, PostgreSQL wire batching, and local folds."""
import os
import socket
import struct
import subprocess
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from nettest import build

here = Path(__file__).parent / 'workloads'
local = build(str(here / 'local.vu'))
network = build(str(here / 'network.vu'))
last = threading.Event()


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_GET(self):
        if self.path == '/last':
            last.set()
        if self.path == '/slow' and not last.wait(4):
            self.send_error(500)
            return
        body = self.path[1:].encode()
        self.send_response(200)
        self.send_header('Content-Length', str(len(body)))
        self.end_headers()
        self.wfile.write(body)


def msg(kind, body=b''):
    return kind + struct.pack('>I', len(body) + 4) + body


def read_packet(conn):
    n, = struct.unpack('>I', conn.recv(4, socket.MSG_WAITALL))
    return conn.recv(n - 4, socket.MSG_WAITALL) if n > 4 else b''


def serve_pg(c):
    c.settimeout(6)
    read_packet(c)
    ready = msg(b'Z', b'I')
    c.sendall(msg(b'R', bytes(4)) + ready)
    offset = 0
    for window in [64, 1, 3, 1]:
        # Withhold responses until the entire window is submitted.
        kinds = b''
        binds = []
        while not kinds.endswith(b'S'):
            kind = c.recv(1)
            body = read_packet(c)
            kinds += kind
            if kind == b'B':
                binds.append(body)
        assert kinds == b'P' + b'BDE' * window + b'S', kinds
        if window == 3:
            assert binds[0][6:10] == b'\xff' * 4
            c.sendall(msg(b'1') + msg(b'E', b'C22P02\0Mbad integer\0\0') + ready)
            continue
        data = msg(b'1')
        for bind in binds:
            text = str(offset).encode()
            if offset < 65:
                assert bind[10:-2] == text
            offset += 1
            data += msg(b'2') + msg(b'T', b'\0\1id\0' + bytes(18))
            data += msg(b'D', struct.pack('>HI', 1, len(text)) + text)
            data += msg(b'C', b'SELECT 1\0')
        c.sendall(data + ready)


for threads in ['1', '4']:
    out = subprocess.check_output([local], env=dict(os.environ, VU_THREADS=threads), timeout=20)
    assert out == b'3 5\n-4\n40004\n', out

with ThreadingHTTPServer(('127.0.0.1', 0), Handler) as http, socket.socket() as pg:
    threading.Thread(target=http.serve_forever, daemon=True).start()
    pg.bind(('127.0.0.1', 0))
    pg.listen()
    pg.settimeout(10)
    with subprocess.Popen([network, str(http.server_port), str(pg.getsockname()[1])],
                          stdout=subprocess.PIPE, text=True) as proc:
        try:
            with pg.accept()[0] as conn:
                serve_pg(conn)
            out, _ = proc.communicate(timeout=10)
            assert proc.returncode == 0 and out.splitlines() == [
                'slow', 'fast', 'error', 'last', '65 results',
                'server: bad integer (SQLSTATE 22P02)', 'recovered'], out
        finally:
            if proc.poll() is None:
                proc.kill()
            http.shutdown()
print('5 passed, 0 failed')
