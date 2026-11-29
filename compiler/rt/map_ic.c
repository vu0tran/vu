struct ME_@@M@@ { @@KC@@ key; @@VC@@ val; };
/* A map with Int, Byte or Bool keys, in insertion order: a table of nidx (from 8)
   buckets probed as SwissTable does: a control byte a bucket (empty 0x80, removed 0xFE, else the
   top 7 bits of the hash), read 8 at a time (vu_mg_*), so a probe passes over other keys without
   reading their buckets, and the key and value are in the bucket the probe finds; ord lists the
   buckets in insertion order (nents of them, with removed ones, whose buckets stay removed until the
   table is rebuilt: a new key never takes a removed bucket). Keys hash with vu_hash_int_fast, or after
   a long probe vu_hash_int (sip). */
static inline uint64_t vu_mhash_@@M@@(const @@M@@ *m, const @@KC@@ *k) { return m->sip ? vu_hash_int((int64_t)*k) : vu_hash_int_fast((int64_t)*k, m->nidx); }   /* (m has a table) */
static inline bool vu_mkeq_@@M@@(const ME_@@M@@ *en, const @@KC@@ *k, uint64_t h) { (void)h; return en->key == *k;}
/* The ix-th entry in insertion order, or NULL if it was removed (for loops and to_json) */
static inline ME_@@M@@ *vu_ment_@@M@@(const @@M@@ *m, int64_t ix) {
    uint32_t b = m->ord[ix];
    return (m->ctrl[b] & 0x80) ? NULL : &m->ents[b];
}
/* The bucket holding k (hash h), or -1 */
static inline int64_t vu_mfindh_@@M@@(const @@M@@ *m, const @@KC@@ *k, uint64_t h) {
    uint64_t mask = (uint64_t)m->nidx - 1, pos = h & mask, stride = 0;
    uint8_t tag = (uint8_t)(h >> 57);
    for (;;) {
        uint64_t g = vu_mg_load(m->ctrl + pos);
        for (uint64_t t = vu_mg_match(g, tag); t; t &= t - 1) {
            uint64_t i = (pos + vu_mg_first(t)) & mask;
            if (vu_mkeq_@@M@@(&m->ents[i], k, h)) return (int64_t)i;
        }
        if (vu_mg_empty(g)) return -1;
        stride += 8;
        pos = (pos + stride) & mask;
    }
}
/* vu_mfindh, and when k isn't there, the bucket a new key takes (*at): the first empty one in the
   group the probe stopped at, the one vu_mfree finds (a new key never takes a removed bucket); not
   after a long probe, so vu_madd counts it again */
