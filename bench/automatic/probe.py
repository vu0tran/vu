"""Scratch comparison of private map layouts. Use the same generated program throughout."""
import os, platform, random, re, statistics, subprocess as sp, tempfile, time
from pathlib import Path

arch = platform.machine()
print(arch, os.cpu_count(), flush=True)
cpu = '-mcpu=native' if arch in ('arm64','aarch64') else '-march=native'
src = Path('bench/intent')
vu = Path(os.environ.get('VU', './vu')).resolve()
td = tempfile.TemporaryDirectory()
out = Path(td.name)
c = out/'plain.c'
sp.run([vu, 'build', src/'groupsum.vu','--emit-c',c,'-o',out/'Vu'], check=True)
sp.run(['cc','-O3',cpu,src/'groupsum_best.c','-o',out/'C'], check=True)
orig = c.read_text()
flags = ['clang','-std=gnu11','-fwrapv','-fno-math-errno','-fno-trapping-math',
         '-ffp-contract=off','-w','-O3','-fno-stack-protector',cpu]
names = ['Vu', 'C']


def repl(t,a,b):
    assert t.count(a) == 1, (a,t.count(a))
    return t.replace(a,b)


def add(name, width=64, walk=0, prefetch='1', pages=False, fused=False, hot=False, spin=False, gap=0):
    t=orig
    if pages:
        t=repl(t,'    v->cap = n;\n    v->order = (uint32_t *)vu_lalloc','''#if defined(__linux__) && defined(MADV_HUGEPAGE)
    if (n >= 1048576) {
        long page = sysconf(_SC_PAGESIZE);
        if (page > 0) {
            uintptr_t a = (uintptr_t)v->cells, mask = (uintptr_t)page - 1;
            uintptr_t next = (a + mask) & ~mask;
            (void)madvise((void *)next, ((a + n*sizeof(*v->cells)) & ~mask) - next, MADV_HUGEPAGE);
        }
    }
#endif
    v->cap = n;
    v->order = (uint32_t *)vu_lalloc''')
        t=repl(t,'static bool vu_mcompact_M3_IntInt(', '#ifdef __linux__\n#include <sys/mman.h>\n#endif\nstatic bool vu_mcompact_M3_IntInt(')
    if walk:
        t=repl(t,'uint64_t x = v->cells[i];',f'if (ix + {walk} < v->live) __builtin_prefetch(v->cells + v->order[ix + {walk}]);\n        uint64_t x = v->cells[i];')
    a,b=t.index('static int vu_sum_add('), t.index('/* Str keys of maps: a keyed')
    z=t[a:b].replace('i + 64',f'i + {width}').replace('slots[64]',f'slots[{width}]')
    if prefetch != '1':
        z=z.replace('__builtin_prefetch(cells + pos, 1);',f'__builtin_prefetch(cells + pos, {prefetch});' if prefetch else '')
    if fused:
        z=repl(z,'while ((x = cells[pos]) && (x & VU_SUM_MASK) != key) {','''x = cells[pos];
            while ((x != 0) & ((x & VU_SUM_MASK) != key)) {''')
        z=repl(z,'pos = (pos + 1) & mask;', 'pos = (pos + 1) & mask; x = cells[pos];')
    if hot:
        z=repl(z,'if (key > VU_SUM_MASK || live >= n - n / 8) goto done;', 'if (__builtin_expect((key > VU_SUM_MASK) | (live >= n - n / 8), 0)) goto done;')
        z=repl(z,'if (sum - 1 >= UINT16_MAX) goto done;', 'if (__builtin_expect(sum - 1 >= UINT16_MAX, 0)) goto done;')
    if spin:
        z=repl(z,'vu_hash_int_fast(b->keys[j], (int64_t)n) & mask','((((uint64_t)b->keys[j] ^ vu_sip_k0) * 0x9E3779B97F4A7C15ULL) >> (64 - __builtin_ctzll(n)))')
    if gap:
        z=repl(z,f'__builtin_prefetch(cells + pos, {prefetch});',f'if (j - i < {gap}) __builtin_prefetch(cells + pos, {prefetch});')
        z=repl(z,'uint64_t key = (uint64_t)b->keys[i]',f'if (i + {gap} < stop) __builtin_prefetch(cells + slots[i - start + {gap}], {prefetch});\n            uint64_t key = (uint64_t)b->keys[i]')
    t=t[:a]+z+t[b:]
    f=out/(name+'.c')
    f.write_text(t)
    sp.run([*flags,f,'-o',out/name,'-lm'],check=True)
    names.append(name)


add('read',prefetch='0')
add('huge',pages=True)
add('wide',width=256)
add('small',width=32)
add('ahead',walk=48)
add('fuse',fused=True,hot=True,spin=True)
add('lead',width=256,gap=32,prefetch='0')
add('hm',pages=True,walk=48,width=128,prefetch='0')
add('hf',pages=True,walk=48,fused=True,hot=True,spin=True)
add('hf2',pages=True,walk=48,fused=True,hot=True,spin=True,width=256,gap=64,prefetch='0')
add('hwide',pages=True,width=256,walk=64,prefetch='1,0',hot=True)
add('mix',walk=64,width=128,prefetch='0',hot=True,spin=True,fused=True)
rng=random.Random(492)
rounds = int(os.getenv('ROUNDS','9'))
print('variants', names, flush=True)
for n in (3_000_000,4_000_000,10_000_000):
    samples={k:[] for k in names}
    baseline=None
    for r in range(rounds+1):
        order=names[:]
        rng.shuffle(order)
        for k in order:
            start=time.perf_counter_ns()
            ans=sp.check_output([out/k,str(n),'2'], timeout=20)
            dt=(time.perf_counter_ns()-start)/1e6
            if baseline is None: baseline=ans
            assert ans == baseline, (n,k,ans,baseline)
            if r:samples[k].append(dt)
    for k in sorted(samples,key=lambda k:statistics.median(samples[k])):
        m=statistics.median(samples[k])
        mad=statistics.median(abs(x-m) for x in samples[k])
        print(f'groupsum {n} {k} {m:.2f} ±{mad:.2f}',flush=True)
