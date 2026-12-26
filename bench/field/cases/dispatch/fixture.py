import random
import sys

scale, seed = map(int, sys.argv[1:])
r = random.Random(seed)
print(256)
for i in range(6000 * scale):
    print(i//3, *(r.randrange(100) for _ in range(4)), r.randrange(8,50))
