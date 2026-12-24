import random
import sys

scale, seed = map(int, sys.argv[1:])
r = random.Random(seed)
print(2048, 16000)
for i in range(20000 * scale):
    print(int(r.random() ** 3 * 16000), r.randint(50, 50000) if r.random() < .32 else 0, r.randrange(100, 20000))
