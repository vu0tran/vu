"""Compare a one-function edit on disk with and without a persistent session."""
import json
from pathlib import Path
import subprocess
import tempfile
from time import perf_counter_ns

VU = Path(__file__).resolve().parents[2] / 'vu'


def main():
    count = 5000
    funcs = ''.join(f'fn value{i}(x: Int) -> Int:\n  return x + {i}\n\n'
                    for i in range(count))
    source = funcs + 'fn main():\n  print("{value0(7)}")\n'
    samples = {'once_ns': [], 'session_ns': [], 'skipped': []}
    with tempfile.TemporaryDirectory() as temp:
        path = Path(temp) / 'project.vu'
        path.write_text(source)
        with subprocess.Popen([VU, 'check', '--server', path], stdin=subprocess.PIPE,
                              stdout=subprocess.PIPE, text=True) as server:
            try:
                for i in range(10):
                    path.write_text(source.replace('return x + 0\n', f'return x + {i}\n'))
                    for mode in ['once_ns', 'session_ns'][::1 if i % 2 == 0 else -1]:
                        start = perf_counter_ns()
                        if mode == 'once_ns':
                            subprocess.run([VU, 'check', path], check=True)
                        else:
                            server.stdin.write('{}\n')
                            server.stdin.flush()
                            response = json.loads(server.stdout.readline())
                            if not response['ok']:
                                raise ValueError(response)
                            if i:
                                samples['skipped'].append(response['skipped'])
                        if i:
                            samples[mode].append(perf_counter_ns() - start)
            finally:
                server.stdin.close()
            if server.wait():
                raise RuntimeError('check server failed')
    print(json.dumps(samples, indent=2))


if __name__ == '__main__':
    main()
