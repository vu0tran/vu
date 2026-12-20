import random
import sys

scale, seed = map(int, sys.argv[1:])
r = random.Random(seed)
n = 160
print(n, 9000)
for _ in range(9000):
    t = _ // 7
    print(t, r.randrange(n), r.randrange(n), t+r.randint(2, 40))
for _ in range(200 * scale):
    print(r.randrange(n), r.randrange(n), r.randrange(1300))
