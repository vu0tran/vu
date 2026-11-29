import random, sys
random.seed(7)
words = ["alpha", "beta", "gamma", "delta", "server", "request", "user", "timeout", "value", "error", "info", "debug"]
out = []
n = 0
while n < 4_000_000:
    k = random.random()
    if k < 0.05:
        l = f"{random.randint(1,99999)} ERROR {random.choice(words)} failed for {random.choice(words)}{random.randint(1,99)}@{random.choice(words)}.com"
    elif k < 0.3:
        l = f"{random.randint(1,99999)} INFO {random.choice(words)} {random.choice(words)} took {random.randint(1,999)} ms"
    else:
        l = " ".join(random.choice(words) for _ in range(10))
    out.append(l)
    n += len(l) + 1
open(sys.argv[1], "w").write("\n".join(out) + "\n")
