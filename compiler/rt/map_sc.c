/* (a removed entry's key has len -1: no flag of its own, so an entry is 40 bytes for {Str: Int}, was 48) */
struct ME_@@M@@ { @@KC@@ key; @@VC@@ val; uint64_t hash; };
static inline bool vu_mlive_@@M@@(const ME_@@M@@ *en) { return en->key.len >= 0; }
/* The ix-th entry in insertion order, or NULL if it was removed (for loops and to_json) */
static inline ME_@@M@@ *vu_ment_@@M@@(const @@M@@ *m, int64_t ix) { return vu_mlive_@@M@@(&m->ents[ix]) ? &m->ents[ix] : NULL; }
/* Small maps (up to VU_SMALL_MAP entries) have no index: a scan comparing keys beats hashing them.
   Bigger maps hash with a keyed multiply-mix (vu_fhash; SipHash once an insert's probe runs far,
   see vu_msip) and probe an index into the entries (linear probing). An index slot is 0
   when empty, else 32 bits: the entry's number + 1 in the low log2(slots) bits (it's below the
   number of slots), and the top bits of the key's hash above them, so a probe passes over most other
   keys without reading their entries. (4 bytes a slot, not 8: a big map's index stays in the cache
   twice as well.) */
static inline uint32_t vu_mslot_bits_@@M@@(const @@M@@ *m, uint64_t h, int64_t e) {
    return ((uint32_t)(h >> 32) & ~(uint32_t)(m->nidx - 1)) | (uint32_t)(e + 1);
}
static inline uint64_t vu_mhash_@@M@@(const @@M@@ *m, const @@KC@@ *k) { return m->sip ? vu_siphash(k->data, (size_t)k->len) : vu_fhash(k->data, (size_t)k->len);}
/* The entry holding k (hash h), or -1; *at is then the empty slot where the probe ended. */
static inline int64_t vu_mfindh_@@M@@(const @@M@@ *m, const @@KC@@ *k, uint64_t h, uint64_t *at) {
    uint64_t mask = (uint64_t)m->nidx - 1;
    uint32_t em = (uint32_t)mask, tag = (uint32_t)(h >> 32) & ~em;
    for (uint64_t i = h & mask;; i = (i + 1) & mask) {
        uint32_t s = m->idx[i];
        if (s == 0) { *at = i; return -1; }
        if ((s & ~em) != tag) continue;
        int64_t e = (int64_t)(s & em) - 1;
        const ME_@@M@@ *en = &m->ents[e];
        if (vu_mlive_@@M@@(en) && en->hash == h && vu_str_eq(&en->key, k)) return e;
    }
}
static int64_t vu_mfind_@@M@@(const @@M@@ *m, const @@KC@@ *k) {
    if (!m->nidx) {
        for (int64_t i = 0; i < m->nents; i++) {
            const ME_@@M@@ *en = &m->ents[i];
            if (vu_mlive_@@M@@(en) && (vu_str_eq(&en->key, k))) return i;
        }
        return -1;
    }
    uint64_t at;
    return vu_mfindh_@@M@@(m, k, vu_mhash_@@M@@(m, k), &at);
}
/* The place of k's value, or NULL (codegen's lookup, for `if k in m:` and the like) */
static inline @@VC@@ *vu_mfindv_@@M@@(const @@M@@ *m, const @@KC@@ *k) {
    int64_t e = vu_mfind_@@M@@(m, k);
    return e < 0 ? NULL : &m->ents[e].val;
}
/* Lookups and inserts fetched ahead (codegen's each_str_prefetch, c4_stmt.vu): a loop over a list of
   Str keys that looks each one up in m, or inserts or counts it, starts fetching the index slot of the
   key 32 ahead (ks[j], j < n), so several of those misses are in flight at once. Only once the map is
   big (its index and entries at least VU_PFS_BYTES): hashing each key twice costs a map in the
   cache. Only a hint: it reads m's header and the key, and a prefetch never faults; the loop runs as
   it would without it. */