static inline int64_t vu_mfindh_at_@@M@@(const @@M@@ *m, const @@KC@@ *k, uint64_t h, uint64_t *at) {
    uint64_t mask = (uint64_t)m->nidx - 1, pos = h & mask, stride = 0;
    uint8_t tag = (uint8_t)(h >> 57);
    for (;;) {
        uint64_t g = vu_mg_load(m->ctrl + pos);
        for (uint64_t t = vu_mg_match(g, tag); t; t &= t - 1) {
            uint64_t i = (pos + vu_mg_first(t)) & mask;
            if (vu_mkeq_@@M@@(&m->ents[i], k, h)) return (int64_t)i;
        }
        uint64_t e = vu_mg_empty(g);
        if (e) { if (stride < 8 * VU_IPROBE) *at = (pos + vu_mg_first(e)) & mask; return -1; }
        stride += 8;
        pos = (pos + stride) & mask;
    }
}
static int64_t vu_mfind_@@M@@(const @@M@@ *m, const @@KC@@ *k) {
    if (!m->nidx) return -1;
    return vu_mfindh_@@M@@(m, k, vu_mhash_@@M@@(m, k));
}
/* An empty bucket for hash h (and how many groups the probe read, in *groups) */
static inline uint64_t vu_mfree_@@M@@(const @@M@@ *m, uint64_t h, int64_t *groups) {
    uint64_t mask = (uint64_t)m->nidx - 1, pos = h & mask, stride = 0;
    for (int64_t n = 1;; n++) {
        uint64_t e = vu_mg_empty(vu_mg_load(m->ctrl + pos));
        if (e) { *groups = n; return (pos + vu_mg_first(e)) & mask; }
        stride += 8;
        pos = (pos + stride) & mask;
    }
}
static inline void vu_mset_ctrl_@@M@@(@@M@@ *m, uint64_t i, uint8_t v) {
    m->ctrl[i] = v;
    m->ctrl[((i - 8) & (uint64_t)(m->nidx - 1)) + 8] = v;   /* (the first 8 are mirrored past the end) */
}
/* A table of n buckets (a power of 2, at least 8) for the live entries, in their order */
static void vu_mrehash_@@M@@(@@M@@ *m, int64_t n, bool unused) {
    if (n > ((int64_t)1 << 31)) vu_oom();
    uint8_t *ctrl = (uint8_t *)vu_lalloc((size_t)n + 8);
    memset(ctrl, 0x80, (size_t)n + 8);
    ME_@@M@@ *bk = (ME_@@M@@ *)vu_lalloc((size_t)n * sizeof(ME_@@M@@));
    int64_t oc = m->cap;
    uint32_t *ord = (uint32_t *)vu_lalloc((size_t)(m->live > 4 ? m->live : 4) * sizeof(uint32_t));
    ME_@@M@@ *old = m->ents;
    uint8_t *octrl = m->ctrl;
    uint32_t *oord = m->ord;
    int64_t on = m->nidx, ne = m->nents;
    m->ents = bk; m->ctrl = ctrl; m->nidx = n;
    int64_t j = 0;
    for (int64_t ix = 0; ix < ne; ix++) {
        ME_@@M@@ *en;
        uint32_t b = oord[ix];
        if (octrl[b] & 0x80) continue;
        en = &old[b];
        uint64_t h = vu_mhash_@@M@@(m, &en->key);
        int64_t gs;
        uint64_t i = vu_mfree_@@M@@(m, h, &gs);
        vu_mset_ctrl_@@M@@(m, i, (uint8_t)(h >> 57));
        bk[i] = *en;
        ord[j++] = (uint32_t)i;
    }
    vu_lfree(old, (size_t)on * sizeof(ME_@@M@@));
    vu_lfree(octrl, (size_t)on + 8);
    vu_lfree(oord, (size_t)oc * sizeof(uint32_t));
    m->ord = ord;
    m->cap = m->live > 4 ? m->live : 4;
    m->nents = j;
    m->grow = n - n / 8 - j;
}
/* Room for one more key: a bigger table (or the same size, without its removed buckets) */
static void vu_mroom_@@M@@(@@M@@ *m, bool unused) {
    int64_t want = (m->live + 1) * 2, n = 8;
    while (n < want) n *= 2;
    vu_mrehash_@@M@@(m, n, unused);
}
/* A new entry for k (not in the map, hash h when the map has a table), its key copied or (take)
   taken; returns its bucket (its index in the small array) */
