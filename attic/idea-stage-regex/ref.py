import re, sys
t = open(sys.argv[1]).read()
p = [r"\w+@\w+\.com", r"ERROR [a-z]+", r"[0-9]+ ms"][int(sys.argv[2]) - 1]
ms = list(re.finditer(p, t, re.A))
print(len(ms), sum(m.end() - m.start() for m in ms))
