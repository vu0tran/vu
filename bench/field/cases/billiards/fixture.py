import random
import sys

scale, seed = map(int, sys.argv[1:])
r = random.Random(seed)
print(60 * scale, 1024)
for i in range(850):
    print(r.randrange(8, 1017), r.randrange(8, 1017), r.randrange(-6, 7), r.randrange(-6, 7))
