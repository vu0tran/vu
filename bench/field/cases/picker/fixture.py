import random
import sys

scale, seed = map(int, sys.argv[1:])
r = random.Random(seed)
w, h = 76, 50
print(w,h)
free = []
for y in range(h):
    row = []
    for x in range(w):
        block = x in (0,w-1) or y in (0,h-1) or (x%4 in (2,3) and y%10>=3)
        row.append(int(block))
        if not block:
            free.append(y*w+x)
    print(*row)
for k in range(500 * scale):
    print(r.choice(free) if k%17 else 3*w+3)
