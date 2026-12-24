import random
import sys

scale, seed = map(int, sys.argv[1:])
r = random.Random(seed)
for i in range(2400 * scale):
    print(f"2026-01-01T00:{i//60%60:02}:{i%60:02} worker={r.randrange(20)} region=west job={r.randrange(65536)} status={r.choice(['done', 'queued', 'retry'])}")
