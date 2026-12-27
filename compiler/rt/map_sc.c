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
/* k's entry (hash h) when r >= 0; else k isn't there and -r - 1 is the empty slot where the probe
   ended. The index never names a removed entry (vu_munslot takes its slot out), so a slot whose tag
   matches is an entry with the same 64-bit hash and the same length, nearly always k. The keys
   compare a word at a time without memcmp, so the probe calls nothing and keeps its answer in a
   register, and a lookup needs no stack frame (a lookup of a short key in a map of 1,000 keys took
   131 instructions, then 89). */
/* (the bodies of vu_mfindh and vu_madd are inlined into their wrappers and into the twins of the lookups
   below, so the wrappers keep their callers alone and the C compiler inlines them where it did before) */
static inline __attribute__((always_inline)) int64_t vu_mprobe_@@M@@(const @@M@@ *m, const @@KC@@ *k, uint64_t h) {
    uint64_t mask = (uint64_t)m->nidx - 1;
    uint32_t em = (uint32_t)mask, tag = (uint32_t)(h >> 32) & ~em;
    int64_t n = k->len;
    for (uint64_t i = h & mask;; i = (i + 1) & mask) {
        uint32_t s = m->idx[i];
        if (s == 0) return -(int64_t)i - 1;
        if ((s & ~em) != tag) continue;
        int64_t e = (int64_t)(s & em) - 1;
        const ME_@@M@@ *en = &m->ents[e];
        if (en->hash != h || en->key.len != n) continue;
        if (vu_str_eqn(en->key.data, k->data, n)) return e;
    }
}
/* The entry holding k (hash h), or -1; *at is then the empty slot where the probe ended. */
static inline __attribute__((always_inline)) int64_t vu_mfindh0_@@M@@(const @@M@@ *m, const @@KC@@ *k, uint64_t h, uint64_t *at) {
    int64_t r = vu_mprobe_@@M@@(m, k, h);
    if (r >= 0) return r;
    *at = (uint64_t)(-r - 1);
    return -1;
}
static inline int64_t vu_mfindh_@@M@@(const @@M@@ *m, const @@KC@@ *k, uint64_t h, uint64_t *at) { return vu_mfindh0_@@M@@(m, k, h, at); }
static inline int64_t vu_msmall_@@M@@(const @@M@@ *m, const @@KC@@ *k) {
    uint64_t key = vu_small_key(k);
    for (int64_t i = 0; i < m->nents; i++) {
        const ME_@@M@@ *en = &m->ents[i];
        /* Removed keys have length -1. */
        if (en->hash == key && en->key.len == k->len &&
            (k->len <= 8 || vu_str_eq(&en->key, k))) return i;
    }
    return -1;
}
/* (out of line, so vu_mfind reaches them in tail position) */
__attribute__((noinline, pure)) VU_ONCE int64_t vu_msmalln_@@M@@(const @@M@@ *m, const @@KC@@ *k);
#ifndef VU_PART
__attribute__((noinline)) VU_ONCE int64_t vu_msmalln_@@M@@(const @@M@@ *m, const @@KC@@ *k) { return vu_msmall_@@M@@(m, k); }
#endif
__attribute__((noinline, pure)) VU_ONCE int64_t vu_mfinds_@@M@@(const @@M@@ *m, const @@KC@@ *k);
#ifndef VU_PART
__attribute__((noinline)) VU_ONCE int64_t vu_mfinds_@@M@@(const @@M@@ *m, const @@KC@@ *k) {
    int64_t r = vu_mprobe_@@M@@(m, k, vu_siphash(k->data, (size_t)k->len));
    return r < 0 ? -1 : r;
}
#endif
static int64_t vu_mfind_@@M@@(const @@M@@ *m, const @@KC@@ *k) {
    if (!m->nidx) return vu_msmalln_@@M@@(m, k);
    if (m->sip) return vu_mfinds_@@M@@(m, k);
    int64_t r = vu_mprobe_@@M@@(m, k, vu_fhash(k->data, (size_t)k->len));
    return r < 0 ? -1 : r;
}
/* Entry e leaves the index (backward-shift deletion: the slots after it on its run move back
   where their probes allow, so no slot is left marking a removed entry, and later probes stay as
   short as the live keys make them. A cache of 5,000 keys that removes and adds one per miss
   passed over removed entries' slots in 37% of its probes.) */
