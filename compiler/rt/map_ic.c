struct ME_@@M@@ { @@KC@@ key; @@VC@@ val; };
/* A map with Int, Byte or Bool keys, in insertion order, in one of two layouts (dmode):

   Hashed (dmode 0, or 2 once it has left the dense layout for good): a table of nidx (from 8)
   buckets probed as SwissTable does: a control byte a bucket (empty 0x80, removed 0xFE, else the
   top 7 bits of the hash), read 8 at a time (vu_mg_*), so a probe passes over other keys without
   reading their buckets, and the key and value are in the bucket the probe finds; ord lists the
   buckets in insertion order (nents of them, with removed ones, whose buckets stay removed until the
   table is rebuilt: a new key never takes a removed bucket). Keys hash with vu_hash_int_fast, or after
   a long probe vu_hash_int (sip).

   Dense (dmode 1): key k is in bucket k - dbase of nidx buckets, so a lookup is a subtraction, a
   bounds check and a bit test. bits holds two words for each 64 buckets: which hold a key, and which
   have ever held one. ord lists the buckets in insertion order as in the hashed layout. A bucket gets
   a second entry in ord when its key is removed and put back; from the first time that happens, idx
   says which entry is the live one (idx[b] = its index in ord + 1). Before that each bucket has at
   most one entry, and the entry of a bucket that holds no key is a removed one.

   A hashed map (dmode 0) becomes dense when it holds at least VU_DMIN keys and the range they span
   (max - min) is less than VU_DSPARSE times their count. A rebuild of its table finds the range on
   the way (it reads every key), so it knows how many keys there must be before that can hold
   (dnext); when there are that many, vu_mdcheck reads the keys once for the range now, and either
   makes the map dense or sets the next count to look again (a quarter more keys at least). So an
   insert into a sparse map pays one comparison. A dense map tracks its smallest and largest key
   (dlo, dhi) and the most keys it has held (dpeak), and grows its range by half again when a key falls
   outside it; the first key that would make it sparser than the rule allows (range at least
   VU_DSPARSE times dpeak) turns it back into a hashed map for good (dmode 2), so its buckets never
   outnumber VU_DSPARSE times (and half again) the most keys it has held: about as much memory as
   the table it replaces. Measured on bench/lib/intmap (CHANGELOG.md): VU_DSPARSE 8 is 10% fewer
   instructions there, at up to twice the memory for keys spread that thin. */
