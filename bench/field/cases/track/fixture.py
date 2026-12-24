import random
import sys

scale, seed = map(int, sys.argv[1:])
r = random.Random(seed)
n = 24
print(n)
x, y = 10, 15
for _ in range(2500 * scale):
    step = r.randrange(4,20)
    x += step
    print(step + r.randint(-3,3))
    for j in range(n):
        print(x + r.randint(-12,12), y + r.randint(-10,10), r.randint(0,30))