#ifndef VU_PFS_BYTES
#define VU_PFS_BYTES (8 << 20)
#endif
static inline void vu_mpfs_@@M@@(const @@M@@ *m, const @@KC@@ *ks, int64_t j, int64_t n) {
    if (j >= n || !m->nidx || (uint64_t)m->nidx * sizeof(uint32_t) + (uint64_t)m->nents * sizeof(ME_@@M@@) < (uint64_t)VU_PFS_BYTES) return;
    uint64_t h = vu_mhash_@@M@@(m, &ks[j]);
    __builtin_prefetch(&m->idx[h & (uint64_t)(m->nidx - 1)]);
}
static void vu_mindex_@@M@@(@@M@@ *m, int64_t want) {
    int64_t j = 0;
    for (int64_t i = 0; i < m->nents; i++) if (vu_mlive_@@M@@(&m->ents[i])) m->ents[j++] = m->ents[i];
    m->nents = j;
    if (m->adead > 4096 && m->adead * 2 > m->aused) {
        /* (most of the keys' bytes are dead: the live keys copied into new chunks) */
        void *ak = NULL; uint8_t *ap = NULL; int64_t aleft = 0, aused = 0;
        for (int64_t i = 0; i < m->nents; i++)
            if (m->ents[i].key.cap < 0) m->ents[i].key = vu_akey(&ak, &ap, &aleft, &aused, &m->ents[i].key);
        vu_afree(m->ak);
        m->ak = ak; m->ap = ap; m->aleft = aleft; m->aused = aused; m->adead = 0;
    }
    int64_t n = 8;
    while (n < want) { if (n >= ((int64_t)1 << 32)) vu_oom(); n *= 2; }   /* (a slot holds an entry's number in 32 bits) */
    vu_lfree(m->idx, (size_t)m->nidx * sizeof(uint32_t));
    m->idx = (uint32_t *)vu_lalloc((size_t)n * sizeof(uint32_t));
    memset(m->idx, 0, (size_t)n * sizeof(uint32_t));
    m->nidx = n;
    uint64_t mask = (uint64_t)n - 1;
    for (int64_t i = 0; i < m->nents; i++) {
        uint64_t h = m->ents[i].hash;
        uint64_t s = h & mask;
        while (m->idx[s]) s = (s + 1) & mask;
        m->idx[s] = vu_mslot_bits_@@M@@(m, h, i);
    }
}
static void vu_mbig_@@M@@(@@M@@ *m) {
    for (int64_t i = 0; i < m->nents; i++) {
        ME_@@M@@ *en = &m->ents[i];
        if (!vu_mlive_@@M@@(en)) continue;
        en->hash = vu_mhash_@@M@@(m, &en->key);
    }
    vu_mindex_@@M@@(m, (m->live + 1) * 2);
}
/* A probe that long means keys chosen to collide under vu_fhash (or very bad luck): the map
   hashes every key again with SipHash, keyed and made for this, from then on. */
static void vu_msip_@@M@@(@@M@@ *m) {
    m->sip = true;
    for (int64_t i = 0; i < m->nents; i++) {
        ME_@@M@@ *en = &m->ents[i];
        if (vu_mlive_@@M@@(en)) en->hash = vu_siphash(en->key.data, (size_t)en->key.len);
    }
    vu_mindex_@@M@@(m, (m->live + 1) * 2);
}
/* A new entry for k (not in the map; hash h, and *at the empty slot its probe ended on when the map
   has an index), its key copied or (take) taken; returns its number. */
