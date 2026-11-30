/* Hand-written reordering of an unordered loop's map lookups (prototype; mk_proto.py puts this into
   vuc's C for rd.vu, before fn_total, and has main call ro_total instead of fn_total).
   RO=pf: in pass order, the probe of the key 16 ahead prefetched (P = 1).
   RO=pB: the keys partitioned by the top B bits of their bucket (one counting pass, one scatter),
   then probed partition by partition; RO=qB the same with a prefetch 16 ahead in the probe loop.
   CH=N (with pB/qB): in chunks of N keys (default: all of them).
   Int sum: exact in any order; it can't overflow in any order if |s0| + sum |v| fits, else the
   caller would run the plain loop. */
#include <stdlib.h>
static inline uint64_t ro_bucket(const M3_IntInt *m, int64_t k) { return vu_mhash_M3_IntInt(m, &k) & (uint64_t)(m->nidx - 1); }
static inline void ro_pf(const M3_IntInt *m, int64_t k) {
    uint64_t pos = ro_bucket(m, k);
    __builtin_prefetch(m->ctrl + pos);
    __builtin_prefetch(&m->ents[pos]);
}
static inline int64_t ro_get(const M3_IntInt *m, int64_t k) { return vu_mgetor_M3_IntInt(m, &k, 0); }
/* sum of v and of |v| (saturating) */
typedef struct { uint64_t s, a; bool sat; } ro_acc;
static inline void ro_add(ro_acc *c, int64_t v) {
    c->s += (uint64_t)v;
    uint64_t av = v < 0 ? (uint64_t)0 - (uint64_t)v : (uint64_t)v;
    if (__builtin_add_overflow(c->a, av, &c->a)) c->sat = true;
}
static void ro_chunk(const M3_IntInt *m, const int64_t *ks, int64_t n, int pb, int pf, int64_t *buf, int64_t *cnt, ro_acc *c) {
    int r = __builtin_ctzll((uint64_t)m->nidx);
    int sh = r - pb;
    int64_t P = (int64_t)1 << pb;
    memset(cnt, 0, (size_t)(P + 1) * sizeof(int64_t));
    for (int64_t i = 0; i < n; i++) cnt[(ro_bucket(m, ks[i]) >> sh) + 1]++;
    for (int64_t p = 0; p < P; p++) cnt[p + 1] += cnt[p];
    for (int64_t i = 0; i < n; i++) { int64_t k = ks[i]; buf[cnt[ro_bucket(m, k) >> sh]++] = k; }
    if (pf) {
        for (int64_t i = 0; i < n; i++) {
            if (i + 16 < n) ro_pf(m, buf[i + 16]);
            ro_add(c, ro_get(m, buf[i]));
        }
    } else {
        for (int64_t i = 0; i < n; i++) ro_add(c, ro_get(m, buf[i]));
    }
}
static int64_t ro_total(M3_IntInt *m, L_Int *keys) {
    const char *ro = getenv("RO");
    const int64_t *ks = keys->data;
    int64_t n = keys->len;
    ro_acc c = {0, 0, false};
    if (!ro || !*ro) return fn_total(m, keys);
    if (m->dmode & 1) { fprintf(stderr, "dense\n"); exit(1); }
    if (!strcmp(ro, "pf")) {
        for (int64_t i = 0; i < n; i++) {
            if (i + 16 < n) ro_pf(m, ks[i + 16]);
            ro_add(&c, ro_get(m, ks[i]));
        }
    } else {
        int pb = atoi(ro + 1), pf = ro[0] == 'q';
        int64_t ch = getenv("CH") ? atoll(getenv("CH")) : n;
        if (ch > n) ch = n;
        if (ch < 1) ch = 1;
        int64_t *buf = malloc((size_t)ch * sizeof(int64_t));
        int64_t *cnt = malloc((size_t)((1 << pb) + 1) * sizeof(int64_t));
        for (int64_t i = 0; i < n; i += ch) ro_chunk(m, ks + i, i + ch <= n ? ch : n - i, pb, pf, buf, cnt, &c);
        free(buf); free(cnt);
    }
    if (c.sat || c.a > (uint64_t)INT64_MAX) { fprintf(stderr, "would run the plain loop\n"); exit(1); }
    return (int64_t)c.s;
}
