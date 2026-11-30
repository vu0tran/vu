#!/bin/sh
# The slot count G of chase_loop's C (CHASE_G, 16), varied by editing the emitted C: 8, 16, 32 (the
# ring stays 64). Usage: sh gsweep.sh NAME   (NAME.vu in this directory; out/NAME_gG binaries)
set -e
CF="-std=gnu11 -fwrapv -fno-math-errno -fno-trapping-math -ffp-contract=off -w -O3 -fno-stack-protector"
case "$(uname -m)" in arm64|aarch64) CF="$CF -mcpu=native" ;; *) CF="$CF -march=native" ;; esac
../../vu build $1.vu -o out/$1_vu --emit-c out/$1_g.c
for G in 8 16 32; do
  python3 - out/$1_g.c out/$1_g$G.c $G <<'EOF'
import re, sys
s = open(sys.argv[1]).read()
g = sys.argv[3]
# (only inside the chase_loop blocks: the slot arrays and the slot loop's bound)
out, i = [], 0
for m in re.finditer(r'/\* \w+\(\): 16 calls at a time \(chase_loop\) \*/', s):
    j = m.start()
    k = s.find('int64_t ', s.find('_end:;', j))
    blk_end = s.find('\n        int64_t ', s.find('_end:;', j))
    out.append(s[i:j])
    blk = s[j:blk_end]
    blk = re.sub(r'\[16\]', '[' + g + ']', blk)
    blk = re.sub(r' < 16; ', ' < ' + g + '; ', blk)
    out.append(blk)
    i = blk_end
out.append(s[i:])
open(sys.argv[2], 'w').write(''.join(out))
EOF
  cc $CF out/$1_g$G.c -o out/$1_g$G -lm
done