#ifndef VU_DMIN
#define VU_DMIN 8
#endif
#ifndef VU_DSPARSE
#define VU_DSPARSE 4
#endif
static inline uint64_t vu_mhash_@@M@@(const @@M@@ *m, const @@KC@@ *k) { return m->sip ? vu_hash_int((int64_t)*k) : vu_hash_int_fast((int64_t)*k, m->nidx); }   /* (m has a table) */
static inline bool vu_mkeq_@@M@@(const ME_@@M@@ *en, const @@KC@@ *k, uint64_t h) { (void)h; return en->key == *k;}
/* (dense: whether bucket o holds a key) */
static inline bool vu_mdhas_@@M@@(const @@M@@ *m, uint64_t o) { return (m->bits[2 * (o >> 6)] >> (o & 63)) & 1; }
/* The ix-th entry in insertion order, or NULL if it was removed (for loops and to_json) */
static inline ME_@@M@@ *vu_ment_@@M@@(const @@M@@ *m, int64_t ix) {
    uint32_t b = m->ord[ix];
    if (m->dmode == 1) return vu_mdhas_@@M@@(m, b) && (!m->idx || m->idx[b] == (uint32_t)ix + 1) ? &m->ents[b] : NULL;
    return (m->ctrl[b] & 0x80) ? NULL : &m->ents[b];
}
/* (dense: the bucket holding key kv, or -1) */
static inline int64_t vu_mdfind_@@M@@(const @@M@@ *m, int64_t kv) {
    uint64_t o = (uint64_t)kv - (uint64_t)m->dbase;
    return o < (uint64_t)m->nidx && vu_mdhas_@@M@@(m, o) ? (int64_t)o : -1;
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
static int64_t vu_mfindx_@@M@@(const @@M@@ *m, const @@KC@@ *k) {
    if (!m->nidx) return -1;
    return vu_mfindh_@@M@@(m, k, vu_mhash_@@M@@(m, k));
}
/* The bucket holding k, or -1 (a dense map's lookup inline, a hashed one's call) */
static inline int64_t vu_mfind_@@M@@(const @@M@@ *m, const @@KC@@ *k) {
    if (m->dmode == 1) return vu_mdfind_@@M@@(m, (int64_t)*k);
    return vu_mfindx_@@M@@(m, k);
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
/* (hashed, dmode 0: madd's countdown, grow, stops at the table's 7/8 or at dnext keys, so looking
   again costs inserts nothing; the buckets the table has left are nidx - nidx/8 - nents) */
static inline void vu_mgrow_@@M@@(@@M@@ *m) {
    int64_t g = m->nidx - m->nidx / 8 - m->nents, c = m->dnext - m->live - 1;
    m->grow = c < g ? c : g;
}
/* (hashed, dmode 0, after its table was rebuilt: the keys can't be dense before there are a
   VU_DSPARSE-th as many as their range, and 16 of them spread over the order list give a range no
   bigger than theirs; only when those are close enough are all of them read for it) */
static void vu_mdnext_@@M@@(@@M@@ *m) {
    int64_t j = m->nents;
    uint64_t d = 0;
    if (j) {
        int64_t lo = INT64_MAX, hi = INT64_MIN, step = j < 16 ? 1 : j / 16;
        for (int64_t ix = 0; ix < j; ix += step) {
            int64_t x = (int64_t)m->ents[m->ord[ix]].key;
            lo = x < lo ? x : lo; hi = x > hi ? x : hi;
        }
        if ((uint64_t)hi - (uint64_t)lo < VU_DSPARSE * (uint64_t)(j + 1))
            for (int64_t ix = 0; ix < j; ix++) {
                int64_t x = (int64_t)m->ents[m->ord[ix]].key;
                lo = x < lo ? x : lo; hi = x > hi ? x : hi;
            }
        d = (uint64_t)hi - (uint64_t)lo;
    }
    uint64_t w = d / VU_DSPARSE + 1;
    m->dnext = w > VU_DMIN ? (int64_t)w : VU_DMIN;
    vu_mgrow_@@M@@(m);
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
    if (m->dmode == 0) vu_mdnext_@@M@@(m);
}
/* Room for one more key: a bigger table (or the same size, without its removed buckets) */
static void vu_mroom_@@M@@(@@M@@ *m, bool unused) {
    int64_t want = (m->live + 1) * 2, n = 8;
    while (n < want) n *= 2;
    vu_mrehash_@@M@@(m, n, unused);
}
/* (dense: the bytes of bits for n buckets) */
static inline size_t vu_mdbits_@@M@@(int64_t n) { return (size_t)((n + 63) >> 6) * 2 * sizeof(uint64_t); }
/* (dense: frees the buckets, bits and idx) */
static void vu_mdfree_@@M@@(@@M@@ *m) {
    vu_lfree(m->ents, (size_t)m->nidx * sizeof(ME_@@M@@));
    vu_lfree(m->bits, vu_mdbits_@@M@@(m->nidx));
    if (m->idx) vu_lfree(m->idx, (size_t)m->nidx * sizeof(uint32_t));
    m->ents = NULL; m->bits = NULL; m->idx = NULL;
}
/* Hashed to dense, for the keys in [dlo, dhi]: the order list keeps its buffer, without the removed
   entries. */
__attribute__((noinline)) static void vu_mtodense_@@M@@(@@M@@ *m) {
    int64_t n = (int64_t)((uint64_t)m->dhi - (uint64_t)m->dlo) + 1;
    int64_t base = m->dlo;
    if (base >= 0 && base <= n / 4) { n += base; base = 0; }   /* (keys from near 0: from 0) */
    ME_@@M@@ *bk = (ME_@@M@@ *)vu_lalloc((size_t)n * sizeof(ME_@@M@@));
    uint64_t *bits = (uint64_t *)vu_lalloc(vu_mdbits_@@M@@(n));
    memset(bits, 0, vu_mdbits_@@M@@(n));
    int64_t j = 0;
    for (int64_t ix = 0; ix < m->nents; ix++) {
        uint32_t b = m->ord[ix];
        if (m->ctrl[b] & 0x80) continue;
        uint64_t o = (uint64_t)(int64_t)m->ents[b].key - (uint64_t)base;
        bk[o] = m->ents[b];
        bits[2 * (o >> 6)] |= (uint64_t)1 << (o & 63);
        bits[2 * (o >> 6) + 1] |= (uint64_t)1 << (o & 63);
        m->ord[j++] = (uint32_t)o;
    }
    vu_lfree(m->ents, (size_t)m->nidx * sizeof(ME_@@M@@));
    vu_lfree(m->ctrl, (size_t)m->nidx + 8);
    m->ents = bk; m->ctrl = NULL; m->bits = bits; m->idx = NULL;
    m->nidx = n; m->nents = j; m->grow = 0;
    m->dbase = base;
    m->dmode = 1;
    m->dnext = INT64_MAX;
}
/* Dense to hashed, for good: a table for the live entries, in their order (the order list keeps its
   buffer). */
__attribute__((noinline)) static void vu_mundense_@@M@@(@@M@@ *m) {
    int64_t want = (m->live + 1) * 2, n = 8;
    while (n < want) n *= 2;
    uint8_t *ctrl = (uint8_t *)vu_lalloc((size_t)n + 8);
    memset(ctrl, 0x80, (size_t)n + 8);
    ME_@@M@@ *bk = (ME_@@M@@ *)vu_lalloc((size_t)n * sizeof(ME_@@M@@));
    ME_@@M@@ *old = m->ents;
    int64_t on = m->nidx;
    uint64_t *obits = m->bits;
    uint32_t *oidx = m->idx;
    m->dmode = 2;
    m->dnext = INT64_MAX;
    m->ents = bk; m->ctrl = ctrl; m->nidx = n; m->bits = NULL; m->idx = NULL;
    int64_t j = 0;
    for (int64_t ix = 0; ix < m->nents; ix++) {
        uint32_t b = m->ord[ix];
        if (!((obits[2 * (b >> 6)] >> (b & 63)) & 1) || (oidx && oidx[b] != (uint32_t)ix + 1)) continue;
        uint64_t h = vu_mhash_@@M@@(m, &old[b].key);
        int64_t gs;
        uint64_t i = vu_mfree_@@M@@(m, h, &gs);
        vu_mset_ctrl_@@M@@(m, i, (uint8_t)(h >> 57));
        bk[i] = old[b];
        m->ord[j++] = (uint32_t)i;
    }
    vu_lfree(old, (size_t)on * sizeof(ME_@@M@@));
    vu_lfree(obits, vu_mdbits_@@M@@(on));
    if (oidx) vu_lfree(oidx, (size_t)on * sizeof(uint32_t));
    m->nents = j;
    m->grow = n - n / 8 - j;
}
/* Dense: idx, from the order list (each bucket has one entry in it so far) */
__attribute__((noinline)) static void vu_mdidx_@@M@@(@@M@@ *m) {
    uint32_t *idx = (uint32_t *)vu_lalloc((size_t)m->nidx * sizeof(uint32_t));
    memset(idx, 0, (size_t)m->nidx * sizeof(uint32_t));
    for (int64_t ix = 0; ix < m->nents; ix++) {
        uint32_t b = m->ord[ix];
        if (vu_mdhas_@@M@@(m, b)) idx[b] = (uint32_t)ix + 1;
    }
    m->idx = idx;
}
/* Dense: room in the order list for one more entry: without its removed entries when they are at
   least half of it, else twice as long */
__attribute__((noinline)) static void vu_mdord_@@M@@(@@M@@ *m) {
    if (m->live * 2 <= m->nents) {
        int64_t j = 0;
        for (int64_t ix = 0; ix < m->nents; ix++) {
            if (!vu_ment_@@M@@(m, ix)) continue;
            uint32_t b = m->ord[ix];
            if (m->idx) m->idx[b] = (uint32_t)j + 1;
            m->ord[j++] = b;
        }
        m->nents = j;
        if (j < m->cap) return;
    }
    if (m->cap >= ((int64_t)1 << 31)) vu_oom();
    int64_t c = m->cap * 2;
    m->ord = (uint32_t *)vu_lgrow(m->ord, (size_t)m->cap * sizeof(uint32_t), (size_t)c * sizeof(uint32_t), (size_t)m->nents * sizeof(uint32_t));
    m->cap = c;
}
/* Dense: buckets for key kv, outside them, or false (and the map is hashed now) when that would make
   it too sparse. The range grows by half again, upward from dbase or downward to a dbase that keeps
   the buckets' bits in the same place within their words. */
__attribute__((noinline)) static bool vu_mdgrow_@@M@@(@@M@@ *m, int64_t kv) {
    int64_t lo = kv < m->dlo ? kv : m->dlo, hi = kv > m->dhi ? kv : m->dhi;
    uint64_t d = (uint64_t)hi - (uint64_t)lo, peak = (uint64_t)(m->dpeak > m->live + 1 ? m->dpeak : m->live + 1);
    const uint64_t lim = (uint64_t)1 << 31;
    if (d >= VU_DSPARSE * peak || d >= lim) { vu_mundense_@@M@@(m); return false; }
    uint64_t slack = (d + 1) / 2, on = (uint64_t)m->nidx;
    if (kv > m->dhi) {
        uint64_t n = (uint64_t)hi - (uint64_t)m->dbase + 1;   /* (dbase <= dlo) */
        uint64_t room = (uint64_t)INT64_MAX - (uint64_t)hi;
        n += slack < room ? slack : room;
        if (n > lim) n = lim;
        if (n < (uint64_t)hi - (uint64_t)m->dbase + 1) { vu_mundense_@@M@@(m); return false; }
        m->ents = (ME_@@M@@ *)vu_lgrow(m->ents, on * sizeof(ME_@@M@@), n * sizeof(ME_@@M@@), on * sizeof(ME_@@M@@));
        m->bits = (uint64_t *)vu_lgrow(m->bits, vu_mdbits_@@M@@((int64_t)on), vu_mdbits_@@M@@((int64_t)n), vu_mdbits_@@M@@((int64_t)on));
        memset((char *)m->bits + vu_mdbits_@@M@@((int64_t)on), 0, vu_mdbits_@@M@@((int64_t)n) - vu_mdbits_@@M@@((int64_t)on));
        if (m->idx) {
            m->idx = (uint32_t *)vu_lgrow(m->idx, on * sizeof(uint32_t), n * sizeof(uint32_t), on * sizeof(uint32_t));
            memset(m->idx + on, 0, (n - on) * sizeof(uint32_t));
        }
        m->nidx = (int64_t)n;
        return true;
    }
    /* (downward: dbase moves down by a multiple of 64, at least to kv less the slack) */
    uint64_t room = lo >= 0 ? (uint64_t)lo : (uint64_t)lo - (uint64_t)INT64_MIN;   /* (keys >= 0: not below 0) */
    uint64_t want = (uint64_t)m->dbase - (uint64_t)lo + (slack < room ? slack : room);
    uint64_t delta = (want + 63) & ~(uint64_t)63;
    if (delta > (uint64_t)m->dbase - (uint64_t)INT64_MIN || on + delta > lim) { vu_mundense_@@M@@(m); return false; }
    uint64_t n = on + delta;
    ME_@@M@@ *bk = (ME_@@M@@ *)vu_lalloc(n * sizeof(ME_@@M@@));
    memcpy(bk + delta, m->ents, on * sizeof(ME_@@M@@));
    uint64_t *bits = (uint64_t *)vu_lalloc(vu_mdbits_@@M@@((int64_t)n));
    memset(bits, 0, vu_mdbits_@@M@@((int64_t)n));
    memcpy(bits + 2 * (delta >> 6), m->bits, vu_mdbits_@@M@@((int64_t)on));
    if (m->idx) {
        uint32_t *idx = (uint32_t *)vu_lalloc(n * sizeof(uint32_t));
        memset(idx, 0, delta * sizeof(uint32_t));
        memcpy(idx + delta, m->idx, on * sizeof(uint32_t));
        vu_lfree(m->idx, on * sizeof(uint32_t));
        m->idx = idx;
    }
    vu_lfree(m->ents, on * sizeof(ME_@@M@@));
    vu_lfree(m->bits, vu_mdbits_@@M@@((int64_t)on));
    m->ents = bk; m->bits = bits;
    for (int64_t ix = 0; ix < m->nents; ix++) m->ord[ix] += (uint32_t)delta;
    m->dbase = (int64_t)((uint64_t)m->dbase - delta);
    m->nidx = (int64_t)n;
    return true;
}
/* Dense: a new entry for k (not in the map); returns its bucket, or -1 if the map is hashed now */
__attribute__((noinline)) static int64_t vu_mdadd_@@M@@(@@M@@ *m, @@KC@@ *k) {
    int64_t kv = (int64_t)*k;
    uint64_t o = (uint64_t)kv - (uint64_t)m->dbase;
    if (o >= (uint64_t)m->nidx) {
        if (!vu_mdgrow_@@M@@(m, kv)) return -1;
        o = (uint64_t)kv - (uint64_t)m->dbase;
    }
    if (m->nents == m->cap) vu_mdord_@@M@@(m);
    uint64_t w = 2 * (o >> 6), bit = (uint64_t)1 << (o & 63);
    if ((m->bits[w + 1] & bit) && !m->idx) vu_mdidx_@@M@@(m);   /* (a key put back: its bucket gets a second entry) */
    m->bits[w] |= bit;
    m->bits[w + 1] |= bit;
    if (m->idx) m->idx[o] = (uint32_t)m->nents + 1;
    m->ents[o].key = *k;
    m->ord[m->nents++] = (uint32_t)o;
    m->live++;
    if (m->live > m->dpeak) m->dpeak = m->live;
    if (kv < m->dlo) m->dlo = kv;
    if (kv > m->dhi) m->dhi = kv;
    return (int64_t)o;
}
/* Hashed (dmode 0), with dnext keys after k: dense from now if its keys and k are dense enough, else
   when to look again (at a quarter of their range, and not before a quarter more keys) */
__attribute__((noinline)) static void vu_mdcheck_@@M@@(@@M@@ *m, int64_t kv) {
    uint64_t n = (uint64_t)m->live + 1;
    if (n < VU_DMIN) { m->dnext = VU_DMIN; return; }
    int64_t lo = kv, hi = kv;
    for (int64_t ix = 0; ix < m->nents; ix++) {
        uint32_t b = m->ord[ix];
        if (m->ctrl[b] & 0x80) continue;
        int64_t x = (int64_t)m->ents[b].key;
        lo = x < lo ? x : lo;
        hi = x > hi ? x : hi;
    }
    uint64_t d = (uint64_t)hi - (uint64_t)lo;
    if (d < VU_DSPARSE * n && d < ((uint64_t)1 << 30)) {   /* (bucket numbers fit ord's 32 bits) */
        m->dlo = lo; m->dhi = hi; m->dpeak = m->live;
        vu_mtodense_@@M@@(m);
        return;
    }
    uint64_t w = d / VU_DSPARSE + 1, g = n + n / 4 + 1;
    m->dnext = (int64_t)(w > g ? w : g);
    vu_mgrow_@@M@@(m);
}
/* A new entry for k in a hashed map (k not in it, hash h when the map has a table), its key copied or
   (take) taken; returns its bucket (its index in the small array). The map may become dense first
   (dnext is INT64_MAX in the other layouts). */
static int64_t vu_madd_@@M@@(@@M@@ *m, @@KC@@ *k, uint64_t h, uint64_t at, bool take) {
    if (!m->nidx) { vu_mroom_@@M@@(m, false); h = vu_mhash_@@M@@(m, k); at = UINT64_MAX; }   /* (the first key: a table of 8) */
    else if (m->grow <= 0) {
        if (m->dmode == 0 && m->live + 1 >= m->dnext) {
            vu_mdcheck_@@M@@(m, (int64_t)*k);   /* (dense enough now?) */
            if (m->dmode == 1) {
                int64_t o = vu_mdadd_@@M@@(m, k);
                if (o >= 0) return o;
                h = vu_mhash_@@M@@(m, k); at = UINT64_MAX;   /* (hashed again) */
            }
        }
        if (m->dmode == 0 && m->nidx - m->nidx / 8 - m->nents > 0) vu_mgrow_@@M@@(m);   /* (only dnext: room yet) */
        else if (m->grow <= 0) { vu_mroom_@@M@@(m, false); h = vu_mhash_@@M@@(m, k); at = UINT64_MAX; }   /* (the hash depends on the size) */
    }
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
/* vu_mput for a hashed map, and a dense one's slow cases (k outside its range, a bucket that had a key
   before, the order list full), which may make it hashed */
static void vu_mputx_@@M@@(@@M@@ *m, @@KC@@ *k, @@VC@@ v, bool take) {
    uint64_t h = 0;
    int64_t e;
    uint64_t at = UINT64_MAX;
    if (m->dmode == 1) {
        e = vu_mdfind_@@M@@(m, (int64_t)*k);
        if (e < 0 && (e = vu_mdadd_@@M@@(m, k)) >= 0) { m->ents[e].val = v; return; }
        if (e >= 0) { ME_@@M@@ *en = &m->ents[e]; en->val = v; (void)take; return; }
        /* (hashed now) */
    }
    if (m->nidx) { h = vu_mhash_@@M@@(m, k); e = vu_mfindh_at_@@M@@(m, k, h, &at); }
    else e = -1;
    if (e >= 0) { ME_@@M@@ *en = &m->ents[e]; en->val = v; (void)take; return; }
    e = vu_madd_@@M@@(m, k, h, at, take);
    m->ents[e].val = v;
}
/* Dense: bucket o (in range, without a key) takes k if it never had one and the order list has room
   (the common case, inline); else false */
static inline bool vu_mdfresh_@@M@@(@@M@@ *m, uint64_t o, @@KC@@ *k) {
    uint64_t *bw = m->bits + 2 * (o >> 6), bit = (uint64_t)1 << (o & 63);
    if ((bw[1] & bit) || m->nents == m->cap) return false;
    int64_t kv = (int64_t)*k;
    bw[0] |= bit;
    bw[1] |= bit;
    if (m->idx) m->idx[o] = (uint32_t)m->nents + 1;
    m->ents[o].key = *k;
    m->ord[m->nents++] = (uint32_t)o;
    if (++m->live > m->dpeak) m->dpeak = m->live;
    if (kv < m->dlo) m->dlo = kv;
    if (kv > m->dhi) m->dhi = kv;
    return true;
}
static inline void vu_mput_@@M@@(@@M@@ *m, @@KC@@ *k, @@VC@@ v, bool take) {
    if (m->dmode == 1) {
        uint64_t o = (uint64_t)(int64_t)*k - (uint64_t)m->dbase;
        if (o < (uint64_t)m->nidx) {
            if (vu_mdhas_@@M@@(m, o)) { ME_@@M@@ *en = &m->ents[o]; en->val = v; (void)take; return; }
            if (vu_mdfresh_@@M@@(m, o, k)) { m->ents[o].val = v; return; }
        }
    }
    vu_mputx_@@M@@(m, k, v, take);
}
static inline void vu_mset_@@M@@(@@M@@ *m, const @@KC@@ *k, @@VC@@ v, int line) { (void)line; vu_mput_@@M@@(m, (@@KC@@ *)k, v, false); }
/* Takes ownership of *k: the map keeps it, or frees it if the key was already there. */
static inline void vu_mtake_@@M@@(@@M@@ *m, @@KC@@ *k, @@VC@@ v, int line) { (void)line; vu_mput_@@M@@(m, k, v, true); }
static inline @@VC@@ *vu_mget_@@M@@(@@M@@ *m, const @@KC@@ *k, int line) {
    int64_t e = vu_mfind_@@M@@(m, k);
    if (e < 0) vu_fail(line, "key not found in map");
    return &m->ents[e].val;
}
static inline bool vu_mhas_@@M@@(const @@M@@ *m, const @@KC@@ *k) { return vu_mfind_@@M@@(m, k) >= 0; }
static inline bool vu_mremove_@@M@@(@@M@@ *m, const @@KC@@ *k) {
    int64_t e = vu_mfind_@@M@@(m, k);
    if (e < 0) return false;
    ME_@@M@@ *en = &m->ents[e];

    if (m->dmode == 1) m->bits[2 * ((uint64_t)e >> 6)] &= ~((uint64_t)1 << (e & 63));
    else vu_mset_ctrl_@@M@@(m, (uint64_t)e, 0xFE);
    m->live--;
    return true;
}
static inline @@VC@@ vu_mgetor_@@M@@(const @@M@@ *m, const @@KC@@ *k, @@VC@@ d) {
    int64_t e = vu_mfind_@@M@@(m, k);
    return e < 0 ? d : m->ents[e].val;
}
/* m[k] = m.get(k, d) + x and the like, with one lookup: the value's place, k added with d first when
   it's missing (its key copied, or taken: then freed if the key was already there). */
static @@VC@@ *vu_mslotx_@@M@@(@@M@@ *m, @@KC@@ *k, @@VC@@ d, bool take) {
    uint64_t h = 0;
    int64_t e;
    uint64_t at = UINT64_MAX;
    if (m->dmode == 1) {   /* (as in vu_mputx) */
        e = vu_mdfind_@@M@@(m, (int64_t)*k);
        if (e < 0 && (e = vu_mdadd_@@M@@(m, k)) >= 0) { m->ents[e].val = d; return &m->ents[e].val; }
        if (e >= 0) { (void)take; return &m->ents[e].val; }
    }
    if (m->nidx) { h = vu_mhash_@@M@@(m, k); e = vu_mfindh_at_@@M@@(m, k, h, &at); }
    else e = -1;
    if (e >= 0) { (void)take; return &m->ents[e].val; }
    e = vu_madd_@@M@@(m, k, h, at, take);
    m->ents[e].val = d;
    return &m->ents[e].val;
}
static inline @@VC@@ *vu_mslot_@@M@@(@@M@@ *m, @@KC@@ *k, @@VC@@ d, bool take) {
    if (m->dmode == 1) {
        uint64_t o = (uint64_t)(int64_t)*k - (uint64_t)m->dbase;
        if (o < (uint64_t)m->nidx) {
            if (vu_mdhas_@@M@@(m, o)) { (void)take; return &m->ents[o].val; }
            if (vu_mdfresh_@@M@@(m, o, k)) { m->ents[o].val = d; return &m->ents[o].val; }
        }
    }
    return vu_mslotx_@@M@@(m, k, d, take);
}
static void vu_dropall_@@M@@(@@M@@ *p) {
    for (int64_t ix = 0; ix < p->nents; ix++) {
        ME_@@M@@ *en = vu_ment_@@M@@(p, ix);
        if (en) { (void)en; }
    }
    if (p->dmode == 1) vu_mdfree_@@M@@(p);
    else {
        vu_lfree(p->ents, (size_t)p->nidx * sizeof(ME_@@M@@));
        vu_lfree(p->ctrl, (size_t)p->nidx + 8);
    }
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
