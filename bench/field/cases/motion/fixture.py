import random
import sys

scale, seed = map(int, sys.argv[1:])
r = random.Random(seed)
w, h = 128, 96
print(w, h)
for t in range(10 * scale):
    x, y = (5*t) % (w-24), (3*t) % (h-24)
    for j in range(h):
        print(*(r.randrange(20, 36) + 150 * (x <= k < x+24 and y <= j < y+24) for k in range(w)))
