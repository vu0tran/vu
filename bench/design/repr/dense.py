import sys
src = open(sys.argv[1]).read()
defs = r'''
/* dense {Int: Int}: values indexed by key, one presence bit per key. A key < 0 or far past
   the live count would switch to the SwissTable (the check is kept; the switch isn't written). */
typedef struct { int64_t *val; uint64_t *bits; int64_t cap, live; } DM;
static void dm_fallback(void) { fprintf(stderr, "dense map: would switch to hash\n"); abort(); }
static __attribute__((noinline)) void dm_grow(DM *m, int64_t k) {
    if (k < 0 || k > 4 * m->live + (1 << 21)) dm_fallback();
    int64_t nc = m->cap ? m->cap : 1024; while (nc <= k) nc *= 2;
    m->val = realloc(m->val, nc * 8); m->bits = realloc(m->bits, (nc / 64) * 8);
    memset(m->bits + m->cap / 64, 0, (nc - m->cap) / 8); m->cap = nc;
}
static inline bool dm_has(DM *m, int64_t k) { return (uint64_t)k < (uint64_t)m->cap && (m->bits[k >> 6] >> (k & 63) & 1); }
static inline int64_t *dm_slot(DM *m, int64_t k, int64_t dflt) {
    if ((uint64_t)k >= (uint64_t)m->cap) dm_grow(m, k);
    uint64_t b = 1ull << (k & 63);
    if (!(m->bits[k >> 6] & b)) { m->bits[k >> 6] |= b; m->val[k] = dflt; m->live++; }
    return &m->val[k];
}
static inline int64_t dm_getor(DM *m, int64_t k, int64_t d) { return dm_has(m, k) ? m->val[k] : d; }
static inline bool dm_remove(DM *m, int64_t k) { if (!dm_has(m, k)) return false; m->bits[k >> 6] &= ~(1ull << (k & 63)); m->live--; return true; }
'''
i = src.index('VU_FN int vu_main(void) {')
head, body = src[:i], src[i:]
R = [('M3_IntInt v_counts = ({ M3_IntInt _t1 = {0};  _t1; });', 'DM v_counts = {0};'),
('vu_mslot_M3_IntInt(&v_counts, &(int64_t){v_k}, _t7, false)', 'dm_slot(&v_counts, v_k, _t7)'),
('int64_t _t13 = vu_mfind_M3_IntInt(&v_counts, &v_k);', 'bool _t13 = dm_has(&v_counts, v_k);'),
('if (_t13 >= 0)', 'if (_t13)'),
('((v_counts).ents[_t13].val)', '(v_counts.val[v_k])'),
('M3_IntInt *_t18 = &v_counts; int64_t _t19 = vu_mgetor_M3_IntInt(&(*_t18), &v_i, 0);', 'int64_t _t19 = dm_getor(&v_counts, v_i, 0);'),
('M3_IntInt *_t26 = &v_counts; int64_t _t27 = vu_mgetor_M3_IntInt(&(*_t26), &v_i, 0);', 'int64_t _t27 = dm_getor(&v_counts, v_i, 0);'),
('(void)vu_mremove_M3_IntInt(&v_counts, &v_i);', '(void)dm_remove(&v_counts, v_i);'),
('vu_mset_M3_IntInt(&v_counts, &(int64_t){vu_add(v_n, v_i, 24)}, _t36, 24);', '*dm_slot(&v_counts, vu_add(v_n, v_i, 24), 0) = _t36;'),
('M3_IntInt *_t37 = &v_counts; int64_t _t38 = _t37->nents;', 'DM *_t37 = &v_counts; int64_t _t38 = _t37->cap;'),
('ME_M3_IntInt *_t40 = vu_ment_M3_IntInt(_t37, _t39); if (!_t40) continue;   /* removed entry */', 'if (!dm_has(_t37, _t39)) continue;'),
('int64_t *v_k = &_t40->key;', 'int64_t vk_ = _t39; int64_t *v_k = &vk_;'),
('int64_t *v_v = &_t40->val;', 'int64_t *v_v = &_t37->val[_t39];'),
('M3_IntInt *_t47 = &v_counts; int64_t _t48 = ((*_t47)).live;', 'int64_t _t48 = v_counts.live;'),
('drop_M3_IntInt(&v_counts);', 'free(v_counts.val); free(v_counts.bits);')]
for a, b in R:
    assert a in body, a
    body = body.replace(a, b)
assert 'M3_IntInt' not in body
open(sys.argv[2], 'w').write(head + defs + body)
