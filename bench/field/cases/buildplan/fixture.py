import random
import sys

scale, seed = map(int, sys.argv[1:])
r = random.Random(seed)
n = 3500
edges = [(r.randrange(i),i) for i in range(1,n) for _ in range(3)]
print(n, len(edges))
print(*(r.randint(1,500) for _ in range(n)))
for edge in edges:
    print(*edge)
for _ in range(300 * scale):
    print(int(r.random()**3*n))
