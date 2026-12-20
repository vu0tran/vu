import random
import sys

scale, seed = map(int, sys.argv[1:])
r = random.Random(seed)
print(128)
for i in range(128 * 180 * scale):
    print(r.randrange(-12,13),r.randrange(-12,13),int(r.random()<.18))
