import random
import sys

scale, seed = map(int, sys.argv[1:])
r = random.Random(seed)
n, inputs = 3000, 128
print(n, inputs)
for i in range(inputs, n):
    print(r.randrange(max(0, i-130), i), r.randrange(i), r.randrange(1, 100))
for i in range(500 * scale):
    print(r.randrange(inputs), r.randrange(100000))
