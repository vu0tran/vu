import random
import sys

scale, seed = map(int, sys.argv[1:])
r = random.Random(seed)
print("initial document")
for i in range(10000 * scale):
    cmd = r.choice("IIILRBBQ")
    if cmd == "I":
        print("I", r.choice(["let value = 32;", "record", "    ", "z", " + 1"]))
    elif cmd == "Q":
        print(cmd)
    else:
        print(cmd, r.randint(1, 20 if cmd == "B" else 150))
