"""Make the hand-interleaved C from vuc's C for mp.vu (built by a compiler without prefetching):
with -DPFD=D a prefetch D keys ahead in the lookup loop, with -DGRP=G the lookups run in groups of G
(hash and prefetch all G, then finish them in order), with neither the plain loop. Same output.
Usage: python3 mk_map.py IN.c OUT.c"""
import re, sys
src = open(sys.argv[1]).read()
helper = r'''
/* (interleave prototype) start fetching what a lookup of k will read first */
static inline void il_mpf(const M3_IntInt *m, const int64_t *k) {
    if (m->dmode & 1) {
        uint64_t o = (uint64_t)*k - (uint64_t)m->dbase;
        if (o < (uint64_t)m->nidx) { __builtin_prefetch(&m->bits[2 * (o >> 6)]); __builtin_prefetch(m->dval + o * (uint64_t)m->dstep); }
        return;
    }
    if (!m->nidx) return;
    uint64_t pos = vu_mhash_M3_IntInt(m, k) & (uint64_t)(m->nidx - 1);
    __builtin_prefetch(m->ctrl + pos);
    __builtin_prefetch(&m->ents[pos]);
}
'''
anchor = '/* An empty bucket for hash h (and how many groups the probe read, in *groups) */\nstatic inline uint64_t vu_mfree_M3_IntInt'
assert src.count(anchor) == 1
src = src.replace(anchor, helper + anchor)
bind = re.search(r'int64_t v_k = \(\*\(&\(v_keys\)\.data\[(u_t\d+)\]\)\);', src)
cn = bind.group(1)
head = re.search(r'for \(int64_t ' + cn + r' = (_t\d+); ' + cn + r' < (_t\d+); ' + cn + r'\+\+\) \{', src)
lo, hi = head.group(1), head.group(2)
grp = f'''int64_t il_g0 = {lo};
#ifdef GRP
        for (; il_g0 + GRP <= {hi}; il_g0 += GRP) {{
            for (int il_j = 0; il_j < GRP; il_j++) il_mpf(&v_m, &v_keys.data[il_g0 + il_j]);
            for (int il_j = 0; il_j < GRP; il_j++) v_s = vu_add(v_s, vu_mgetor_M3_IntInt(&v_m, &v_keys.data[il_g0 + il_j], 0), 25);
        }}
#endif
        '''
src = src.replace(head.group(0), grp + head.group(0).replace(f'{cn} = {lo}', f'{cn} = il_g0'))
src = src.replace(bind.group(0), bind.group(0) + f'''
#ifdef PFD
            if ({cn} + PFD < {hi}) il_mpf(&v_m, &v_keys.data[{cn} + PFD]);
#endif''')
open(sys.argv[2], 'w').write(src)
