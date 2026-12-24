import random
import sys

scale, seed = map(int, sys.argv[1:])
r = random.Random(seed)
print(800)
for i in range(8001 * scale):
    print(r.randrange(4500), -1 if r.random()<.25 else r.randrange(100000))