VU_ONCE void vu_munslot_@@M@@(@@M@@ *m, int64_t e);
#ifndef VU_PART
VU_ONCE void vu_munslot_@@M@@(@@M@@ *m, int64_t e) {
    uint64_t mask = (uint64_t)m->nidx - 1;
    uint32_t em = (uint32_t)mask, want = (uint32_t)(e + 1);
    uint64_t i = m->ents[e].hash & mask, n = 0;
    /* (every live entry has a slot on its probe; not finding it means the map is corrupt) */
    while ((m->idx[i] & em) != want) {
        if (++n > mask) { fprintf(stderr, "vu: internal error: a map entry has no index slot\n"); abort(); }
        i = (i + 1) & mask;
    }
    for (uint64_t j = (i + 1) & mask;; j = (j + 1) & mask) {
        uint32_t s = m->idx[j];
        if (s == 0) break;
        uint64_t home = m->ents[(s & em) - 1].hash & mask;
        /* (s may move to i unless its home is in (i, j]) */
        if (((j - home) & mask) >= ((j - i) & mask)) { m->idx[i] = s; i = j; }
    }
    m->idx[i] = 0;
}
#endif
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
#define VU_PFS_BYTES vu_tune(VU_T_SPF)
#endif
static inline void vu_mpfs_@@M@@(const @@M@@ *m, const @@KC@@ *ks, int64_t j, int64_t n) {
    if (j >= n || !m->nidx || (uint64_t)m->nidx * sizeof(uint32_t) + (uint64_t)m->nents * sizeof(ME_@@M@@) < (uint64_t)VU_PFS_BYTES) return;
    uint64_t h = vu_mhash_@@M@@(m, &ks[j]);
    __builtin_prefetch(&m->idx[h & (uint64_t)(m->nidx - 1)]);
}
VU_ONCE void vu_mindex_@@M@@(@@M@@ *m, int64_t want);
#ifndef VU_PART
VU_ONCE void vu_mindex_@@M@@(@@M@@ *m, int64_t want) {
    if (m->live != m->nents) {   /* (removed entries go; a map that never lost one isn't copied over itself) */
        int64_t j = 0;
        for (int64_t i = 0; i < m->nents; i++) if (vu_mlive_@@M@@(&m->ents[i])) m->ents[j++] = m->ents[i];
        m->nents = j;
    }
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
#endif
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
static inline __attribute__((always_inline)) int64_t vu_madd0_@@M@@(@@M@@ *m, @@KC@@ *k, uint64_t h, uint64_t at, bool take) {
    bool probe = false;
    if (!m->nidx) {
        if (m->nents >= VU_SMALL_MAP) { vu_mbig_@@M@@(m); h = vu_mhash_@@M@@(m, k); probe = true; }
    } else if ((m->nents + 1) * 4 > m->nidx * 3) { vu_mindex_@@M@@(m, (m->live + 1) * 2); probe = true; }
    if (m->nents >= (int64_t)UINT32_MAX - 1) vu_oom();   /* (the index holds an entry's number + 1 in 32 bits) */
    if (m->nents == m->cap) {
        if (m->cap > (int64_t)(PTRDIFF_MAX / sizeof(ME_@@M@@) / 2)) vu_oom();
        /* 4 entries first (most objects are small), then 12, so a typical record grows once; then 1.5x. */
        int64_t c = m->cap == 0 ? 4 : m->cap == 4 ? 8 : m->cap == 8 ? 12 : m->cap + m->cap / 2;
        ME_@@M@@ *d = (ME_@@M@@ *)vu_lgrow(m->ents, (size_t)m->cap * sizeof(ME_@@M@@), (size_t)c * sizeof(ME_@@M@@), (size_t)m->nents * sizeof(ME_@@M@@));
        m->ents = d;
        m->cap = c;
    }
    int64_t e = m->nents;
    ME_@@M@@ *en = &m->ents[e];
    en->key = take ? *k : vu_akey(&m->ak, &m->ap, &m->aleft, &m->aused, k); en->hash = m->nidx ? h : vu_small_key(&en->key);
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
static int64_t vu_madd_@@M@@(@@M@@ *m, @@KC@@ *k, uint64_t h, uint64_t at, bool take) { return vu_madd0_@@M@@(m, k, h, at, take); }
/* (vu_mput when k's hash under vu_fhash and its probe's answer r are known) */
__attribute__((noinline)) VU_ONCE void vu_mput2_@@M@@(@@M@@ *m, @@KC@@ *k, @@VC@@ v, bool take, uint64_t h, int64_t r);
#ifndef VU_PART
__attribute__((noinline)) VU_ONCE void vu_mput2_@@M@@(@@M@@ *m, @@KC@@ *k, @@VC@@ v, bool take, uint64_t h, int64_t r) {
    if (r >= 0) { ME_@@M@@ *en = &m->ents[r]; en->val = v; if (take) drop_Str(k);(void)take; return; }
    int64_t e = vu_madd0_@@M@@(m, k, h, (uint64_t)(-r - 1), take);
    m->ents[e].val = v;
}
#endif
__attribute__((noinline)) VU_ONCE void vu_mput1_@@M@@(@@M@@ *m, @@KC@@ *k, @@VC@@ v, bool take);
#ifndef VU_PART
__attribute__((noinline)) VU_ONCE void vu_mput1_@@M@@(@@M@@ *m, @@KC@@ *k, @@VC@@ v, bool take) {
    uint64_t h = 0, at = 0;
    int64_t e;
    if (m->nidx) { h = vu_mhash_@@M@@(m, k); e = vu_mfindh_@@M@@(m, k, h, &at); }
    else e = vu_mfind_@@M@@(m, k);
    if (e >= 0) { ME_@@M@@ *en = &m->ents[e]; en->val = v; if (take) drop_Str(k);(void)take; return; }
    e = vu_madd_@@M@@(m, k, h, at, take);
    m->ents[e].val = v;
}
#endif
/* (an index on vu_fhash, the common case, probes here; replacing a value needs no stack frame) */
static void vu_mput_@@M@@(@@M@@ *m, @@KC@@ *k, @@VC@@ v, bool take) {
    if (m->nidx && !m->sip) {
        uint64_t h = vu_fhash(k->data, (size_t)k->len);
        int64_t r = vu_mprobe_@@M@@(m, k, h);
        if (r >= 0 && !take) { ME_@@M@@ *en = &m->ents[r]; en->val = v; return; }
        return vu_mput2_@@M@@(m, k, v, take, h, r);
    }
    return vu_mput1_@@M@@(m, k, v, take);
}
VU_ONCE void vu_mset_@@M@@(@@M@@ *m, const @@KC@@ *k, @@VC@@ v, int line);
#ifndef VU_PART
VU_ONCE void vu_mset_@@M@@(@@M@@ *m, const @@KC@@ *k, @@VC@@ v, int line) { (void)line; vu_mput_@@M@@(m, (@@KC@@ *)k, v, false); }
#endif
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
    if (m->nidx) vu_munslot_@@M@@(m, e);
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
__attribute__((noinline)) VU_ONCE @@VC@@ *vu_mslot2_@@M@@(@@M@@ *m, @@KC@@ *k, @@VC@@ d, bool take, uint64_t h, int64_t r);
#ifndef VU_PART
__attribute__((noinline)) VU_ONCE @@VC@@ *vu_mslot2_@@M@@(@@M@@ *m, @@KC@@ *k, @@VC@@ d, bool take, uint64_t h, int64_t r) {
    if (r >= 0) { if (take) drop_Str(k);(void)take; return &m->ents[r].val; }
    int64_t e = vu_madd0_@@M@@(m, k, h, (uint64_t)(-r - 1), take);
    m->ents[e].val = d;
    return &m->ents[e].val;
}
#endif
__attribute__((noinline)) VU_ONCE @@VC@@ *vu_mslot1_@@M@@(@@M@@ *m, @@KC@@ *k, @@VC@@ d, bool take);
#ifndef VU_PART
__attribute__((noinline)) VU_ONCE @@VC@@ *vu_mslot1_@@M@@(@@M@@ *m, @@KC@@ *k, @@VC@@ d, bool take) {
    uint64_t h = 0, at = 0;
    int64_t e;
    if (m->nidx) { h = vu_mhash_@@M@@(m, k); e = vu_mfindh_@@M@@(m, k, h, &at); }
    else e = vu_mfind_@@M@@(m, k);
    if (e >= 0) { if (take) drop_Str(k);(void)take; return &m->ents[e].val; }
    e = vu_madd_@@M@@(m, k, h, at, take);
    m->ents[e].val = d;
    return &m->ents[e].val;
}
#endif
static @@VC@@ *vu_mslot_@@M@@(@@M@@ *m, @@KC@@ *k, @@VC@@ d, bool take) {
    if (m->nidx && !m->sip) {
        uint64_t h = vu_fhash(k->data, (size_t)k->len);
        int64_t r = vu_mprobe_@@M@@(m, k, h);
        if (r >= 0 && !take) return &m->ents[r].val;
        return vu_mslot2_@@M@@(m, k, d, take, h, r);
    }
    return vu_mslot1_@@M@@(m, k, d, take);
}
static void vu_dropents_@@M@@(ME_@@M@@ *ents, int64_t n) {
    for (int64_t i = 0; i < n; i++) { ME_@@M@@ *en = &ents[i]; if (!vu_mlive_@@M@@(en)) continue; drop_Str(&en->key);}
}
VU_ONCE void vu_freeents_@@M@@(void *v, int64_t n);
#ifndef VU_PART
VU_ONCE void vu_freeents_@@M@@(void *v, int64_t n) { vu_dropents_@@M@@((ME_@@M@@ *)v, n); free(v); }
#endif
VU_ONCE void vu_freeak_@@M@@(void *v, int64_t n);
#ifndef VU_PART
VU_ONCE void vu_freeak_@@M@@(void *v, int64_t n) { (void)n; vu_afree(v); }
#endif
VU_ONCE void drop_@@M@@(@@M@@ *p);
#ifndef VU_PART
VU_ONCE void drop_@@M@@(@@M@@ *p) {
    vu_lfree(p->idx, (size_t)p->nidx * sizeof(uint32_t));
    if (!p->ents) return;
    if (__builtin_expect(vu_drop_depth < VU_MAX_DROP_DEPTH, 1)) { vu_drop_depth++; vu_dropents_@@M@@(p->ents, p->nents); vu_lfree(p->ents, (size_t)p->cap * sizeof(ME_@@M@@)); vu_afree(p->ak); vu_drop_depth--; }
    else { vu_defer(vu_freeents_@@M@@, p->ents, p->nents); vu_defer(vu_freeak_@@M@@, p->ak, 0); }
}
#endif
/* Str-key lookups in a loop, fetched ahead in stages (codegen's each_str_pf, c4_stmt.vu). A lookup
   of a Str key misses the cache three times over, each address known only when the miss before it
   is back: the index slot (from the key's hash), the entry (from the slot), and the stored key's
   bytes (from the entry), which the compare reads. A loop over a list of keys runs three stages
   ahead of its lookups: for the key 3*VU_SPF_D places ahead, its hash, and its slot fetched (A);
   2*D ahead, the slot read (in cache by then) and the entry of the first slot on the probe with the
   key's tag fetched (B); D ahead, that entry read and its key's bytes fetched, from the map's key
   chunks or the key's own buffer (C). The lookups themselves run as before, in order, and take the
   hash A computed when it is the hash of their key under the map's current function
   (vu_spfh). The stages read m's header, its index and its entries within bounds (an entry number is
   checked against the entries there are now: the loop's body may have changed m) and prefetch,
   which never faults. A ring keeps each key's hash and entry between its stages. Measured:
   bench/strmap/NOTES.md. */
#ifndef VU_SPF_BYTES
#define VU_SPF_BYTES vu_tune(VU_T_SPF)
#endif
#ifndef VU_SPF_RING
#ifndef VU_SPF_D
#define VU_SPF_D 8
#endif
#define VU_SPF_RING 64   /* (more than 3 * VU_SPF_D: a key's place is reused only after its lookup) */
typedef struct { uint64_t h[VU_SPF_RING]; int64_t e[VU_SPF_RING]; uint8_t sip[VU_SPF_RING]; } vu_spf;
_Static_assert(3 * VU_SPF_D < VU_SPF_RING && VU_SPF_D > 0, "VU_SPF_D: from 1 to 21");
#endif
/* (the index and the entries take at least VU_SPF_BYTES, 8 MB on M1, vu_tune: a smaller map is mostly in cache) */
static inline bool vu_mpf_big_@@M@@(const @@M@@ *m) {
    return (uint64_t)m->nidx * sizeof(uint32_t) + (uint64_t)m->nents * sizeof(ME_@@M@@) >= (uint64_t)VU_SPF_BYTES;
}
/* (A runs for every key, also while m has no index, so every key from the loop's start has its hash) */
static inline void vu_spfa_@@M@@(const @@M@@ *m, vu_spf *r, const @@KC@@ *ks, int64_t j, int64_t n) {
    const @@KC@@ *k = &ks[j];
    bool sip = m->sip;
    uint64_t h = sip ? vu_siphash(k->data, (size_t)k->len) : vu_fhash(k->data, (size_t)k->len);
    r->h[j & (VU_SPF_RING - 1)] = h;
    r->sip[j & (VU_SPF_RING - 1)] = sip;
    if (m->nidx) __builtin_prefetch(&m->idx[h & (uint64_t)(m->nidx - 1)]);
    if (j + VU_SPF_D < n) __builtin_prefetch(ks[j + VU_SPF_D].data);
}
static inline void vu_spfb_@@M@@(const @@M@@ *m, vu_spf *r, int64_t j) {
    uint64_t h = r->h[j & (VU_SPF_RING - 1)], mask = (uint64_t)m->nidx - 1;
    uint32_t em = (uint32_t)mask, tag = (uint32_t)(h >> 32) & ~em;
    int64_t e = -1;
    uint64_t i = h & mask;
    for (int t = 0; t < 4; t++, i = (i + 1) & mask) {
        uint32_t s = m->idx[i];
        if (s == 0) break;
        if ((s & ~em) == tag) {
            e = (int64_t)(s & em) - 1;
            const char *p = (const char *)&m->ents[e];
            __builtin_prefetch(p);
            __builtin_prefetch(p + sizeof(ME_@@M@@) - 1);
            break;
        }
    }
    r->e[j & (VU_SPF_RING - 1)] = e;
}
static inline void vu_spfc_@@M@@(const @@M@@ *m, const vu_spf *r, int64_t j) {
    int64_t e = r->e[j & (VU_SPF_RING - 1)];
    if ((uint64_t)e >= (uint64_t)m->nents) return;
    const @@KC@@ *k = &m->ents[e].key;
    if (k->len > 0) { __builtin_prefetch(k->data); __builtin_prefetch(k->data + k->len - 1); }
}
/* Before the loop's pass i0: the stages of its first keys */
static inline void vu_spf0_@@M@@(const @@M@@ *m, vu_spf *r, const @@KC@@ *ks, int64_t i0, int64_t n) {
    for (int64_t j = i0; j < n && j < i0 + 3 * VU_SPF_D; j++) vu_spfa_@@M@@(m, r, ks, j, n);
    for (int64_t j = i0; j < n && j < i0 + 2 * VU_SPF_D; j++) r->e[j & (VU_SPF_RING - 1)] = -1;
    if (!m->nidx) return;
    for (int64_t j = i0; j < n && j < i0 + 2 * VU_SPF_D; j++) vu_spfb_@@M@@(m, r, j);
    for (int64_t j = i0; j < n && j < i0 + VU_SPF_D; j++) vu_spfc_@@M@@(m, r, j);
}
/* Pass i's stages: C for the key D ahead, B for 2D, A for 3D. (Every field is read first,
   unconditionally, as vu_mpf does for Int keys: each_as_range) */
static inline void vu_spf_@@M@@(const @@M@@ *m, vu_spf *r, const @@KC@@ *ks, int64_t i, int64_t n) {
    int64_t nidx = m->nidx, nents = m->nents;
    const uint32_t *idx = m->idx;
    const ME_@@M@@ *ents = m->ents;
    bool sip = m->sip;
    (void)idx; (void)ents; (void)nents; (void)sip;
    if (nidx) {
        if (i + VU_SPF_D < n) vu_spfc_@@M@@(m, r, i + VU_SPF_D);
        if (i + 2 * VU_SPF_D < n) vu_spfb_@@M@@(m, r, i + 2 * VU_SPF_D);
    } else if (i + 2 * VU_SPF_D < n) r->e[(i + 2 * VU_SPF_D) & (VU_SPF_RING - 1)] = -1;
    if (i + 3 * VU_SPF_D < n) vu_spfa_@@M@@(m, r, ks, i + 3 * VU_SPF_D, n);
}
/* The hash of k for m's lookup at the loop's pass i: A's, when k is that pass's key (the list's
   element itself: the list can't change in the loop) and A hashed it with the function m uses now
   (an insert in the body may have switched m to SipHash since); else computed. */
static inline uint64_t vu_spfh_@@M@@(const vu_spf *r, const @@KC@@ *ks, int64_t i, const @@M@@ *m, const @@KC@@ *k) {
    int64_t s = i & (VU_SPF_RING - 1);
    return k == &ks[i] && r->sip[s] == m->sip ? r->h[s] : vu_mhash_@@M@@(m, k);
}
/* Twins of the lookups for that loop (each_str_pf renames its calls to these, with the ring, the
   list's keys and the pass): the same, with the hash from vu_spfh */
static inline int64_t vu_mfindp_@@M@@(const vu_spf *r, const @@KC@@ *ks, int64_t i, const @@M@@ *m, const @@KC@@ *k) {
    if (!m->nidx) return vu_msmall_@@M@@(m, k);
    uint64_t at;
    return vu_mfindh0_@@M@@(m, k, vu_spfh_@@M@@(r, ks, i, m, k), &at);
}
static inline @@VC@@ *vu_mfindvp_@@M@@(const vu_spf *r, const @@KC@@ *ks, int64_t i, const @@M@@ *m, const @@KC@@ *k) {
    int64_t e = vu_mfindp_@@M@@(r, ks, i, m, k);
    return e < 0 ? NULL : &m->ents[e].val;
}
static inline @@VC@@ *vu_mgetp_@@M@@(const vu_spf *r, const @@KC@@ *ks, int64_t i, @@M@@ *m, const @@KC@@ *k, int line) {
    int64_t e = vu_mfindp_@@M@@(r, ks, i, m, k);
    if (e < 0) vu_fail(line, "key not found in map");
    return &m->ents[e].val;
}
static inline bool vu_mhasp_@@M@@(const vu_spf *r, const @@KC@@ *ks, int64_t i, const @@M@@ *m, const @@KC@@ *k) { return vu_mfindp_@@M@@(r, ks, i, m, k) >= 0; }
static void vu_mputp_@@M@@(const vu_spf *r, const @@KC@@ *ks, int64_t i, @@M@@ *m, @@KC@@ *k, @@VC@@ v, bool take) {
    uint64_t h = 0, at = 0;
    int64_t e;
    if (m->nidx) { h = vu_spfh_@@M@@(r, ks, i, m, k); e = vu_mfindh0_@@M@@(m, k, h, &at); }
    else e = vu_mfindp_@@M@@(r, ks, i, m, k);
    if (e >= 0) { ME_@@M@@ *en = &m->ents[e]; en->val = v; if (take) drop_Str(k);(void)take; return; }
    e = vu_madd0_@@M@@(m, k, h, at, take);
    m->ents[e].val = v;
}
static void vu_msetp_@@M@@(const vu_spf *r, const @@KC@@ *ks, int64_t i, @@M@@ *m, const @@KC@@ *k, @@VC@@ v, int line) { (void)line; vu_mputp_@@M@@(r, ks, i, m, (@@KC@@ *)k, v, false); }
static void vu_mtakep_@@M@@(const vu_spf *r, const @@KC@@ *ks, int64_t i, @@M@@ *m, @@KC@@ *k, @@VC@@ v, int line) { (void)line; vu_mputp_@@M@@(r, ks, i, m, k, v, true); }
static inline @@VC@@ vu_mgetorp_@@M@@(const vu_spf *r, const @@KC@@ *ks, int64_t i, const @@M@@ *m, const @@KC@@ *k, @@VC@@ d) {
    int64_t e = vu_mfindp_@@M@@(r, ks, i, m, k);
    return e < 0 ? d : m->ents[e].val;
}
static @@VC@@ *vu_mslotp_@@M@@(const vu_spf *r, const @@KC@@ *ks, int64_t i, @@M@@ *m, @@KC@@ *k, @@VC@@ d, bool take) {
    uint64_t h = 0, at = 0;
    int64_t e;
    if (m->nidx) { h = vu_spfh_@@M@@(r, ks, i, m, k); e = vu_mfindh0_@@M@@(m, k, h, &at); }
    else e = vu_mfindp_@@M@@(r, ks, i, m, k);
    if (e >= 0) { if (take) drop_Str(k);(void)take; return &m->ents[e].val; }
    e = vu_madd0_@@M@@(m, k, h, at, take);
    m->ents[e].val = d;
    return &m->ents[e].val;
}
/* Lookups of a Str variable that can't change, looked up two or more times in its scope (codegen's
   hash cache, hc_decl in c4_stmt.vu): its hash, once computed, is kept in the variable's vu_hc and
   taken from there by every later lookup, in this map or another. A map with an index and not
   switched to SipHash hashes with vu_fhash, keyed per run, not per map: the same hash in every such
   map. A small map (no index) scans and needs no hash; a map on SipHash hashes as before (the flood
   check is untouched: an insert that probes far still switches the map in vu_madd). */
static inline __attribute__((always_inline)) uint64_t vu_mhashc_@@M@@(const @@M@@ *m, const @@KC@@ *k, vu_hc *c) {
    if (m->sip) return vu_siphash(k->data, (size_t)k->len);
    if (!c->ok) { c->h = vu_fhash(k->data, (size_t)k->len); c->ok = true; }
    return c->h;
}
/* (the lookups through a hash cache are inlined, probe and all, wherever they're called: the
   compiler checking itself 1.2% fewer instructions, vgolint 0.6%, vlint 0.1-0.4%, for 9%, 2.6%, 2%
   bigger binaries; inlining only an empty map's case and the cache's entry kept a fifth of that,
   CHANGELOG.md) */
#ifndef VU_MAI
#define VU_MAI __attribute__((always_inline))
#endif
/* (k laundered: inlined with a key let from a literal, gcc 14 followed the literal's 4 bytes into
   vu_str_eq's 8-byte loads, a path the length rules out, and warned -Warray-bounds) */
static inline __attribute__((always_inline)) int64_t vu_mfindc0_@@M@@(vu_hc *c, const @@M@@ *m, const @@KC@@ *k) {
    __asm__("" : "+r"(k));
    if (!m->nidx) return vu_msmall_@@M@@(m, k);
    if (c->m == (const void *)m && (uint64_t)c->e < (uint64_t)m->nents) {
        const ME_@@M@@ *en = &m->ents[c->e];
        if (vu_mlive_@@M@@(en) && vu_str_eq(&en->key, k)) return c->e;
    }
    uint64_t at;
    int64_t e = vu_mfindh0_@@M@@(m, k, vu_mhashc_@@M@@(m, k, c), &at);
    if (e >= 0) { c->m = m; c->e = e; }
    return e;
}
static inline VU_MAI @@VC@@ *vu_mfindvc_@@M@@(vu_hc *c, const @@M@@ *m, const @@KC@@ *k) {
    int64_t e = vu_mfindc0_@@M@@(c, m, k);
    return e < 0 ? NULL : &m->ents[e].val;
}
static inline VU_MAI @@VC@@ *vu_mgetc_@@M@@(vu_hc *c, @@M@@ *m, const @@KC@@ *k, int line) {
    int64_t e = vu_mfindc0_@@M@@(c, m, k);
    if (e < 0) vu_fail(line, "key not found in map");
    return &m->ents[e].val;
}
static inline VU_MAI bool vu_mhasc_@@M@@(vu_hc *c, const @@M@@ *m, const @@KC@@ *k) { return vu_mfindc0_@@M@@(c, m, k) >= 0; }
static bool vu_mremovec_@@M@@(vu_hc *c, @@M@@ *m, const @@KC@@ *k) {
    int64_t e = vu_mfindc0_@@M@@(c, m, k);
    if (e < 0) return false;
    if (m->nidx) vu_munslot_@@M@@(m, e);
    ME_@@M@@ *en = &m->ents[e];
    if (en->key.cap < 0) m->adead += en->key.len;
    drop_Str(&en->key);
    en->key = (vu_str){NULL, -1, 0};
    m->live--;
    return true;
}
static void vu_mputc_@@M@@(vu_hc *c, @@M@@ *m, @@KC@@ *k, @@VC@@ v, bool take) {
    __asm__("" : "+r"(k));
    uint64_t h = 0, at = 0;
    int64_t e;
    if (m->nidx && c->m == (const void *)m && (uint64_t)c->e < (uint64_t)m->nents && vu_mlive_@@M@@(&m->ents[c->e]) && vu_str_eq(&m->ents[c->e].key, k)) e = c->e;
    else if (m->nidx) { h = vu_mhashc_@@M@@(m, k, c); e = vu_mfindh0_@@M@@(m, k, h, &at); }
    else e = vu_mfindc0_@@M@@(c, m, k);
    if (e >= 0) { ME_@@M@@ *en = &m->ents[e]; en->val = v; if (take) drop_Str(k);(void)take; return; }
    e = vu_madd0_@@M@@(m, k, h, at, take);
    m->ents[e].val = v;
}
static void vu_msetc_@@M@@(vu_hc *c, @@M@@ *m, const @@KC@@ *k, @@VC@@ v, int line) { (void)line; vu_mputc_@@M@@(c, m, (@@KC@@ *)k, v, false); }
static void vu_mtakec_@@M@@(vu_hc *c, @@M@@ *m, @@KC@@ *k, @@VC@@ v, int line) { (void)line; vu_mputc_@@M@@(c, m, k, v, true); }
static inline VU_MAI @@VC@@ vu_mgetorc_@@M@@(vu_hc *c, const @@M@@ *m, const @@KC@@ *k, @@VC@@ d) {
    int64_t e = vu_mfindc0_@@M@@(c, m, k);
    return e < 0 ? d : m->ents[e].val;
}
static @@VC@@ *vu_mslotc_@@M@@(vu_hc *c, @@M@@ *m, @@KC@@ *k, @@VC@@ d, bool take) {
    __asm__("" : "+r"(k));
    uint64_t h = 0, at = 0;
    int64_t e;
    if (m->nidx && c->m == (const void *)m && (uint64_t)c->e < (uint64_t)m->nents && vu_mlive_@@M@@(&m->ents[c->e]) && vu_str_eq(&m->ents[c->e].key, k)) e = c->e;
    else if (m->nidx) { h = vu_mhashc_@@M@@(m, k, c); e = vu_mfindh0_@@M@@(m, k, h, &at); }
    else e = vu_mfindc0_@@M@@(c, m, k);
    if (e >= 0) { if (take) drop_Str(k);(void)take; return &m->ents[e].val; }
    e = vu_madd0_@@M@@(m, k, h, at, take);
    m->ents[e].val = d;
    return &m->ents[e].val;
}/* for k, v in src: dst[k] = v (codegen's map_copy, c4_stmt.vu). Into a map with no entries, src's
   live entries are copied in order with the hashes they have, its index too when every entry is live
   (the same slots fit the same entries), and their keys' bytes into one chunk the size they need,
   instead of each key hashed, probed for and inserted. Otherwise entry by entry, as the loop does. */
static void vu_mcopy_@@M@@(@@M@@ *dst, const @@M@@ *src) {
    int64_t n = src->nents;
    if (dst == src || n == 0) return;
    if (dst->nents != 0 || dst->nidx != 0 || src->live != n) {
        for (int64_t i = 0; i < n; i++) {
            const ME_@@M@@ *en = &src->ents[i];
            if (vu_mlive_@@M@@(en)) vu_mset_@@M@@(dst, &en->key, en->val, 0);
        }
        return;
    }
    if (dst->cap < n) {
        /* (at least 4: vu_madd grows a capacity c to c + c / 2, which is c for 1) */
        int64_t c = n < 4 ? 4 : n;
        if (c > (int64_t)(PTRDIFF_MAX / sizeof(ME_@@M@@) / 2)) vu_oom();
        dst->ents = (ME_@@M@@ *)vu_lgrow(dst->ents, (size_t)dst->cap * sizeof(ME_@@M@@), (size_t)c * sizeof(ME_@@M@@), 0);
        dst->cap = c;
    }
    int64_t bytes = 0;
    for (int64_t i = 0; i < n; i++) { int64_t l = src->ents[i].key.len; if (l > 0 && l <= 256) bytes += l; }
    if (bytes > dst->aleft) {
        vu_achunk *c = (vu_achunk *)vu_malloc(sizeof(vu_achunk) + (size_t)bytes);
        c->next = (vu_achunk *)dst->ak;
        dst->ak = c;
        dst->ap = (uint8_t *)(c + 1);
        dst->aleft = bytes;
    }
    for (int64_t i = 0; i < n; i++) {
        const ME_@@M@@ *en = &src->ents[i];
        ME_@@M@@ *d = &dst->ents[i];
        d->key = vu_akey(&dst->ak, &dst->ap, &dst->aleft, &dst->aused, &en->key);
        d->val = en->val;
        d->hash = en->hash;
    }
    dst->nents = n;
    dst->live = n;
    dst->sip = src->sip;
    if (src->nidx) {
        dst->idx = (uint32_t *)vu_lalloc((size_t)src->nidx * sizeof(uint32_t));
        memcpy(dst->idx, src->idx, (size_t)src->nidx * sizeof(uint32_t));
        dst->nidx = src->nidx;
    }
}
/* copy(src) into r, an empty map: the live entries in order with the hashes they have, their keys'
   bytes in one chunk of the size they need, and the index as it is (made from the hashes when src has
   removed entries). No key is hashed, probed for or inserted. The values are src's own, bit for bit:
   vu_cp_ (c3b_calls.vu) then puts a copy of each in its place. */
static void vu_mclone_@@M@@(@@M@@ *r, const @@M@@ *src) {
    int64_t n = src->live, bytes = 0, j = 0, c = n < 4 ? 4 : n;   /* (at least 4: as in vu_madd) */
    if (n == 0) return;
    if (c > (int64_t)(PTRDIFF_MAX / sizeof(ME_@@M@@) / 2)) vu_oom();
    ME_@@M@@ *d = (ME_@@M@@ *)vu_lalloc((size_t)c * sizeof(ME_@@M@@));
    for (int64_t i = 0; i < src->nents; i++) { int64_t l = src->ents[i].key.len; if (l > 0 && l <= 256) bytes += l; }
    if (bytes) {
        vu_achunk *ch = (vu_achunk *)vu_malloc(sizeof(vu_achunk) + (size_t)bytes);
        ch->next = NULL;
        r->ak = ch;
        r->ap = (uint8_t *)(ch + 1);
        r->aleft = bytes;
    }
    for (int64_t i = 0; i < src->nents; i++) {
        const ME_@@M@@ *en = &src->ents[i];
        if (!vu_mlive_@@M@@(en)) continue;
        d[j].key = vu_akey(&r->ak, &r->ap, &r->aleft, &r->aused, &en->key);
        d[j].val = en->val;
        d[j++].hash = en->hash;
    }
    r->ents = d;
    r->cap = c;
    r->nents = r->live = n;
    r->sip = src->sip;
    if (!src->nidx) return;
    if (src->nents != n) { vu_mindex_@@M@@(r, (n + 1) * 2); return; }
    r->idx = (uint32_t *)vu_lalloc((size_t)src->nidx * sizeof(uint32_t));
    memcpy(r->idx, src->idx, (size_t)src->nidx * sizeof(uint32_t));
    r->nidx = src->nidx;
}