static int64_t vu_madd_@@M@@(@@M@@ *m, @@KC@@ *k, uint64_t h, uint64_t at, bool take) {
    if (!m->nidx) { vu_mroom_@@M@@(m, false); h = vu_mhash_@@M@@(m, k); at = UINT64_MAX; }   /* (the first key: a table of 8) */
    else if (m->grow <= 0) { vu_mroom_@@M@@(m, false); h = vu_mhash_@@M@@(m, k); at = UINT64_MAX; }   /* (the hash depends on the size) */
    if (m->nents == m->cap) {
        if (m->cap >= ((int64_t)1 << 31)) vu_oom();
        int64_t c = m->cap * 2;
        m->ord = (uint32_t *)vu_lgrow(m->ord, (size_t)m->cap * sizeof(uint32_t), (size_t)c * sizeof(uint32_t), (size_t)m->nents * sizeof(uint32_t));
        m->cap = c;
    }
    int64_t gs = 0;
    uint64_t i = at != UINT64_MAX ? at : vu_mfree_@@M@@(m, h, &gs);
    vu_mset_ctrl_@@M@@(m, i, (uint8_t)(h >> 57));
    m->grow--;
    ME_@@M@@ *en = &m->ents[i];
    en->key = *k;
    m->ord[m->nents++] = (uint32_t)i;
    m->live++;
    if (gs > VU_IPROBE && !m->sip) {   /* (keys that collide: hash them all with vu_hash_int) */
        m->sip = true;
        vu_mrehash_@@M@@(m, m->nidx, false);
        return vu_mfindh_@@M@@(m, k, vu_mhash_@@M@@(m, k));
    }
    return (int64_t)i;
}
static void vu_mput_@@M@@(@@M@@ *m, @@KC@@ *k, @@VC@@ v, bool take) {
    uint64_t h = 0;
    int64_t e;
    uint64_t at = UINT64_MAX;
    if (m->nidx) { h = vu_mhash_@@M@@(m, k); e = vu_mfindh_at_@@M@@(m, k, h, &at); }
    else e = vu_mfind_@@M@@(m, k);
    if (e >= 0) { ME_@@M@@ *en = &m->ents[e]; en->val = v; (void)take; return; }
    e = vu_madd_@@M@@(m, k, h, at, take);
    m->ents[e].val = v;
}
static void vu_mset_@@M@@(@@M@@ *m, const @@KC@@ *k, @@VC@@ v, int line) { (void)line; vu_mput_@@M@@(m, (@@KC@@ *)k, v, false); }
/* Takes ownership of *k: the map keeps it, or frees it if the key was already there. */
static void vu_mtake_@@M@@(@@M@@ *m, @@KC@@ *k, @@VC@@ v, int line) { (void)line; vu_mput_@@M@@(m, k, v, true); }
static @@VC@@ *vu_mget_@@M@@(@@M@@ *m, const @@KC@@ *k, int line) {
    int64_t e = vu_mfind_@@M@@(m, k);
    if (e < 0) vu_fail(line, "key not found in map");
    return &m->ents[e].val;
}
static bool vu_mhas_@@M@@(const @@M@@ *m, const @@KC@@ *k) { return vu_mfind_@@M@@(m, k) >= 0; }
static bool vu_mremove_@@M@@(@@M@@ *m, const @@KC@@ *k) {
    int64_t e = vu_mfind_@@M@@(m, k);
    if (e < 0) return false;
    ME_@@M@@ *en = &m->ents[e];
    
    vu_mset_ctrl_@@M@@(m, (uint64_t)e, 0xFE);
    m->live--;
    return true;
}
static @@VC@@ vu_mgetor_@@M@@(const @@M@@ *m, const @@KC@@ *k, @@VC@@ d) {
    int64_t e = vu_mfind_@@M@@(m, k);
    return e < 0 ? d : m->ents[e].val;
}
/* m[k] = m.get(k, d) + x and the like, with one lookup: the value's place, k added with d first when
   it's missing (its key copied, or taken: then freed if the key was already there). */
static @@VC@@ *vu_mslot_@@M@@(@@M@@ *m, @@KC@@ *k, @@VC@@ d, bool take) {
    uint64_t h = 0;
    int64_t e;
    uint64_t at = UINT64_MAX;
    if (m->nidx) { h = vu_mhash_@@M@@(m, k); e = vu_mfindh_at_@@M@@(m, k, h, &at); }
    else e = vu_mfind_@@M@@(m, k);
    if (e >= 0) { (void)take; return &m->ents[e].val; }
    e = vu_madd_@@M@@(m, k, h, at, take);
    m->ents[e].val = d;
    return &m->ents[e].val;
}
static void vu_dropall_@@M@@(@@M@@ *p) {
    for (int64_t ix = 0; ix < p->nents; ix++) {
        ME_@@M@@ *en = vu_ment_@@M@@(p, ix);
        if (en) { (void)en; }
    }
    vu_lfree(p->ents, (size_t)p->nidx * sizeof(ME_@@M@@));
    vu_lfree(p->ctrl, (size_t)p->nidx + 8);
    vu_lfree(p->ord, (size_t)p->cap * sizeof(uint32_t));
}
static void vu_freemap_@@M@@(void *v, int64_t n) { (void)n; vu_dropall_@@M@@((@@M@@ *)v); free(v); }
static void drop_@@M@@(@@M@@ *p) {
    if (!p->ents) return;
    if (__builtin_expect(vu_drop_depth < VU_MAX_DROP_DEPTH, 1)) { vu_drop_depth++; vu_dropall_@@M@@(p); vu_drop_depth--; }
    else {
        @@M@@ *c = (@@M@@ *)vu_malloc(sizeof *c);
        *c = *p;
        vu_defer(vu_freemap_@@M@@, c, 0);
    }
}