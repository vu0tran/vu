#!/usr/bin/env python3
"""Differential checks for the derived idiomatic graph examples."""
import os
import random
import shlex
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
LLM = os.path.dirname(HERE)
sys.path.insert(0, LLM)
import tasks

VU = os.environ.get('VU', os.path.join(LLM, '..', '..', 'vu'))
VU_FLAGS = shlex.split(os.environ.get('VU_FLAGS', ''))


def random_topo(rng):
    n = rng.randint(1, 40)
    edges = [(rng.randrange(n), rng.randrange(n)) for _ in range(rng.randint(0, n * 4))]
    return f'{n} {len(edges)}\n' + ''.join(f'{a} {b}\n' for a, b in edges)


def random_dijkstra(rng):
    n = rng.randint(1, 40)
    edges = [(rng.randrange(n), rng.randrange(n), rng.choice((0, 1, 2, 1000)))
             for _ in range(rng.randint(0, n * 5))]
    source = rng.randrange(n)
    return f'{n} {len(edges)} {source}\n' + ''.join(f'{a} {b} {w}\n' for a, b, w in edges)


def check(name, task, extras, out):
    source = os.path.join(HERE, name + '.vu')
    binary = os.path.join(out, name)
    built = subprocess.run([VU, 'build', source, '-o', binary] + VU_FLAGS,
                           capture_output=True, text=True)
    if built.returncode:
        raise RuntimeError(built.stderr or built.stdout)
    cases = task.gen(random.Random(1)) + extras
    for index, input_text in enumerate(cases):
        expected = task.ref(input_text)
        result = subprocess.run([binary], input=input_text, capture_output=True, text=True, timeout=10)
        if result.returncode or result.stdout != expected:
            print(f'{name} case {index} failed (exit {result.returncode})', file=sys.stderr)
            print(f'input: {input_text[:500]!r}', file=sys.stderr)
            print(f'want:  {expected[:500]!r}', file=sys.stderr)
            print(f'got:   {result.stdout[:500]!r}', file=sys.stderr)
            print(result.stderr[-500:], file=sys.stderr)
            return False
    print(f'{name}: {len(cases)} passed')
    return True


def main():
    rng = random.Random(20261215)
    topo = [random_topo(rng) for _ in range(200)]
    dijkstra = [random_dijkstra(rng) for _ in range(200)]
    with tempfile.TemporaryDirectory() as out:
        ok = check('topo', tasks.Topo, topo, out)
        ok = check('dijkstra', tasks.Dijkstra, dijkstra, out) and ok
    return 0 if ok else 1


if __name__ == '__main__':
    sys.exit(main())
