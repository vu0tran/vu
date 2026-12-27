"""Compare two builds of server.vu on one worker, using wrk against localhost."""
from collections import Counter
import http.client
import json
import os
from pathlib import Path
import random
import socket
import statistics
import subprocess
import sys
import tempfile
import time

SCRIPT = """
local function read(name)
    local f = assert(io.open(os.getenv(name), "rb"))
    local data = f:read("*a")
    f:close()
    return data
end
wrk.method = "POST"
wrk.path = "/usage"
wrk.headers["Content-Type"] = "application/json"
wrk.body = read("BATCH")
local expected = read("EXPECTED")
local worker
function setup(t) worker = t end
checked = 0
bad = 0
function response(status, headers, body)
    if status ~= 200 or body ~= expected then bad = bad + 1 end
    checked = checked + 1
end
function done(s)
    local e = s.errors
    print("checked", worker:get("checked"), worker:get("bad"), s.requests,
          e.connect + e.read + e.write + e.status + e.timeout, s.duration)
end
"""


def trial(exe, folder, data, expected):
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    env = dict(os.environ, VU_THREADS="1", BATCH=str(folder / "batch"), EXPECTED=str(folder / "expected"))
    proc = subprocess.Popen([exe, str(port)], env=env)
    try:
        for _ in range(150):
            if proc.poll() is not None:
                raise RuntimeError("server exited")
            try:
                conn = http.client.HTTPConnection("127.0.0.1", port, timeout=3)
                conn.connect()
                break
            except ConnectionRefusedError:
                time.sleep(0.02)
        else:
            raise RuntimeError("server did not start")
        for payload, status in [(b"[!", 400), (data, 200)]:
            conn.request("POST", "/usage", payload, {"Content-Type": "application/json"})
            res = conn.getresponse()
            body = res.read()
            if res.status != status or (status == 200 and body != expected):
                raise ValueError((res.status, body[:100]))
        conn.close()
        out = subprocess.check_output(["wrk", "-t1", "-c4", "-d2s", "-s", folder / "post.lua",
                                       f"http://127.0.0.1:{port}"], env=env, text=True, timeout=10)
        line, = [s for s in out.splitlines() if s.startswith("checked")]
        checked, bad, requests, errors, micros = map(int, line.split()[1:])
        if not checked or checked != requests or bad or errors:
            raise RuntimeError(out)
        return checked, micros, checked * 2_000_000 / micros
    finally:
        proc.terminate()
        try:
            proc.wait(5)
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.wait()


def run(folder, before, after):
    rng = random.Random(872)
    batch = [dict(service=f"svc-{rng.randrange(20)}", path=f"/records/{i}",
                  bytes=rng.randrange(100000)) for i in range(1000)]
    sums = Counter()
    for r in batch:
        sums[r["service"]] += r["bytes"]
    data = json.dumps(batch).encode()
    expected = json.dumps(sums, separators=(",", ":")).encode()
    (folder / "batch").write_bytes(data)
    (folder / "expected").write_bytes(expected)
    (folder / "post.lua").write_text(SCRIPT)
    print("Request bytes", len(data), flush=True)
    results = [[], []]
    for i in range(6):
        for index in ([0, 1] if i % 2 == 0 else [1, 0]):
            n, micros, rate = trial([before, after][index], folder, data, expected)
            print(i, ["before", "after"][index], n, micros, round(rate), flush=True)
            results[index].append(rate)
    print("Median verified responses per two seconds", *map(statistics.median, results))


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as work:
        run(Path(work), *sys.argv[1:])