static int64_t vu_madd_@@M@@(@@M@@ *m, @@KC@@ *k, uint64_t h, uint64_t at, bool take) {
    bool probe = false;
    if (!m->nidx) {
        if (m->nents >= VU_SMALL_MAP) { vu_mbig_@@M@@(m); h = vu_mhash_@@M@@(m, k); probe = true; }
    } else if ((m->nents + 1) * 4 > m->nidx * 3) { vu_mindex_@@M@@(m, (m->live + 1) * 2); probe = true; }
    if (m->nents >= (int64_t)UINT32_MAX - 1) vu_oom();   /* (the index holds an entry's number + 1 in 32 bits) */
    if (m->nents == m->cap) {
        if (m->cap > (int64_t)(PTRDIFF_MAX / sizeof(ME_@@M@@) / 2)) vu_oom();
        /* 4 entries first (most objects are small), then 12, so a typical record grows once; then 1.5x. */
        int64_t c = m->cap == 0 ? 4 : m->cap == 4 ? 12 : m->cap + m->cap / 2;
        ME_@@M@@ *d = (ME_@@M@@ *)vu_lgrow(m->ents, (size_t)m->cap * sizeof(ME_@@M@@), (size_t)c * sizeof(ME_@@M@@), (size_t)m->nents * sizeof(ME_@@M@@));
        m->ents = d;
        m->cap = c;
    }
    int64_t e = m->nents;
    ME_@@M@@ *en = &m->ents[e];
    en->key = take ? *k : vu_akey(&m->ak, &m->ap, &m->aleft, &m->aused, k); en->hash = m->nidx ? h : 0;
    m->nents++;
    m->live++;
    if (m->nidx) {
        uint64_t mask = (uint64_t)m->nidx - 1;
        if (probe) { at = h & mask; while (m->idx[at]) at = (at + 1) & mask; }
        m->idx[at] = vu_mslot_bits_@@M@@(m, h, e);
        uint64_t d = (at - (h & mask)) & mask;
        if (!m->sip && d > VU_MPROBE && (d > VU_MPROBE_FULL || m->nents * 2 <= m->nidx)) { vu_msip_@@M@@(m); e = m->nents - 1; }   /* (the new entry is the last) */
    }
    return e;
}
static void vu_mput_@@M@@(@@M@@ *m, @@KC@@ *k, @@VC@@ v, bool take) {
    uint64_t h = 0, at = 0;
    int64_t e;
    if (m->nidx) { h = vu_mhash_@@M@@(m, k); e = vu_mfindh_@@M@@(m, k, h, &at); }
    else e = vu_mfind_@@M@@(m, k);
    if (e >= 0) { ME_@@M@@ *en = &m->ents[e]; en->val = v; if (take) drop_Str(k);(void)take; return; }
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
    if (en->key.cap < 0) m->adead += en->key.len;
    drop_Str(&en->key);
    en->key = (vu_str){NULL, -1, 0};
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
    uint64_t h = 0, at = 0;
    int64_t e;
    if (m->nidx) { h = vu_mhash_@@M@@(m, k); e = vu_mfindh_@@M@@(m, k, h, &at); }
    else e = vu_mfind_@@M@@(m, k);
    if (e >= 0) { if (take) drop_Str(k);(void)take; return &m->ents[e].val; }
    e = vu_madd_@@M@@(m, k, h, at, take);
    m->ents[e].val = d;
    return &m->ents[e].val;
}
static void vu_dropents_@@M@@(ME_@@M@@ *ents, int64_t n) {
    for (int64_t i = 0; i < n; i++) { ME_@@M@@ *en = &ents[i]; if (!vu_mlive_@@M@@(en)) continue; drop_Str(&en->key);}
}
static void vu_freeents_@@M@@(void *v, int64_t n) { vu_dropents_@@M@@((ME_@@M@@ *)v, n); free(v); }
static void vu_freeak_@@M@@(void *v, int64_t n) { (void)n; vu_afree(v); }
static void drop_@@M@@(@@M@@ *p) {
    vu_lfree(p->idx, (size_t)p->nidx * sizeof(uint32_t));
    if (!p->ents) return;
    if (__builtin_expect(vu_drop_depth < VU_MAX_DROP_DEPTH, 1)) { vu_drop_depth++; vu_dropents_@@M@@(p->ents, p->nents); vu_lfree(p->ents, (size_t)p->cap * sizeof(ME_@@M@@)); vu_afree(p->ak); vu_drop_depth--; }
    else { vu_defer(vu_freeents_@@M@@, p->ents, p->nents); vu_defer(vu_freeak_@@M@@, p->ak, 0); }
}