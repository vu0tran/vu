import random
import sys

scale, seed = map(int, sys.argv[1:])
r = random.Random(seed)
for i in range(10000 * scale):
    print(f"/team{r.randrange(25)}/project{r.randrange(70)}/build{r.randrange(16)}/obj/file{i}.o", r.randint(10, 1000000))
