import random
import sys

scale, seed = map(int, sys.argv[1:])
r = random.Random(seed)
d, h, c = 48, 64, 8
print(d, h, c)
for n in [d]*h + [h]*c:
    print(*(r.randint(-8, 8) for _ in range(n)))
for i in range(1500 * scale):
    print(*(r.randint(-100, 100) for _ in range(d)))
