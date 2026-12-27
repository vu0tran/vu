struct ME_@@M@@ { @@KC@@ key; @@VS@@ val; };
/* A map with Int, Byte or Bool keys, in insertion order, in one of two layouts (dmode):

   Hashed (dmode 0, or 2 once it has left the dense layout for good): a table of nidx (from 8)
   buckets probed as SwissTable does: a control byte a bucket (empty 0x80, removed 0xFE, else the
   top 7 bits of the hash), read 8 at a time (vu_mg_*), so a probe passes over other keys without
   reading their buckets, and the key and value are in the bucket the probe finds; ord lists the
   buckets in insertion order (nents of them, with removed ones, whose buckets stay removed until the
   table is rebuilt: a new key never takes a removed bucket). Keys hash with vu_hash_int_fast, or after
   a long probe vu_hash_int (sip).

   Dense (dmode 1): key k is in bucket k - dbase of nidx buckets, so a lookup is a subtraction, a
   bounds check and a bit test. A bucket holds only the value (ents is an array of values: a key is
   its bucket's number plus dbase), so it takes the bytes of a value, not of a key and a value: half
   for {Int: Int}, a sixteenth for {Int: Bool} and sets. bits holds two words for each 64 buckets: which hold a key, and which
   have ever held one. ord lists the buckets in insertion order as in the hashed layout. A bucket gets
   a second entry in ord when its key is removed and put back; from the first time that happens, idx
   says which entry is the live one (idx[b] = its index in ord + 1). Before that each bucket has at
   most one entry, and the entry of a bucket that holds no key is a removed one.

   A hashed map (dmode 0) becomes dense when it holds at least VU_DMIN keys and the range they span
   (max - min) is less than vu_dsp times their count: as many buckets of a value as fill the bytes of
   2 buckets of a key and a value, and 4 at least (4 for {Int: Int} and bigger values, as before
   buckets held only values, at half the bytes or less; 26 for {Int: Bool} and sets). Measured
   (CHANGELOG.md): the bytes of 4 such buckets (8 for {Int: Int}) were 0.15% fewer instructions on
   vgolint, but 0.3% more and 3% more memory on the compiler checking itself; 2 is fewer on both. A rebuild of its table finds the range on
   the way (it reads every key), so it knows how many keys there must be before that can hold
   (dnext); when there are that many, vu_mdcheck reads the keys once for the range now, and either
   makes the map dense or sets the next count to look again (a quarter more keys at least). So an
   insert into a sparse map pays one comparison. A dense map tracks its smallest and largest key
   (dlo, dhi) and the most keys it has held (dpeak), and grows its range by half again when a key falls
   outside it; a key that would make it sparser than the rule allows (range at least vu_dsp times
   dpeak) is a far one (below), and too many of those turn it back into a hashed map for good (dmode 2), so its buckets never
   outnumber vu_dsp times (and half again) the most keys it has held: about as much memory as
   the table it replaces. Measured on bench/lib/intmap (CHANGELOG.md): VU_DSPARSE 8 is 10% fewer
   instructions there, at up to twice the memory for keys spread that thin (with keys in the
   buckets). A bucket whose key is put back needs idx (4 bytes a bucket), so a map with more buckets
   than 6 times the most keys it has held turns hashed then instead (vu_mdadd).

   Values only (dmode 3): a dense map whose keys were all added in increasing order, so that their
   order is their insertion order. ents holds the values as in dmode 1 (vu_mvals: bucket o's is the
   o-th), but there is no order list (ord NULL, cap 0) and no idx, and only the first of each pair of bit words
   is kept (which buckets hold a key). nents is one past the last bucket that may hold a key: a loop
   goes through the buckets below it (vu_mentkv), and a key whose bucket is at nents or after it
   keeps the order. A map becomes dense this way when the keys in its order list increase and the key
   being added comes after them (vu_mtodense); it turns into the dense layout above, for good, at the
   first key that would come before one it holds, or below dbase (vu_mvtoord). Codegen reaches values
   through vu_mfindv and vu_mentkv, which serve every layout.

   Both dense layouts keep bucket o's value at ents viewed as an array of values (vu_mdv), so a lookup
   in either is one test of dmode (odd: dense) and the same arithmetic.

   Far keys: a key that would make a dense map too sparse doesn't end the layout: a few such keys are kept
   beside the buckets (vu_mfr below), in the same order list, so a map of close keys with some far away
   (a sentinel, ids from another range) stays dense for the close ones. Only when there are more of them
   than of the others does it turn hashed for good. A hashed map whose range is too wide looks, each time
   its table is rebuilt, whether most of its keys are close together (vu_mdnear), and then turns dense
   with the others far.

   Values kept outside (map_outside in c2_types.vu: structs past a size): a bucket holds a pointer to
   its key's value, a block of its own (vu_lalloc) from the key's insert to its removal. So a table
   that is rebuilt, grown or turned dense moves 8 bytes a key, an empty bucket costs 8 bytes, not a
   value's, and a value never moves. What a bucket holds, the value or the pointer, is VS below; what
   codegen calls gives the value's own place either way.

   The header (c5_build.vu) is 104 bytes: the fields one layout never reads share their place with
   another's. ctrl (hashed) is bits (dense), and grow and dnext (hashed) are dlo, dhi and dpeak
   (dense). So a change of layout writes the new layout's fields after it has read the old one's, and
   never one of the old layout's after (vu_mtodense, vu_mdpre, vu_mundense). */
#ifndef VU_DMIN
#define VU_DMIN 8
#endif
/* (the lookups below are inlined wherever they're called: a dense map's then costs no call, and a
   hashed map's one call, not two; CHANGELOG.md. Not the inserts (mput, mset, mslot): forced into every
   caller, they made Apple clang 21 at -O1 miscompile a loop in vuc's fn_stmts (IndVarSimplify turned
   its exit test into `len == 1`, so it ran past the end), as tests/run_selfhost.sh builds the seed) */
#ifndef VU_MAI
#define VU_MAI __attribute__((always_inline))
#endif
/* (dense: how sparse the keys may be, as above; VU_DSPARSE=N in VU_CDEFS sets it for every map,
   VU_DSP_BUDGET=N the buckets of a key and a value whose bytes the values may fill) */
#ifndef VU_DSP_BUDGET
#define VU_DSP_BUDGET 2
#endif
#ifndef VU_DSPARSE_MAX
#define VU_DSPARSE_MAX 32
#endif
static inline uint64_t vu_dsp_@@M@@(void) {
#ifdef VU_DSPARSE
    return (uint64_t)VU_DSPARSE;
#else
    /* (VU_DSP_BUDGET buckets of a key and a value, with their bits, in buckets of a value; x 4 for
       the bits' quarter byte, and rounded) */
    uint64_t r = (VU_DSP_BUDGET * (4 * sizeof(ME_@@M@@) + 1) + (4 * sizeof(@@VS@@) + 1) / 2) / (4 * sizeof(@@VS@@) + 1);
    return r < 4 ? 4 : r > VU_DSPARSE_MAX ? VU_DSPARSE_MAX : r;
#endif
}
static inline uint64_t vu_mhash_@@M@@(const @@M@@ *m, const @@KC@@ *k) { return m->sip ? vu_hash_int((int64_t)*k) : vu_hash_int_fast((int64_t)*k, m->nidx); }   /* (m has a table) */
/* (hashed: the control bytes and the buckets are one allocation, the bytes first and the buckets
   right after them, so a small table's probe reads its control bytes and its key from neighbouring
   lines, not from two blocks of the pool: vu_mtoff is where the buckets start, vu_mtbytes the size) */
static inline size_t vu_mtoff_@@M@@(int64_t n) { size_t a = _Alignof(ME_@@M@@) > 8 ? _Alignof(ME_@@M@@) : 8; return ((size_t)n + 8 + a - 1) & ~(a - 1); }
static inline size_t vu_mtbytes_@@M@@(int64_t n) { return vu_mtoff_@@M@@(n) + (size_t)n * sizeof(ME_@@M@@); }
static inline uint8_t *vu_mtalloc_@@M@@(int64_t n, ME_@@M@@ **bk) {
    uint8_t *ctrl = (uint8_t *)vu_lalloc(vu_mtbytes_@@M@@(n));
    memset(ctrl, 0x80, (size_t)n + 8);
    *bk = (ME_@@M@@ *)(void *)(ctrl + vu_mtoff_@@M@@(n));
    return ctrl;
}
static inline bool vu_mkeq_@@M@@(const ME_@@M@@ *en, const @@KC@@ *k, uint64_t h) { (void)h; return en->key == *k;}
/* The far keys of a dense map (dmode 1 only; m->far): keys too far from the others for a bucket, kept
   beside them in entries of their own, found through a small open-addressed table. An entry's bucket
   number, in the order list and as what a find returns, is VU_FARB + its index, which no dense bucket
   reaches (at most 2^31 of them). at[i] is the index of entry i's place in the order list + 1, 0 when
   it holds no key: as idx does for buckets, it says which entry of the order list is the live one, so
   an entry can be used again at once. The table never holds a removed key (vu_mfardel moves the ones
   after it back), so keys coming and going cost the same for ever. A key is far only while it's outside
   the buckets: when they grow over it, it moves into its own (vu_mfarin). One block: this, then the
   entries, at and the table (twice as many places as entries). Its pointer is in the word before bits. */
#ifndef VU_FARB
#define VU_FARB 0x80000000u
#endif
typedef struct { int64_t cap, n, live, fr; } vu_mfr_@@M@@;   /* (fr: the first free entry + 1; the next is in its key) */
static inline vu_mfr_@@M@@ *vu_mfr_of_@@M@@(const @@M@@ *m) { return *(vu_mfr_@@M@@ **)(void *)(m->bits - 1); }
static inline ME_@@M@@ *vu_mfr_e_@@M@@(const vu_mfr_@@M@@ *f) { return (ME_@@M@@ *)(void *)(uintptr_t)(f + 1); }
static inline uint32_t *vu_mfr_at_@@M@@(const vu_mfr_@@M@@ *f) { return (uint32_t *)(void *)(vu_mfr_e_@@M@@(f) + f->cap); }
static inline size_t vu_mfr_sz_@@M@@(int64_t cap) { return sizeof(vu_mfr_@@M@@) + (size_t)cap * (sizeof(ME_@@M@@) + 3 * sizeof(uint32_t)); }
/* (dense: the bytes of bits for n buckets, and the bits, with that word before them) */
static inline size_t vu_mdbits_@@M@@(int64_t n) { return (size_t)((n + 63) >> 6) * 2 * sizeof(uint64_t); }
static inline uint64_t *vu_mbnew_@@M@@(int64_t n) {
    uint64_t *b = (uint64_t *)vu_lalloc(vu_mdbits_@@M@@(n) + sizeof(uint64_t));
    *(vu_mfr_@@M@@ **)(void *)b = NULL;
    return b + 1;
}
static inline void vu_mbfree_@@M@@(uint64_t *bits, int64_t n) { vu_lfree(bits - 1, vu_mdbits_@@M@@(n) + sizeof(uint64_t)); }
/* (a far key's place in the table of 2 * cap: the hashed layout's hash, and vu_hash_int's after a long
   probe there or here, so keys chosen to collide can't make it slow) */
static inline uint64_t vu_mfrh_@@M@@(const @@M@@ *m, const vu_mfr_@@M@@ *f, int64_t kv) { return (m->sip ? vu_hash_int(kv) : vu_hash_int_fast(kv, 2 * f->cap)) & (2 * (uint64_t)f->cap - 1); }
/* (the entry of far key kv, or NULL) */
static inline VU_MAI ME_@@M@@ *vu_mfare_@@M@@(const @@M@@ *m, int64_t kv) {
    const vu_mfr_@@M@@ *f = vu_mfr_of_@@M@@(m);
    ME_@@M@@ *e = vu_mfr_e_@@M@@(f);
    const uint32_t *tab = vu_mfr_at_@@M@@(f) + f->cap;
    uint64_t mask = 2 * (uint64_t)f->cap - 1;
    for (uint64_t p = vu_mfrh_@@M@@(m, f, kv); tab[p]; p = (p + 1) & mask)
        if ((int64_t)e[tab[p] - 1].key == kv) return &e[tab[p] - 1];
    return NULL;
}
/* The bucket (VU_FARB + its entry) of far key kv, or -1 */
__attribute__((noinline, pure)) VU_ONCE int64_t vu_mfarx_@@M@@(const @@M@@ *m, int64_t kv);
#ifndef VU_PART
__attribute__((noinline, pure)) VU_ONCE int64_t vu_mfarx_@@M@@(const @@M@@ *m, int64_t kv) {
    const ME_@@M@@ *en = vu_mfare_@@M@@(m, kv);
    return en ? (int64_t)VU_FARB + (en - vu_mfr_e_@@M@@(vu_mfr_of_@@M@@(m))) : -1;
}
#endif
/* The place of a far key's value, or NULL */
__attribute__((noinline, pure)) VU_ONCE @@VC@@ *vu_mfarv_@@M@@(const @@M@@ *m, int64_t kv);
#ifndef VU_PART
__attribute__((noinline, pure)) VU_ONCE @@VC@@ *vu_mfarv_@@M@@(const @@M@@ *m, int64_t kv) {
    ME_@@M@@ *en = vu_mfare_@@M@@(m, kv);
    return en ? @@DR@@&en->val : NULL;
}
#endif
/* (fills the empty table) */
static void vu_mfrtab_@@M@@(const @@M@@ *m, const vu_mfr_@@M@@ *f) {
    const ME_@@M@@ *e = vu_mfr_e_@@M@@(f);
    uint32_t *at = vu_mfr_at_@@M@@(f), *tab = at + f->cap;
    uint64_t mask = 2 * (uint64_t)f->cap - 1;
    for (int64_t i = 0; i < f->n; i++) {
        if (!at[i]) continue;
        uint64_t p = vu_mfrh_@@M@@(m, f, (int64_t)e[i].key);
        while (tab[p]) p = (p + 1) & mask;
        tab[p] = (uint32_t)i + 1;
    }
}
/* An entry for far key kv (not in the map), its place in the order list ix; returns its index */
__attribute__((noinline)) VU_ONCE int64_t vu_mfarnew_@@M@@(@@M@@ *m, int64_t kv, int64_t ix);
#ifndef VU_PART
__attribute__((noinline)) VU_ONCE int64_t vu_mfarnew_@@M@@(@@M@@ *m, int64_t kv, int64_t ix) {
    vu_mfr_@@M@@ *f = m->far ? vu_mfr_of_@@M@@(m) : NULL;
    if (!f || (!f->fr && f->n == f->cap)) {   /* (the first, or twice as many entries and places) */
        int64_t c = f ? f->cap * 2 : 8;
        if (c > ((int64_t)1 << 30)) vu_oom();
        vu_mfr_@@M@@ *g = (vu_mfr_@@M@@ *)vu_lalloc(vu_mfr_sz_@@M@@(c));
        g->cap = c; g->n = f ? f->n : 0; g->live = f ? f->live : 0; g->fr = 0;
        ME_@@M@@ *e = vu_mfr_e_@@M@@(g);
        uint32_t *at = vu_mfr_at_@@M@@(g);
        memset(at, 0, (size_t)c * 3 * sizeof(uint32_t));
        if (f) {   /* (full: every entry holds a key) */
            memcpy(e, vu_mfr_e_@@M@@(f), (size_t)f->n * sizeof(ME_@@M@@));
            memcpy(at, vu_mfr_at_@@M@@(f), (size_t)f->n * sizeof(uint32_t));
            vu_mfrtab_@@M@@(m, g);
            vu_lfree(f, vu_mfr_sz_@@M@@(f->cap));
        }
        *(vu_mfr_@@M@@ **)(void *)(m->bits - 1) = g;
        m->far = true;
        f = g;
    }
    ME_@@M@@ *e = vu_mfr_e_@@M@@(f);
    uint32_t *at = vu_mfr_at_@@M@@(f), *tab = at + f->cap;
    int64_t i;
    if (f->fr) { i = f->fr - 1; f->fr = (int64_t)e[i].key; }
    else i = f->n++;
    e[i].key = (@@KC@@)kv;
    at[i] = (uint32_t)ix + 1;
    f->live++;
    uint64_t mask = 2 * (uint64_t)f->cap - 1, p = vu_mfrh_@@M@@(m, f, kv), p0 = p;
    while (tab[p]) p = (p + 1) & mask;
    tab[p] = (uint32_t)i + 1;
    if (((p - p0) & mask) > 64 && !m->sip) {
        m->sip = true;
        memset(tab, 0, 2 * (size_t)f->cap * sizeof(uint32_t));
        vu_mfrtab_@@M@@(m, f);
    }
    return i;
}
#endif
/* Forgets the far key of entry i (its value dropped or moved already) */
__attribute__((noinline)) VU_ONCE void vu_mfardel_@@M@@(const @@M@@ *m, int64_t i);
#ifndef VU_PART
__attribute__((noinline)) VU_ONCE void vu_mfardel_@@M@@(const @@M@@ *m, int64_t i) {
    vu_mfr_@@M@@ *f = vu_mfr_of_@@M@@(m);
    ME_@@M@@ *e = vu_mfr_e_@@M@@(f);
    uint32_t *at = vu_mfr_at_@@M@@(f), *tab = at + f->cap;
    uint64_t mask = 2 * (uint64_t)f->cap - 1, p = vu_mfrh_@@M@@(m, f, (int64_t)e[i].key);
    while (tab[p] != (uint32_t)i + 1) p = (p + 1) & mask;
    for (uint64_t q = (p + 1) & mask; tab[q]; q = (q + 1) & mask) {   /* (one after the gap moves into it, unless its probe starts after the gap) */
        uint64_t s = vu_mfrh_@@M@@(m, f, (int64_t)e[tab[q] - 1].key);
        if (((q - s) & mask) >= ((q - p) & mask)) { tab[p] = tab[q]; p = q; }
    }
    tab[p] = 0;
    at[i] = 0;
    e[i].key = (@@KC@@)f->fr;
    f->fr = i + 1;
    f->live--;
}
#endif
/* No far key left, and none that was removed still in the order list (its entry there reads the block):
   the block goes, so finds and loops are those of a map that never had one */
static void vu_mfrdrop_@@M@@(@@M@@ *m) {
    vu_mfr_@@M@@ *f = vu_mfr_of_@@M@@(m);
    if (f->live > 0 || m->nents != m->live) return;
    vu_lfree(f, vu_mfr_sz_@@M@@(f->cap));
    *(vu_mfr_@@M@@ **)(void *)(m->bits - 1) = NULL;
    m->far = false;
}
/* The buckets have grown: far keys they cover now move into them, each to its key's (which never held one) */
__attribute__((noinline)) VU_ONCE void vu_mfarin_@@M@@(@@M@@ *m);
#ifndef VU_PART
__attribute__((noinline)) VU_ONCE void vu_mfarin_@@M@@(@@M@@ *m) {
    vu_mfr_@@M@@ *f = vu_mfr_of_@@M@@(m);
    ME_@@M@@ *e = vu_mfr_e_@@M@@(f);
    uint32_t *at = vu_mfr_at_@@M@@(f);
    for (int64_t i = 0; i < f->n; i++) {
        if (!at[i]) continue;
        int64_t kv = (int64_t)e[i].key;
        uint64_t o = (uint64_t)kv - (uint64_t)m->dbase;
        if (o >= (uint64_t)m->nidx) continue;
        ((@@VS@@ *)(void *)m->ents)[o] = e[i].val;
        m->bits[2 * (o >> 6)] |= (uint64_t)1 << (o & 63);
        m->bits[2 * (o >> 6) + 1] |= (uint64_t)1 << (o & 63);
        m->ord[at[i] - 1] = (uint32_t)o;
        if (m->idx) m->idx[o] = at[i];
        if (kv < m->dlo) m->dlo = kv;
        if (kv > m->dhi) m->dhi = kv;
        vu_mfardel_@@M@@(m, i);
    }
    vu_mfrdrop_@@M@@(m);
}
#endif
/* Whether a dense map takes one more far key: 8, and then as many as it has held near ones. Past that a
   table holds them all as well */
static inline bool vu_mfarok_@@M@@(const @@M@@ *m) {
    if (sizeof(@@KC@@) < 4) return false;
    int64_t n = m->far ? vu_mfr_of_@@M@@(m)->live : 0;
    return n < 8 || 2 * n < m->dpeak;
}
/* (dense: whether bucket o holds a key) */
static inline bool vu_mdhas_@@M@@(const @@M@@ *m, uint64_t o) { return (m->bits[2 * (o >> 6)] >> (o & 63)) & 1; }
/* (dense, either layout: the values) */
static inline @@VS@@ *vu_mvals_@@M@@(const @@M@@ *m) { return (@@VS@@ *)(void *)m->ents; }
/* (dense, either layout: the place of bucket o's value) */
static inline @@VC@@ *vu_mdv_@@M@@(const @@M@@ *m, uint64_t o) { return @@DR@@((@@VS@@ *)(void *)m->ents + o); }
/* (values only: dpeak and dhi made exact. A new key's insert leaves them to this, since until a key
   is removed the most keys held is at least live, and the largest key at least the one in bucket
   nents - 1) */
static inline void vu_mvsync_@@M@@(@@M@@ *m) {
    if (m->live > m->dpeak) m->dpeak = m->live;
    if (m->nents > 0) {
        int64_t top = (int64_t)((uint64_t)m->dbase + (uint64_t)(m->nents - 1));
        if (top > m->dhi) m->dhi = top;
    }
}
/* The place of the value in bucket e, in any layout */
static inline @@VC@@ *vu_mvp_@@M@@(const @@M@@ *m, int64_t e) {
    if (!(m->dmode & 1)) return @@DR@@&m->ents[e].val;
    if (__builtin_expect(e >= (int64_t)VU_FARB, 0)) return @@DR@@&vu_mfr_e_@@M@@(vu_mfr_of_@@M@@(m))[e - VU_FARB].val;
    return vu_mdv_@@M@@(m, (uint64_t)e);
}
/* The place for the value of a new key in bucket e (its block made, when values are kept outside) */
static inline @@VC@@ *vu_mvnew_@@M@@(const @@M@@ *m, int64_t e) {
    @@VS@@ *sp = !(m->dmode & 1) ? &m->ents[e].val : __builtin_expect(e >= (int64_t)VU_FARB, 0) ? &vu_mfr_e_@@M@@(vu_mfr_of_@@M@@(m))[e - VU_FARB].val : vu_mvals_@@M@@(m) + e;
#if @@BIG@@
    *sp = (@@VC@@ *)vu_lalloc(sizeof(@@VC@@));
#endif
    return @@DR@@sp;
}
/* (dense, dmode 1: whether the ix-th entry in insertion order is live, not removed) */
static inline bool vu_mdlive_@@M@@(const @@M@@ *m, int64_t ix) {
    uint32_t b = m->ord[ix];
    if (b >= VU_FARB) return vu_mfr_at_@@M@@(vu_mfr_of_@@M@@(m))[b - VU_FARB] == (uint32_t)ix + 1;
    return vu_mdhas_@@M@@(m, b) && (!m->idx || m->idx[b] == (uint32_t)ix + 1);
}
/* The ix-th entry in insertion order, or NULL if it was removed (hashed layouts only) */
static inline ME_@@M@@ *vu_ment_@@M@@(const @@M@@ *m, int64_t ix) {
    uint32_t b = m->ord[ix];
    return (m->ctrl[b] & 0x80) ? NULL : &m->ents[b];
}
/* For loops: the place of the ix-th entry's value (ix below nents), and its key in *k; NULL if it was
   removed. In the values-only layout ix is a bucket, whose key is dbase + ix. */
static inline @@VC@@ *vu_mentkv_@@M@@(const @@M@@ *m, int64_t ix, @@KC@@ *k) {
    if (m->dmode == 1) {
        if (!vu_mdlive_@@M@@(m, ix)) return NULL;
        uint32_t b = m->ord[ix];
        if (__builtin_expect(b >= VU_FARB, 0)) {
            ME_@@M@@ *fe = &vu_mfr_e_@@M@@(vu_mfr_of_@@M@@(m))[b - VU_FARB];
            *k = fe->key;
            return @@DR@@&fe->val;
        }
        *k = (@@KC@@)(int64_t)((uint64_t)m->dbase + (uint64_t)b);
        return @@DR@@&vu_mvals_@@M@@(m)[b];
    }
    if (m->dmode == 3) {
        if (!vu_mdhas_@@M@@(m, (uint64_t)ix)) return NULL;
        *k = (@@KC@@)(int64_t)((uint64_t)m->dbase + (uint64_t)ix);
        return @@DR@@&vu_mvals_@@M@@(m)[ix];
    }
    /* The ordered walk of a large hashed map follows random addresses.
       Only read ahead inside ord on the hashed path. */
    if (m->nidx > 131072 && ix + 16 < m->nents) {
        uint32_t next = m->ord[ix + 16];
        __builtin_prefetch(&m->ents[next]);
        __builtin_prefetch(m->ctrl + next);
    }
    ME_@@M@@ *en = vu_ment_@@M@@(m, ix);
    if (!en) return NULL;
    *k = en->key;
    return @@DR@@&en->val;
}
/* Whether every entry of the order list is a live bucket: buckets, no far keys, nothing removed. A loop
   asks once, as nothing is added or removed while it runs, and then reads its entries with
   vu_mentall, which has nothing to test. */
static inline bool vu_mall_@@M@@(const @@M@@ *m) { return m->dmode == 1 && !m->far && m->nents == m->live; }
static inline @@VC@@ *vu_mentall_@@M@@(const @@M@@ *m, int64_t ix, @@KC@@ *k) {
    uint32_t b = m->ord[ix];
    *k = (@@KC@@)(int64_t)((uint64_t)m->dbase + (uint64_t)b);
    return @@DR@@&vu_mvals_@@M@@(m)[b];
}
/* (dense: the bucket holding key kv, or -1) */
static inline int64_t vu_mdfind_@@M@@(const @@M@@ *m, int64_t kv) {
    uint64_t o = (uint64_t)kv - (uint64_t)m->dbase;
    if (o < (uint64_t)m->nidx && vu_mdhas_@@M@@(m, o)) return (int64_t)o;
    return __builtin_expect(m->far, 0) ? vu_mfarx_@@M@@(m, kv) : -1;
}
/* The bucket holding k (hash h), or -1 */
static inline int64_t vu_mfindh_@@M@@(const @@M@@ *m, const @@KC@@ *k, uint64_t h) {
    uint64_t mask = (uint64_t)m->nidx - 1, pos = h & mask, stride = 0;
    uint8_t tag = (uint8_t)(h >> 57);
    VU_EARLY(&m->ents[pos]);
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
    VU_EARLY(&m->ents[pos]);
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
static inline VU_MAI int64_t vu_mfind_@@M@@(const @@M@@ *m, const @@KC@@ *k) {
    if (m->dmode & 1) return vu_mdfind_@@M@@(m, (int64_t)*k);
    return vu_mfindx_@@M@@(m, k);
}
/* The place of k's value, or NULL (codegen's lookup, for `if k in m:` and the like) */
static inline VU_MAI @@VC@@ *vu_mfindv_@@M@@(const @@M@@ *m, const @@KC@@ *k) {
    if (m->dmode & 1) {
        uint64_t o = (uint64_t)(int64_t)*k - (uint64_t)m->dbase;
        if (o < (uint64_t)m->nidx && vu_mdhas_@@M@@(m, o)) {
            @@VC@@ *vp = vu_mdv_@@M@@(m, o);
            if (!vp) __builtin_unreachable();   /* (so that the caller's test for NULL is of the misses only) */
            return vp;
        }
        return __builtin_expect(m->far, 0) ? vu_mfarv_@@M@@(m, (int64_t)*k) : NULL;
    }
    int64_t e = vu_mfindx_@@M@@(m, k);
    return e < 0 ? NULL : @@DR@@&m->ents[e].val;
}
/* Starts fetching what a lookup of k will read first, so that a loop looking up a list's keys one
   after another (codegen's each_prefetch, c4_stmt.vu) has several cache misses in flight instead of
   one: the control bytes and the first bucket of its probe, or a dense map's bucket and bit word.
   Only a hint: it reads nothing but m's header, and a prefetch never faults. The loop calls it only
   when vu_mpf_big said, before it started, that m's buckets take at least VU_PF_BYTES: a smaller
   table is mostly in cache, where the extra hash costs time (bench/interleave/NOTES.md). */
#ifndef VU_PF_BYTES
#define VU_PF_BYTES vu_tune(VU_T_PF)
#endif
static inline bool vu_mpf_big_@@M@@(const @@M@@ *m) { return VU_PF_ON && (uint64_t)m->nidx * sizeof(ME_@@M@@) >= (uint64_t)VU_PF_BYTES; }
/* (ks[j] when j < n: the key ahead. Every field a lookup reads is read first, unconditionally: the
   prefetching copy reaches m through a pointer the C compiler can't see through (each_as_range), so
   it can read a field once before the loop only if every pass reads it) */
static inline void vu_mpf_@@M@@(const @@M@@ *m, const @@KC@@ *ks, int64_t j, int64_t n) {
    uint8_t dm = m->dmode;
    bool sip = m->sip;
    int64_t nidx = m->nidx, dbase = m->dbase;
    const uint8_t *ctrl = m->ctrl;
    @@VS@@ const *dval = vu_mvals_@@M@@(m);
    const uint64_t *bits = m->bits;
    const ME_@@M@@ *ents = m->ents;
    if (j >= n) return;
    @@KC@@ k = ks[j];
    if (dm & 1) {
        uint64_t o = (uint64_t)(int64_t)k - (uint64_t)dbase;
        if (o < (uint64_t)nidx) { __builtin_prefetch(&bits[2 * (o >> 6)]); __builtin_prefetch(dval + o); }
        return;
    }
    if (!nidx) return;
    uint64_t h = sip ? vu_hash_int((int64_t)k) : vu_hash_int_fast((int64_t)k, nidx);
    uint64_t pos = h & (uint64_t)(nidx - 1);
    __builtin_prefetch(ctrl + pos);
    __builtin_prefetch(&ents[pos]);
}
/* (the same with each key an Int field of a struct: element j's at base + j * stride + off; the list's
   data read only when j < n, so an empty list's NULL is never offset) */
static inline void vu_mpff_@@M@@(const @@M@@ *m, const void *base, size_t stride, size_t off, int64_t j, int64_t n) {
    uint8_t dm = m->dmode;
    bool sip = m->sip;
    int64_t nidx = m->nidx, dbase = m->dbase;
    const uint8_t *ctrl = m->ctrl;
    @@VS@@ const *dval = vu_mvals_@@M@@(m);
    const uint64_t *bits = m->bits;
    const ME_@@M@@ *ents = m->ents;
    if (j >= n) return;
    @@KC@@ k;
    memcpy(&k, (const char *)base + (size_t)j * stride + off, sizeof k);
    if (dm & 1) {
        uint64_t o = (uint64_t)(int64_t)k - (uint64_t)dbase;
        if (o < (uint64_t)nidx) { __builtin_prefetch(&bits[2 * (o >> 6)]); __builtin_prefetch(dval + o); }
        return;
    }
    if (!nidx) return;
    uint64_t h = sip ? vu_hash_int((int64_t)k) : vu_hash_int_fast((int64_t)k, nidx);
    uint64_t pos = h & (uint64_t)(nidx - 1);
    __builtin_prefetch(ctrl + pos);
    __builtin_prefetch(&ents[pos]);
}
/* (the same with the keys in an [Int] kept narrow, ks its elements at width w: vu_nl) */
static inline void vu_mpfn_@@M@@(const @@M@@ *m, const void *ks, unsigned w, int64_t j, int64_t n) {
    uint8_t dm = m->dmode;
    bool sip = m->sip;
    int64_t nidx = m->nidx, dbase = m->dbase;
    const uint8_t *ctrl = m->ctrl;
    @@VS@@ const *dval = vu_mvals_@@M@@(m);
    const uint64_t *bits = m->bits;
    const ME_@@M@@ *ents = m->ents;
    if (j >= n) return;
    @@KC@@ k = (@@KC@@)vu_nat(ks, w, j);
    if (dm & 1) {
        uint64_t o = (uint64_t)(int64_t)k - (uint64_t)dbase;
        if (o < (uint64_t)nidx) { __builtin_prefetch(&bits[2 * (o >> 6)]); __builtin_prefetch(dval + o); }
        return;
    }
    if (!nidx) return;
    uint64_t h = sip ? vu_hash_int((int64_t)k) : vu_hash_int_fast((int64_t)k, nidx);
    uint64_t pos = h & (uint64_t)(nidx - 1);
    __builtin_prefetch(ctrl + pos);
    __builtin_prefetch(&ents[pos]);
}
/* Inserts fetched ahead (codegen's ins_prefetch, c4_stmt.vu): a loop that inserts or updates keys
   it computes from its counter, the elements of a list or variables it steps runs a copy of the key's
   computation 16 passes ahead, and starts fetching where that key's insert will write. The map grows
   as the loop runs, so the copy that does so is chosen before the loop when the map is big or the
   loop's passes could make it big (vu_mpf_grow: a table of twice as many buckets as keys at least
   VU_IPF_BYTES, 8 MB on M1, vu_tune), and each call looks at the table's size again (vu_mpfw). Only hints: the inserts are
   the plain loop's, in its order, so a table rebuilt between the fetch and the insert, or a key
   repeated within 16 passes, change nothing but which fetches were useful. */
#ifndef VU_IPF_PASS
#ifdef VU_IPF_BYTES
#define VU_IPF_PASS VU_IPF_BYTES
#else
#define VU_IPF_BYTES vu_tune(VU_T_IPF)
#define VU_IPF_PASS vu_tuned(VU_T_IPF)
#endif
#endif
static inline bool vu_mpf_grow_@@M@@(const @@M@@ *m, int64_t trips) {
    uint64_t t = trips > 0 ? (uint64_t)trips : 0;
    /* (through a variable: where vu_tune's IPF is a constant 0, gcc -Wextra warns that x >= 0 always holds) */
    const uint64_t lim = (uint64_t)VU_IPF_BYTES;
    return (uint64_t)m->nidx * sizeof(ME_@@M@@) >= lim || (uint64_t)m->live + t >= lim / (2 * sizeof(ME_@@M@@));
}
/* (whether to fetch for m now, tested first on every pass, so that a map that stays small pays one
   comparison a pass: a hashed table of at least lim, VU_IPF_PASS read once before the loop (vu_mpf_grow
   has called vu_tune). Not the dense layouts: an insert there is
   one miss at an address the key gives, which the core already overlaps with the next passes'; fetching
   ahead made a loop of 10M random inserts into 1M dense keys 0.063 s to 0.050 from a list, but 0.040 to
   0.048 from a stepped variable, bench/interleave/ins_small.vu) */
static inline bool vu_mpf_on_@@M@@(const @@M@@ *m, uint64_t lim) { return !(m->dmode & 1) && (uint64_t)m->nidx * sizeof(ME_@@M@@) >= lim; }
/* (m hashed, vu_mpf_on) */
static inline uint64_t vu_mpfw_@@M@@(const @@M@@ *m, int64_t k) {
    int64_t nidx = m->nidx;
    uint64_t h = m->sip ? vu_hash_int(k) : vu_hash_int_fast(k, nidx);
    uint64_t pos = h & (uint64_t)(nidx - 1);
    __builtin_prefetch(m->ctrl + pos, 1);
    __builtin_prefetch(&m->ents[pos], 1);
    return pos;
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
/* (hashed: whether at least half of the map's keys, by a sample of up to 32 of them, are within r of
   one of them, *c then) */
static bool vu_mdnear_@@M@@(const @@M@@ *m, uint64_t r, int64_t *c) {
    int64_t s[32], j = m->nents, step = j < 32 ? 1 : (j + 31) / 32;
    int n = 0;
    for (int64_t ix = 0; ix < j; ix += step) if (!(m->ctrl[m->ord[ix]] & 0x80)) s[n++] = (int64_t)m->ents[m->ord[ix]].key;
    if (n < 16) return false;
    for (int t = 1; t < 8; t += 2) {   /* (four of them tried: a cluster of half the keys is missed once in 16) */
        int64_t x = s[t * n / 8];
        int near = 0;
        for (int i = 0; i < n; i++) near += (s[i] < x ? (uint64_t)x - (uint64_t)s[i] : (uint64_t)s[i] - (uint64_t)x) <= r;
        if (2 * near > n) { *c = x; return true; }
    }
    return false;
}
/* (hashed, dmode 0, after its table was rebuilt: the keys can't be dense before there are a
   vu_dsp-th as many as their range, and 16 of them spread over the order list give a range no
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
        if ((uint64_t)hi - (uint64_t)lo < vu_dsp_@@M@@() * (uint64_t)(j + 1))
            for (int64_t ix = 0; ix < j; ix++) {
                int64_t x = (int64_t)m->ents[m->ord[ix]].key;
                lo = x < lo ? x : lo; hi = x > hi ? x : hi;
            }
        d = (uint64_t)hi - (uint64_t)lo;
    }
    uint64_t w = d / vu_dsp_@@M@@() + 1;
    m->dnext = w > VU_DMIN ? (int64_t)w : VU_DMIN;
    /* (too wide a range for twice the keys: dense with far keys, if most are close together, from the next one) */
    int64_t c;
    if (sizeof(@@KC@@) >= 4 && j >= 28 && w > 2 * (uint64_t)j && vu_mdnear_@@M@@(m, vu_dsp_@@M@@() * (uint64_t)j / 2, &c)) m->dnext = j + 1;
    vu_mgrow_@@M@@(m);
}
/* A table of n buckets (a power of 2, at least 8) for the live entries, in their order */
VU_ONCE void vu_mrehash_@@M@@(@@M@@ *m, int64_t n, bool unused);
#ifndef VU_PART
VU_ONCE void vu_mrehash_@@M@@(@@M@@ *m, int64_t n, bool unused) {
    if (n > ((int64_t)1 << 31)) vu_oom();
    ME_@@M@@ *bk;
    uint8_t *ctrl = vu_mtalloc_@@M@@(n, &bk);
    int64_t oc = m->cap;
    ME_@@M@@ *old = m->ents;
    uint8_t *octrl = m->ctrl;
    /* (the order list is rebuilt in place: entry ix is read before it's written, and j <= ix) */
    if (!m->ord) { m->ord = (uint32_t *)vu_lalloc(4 * sizeof(uint32_t)); m->cap = 4; }
    uint32_t *oord = m->ord, *ord = oord;
    int64_t on = m->nidx, ne = m->nents;
    m->ents = bk; m->ctrl = ctrl; m->nidx = n;
    int64_t j = 0;
    /* Bucket order, not insertion order: the old table is read straight through, and since a bucket
       is the top bits of the hash's product (vu_hash_int_fast), each lands in the new table near
       twice its old place, so the new one is written nearly in order too. Read in insertion order,
       both tables were read at random: a 16M-key map's inserts took 2.2 times Rust's, 60% of it here
       (bench/interleave/NOTES.md). Then the order list is the old one with each bucket replaced by
       its new one, kept in rm (rm[b] for old bucket b, 4 bytes each) over the start of the old
       table's buckets: entry b's are bytes 4b to 4b + 3, inside an entry at or before b, which has
       been read by then (b goes up, and entries are at least 4 bytes). A quarter of the old table or
       less, so the order list's reads, one a key at random, mostly hit the cache: with the new bucket
       in each old entry, 16M inserts spent 0.135 s on them, now 0.06 (bench/interleave/NOTES.md).
       (Entries under 4 bytes, Byte or Bool keys with small values, are in small tables: those go in
       insertion order.) */
    if (sizeof(ME_@@M@@) >= sizeof(uint32_t)) {
        const uint64_t mask = (uint64_t)n - 1;
        const bool sip = m->sip;
        uint8_t *rm = (uint8_t *)(void *)old;
        for (int64_t b0 = 0; b0 < on; b0 += 8)   /* (8 control bytes at a time: the full ones' high bit is clear) */
            for (uint64_t f = ~vu_mg_load(octrl + b0) & 0x8080808080808080ULL; f; f &= f - 1) {
                int64_t b = b0 + (int64_t)vu_mg_first(f);
                ME_@@M@@ en = old[b];
                uint64_t h = sip ? vu_hash_int((int64_t)en.key) : vu_hash_int_fast((int64_t)en.key, n);
                uint64_t pos = h & mask, stride = 0, e;
                while (!(e = vu_mg_empty(vu_mg_load(ctrl + pos)))) { stride += 8; pos = (pos + stride) & mask; }
                uint64_t i = (pos + vu_mg_first(e)) & mask;   /* (vu_mfree's bucket) */
                uint8_t tag = (uint8_t)(h >> 57);
                ctrl[i] = tag;
                if (i < 8) ctrl[(uint64_t)n + i] = tag;   /* (the mirror: vu_mset_ctrl's second store, the same byte for i >= 8) */
                bk[i] = en;
                uint32_t w = (uint32_t)i;
                memcpy(rm + 4 * (uint64_t)b, &w, sizeof w);
            }
        if (m->live == ne)   /* (no removed entries: every bucket in the order list holds a key) */
            for (int64_t ix = 0; ix < ne; ix++) {
                if (ix + 64 < ne) __builtin_prefetch(rm + 4 * (uint64_t)oord[ix + 64]);   /* (64 ahead: 0.07 s to 0.05 at 16M keys) */
                uint32_t w;
                memcpy(&w, rm + 4 * (uint64_t)oord[ix], sizeof w);
                ord[j++] = w;
            }
        else
            for (int64_t ix = 0; ix < ne; ix++) {
                if (ix + 64 < ne) { uint32_t b2 = oord[ix + 64]; __builtin_prefetch(&octrl[b2]); __builtin_prefetch(rm + 4 * (uint64_t)b2); }
                uint32_t b = oord[ix];
                if (octrl[b] & 0x80) continue;
                uint32_t w;
                memcpy(&w, rm + 4 * (uint64_t)b, sizeof w);
                ord[j++] = w;
            }
    } else {
        for (int64_t ix = 0; ix < ne; ix++) {
            uint32_t b = oord[ix];
            if (octrl[b] & 0x80) continue;
            ME_@@M@@ *en = &old[b];
            uint64_t h = vu_mhash_@@M@@(m, &en->key);
            int64_t gs;
            uint64_t i = vu_mfree_@@M@@(m, h, &gs);
            vu_mset_ctrl_@@M@@(m, i, (uint8_t)(h >> 57));
            bk[i] = *en;
            ord[j++] = (uint32_t)i;
        }
    }
    vu_lfree(octrl, vu_mtbytes_@@M@@(on));
    (void)oc;
    m->nents = j;
    m->grow = n - n / 8 - j;
    if (m->dmode == 0) vu_mdnext_@@M@@(m);
}
#endif
/* Room for one more key: a bigger table (or the same size, without its removed buckets) */
static void vu_mroom_@@M@@(@@M@@ *m, bool unused) {
    int64_t want = (m->live + 1) * 2, n = 8;
    while (n < want) n *= 2;
    vu_mrehash_@@M@@(m, n, unused);
}
/* (dense: the bytes of a bucket, a value) */
static inline size_t vu_mdbs_@@M@@(const @@M@@ *m) { (void)m; return sizeof(@@VS@@); }
/* (dense: frees the buckets, bits and idx) */
static void vu_mdfree_@@M@@(@@M@@ *m) {
    vu_lfree(m->ents, (size_t)m->nidx * vu_mdbs_@@M@@(m));
    if (m->far) { vu_mfr_@@M@@ *f = vu_mfr_of_@@M@@(m); vu_lfree(f, vu_mfr_sz_@@M@@(f->cap)); m->far = false; }
    vu_mbfree_@@M@@(m->bits, m->nidx);
    if (m->idx) vu_lfree(m->idx, (size_t)m->nidx * sizeof(uint32_t));
    m->ents = NULL; m->bits = NULL; m->idx = NULL;   /* (bits is ctrl's place) */
}
/* Values only to dense, for good: an order list, which is the buckets in order (each has at most one
   entry, so the second bit words are the first); the buckets stay as they are */
__attribute__((noinline)) VU_ONCE void vu_mvtoord_@@M@@(@@M@@ *m);
#ifndef VU_PART
__attribute__((noinline)) VU_ONCE void vu_mvtoord_@@M@@(@@M@@ *m) {
    vu_mvsync_@@M@@(m);
    int64_t n = m->nidx, c = m->live > 4 ? m->live : 4;
    uint32_t *ord = (uint32_t *)vu_lalloc((size_t)c * sizeof(uint32_t));
    int64_t j = 0;
    for (int64_t b = 0; b < m->nents; b++)
        if (vu_mdhas_@@M@@(m, (uint64_t)b)) ord[j++] = (uint32_t)b;
    for (int64_t w = 0; w < (n + 63) >> 6; w++) m->bits[2 * w + 1] = m->bits[2 * w];
    m->ord = ord; m->cap = c; m->nents = j; m->idx = NULL;
    m->dmode = 1;
}
#endif
/* Hashed to dense, for the keys in [dlo, dhi] (others become far ones): the order list keeps its buffer, without the removed
   entries; or values only, without it, when the keys increase along it and kv (the key about to be
   added) comes after them. */
__attribute__((noinline)) VU_ONCE void vu_mtodense_@@M@@(@@M@@ *m, int64_t kv);
#ifndef VU_PART
__attribute__((noinline)) VU_ONCE void vu_mtodense_@@M@@(@@M@@ *m, int64_t kv) {
    int64_t n = (int64_t)((uint64_t)m->dhi - (uint64_t)m->dlo) + 1;
    int64_t base = m->dlo;
    if (base >= 0 && base <= n / 4) { n += base; base = 0; }   /* (keys from near 0: from 0) */
    bool vo = true, any = false;
    int64_t last = INT64_MIN;
    for (int64_t ix = 0; ix < m->nents && vo; ix++) {
        uint32_t b = m->ord[ix];
        if (m->ctrl[b] & 0x80) continue;
        int64_t x = (int64_t)m->ents[b].key;
        vo = (!any || x > last) && (uint64_t)x - (uint64_t)base < (uint64_t)n;
        last = x;
        any = true;
    }
    if (vo && any && kv > last) {
        @@VS@@ *vals = (@@VS@@ *)vu_lalloc((size_t)n * sizeof(@@VS@@));
        uint64_t *vbits = vu_mbnew_@@M@@(n);
        memset(vbits, 0, vu_mdbits_@@M@@(n));
        int64_t top = 0;
        for (int64_t ix = 0; ix < m->nents; ix++) {
            uint32_t b = m->ord[ix];
            if (m->ctrl[b] & 0x80) continue;
            uint64_t o = (uint64_t)(int64_t)m->ents[b].key - (uint64_t)base;
            vals[o] = m->ents[b].val;
            vbits[2 * (o >> 6)] |= (uint64_t)1 << (o & 63);
            top = (int64_t)o + 1;
        }
        vu_lfree(m->ctrl, vu_mtbytes_@@M@@(m->nidx));
        vu_lfree(m->ord, (size_t)m->cap * sizeof(uint32_t));
        m->ents = (ME_@@M@@ *)(void *)vals; m->bits = vbits; m->idx = NULL; m->ord = NULL; m->cap = 0;   /* (bits is ctrl's place) */
        m->nidx = n; m->nents = top;
        m->dbase = base;
        m->dmode = 3;
            return;
    }
    @@VS@@ *bk = (@@VS@@ *)vu_lalloc((size_t)n * sizeof(@@VS@@));
    uint64_t *bits = vu_mbnew_@@M@@(n);
    memset(bits, 0, vu_mdbits_@@M@@(n));
    int64_t j = 0;
    uint8_t *ctrl = m->ctrl;
    m->bits = bits;   /* (ctrl's place) */
    for (int64_t ix = 0; ix < m->nents; ix++) {
        uint32_t b = m->ord[ix];
        if (ctrl[b] & 0x80) continue;
        uint64_t o = (uint64_t)(int64_t)m->ents[b].key - (uint64_t)base;
        if (o >= (uint64_t)n) {   /* (a far key) */
            int64_t i = vu_mfarnew_@@M@@(m, (int64_t)m->ents[b].key, j);
            vu_mfr_e_@@M@@(vu_mfr_of_@@M@@(m))[i].val = m->ents[b].val;
            m->ord[j++] = VU_FARB + (uint32_t)i;
            continue;
        }
        if ((int64_t)m->ents[b].key < m->dlo) m->dlo = (int64_t)m->ents[b].key;   /* (one between 0 and the keys asked for) */
        bk[o] = m->ents[b].val;
        bits[2 * (o >> 6)] |= (uint64_t)1 << (o & 63);
        bits[2 * (o >> 6) + 1] |= (uint64_t)1 << (o & 63);
        m->ord[j++] = (uint32_t)o;
    }
    vu_lfree(ctrl, vu_mtbytes_@@M@@(m->nidx));
    m->ents = (ME_@@M@@ *)(void *)bk; m->idx = NULL;
    m->nidx = n; m->nents = j;
    m->dbase = base;
    m->dmode = 1;
}
#endif
/* An empty map a loop is about to fill, made dense now when ins_prefetch's sample of the loop's keys
   (vu_pf_smp: their range lo..hi, n samples with dup repeats, over trips passes) says the map would turn
   dense anyway: its range under vu_dsp times the different keys the sample counts (no more than the
   passes). Without it the map is hashed until its keys fill a quarter of their range, then turned
   dense: bench/intent/groupsum over 2M dense keys spent 30 of its insert loop's 75 ms building the
   hashed table for its first 7% of rows. The keys counted are its peak, so that a key past the
   sample's range grows the buckets rather than turning the map hashed (vu_mdgrow). Only keys that
   don't all increase (down). */
/* A loop whose body is only `if row.key in m: ...` (sj_copy, c4_stmt.vu): when a sample of 1,024 of its
   keys says a quarter or more aren't in m, a filter of m's keys (8 bits a key, one hash), which the
   loop tests in batches without a branch, so a key it rules out (not in m: the if would be false)
   costs no lookup; else NULL. Keys read at base + i*stride + off. bench/intent/join with half the rows
   missing: see CHANGELOG. *fl is the filter's size in bits, as a power of 2. */
__attribute__((noinline)) VU_ONCE uint64_t *vu_msjf_@@M@@(const @@M@@ *m, const void *base, size_t stride, size_t off, int64_t n, int *fl);
#ifndef VU_PART
__attribute__((noinline)) VU_ONCE uint64_t *vu_msjf_@@M@@(const @@M@@ *m, const void *base, size_t stride, size_t off, int64_t n, int *fl) {
    if (m->live < 4096 || n < 4 * VU_PF_SAMPLE) return NULL;
    int64_t miss = 0;
    for (int64_t s = 0; s < VU_PF_SAMPLE; s++) {
        int64_t i = (int64_t)((uint64_t)s * (uint64_t)n / VU_PF_SAMPLE);
        int64_t k; memcpy(&k, (const char *)base + (size_t)i * stride + off, sizeof k);
        @@KC@@ kk = (@@KC@@)k;
        miss += vu_mfindv_@@M@@(m, &kk) == NULL;
    }
    if (miss * 4 < VU_PF_SAMPLE) return NULL;
    int l = 6;
    while (((int64_t)1 << l) < 8 * m->live) l++;
    uint64_t *f = (uint64_t *)calloc(((size_t)1 << l) / 64 + 1, 8);
    if (!f) vu_oom();
    for (int64_t ix = 0; ix < m->nents; ix++) {
        @@KC@@ k;
        if (!vu_mentkv_@@M@@(m, ix, &k)) continue;
        uint64_t h = VU_SJ_HASH((int64_t)k, l);
        f[h >> 6] |= (uint64_t)1 << (h & 63);
    }
    *fl = l;
    return f;
}
#endif
__attribute__((noinline)) VU_ONCE void vu_mdpre_@@M@@(@@M@@ *m, int64_t lo, int64_t hi, int64_t n, int64_t dup, int64_t trips, bool down);
#ifndef VU_PART
__attribute__((noinline)) VU_ONCE void vu_mdpre_@@M@@(@@M@@ *m, int64_t lo, int64_t hi, int64_t n, int64_t dup, int64_t trips, bool down) {
    /* (keys that only go up, as m[i] = ... does, make the map values-only once dense, which needs no
       order list: left to that, bench/lib/idmap took 25% more time and 12 MB more made dense here) */
    if (!down) return;
    if (m->dmode != 0 || m->nidx != 0 || m->live != 0 || m->nents != 0 || m->cap != 0 || lo > hi || trips <= 0) return;
    uint64_t est = dup ? (uint64_t)n * (uint64_t)n / (2 * (uint64_t)dup) : (uint64_t)trips;
    if (est > (uint64_t)trips) est = (uint64_t)trips;
    uint64_t d = (uint64_t)hi - (uint64_t)lo;
    if (d >= vu_dsp_@@M@@() * est || d >= ((uint64_t)1 << 30)) return;
    int64_t nb = (int64_t)d + 1, base = lo;
    if (base >= 0 && base <= nb / 4) { nb += base; base = 0; }   /* (keys from near 0: from 0) */
    int64_t c = (int64_t)(est < (uint64_t)nb ? est : (uint64_t)nb);
    if (c < 8) c = 8;
    m->ents = (ME_@@M@@ *)(void *)vu_lalloc((size_t)nb * sizeof(@@VS@@));
    m->bits = vu_mbnew_@@M@@(nb);
    memset(m->bits, 0, vu_mdbits_@@M@@(nb));
    m->ord = (uint32_t *)vu_lalloc((size_t)c * sizeof(uint32_t));
    m->cap = c;
    m->idx = NULL;
    m->nidx = nb; m->nents = 0;
    m->dbase = base; m->dlo = lo; m->dhi = hi; m->dpeak = (int64_t)est;
    m->dmode = 1;
}
#endif
/* Dense to hashed, for good: a table for the live entries, in their order (the order list keeps its
   buffer). */
__attribute__((noinline)) VU_ONCE void vu_mundense_@@M@@(@@M@@ *m);
#ifndef VU_PART
__attribute__((noinline)) VU_ONCE void vu_mundense_@@M@@(@@M@@ *m) {
    if (m->dmode == 3) vu_mvtoord_@@M@@(m);
    int64_t want = (m->live + 1) * 2, n = 8;
    while (n < want) n *= 2;
    ME_@@M@@ *bk;
    uint8_t *ctrl = vu_mtalloc_@@M@@(n, &bk);
    @@VS@@ *old = vu_mvals_@@M@@(m);
    int64_t on = m->nidx, obase = m->dbase;
    uint64_t *obits = m->bits;
    uint32_t *oidx = m->idx;
    vu_mfr_@@M@@ *f = m->far ? vu_mfr_of_@@M@@(m) : NULL;
    m->far = false;
    m->dmode = 2;
    m->dnext = INT64_MAX;   /* (after obits, dlo, dhi and dpeak are read: they share places) */
    m->ents = bk; m->ctrl = ctrl; m->nidx = n; m->idx = NULL;
    int64_t j = 0;
    for (int64_t ix = 0; ix < m->nents; ix++) {
        uint32_t b = m->ord[ix];
        const bool far = b >= VU_FARB;
        if (far ? vu_mfr_at_@@M@@(f)[b - VU_FARB] != (uint32_t)ix + 1
                : !((obits[2 * (b >> 6)] >> (b & 63)) & 1) || (oidx && oidx[b] != (uint32_t)ix + 1)) continue;
        @@KC@@ key = far ? vu_mfr_e_@@M@@(f)[b - VU_FARB].key : (@@KC@@)(int64_t)((uint64_t)obase + (uint64_t)b);
        uint64_t h = vu_mhash_@@M@@(m, &key);
        int64_t gs;
        uint64_t i = vu_mfree_@@M@@(m, h, &gs);
        vu_mset_ctrl_@@M@@(m, i, (uint8_t)(h >> 57));
        bk[i].key = key;
        bk[i].val = far ? vu_mfr_e_@@M@@(f)[b - VU_FARB].val : old[b];
        m->ord[j++] = (uint32_t)i;
    }
    vu_lfree(old, (size_t)on * sizeof(@@VS@@));
    vu_mbfree_@@M@@(obits, on);
    if (f) vu_lfree(f, vu_mfr_sz_@@M@@(f->cap));
    if (oidx) vu_lfree(oidx, (size_t)on * sizeof(uint32_t));
    m->nents = j;
    m->grow = n - n / 8 - j;
}
#endif
/* Dense: idx, from the order list (each bucket has one entry in it so far) */
__attribute__((noinline)) VU_ONCE void vu_mdidx_@@M@@(@@M@@ *m);
#ifndef VU_PART
__attribute__((noinline)) VU_ONCE void vu_mdidx_@@M@@(@@M@@ *m) {
    uint32_t *idx = (uint32_t *)vu_lalloc((size_t)m->nidx * sizeof(uint32_t));
    memset(idx, 0, (size_t)m->nidx * sizeof(uint32_t));
    for (int64_t ix = 0; ix < m->nents; ix++) {
        uint32_t b = m->ord[ix];
        if (b < VU_FARB && vu_mdhas_@@M@@(m, b)) idx[b] = (uint32_t)ix + 1;
    }
    m->idx = idx;
}
#endif
/* Dense: room in the order list for one more entry: without its removed entries when they are at
   least half of it, else twice as long */
__attribute__((noinline)) VU_ONCE void vu_mdord_@@M@@(@@M@@ *m);
#ifndef VU_PART
__attribute__((noinline)) VU_ONCE void vu_mdord_@@M@@(@@M@@ *m) {
    if (m->live * 2 <= m->nents) {
        int64_t j = 0;
        for (int64_t ix = 0; ix < m->nents; ix++) {
            if (!vu_mdlive_@@M@@(m, ix)) continue;
            uint32_t b = m->ord[ix];
            if (b >= VU_FARB) vu_mfr_at_@@M@@(vu_mfr_of_@@M@@(m))[b - VU_FARB] = (uint32_t)j + 1;
            else if (m->idx) m->idx[b] = (uint32_t)j + 1;
            m->ord[j++] = b;
        }
        m->nents = j;
        if (m->far) vu_mfrdrop_@@M@@(m);
        if (j < m->cap) return;
    }
    if (m->cap >= ((int64_t)1 << 31)) vu_oom();
    int64_t c = m->cap * 2;
    m->ord = (uint32_t *)vu_lgrow(m->ord, (size_t)m->cap * sizeof(uint32_t), (size_t)c * sizeof(uint32_t), (size_t)m->nents * sizeof(uint32_t));
    m->cap = c;
}
#endif
/* Dense: buckets for key kv, outside them (1); or 2 when that would make it too sparse, and kv is to be a
   far key; or 0, and the map is hashed now, when it has too many of those. The range grows by half again, upward from dbase or downward to a dbase that keeps
   the buckets' bits in the same place within their words (a values-only map leaves that layout
   first: a key below dbase comes before the ones it holds). */
__attribute__((noinline)) VU_ONCE int vu_mdgrow_@@M@@(@@M@@ *m, int64_t kv);
#ifndef VU_PART
__attribute__((noinline)) VU_ONCE int vu_mdgrow_@@M@@(@@M@@ *m, int64_t kv) {
    if (m->dmode == 3) vu_mvsync_@@M@@(m);
    int64_t lo = kv < m->dlo ? kv : m->dlo, hi = kv > m->dhi ? kv : m->dhi;
    uint64_t d = (uint64_t)hi - (uint64_t)lo, peak = (uint64_t)(m->dpeak > m->live + 1 ? m->dpeak : m->live + 1);
    const uint64_t lim = (uint64_t)1 << 31;
    if (m->far) peak -= (uint64_t)vu_mfr_of_@@M@@(m)->live;   /* (the near keys', for their buckets) */
    if (d >= vu_dsp_@@M@@() * peak || d >= lim) { if (vu_mfarok_@@M@@(m)) return 2; vu_mundense_@@M@@(m); return 0; }
    uint64_t slack = (d + 1) / 2, on = (uint64_t)m->nidx, bs = vu_mdbs_@@M@@(m);
    if (kv > m->dhi) {
        uint64_t n = (uint64_t)hi - (uint64_t)m->dbase + 1;   /* (dbase <= dlo) */
        uint64_t room = (uint64_t)INT64_MAX - (uint64_t)hi;
        n += slack < room ? slack : room;
        if (n > lim) n = lim;
        if (n < (uint64_t)hi - (uint64_t)m->dbase + 1) { vu_mundense_@@M@@(m); return 0; }
        m->ents = (ME_@@M@@ *)vu_lgrow(m->ents, on * bs, n * bs, on * bs);
        const size_t fw = sizeof(uint64_t);   /* (the word before them goes along) */
        m->bits = (uint64_t *)vu_lgrow(m->bits - 1, vu_mdbits_@@M@@((int64_t)on) + fw, vu_mdbits_@@M@@((int64_t)n) + fw, vu_mdbits_@@M@@((int64_t)on) + fw) + 1;
        memset((char *)m->bits + vu_mdbits_@@M@@((int64_t)on), 0, vu_mdbits_@@M@@((int64_t)n) - vu_mdbits_@@M@@((int64_t)on));
        if (m->idx) {
            m->idx = (uint32_t *)vu_lgrow(m->idx, on * sizeof(uint32_t), n * sizeof(uint32_t), on * sizeof(uint32_t));
            memset(m->idx + on, 0, (n - on) * sizeof(uint32_t));
        }
        m->nidx = (int64_t)n;
        if (m->far) vu_mfarin_@@M@@(m);
        return 1;
    }
    /* (downward: dbase moves down by a multiple of 64, at least to kv less the slack) */
    if (m->dmode == 3) vu_mvtoord_@@M@@(m);
    uint64_t room = lo >= 0 ? (uint64_t)lo : (uint64_t)lo - (uint64_t)INT64_MIN;   /* (keys >= 0: not below 0) */
    uint64_t want = (uint64_t)m->dbase - (uint64_t)lo + (slack < room ? slack : room);
    uint64_t delta = (want + 63) & ~(uint64_t)63;
    if (delta > (uint64_t)m->dbase - (uint64_t)INT64_MIN || on + delta > lim) { vu_mundense_@@M@@(m); return 0; }
    uint64_t n = on + delta;
    @@VS@@ *bk = (@@VS@@ *)vu_lalloc(n * sizeof(@@VS@@));
    memcpy(bk + delta, vu_mvals_@@M@@(m), on * sizeof(@@VS@@));
    uint64_t *bits = vu_mbnew_@@M@@((int64_t)n);
    memcpy(bits - 1, m->bits - 1, sizeof(uint64_t));   /* (the far keys' pointer) */
    memset(bits, 0, vu_mdbits_@@M@@((int64_t)n));
    memcpy(bits + 2 * (delta >> 6), m->bits, vu_mdbits_@@M@@((int64_t)on));
    if (m->idx) {
        uint32_t *idx = (uint32_t *)vu_lalloc(n * sizeof(uint32_t));
        memset(idx, 0, delta * sizeof(uint32_t));
        memcpy(idx + delta, m->idx, on * sizeof(uint32_t));
        vu_lfree(m->idx, on * sizeof(uint32_t));
        m->idx = idx;
    }
    vu_lfree(m->ents, on * sizeof(@@VS@@));
    vu_mbfree_@@M@@(m->bits, (int64_t)on);
    m->ents = (ME_@@M@@ *)(void *)bk; m->bits = bits;
    for (int64_t ix = 0; ix < m->nents; ix++) if (m->ord[ix] < VU_FARB) m->ord[ix] += (uint32_t)delta;
    m->dbase = (int64_t)((uint64_t)m->dbase - delta);
    m->nidx = (int64_t)n;
    if (m->far) vu_mfarin_@@M@@(m);
    return 1;
}
#endif
/* Values only: whether no bucket after o holds a key (so a key in o keeps the order); a run of more
   than 1024 buckets isn't read, and counts as holding one */
static bool vu_mvafter_@@M@@(const @@M@@ *m, uint64_t o) {
    uint64_t end = (uint64_t)m->nents, b = o + 1;
    if (b >= end) return true;
    if (end - b > 1024) return false;
    while (b < end) {
        uint64_t w = m->bits[2 * (b >> 6)] >> (b & 63), span = 64 - (b & 63);
        if (end - b < span) { span = end - b; w &= ((uint64_t)1 << span) - 1; }
        if (w) return false;
        b += span;
    }
    return true;
}
/* Dense (either layout): a new entry for k (not in the map); returns its bucket, or -1 if the map is
   hashed now. A values-only map stays so if k comes after its keys. */
__attribute__((noinline)) VU_ONCE int64_t vu_mdadd_@@M@@(@@M@@ *m, @@KC@@ *k);
#ifndef VU_PART
__attribute__((noinline)) VU_ONCE int64_t vu_mdadd_@@M@@(@@M@@ *m, @@KC@@ *k) {
    int64_t kv = (int64_t)*k;
    uint64_t o = (uint64_t)kv - (uint64_t)m->dbase;
    if (o >= (uint64_t)m->nidx) {
        int g = vu_mdgrow_@@M@@(m, kv);
        if (!g) return -1;
        if (g == 2) {
            if (m->dmode == 3) vu_mvtoord_@@M@@(m);
            if (m->nents == m->cap) vu_mdord_@@M@@(m);
            int64_t i = vu_mfarnew_@@M@@(m, kv, m->nents);
            m->ord[m->nents++] = VU_FARB + (uint32_t)i;
            if (++m->live > m->dpeak) m->dpeak = m->live;
            return (int64_t)VU_FARB + i;
        }
        o = (uint64_t)kv - (uint64_t)m->dbase;
    }
    if (m->dmode == 3) {
        if (vu_mvafter_@@M@@(m, o)) {
            vu_mvsync_@@M@@(m);   /* (before nents may come down to o + 1) */
            m->bits[2 * (o >> 6)] |= (uint64_t)1 << (o & 63);
            m->nents = (int64_t)o + 1;
            m->live++;
            if (m->live > m->dpeak) m->dpeak = m->live;
            if (kv < m->dlo) m->dlo = kv;
            if (kv > m->dhi) m->dhi = kv;
            return (int64_t)o;
        }
        vu_mvtoord_@@M@@(m);   /* (k comes before a key it holds) */
    }
    if (m->nents == m->cap) vu_mdord_@@M@@(m);
    uint64_t w = 2 * (o >> 6), bit = (uint64_t)1 << (o & 63);
    if ((m->bits[w + 1] & bit) && !m->idx) {   /* (a key put back: its bucket gets a second entry) */
        /* (idx takes 4 bytes a bucket, more than a small value's: a map with more buckets than the
           rule allowed when they held keys (4 times the most keys, and half again) turns hashed) */
        if ((uint64_t)m->nidx > 6 * ((uint64_t)m->dpeak + 1)) { vu_mundense_@@M@@(m); return -1; }
        vu_mdidx_@@M@@(m);
    }
    m->bits[w] |= bit;
    m->bits[w + 1] |= bit;
    if (m->idx) m->idx[o] = (uint32_t)m->nents + 1;
    m->ord[m->nents++] = (uint32_t)o;
    m->live++;
    if (m->live > m->dpeak) m->dpeak = m->live;
    if (kv < m->dlo) m->dlo = kv;
    if (kv > m->dhi) m->dhi = kv;
    return (int64_t)o;
}
#endif
/* Hashed (dmode 0), with dnext keys after k: dense from now if its keys and k are dense enough, else
   when to look again (at a quarter of their range, and not before a quarter more keys) */
__attribute__((noinline)) VU_ONCE void vu_mdcheck_@@M@@(@@M@@ *m, int64_t kv);
#ifndef VU_PART
__attribute__((noinline)) VU_ONCE void vu_mdcheck_@@M@@(@@M@@ *m, int64_t kv) {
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
    if (d < vu_dsp_@@M@@() * n && d < ((uint64_t)1 << 30)) {   /* (bucket numbers fit ord's 32 bits) */
        m->dlo = lo; m->dhi = hi; m->dpeak = m->live;
        vu_mtodense_@@M@@(m, kv);
        return;
    }
    /* (most keys close together and the others far: dense for those within r of one of them, r halved until they are dense) */
    int64_t c;
    uint64_t r = vu_dsp_@@M@@() * n / 2;
    if (sizeof(@@KC@@) >= 4 && n > 28 && vu_mdnear_@@M@@(m, r, &c))
        for (int t = 0; t < 3; t++, r /= 2) {
            uint64_t near = 0;
            lo = hi = c;
            for (int64_t ix = 0; ix < m->nents; ix++) {
                uint32_t b = m->ord[ix];
                if (m->ctrl[b] & 0x80) continue;
                int64_t x = (int64_t)m->ents[b].key;
                if ((x < c ? (uint64_t)c - (uint64_t)x : (uint64_t)x - (uint64_t)c) > r) continue;
                near++;
                lo = x < lo ? x : lo;
                hi = x > hi ? x : hi;
            }
            if (2 * near < n) break;
            if ((uint64_t)hi - (uint64_t)lo < vu_dsp_@@M@@() * near && (uint64_t)hi - (uint64_t)lo < ((uint64_t)1 << 30)) {
                m->dlo = lo; m->dhi = hi; m->dpeak = m->live;
                vu_mtodense_@@M@@(m, kv);
                return;
            }
        }
    uint64_t w = d / vu_dsp_@@M@@() + 1, g = n + n / 4 + 1;
    m->dnext = (int64_t)(w > g ? w : g);
    vu_mgrow_@@M@@(m);
}
#endif
/* Reserve an empty bucket found by the ordinary probe. Callers have
   checked capacity in both the hash table and the insertion order. */
static inline void vu_mplace_@@M@@(@@M@@ *m, const @@KC@@ *k, uint64_t h, uint64_t i) {
    vu_mset_ctrl_@@M@@(m, i, (uint8_t)(h >> 57));
    m->grow--;
    ME_@@M@@ *en = &m->ents[i];
    en->key = *k;
    m->ord[m->nents++] = (uint32_t)i;
    m->live++;
}
/* A new entry for k in a hashed map (k not in it, hash h when the map has a table), its key copied or
   (take) taken; returns its bucket (its index in the small array). The map may become dense first
   (dnext is INT64_MAX in the other layouts). */
static int64_t vu_madd_@@M@@(@@M@@ *m, @@KC@@ *k, uint64_t h, uint64_t at, bool take) {
    if (!m->nidx) { vu_mroom_@@M@@(m, false); h = vu_mhash_@@M@@(m, k); at = UINT64_MAX; }   /* (the first key: a table of 8) */
    else if (m->grow <= 0) {
        if (m->dmode == 0 && m->live + 1 >= m->dnext) {
            vu_mdcheck_@@M@@(m, (int64_t)*k);   /* (dense enough now?) */
            if (m->dmode & 1) {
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
    vu_mplace_@@M@@(m, k, h, i);
    if (gs > VU_IPROBE && !m->sip) {   /* (keys that collide: hash them all with vu_hash_int) */
        m->sip = true;
        vu_mrehash_@@M@@(m, m->nidx, false);
        return vu_mfindh_@@M@@(m, k, vu_mhash_@@M@@(m, k));
    }
    return (int64_t)i;
}
#if !@@BIG@@
/* vu_mput for a hashed map, and a dense one's slow cases (k outside its range, a bucket that had a key
   before, the order list full), which may make it hashed */
static void vu_mputx_@@M@@(@@M@@ *m, @@KC@@ *k, @@VC@@ v, bool take) {
    uint64_t h = 0;
    int64_t e;
    uint64_t at = UINT64_MAX;
    if (m->dmode & 1) {
        e = vu_mdfind_@@M@@(m, (int64_t)*k);
        if (e < 0 && (e = vu_mdadd_@@M@@(m, k)) >= 0) { *vu_mvp_@@M@@(m, e) = v; return; }
        if (e >= 0) { @@VC@@ *vp = vu_mvp_@@M@@(m, e); *vp = v; (void)take; return; }
        /* (hashed now) */
    }
    if (m->nidx) { h = vu_mhash_@@M@@(m, k); e = vu_mfindh_at_@@M@@(m, k, h, &at); }
    else e = -1;
    if (e >= 0) { ME_@@M@@ *en = &m->ents[e]; en->val = v; (void)take; return; }
    if (at != UINT64_MAX && m->grow > 0 && m->nents < m->cap) {
        /* (vu_madd's common case, a new key in a table with room, its control bytes stored last: 20
           fewer instructions an insert, bench/interleave/NOTES.md) */
        ME_@@M@@ *en = &m->ents[at];
        en->key = *k;
        en->val = v;
        m->ord[m->nents++] = (uint32_t)at;
        m->live++;
        m->grow--;
        vu_mset_ctrl_@@M@@(m, at, (uint8_t)(h >> 57));
        return;
    }
    e = vu_madd_@@M@@(m, k, h, at, take);
    *vu_mvp_@@M@@(m, e) = v;   /* (the map may be dense now) */
}
#endif
/* Dense: bucket o (in range, without a key) takes k if it never had one and the order list has room
   (the common case, inline); else false */
static inline bool vu_mdfresh_@@M@@(@@M@@ *m, uint64_t o, @@KC@@ *k) {
    uint64_t *bw = m->bits + 2 * (o >> 6), bit = (uint64_t)1 << (o & 63);
    if ((bw[1] & bit) || m->nents == m->cap) return false;
    int64_t kv = (int64_t)*k;
    bw[0] |= bit;
    bw[1] |= bit;
    if (m->idx) m->idx[o] = (uint32_t)m->nents + 1;
    m->ord[m->nents++] = (uint32_t)o;
    if (++m->live > m->dpeak) m->dpeak = m->live;
    if (kv < m->dlo) m->dlo = kv;
    if (kv > m->dhi) m->dhi = kv;
    return true;
}
/* Values only: bucket o (in range, without a key) takes k if it comes after every bucket that may
   hold one (the common case, inline); else false */
static inline bool vu_mvfresh_@@M@@(@@M@@ *m, uint64_t o, @@KC@@ *k) {
    if (o < (uint64_t)m->nents) return false;
    int64_t kv = (int64_t)*k;
    m->bits[2 * (o >> 6)] |= (uint64_t)1 << (o & 63);
    m->nents = (int64_t)o + 1;
    m->live++;   /* (dpeak and dhi: vu_mvsync) */
    if (kv < m->dlo) m->dlo = kv;
    return true;
}
#if @@BIG@@
/* (values kept outside: the place for k's value, its old value dropped, so that a value is copied once,
   into its block, and not from call to call on the way) */
static @@VC@@ *vu_mputat_@@M@@(@@M@@ *m, @@KC@@ *k, bool take) {
    uint64_t h = 0;
    int64_t e;
    uint64_t at = UINT64_MAX;
    if (m->dmode & 1) {
        uint64_t o = (uint64_t)(int64_t)*k - (uint64_t)m->dbase;
        e = vu_mdfind_@@M@@(m, (int64_t)*k);
        if (e < 0) {
            if (o < (uint64_t)m->nidx && (m->dmode == 1 ? vu_mdfresh_@@M@@(m, o, k) : vu_mvfresh_@@M@@(m, o, k))) return vu_mvnew_@@M@@(m, (int64_t)o);
            if ((e = vu_mdadd_@@M@@(m, k)) >= 0) return vu_mvnew_@@M@@(m, e);
        } else { @@VC@@ *vp = vu_mvp_@@M@@(m, e); (void)take; return vp; }
        /* (hashed now) */
    }
    if (m->nidx) { h = vu_mhash_@@M@@(m, k); e = vu_mfindh_at_@@M@@(m, k, h, &at); }
    else e = -1;
    if (e >= 0) { @@VC@@ *vp = vu_mvp_@@M@@(m, e); (void)take; return vp; }
    e = vu_madd_@@M@@(m, k, h, at, take);
    return vu_mvnew_@@M@@(m, e);   /* (the map may be dense now) */
}
/* (always inlined, here and in vu_mset: a big value is copied once, from the caller's variable to its block) */
static inline VU_MAI void vu_mput_@@M@@(@@M@@ *m, @@KC@@ *k, @@VC@@ v, bool take) { *vu_mputat_@@M@@(m, k, take) = v; }
#else
static inline void vu_mput_@@M@@(@@M@@ *m, @@KC@@ *k, @@VC@@ v, bool take) {
    if (m->dmode & 1) {
        uint64_t o = (uint64_t)(int64_t)*k - (uint64_t)m->dbase;
        if (o < (uint64_t)m->nidx) {
            @@VC@@ *vp = vu_mdv_@@M@@(m, o);
            if (vu_mdhas_@@M@@(m, o)) { *vp = v; (void)take; return; }
            if (m->dmode == 1 ? vu_mdfresh_@@M@@(m, o, k) : vu_mvfresh_@@M@@(m, o, k)) { *vp = v; return; }
        }
    }
    vu_mputx_@@M@@(m, k, v, take);
}
#endif
#if @@BIG@@
VU_MAI
#endif
static inline void vu_mset_@@M@@(@@M@@ *m, const @@KC@@ *k, @@VC@@ v, int line) { (void)line; vu_mput_@@M@@(m, (@@KC@@ *)k, v, false); }
/* Takes ownership of *k: the map keeps it, or frees it if the key was already there. */
static inline void vu_mtake_@@M@@(@@M@@ *m, @@KC@@ *k, @@VC@@ v, int line) { (void)line; vu_mput_@@M@@(m, k, v, true); }
static inline VU_MAI @@VC@@ *vu_mget_@@M@@(@@M@@ *m, const @@KC@@ *k, int line) {
    @@VC@@ *vp = vu_mfindv_@@M@@(m, k);
    if (!vp) vu_fail(line, "key not found in map");
    return vp;
}
static inline VU_MAI bool vu_mhas_@@M@@(const @@M@@ *m, const @@KC@@ *k) { return vu_mfind_@@M@@(m, k) >= 0; }
static inline bool vu_mremove_@@M@@(@@M@@ *m, const @@KC@@ *k) {
    int64_t e = vu_mfind_@@M@@(m, k);
    if (e < 0) return false;
    @@VC@@ *vp = vu_mvp_@@M@@(m, e);
    (void)vp;
#if @@BIG@@
    vu_lfree(vp, sizeof(@@VC@@));
#endif
    if (e >= (int64_t)VU_FARB && (m->dmode & 1)) vu_mfardel_@@M@@(m, e - (int64_t)VU_FARB);
    else if (m->dmode & 1) {
        m->bits[2 * ((uint64_t)e >> 6)] &= ~((uint64_t)1 << (e & 63));
        if (m->dmode == 3) {
            vu_mvsync_@@M@@(m);
            if (e + 1 == m->nents) m->nents = e;   /* (the last bucket: a key may take it again) */
        }
    }
    else vu_mset_ctrl_@@M@@(m, (uint64_t)e, 0xFE);
    m->live--;
    return true;
}
static inline VU_MAI @@VC@@ vu_mgetor_@@M@@(const @@M@@ *m, const @@KC@@ *k, @@VC@@ d) {
    if (m->dmode & 1) {   /* (vu_mfindv, the value read where it's found: one test fewer in a loop of these) */
        uint64_t o = (uint64_t)(int64_t)*k - (uint64_t)m->dbase;
        if (o < (uint64_t)m->nidx && vu_mdhas_@@M@@(m, o)) return *vu_mdv_@@M@@(m, o);
        @@VC@@ const *vp = __builtin_expect(m->far, 0) ? vu_mfarv_@@M@@(m, (int64_t)*k) : NULL;
        return vp ? *vp : d;
    }
    int64_t e = vu_mfindx_@@M@@(m, k);
    return e < 0 ? d : *@@DR@@&m->ents[e].val;
}
/* m[k] = m.get(k, d) + x and the like, with one lookup: the value's place, k added with d first when
   it's missing (its key copied, or taken: then freed if the key was already there). */
static @@VC@@ *vu_mslotx_@@M@@(@@M@@ *m, @@KC@@ *k, @@VC@@ d, bool take) {
    uint64_t h = 0;
    int64_t e;
    uint64_t at = UINT64_MAX;
    if (m->dmode & 1) {   /* (as in vu_mputx) */
        e = vu_mdfind_@@M@@(m, (int64_t)*k);
        if (e < 0 && (e = vu_mdadd_@@M@@(m, k)) >= 0) { @@VC@@ *vp = vu_mvnew_@@M@@(m, e); *vp = d; return vp; }
        if (e >= 0) { (void)take; return vu_mvp_@@M@@(m, e); }
    }
    if (m->nidx) { h = vu_mhash_@@M@@(m, k); e = vu_mfindh_at_@@M@@(m, k, h, &at); }
    else e = -1;
    if (e >= 0) { (void)take; return @@DR@@&m->ents[e].val; }
    e = vu_madd_@@M@@(m, k, h, at, take);
    @@VC@@ *vp = vu_mvnew_@@M@@(m, e);   /* (the map may be dense now) */
    *vp = d;
    return vp;
}
static inline @@VC@@ *vu_mslot_@@M@@(@@M@@ *m, @@KC@@ *k, @@VC@@ d, bool take) {
    if (m->dmode & 1) {
        uint64_t o = (uint64_t)(int64_t)*k - (uint64_t)m->dbase;
        if (o < (uint64_t)m->nidx) {
            @@VC@@ *vp = vu_mdv_@@M@@(m, o);
            if (vu_mdhas_@@M@@(m, o)) { (void)take; return vp; }
            if (m->dmode == 1 ? vu_mdfresh_@@M@@(m, o, k) : vu_mvfresh_@@M@@(m, o, k)) {
#if @@BIG@@
                vp = vu_mvnew_@@M@@(m, (int64_t)o);
#endif
                *vp = d; return vp; }
        }
    }
    return vu_mslotx_@@M@@(m, k, d, take);
}
#ifdef VU_FOLD_@@M@@
/* While a private group sum fits, use two bytes per bucket. Convert to
   ordinary values and presence bits before the map can escape, or before
   an update needs a wider sum or a different key range. ord is already
   in first-seen order. nidx is a power of two above 12288 here. */
static __attribute__((noinline)) void vu_mwiden_@@M@@(@@M@@ *m, vu_row_fold *s) {
    @@VC@@ *vals = (@@VC@@ *)vu_lalloc((size_t)m->nidx * sizeof(*vals));
    uint64_t *bits = vu_mbnew_@@M@@(m->nidx);
    for (int64_t j = 0; j < m->nidx; j += 64) {
        uint64_t mask = 0;
        for (int i = 0; i < 64; ++i) {
            int64_t v = s->small[j + i];
            vals[j + i] = (@@VC@@)(v - 32768);
            mask |= (uint64_t)(v != 0) << i;
        }
        bits[j >> 5] = bits[(j >> 5) + 1] = mask;
    }
    free(s->small);
    s->small = NULL;
    m->ents = (ME_@@M@@ *)(void *)vals;
    m->bits = bits;   /* (ctrl's place) */
    m->idx = NULL;
    m->dmode = 1;
    m->dbase = 0;   /* (dlo and dhi are vu_mplan's: they share places with grow and dnext) */
    m->dpeak = m->nents = m->live;
}
/* Migrate the sample only after every entry fits. A long probe or
   an unavailable scratch table leaves the sampled map untouched. */
static bool vu_mcompact_@@M@@(@@M@@ *m, vu_row_fold *s) {
    vu_sum_view *v = s->view;
    vu_key_batch *b = s->batch;
    int64_t n = 131072;
    while (n < 4194304 && n - n / 8 < s->trips) n *= 2;
    /* A very large, nearly unique stream will need a larger map anyway. */
    if (s->trips > n - n / 8 && m->live > 16384 - 32) return false;
    v->cells = vu_sum_cells(n);
    if (!v->cells) return false;
    v->cap = n;
    v->order = (uint32_t *)vu_lalloc((size_t)n * sizeof(uint32_t));
    int count = 0;
    for (int64_t i = 0; i < m->nents; ++i) {
        ME_@@M@@ *e = &m->ents[m->ord[i]];
        b->keys[count] = (int64_t)e->key;
        b->vals[count++] = (int64_t)e->val;
        if (count == 256 || i + 1 == m->nents) {
            if (vu_sum_add(v, b, count) != count) { vu_sum_release(v); return false; }
            count = 0;
        }
    }
    vu_lfree(m->ctrl, vu_mtbytes_@@M@@(m->nidx));
    vu_lfree(m->ord, (size_t)m->cap * sizeof(uint32_t));
    *m = (@@M@@){0};
    b->view = v;
    return true;
}
/* Once a fresh Int grouping map has seen thousands of mostly distinct
   keys, avoid repeated full-table rebuilds. The row count is only a hint.
   Cap the speculation, and keep all ordinary growth and collision checks. */
static __attribute__((noinline)) bool vu_mplan_@@M@@(@@M@@ *m, vu_row_fold *s) {
    int64_t trips = s->trips;
    if (m->dmode || m->sip || !m->nidx || m->nents != m->live) return false;
    int64_t lo = INT64_MAX, hi = INT64_MIN;
    bool small = sizeof(@@VC@@) == sizeof(int64_t);
    for (int64_t i = 0; i < m->nents; ++i) {
        ME_@@M@@ *e = &m->ents[m->ord[i]];
        int64_t k = (int64_t)e->key, v = (int64_t)e->val;
        if (v < -32767 || v > 32767) small = false;
        if (k < lo) lo = k;
        if (k > hi) hi = k;
    }
    /* A tight, roughly zero-based interval. Reserve through the next
       power of two. Late outliers follow the ordinary dense map policy. */
    if (lo >= 0 && hi < 2097152 && lo <= hi / 16 && hi / 2 < trips) {
        int64_t end = 1;
        while (end <= hi) end *= 2;
        m->dlo = 0;
        m->dhi = end - 1;
        m->dpeak = m->live;
        if (small && end >= 131072 && (s->small = calloc((size_t)end, sizeof(*s->small)))) {
            for (int64_t i = 0; i < m->nents; ++i) {
                ME_@@M@@ *e = &m->ents[m->ord[i]];
                m->ord[i] = (uint32_t)e->key;
                s->small[e->key] = (uint16_t)((int64_t)e->val + 32768);
            }
            vu_lfree(m->ctrl, vu_mtbytes_@@M@@(m->nidx));
            m->ctrl = NULL;
            m->ents = NULL;
            m->nidx = end;
        } else vu_mtodense_@@M@@(m, INT64_MIN);
        if (m->cap <= end) {
            m->ord = (uint32_t *)vu_lgrow(m->ord, (size_t)m->cap * sizeof(uint32_t),
                (size_t)(end + 1) * sizeof(uint32_t), (size_t)m->live * sizeof(uint32_t));
            m->cap = end + 1;
        }
        return true;
    } else {
        s->batch = calloc(1, sizeof(vu_key_batch));
        if (s->view && s->batch && small && lo >= -VU_SUM_BIAS && hi < VU_SUM_BIAS &&
            vu_mcompact_@@M@@(m, s)) return false;
        int64_t n = m->nidx;
        int64_t want = trips > 2097152 ? 2097152 : trips;
        while (n < want) n *= 2;
        if (n > m->nidx) vu_mrehash_@@M@@(m, n, false);
    }
    return false;
}

static __attribute__((noinline)) void vu_mdrain_@@M@@(@@M@@ *m, vu_key_batch *b) {
    int i = 0;
    if (b->view) {
        vu_sum_view *v = b->view;
        i = vu_sum_add(v, b, b->used);
        if (i == b->used) { b->used = 0; return; }
        /* An outlier, a long probe or a full table. Reinsert existing
           sums once, in order, and resume at the unconsumed row. */
        vu_mrehash_@@M@@(m, v->cap, false);
        for (int64_t j = 0; j < v->live; ++j) {
            int64_t key, val;
            vu_sum_read(v, j, &key, &val);
            *vu_mslot_@@M@@(m, &key, 0, false) = (@@VC@@)val;
        }
        vu_sum_release(v);
        b->view = NULL;
    }
    for (; i < b->used; ++i) {
        if (i + 16 < b->used && !(m->dmode & 1)) {
            /* The first probe covers eight buckets and can wrap. */
            uint64_t pos = vu_mpfw_@@M@@(m, b->keys[i + 16]);
            __builtin_prefetch(&m->ents[(pos + 4) & (uint64_t)(m->nidx - 1)], 1);
        }
        /* Most batches have room. Use the probe's insertion point while
           it is valid. Long probes, growth and layout changes still go
           through the ordinary insertion path. A fresh sum is just v. */
        @@KC@@ *k = &b->keys[i];
        @@VC@@ *p;
        if (!(m->dmode & 1) && m->nidx) {
            uint64_t h = vu_mhash_@@M@@(m, k), at = UINT64_MAX;
            int64_t slot = vu_mfindh_at_@@M@@(m, k, h, &at);
            if (slot < 0) {
                if (at != UINT64_MAX && m->grow > 0 && m->nents < m->cap) {
                    vu_mplace_@@M@@(m, k, h, at);
                    p = &m->ents[at].val;
                } else {
                    slot = vu_madd_@@M@@(m, k, h, at, false);
                    p = vu_mvp_@@M@@(m, slot);
                }
                *p = sizeof(*p) == sizeof(int64_t) ? b->vals[i] : 1;
                continue;
            }
            p = &m->ents[slot].val;
        } else p = vu_mslot_@@M@@(m, k, 0, false);
        if (sizeof(*p) == sizeof(int64_t)) {
            int64_t v;
            if (__builtin_add_overflow((int64_t)*p, b->vals[i], &v)) b->overflow = true;
            *p = v;
        } else *p = true;
    }
    b->used = 0;
}
#endif

VU_ONCE void vu_dropall_@@M@@(@@M@@ *p);
#ifndef VU_PART
VU_ONCE void vu_dropall_@@M@@(@@M@@ *p) {
    if (p->dmode & 1)   /* (dense: each live key's value is in the bucket whose bit is set) */
        for (int64_t b = 0, e = p->dmode == 3 ? p->nents : p->nidx; b < e; b++) {
            @@VC@@ *vp = vu_mdhas_@@M@@(p, (uint64_t)b) ? @@DR@@&vu_mvals_@@M@@(p)[b] : NULL;
            if (vp) { (void)vp;
#if @@BIG@@
                vu_lfree(vp, sizeof(@@VC@@));
#endif
            }
        }
    else
        for (int64_t ix = 0; ix < p->nents; ix++) {
            ME_@@M@@ *en = vu_ment_@@M@@(p, ix);
            if (en) { (void)en;
#if @@BIG@@
                vu_lfree(en->val, sizeof(@@VC@@));
#endif
            }
        }
    if (p->far) {
        vu_mfr_@@M@@ *f = vu_mfr_of_@@M@@(p);
        for (int64_t i = 0; i < f->n; i++) {
            if (!vu_mfr_at_@@M@@(f)[i]) continue;
            ME_@@M@@ *en = &vu_mfr_e_@@M@@(f)[i];
            (void)en;
#if @@BIG@@
            vu_lfree(en->val, sizeof(@@VC@@));
#endif
        }
    }
    if (p->dmode & 1) vu_mdfree_@@M@@(p);
    else {
        vu_lfree(p->ctrl, vu_mtbytes_@@M@@(p->nidx));
    }
    vu_lfree(p->ord, (size_t)p->cap * sizeof(uint32_t));
}
#endif
VU_ONCE void vu_freemap_@@M@@(void *v, int64_t n);
#ifndef VU_PART
VU_ONCE void vu_freemap_@@M@@(void *v, int64_t n) { (void)n; vu_dropall_@@M@@((@@M@@ *)v); free(v); }
#endif
static void drop_@@M@@(@@M@@ *p) {
    if (!p->ents) return;
    if (__builtin_expect(vu_drop_depth < VU_MAX_DROP_DEPTH, 1)) { vu_drop_depth++; vu_dropall_@@M@@(p); vu_drop_depth--; }
    else {
        @@M@@ *c = (@@M@@ *)vu_malloc(sizeof *c);
        *c = *p;
        vu_defer(vu_freemap_@@M@@, c, 0);
    }
}

/* Twins of the lookups for the copy of a loop that fetches its lookups ahead (each_as_range renames
   its calls to these): the same code under other names, so the plain copy's calls stay the only
   calls of the originals, which the C compiler then inlines as it did before there was a second copy
   (with two callers it stopped inlining vu_mfindv: 20 more instructions a lookup in a small map's
   loop, bench/interleave/NOTES.md) */
static int64_t vu_mfindxp_@@M@@(const @@M@@ *m, const @@KC@@ *k) {
    if (!m->nidx) return -1;
    return vu_mfindh_@@M@@(m, k, vu_mhash_@@M@@(m, k));
}
static inline int64_t vu_mfindp_@@M@@(const @@M@@ *m, const @@KC@@ *k) {
    if (m->dmode & 1) return vu_mdfind_@@M@@(m, (int64_t)*k);
    return vu_mfindxp_@@M@@(m, k);
}
static inline @@VC@@ *vu_mfindvp_@@M@@(const @@M@@ *m, const @@KC@@ *k) {
    if (m->dmode & 1) {
        uint64_t o = (uint64_t)(int64_t)*k - (uint64_t)m->dbase;
        if (o < (uint64_t)m->nidx && vu_mdhas_@@M@@(m, o)) {
            @@VC@@ *vp = vu_mdv_@@M@@(m, o);
            if (!vp) __builtin_unreachable();   /* (so that the caller's test for NULL is of the misses only) */
            return vp;
        }
        return __builtin_expect(m->far, 0) ? vu_mfarv_@@M@@(m, (int64_t)*k) : NULL;
    }
    int64_t e = vu_mfindxp_@@M@@(m, k);
    return e < 0 ? NULL : @@DR@@&m->ents[e].val;
}
static inline @@VC@@ *vu_mgetp_@@M@@(@@M@@ *m, const @@KC@@ *k, int line) {
    @@VC@@ *vp = vu_mfindvp_@@M@@(m, k);
    if (!vp) vu_fail(line, "key not found in map");
    return vp;
}
static inline bool vu_mhasp_@@M@@(const @@M@@ *m, const @@KC@@ *k) { return vu_mfindp_@@M@@(m, k) >= 0; }
static inline @@VC@@ vu_mgetorp_@@M@@(const @@M@@ *m, const @@KC@@ *k, @@VC@@ d) {
    @@VC@@ const *vp = vu_mfindvp_@@M@@(m, k);
    return vp ? *vp : d;
}
/* Twins of the inserts, for the copy of a loop that fetches its inserts ahead (ins_prefetch renames
   its calls to these), for the same reason as the lookups' twins above: with a second caller, clang
   stopped inlining vu_mset into the loop (a call on every insert, in both copies) */
static int64_t vu_maddp_@@M@@(@@M@@ *m, @@KC@@ *k, uint64_t h, uint64_t at, bool take) {
    if (!m->nidx) { vu_mroom_@@M@@(m, false); h = vu_mhash_@@M@@(m, k); at = UINT64_MAX; }   /* (the first key: a table of 8) */
    else if (m->grow <= 0) {
        if (m->dmode == 0 && m->live + 1 >= m->dnext) {
            vu_mdcheck_@@M@@(m, (int64_t)*k);   /* (dense enough now?) */
            if (m->dmode & 1) {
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
    vu_mplace_@@M@@(m, k, h, i);
    if (gs > VU_IPROBE && !m->sip) {   /* (keys that collide: hash them all with vu_hash_int) */
        m->sip = true;
        vu_mrehash_@@M@@(m, m->nidx, false);
        return vu_mfindh_@@M@@(m, k, vu_mhash_@@M@@(m, k));
    }
    return (int64_t)i;
}
#if !@@BIG@@
static void vu_mputxp_@@M@@(@@M@@ *m, @@KC@@ *k, @@VC@@ v, bool take) {
    uint64_t h = 0;
    int64_t e;
    uint64_t at = UINT64_MAX;
    if (m->dmode & 1) {
        e = vu_mdfind_@@M@@(m, (int64_t)*k);
        if (e < 0 && (e = vu_mdadd_@@M@@(m, k)) >= 0) { *vu_mvp_@@M@@(m, e) = v; return; }
        if (e >= 0) { @@VC@@ *vp = vu_mvp_@@M@@(m, e); *vp = v; (void)take; return; }
        /* (hashed now) */
    }
    if (m->nidx) { h = vu_mhash_@@M@@(m, k); e = vu_mfindh_at_@@M@@(m, k, h, &at); }
    else e = -1;
    if (e >= 0) { ME_@@M@@ *en = &m->ents[e]; en->val = v; (void)take; return; }
    if (at != UINT64_MAX && m->grow > 0 && m->nents < m->cap) {
        /* (vu_madd's common case, a new key in a table with room, its control bytes stored last: 20
           fewer instructions an insert, bench/interleave/NOTES.md) */
        ME_@@M@@ *en = &m->ents[at];
        en->key = *k;
        en->val = v;
        m->ord[m->nents++] = (uint32_t)at;
        m->live++;
        m->grow--;
        vu_mset_ctrl_@@M@@(m, at, (uint8_t)(h >> 57));
        return;
    }
    e = vu_maddp_@@M@@(m, k, h, at, take);
    *vu_mvp_@@M@@(m, e) = v;   /* (the map may be dense now) */
}
#endif
#if @@BIG@@
static inline void vu_mputp_@@M@@(@@M@@ *m, @@KC@@ *k, @@VC@@ v, bool take) { *vu_mputat_@@M@@(m, k, take) = v; }
#else
static inline void vu_mputp_@@M@@(@@M@@ *m, @@KC@@ *k, @@VC@@ v, bool take) {
    if (m->dmode & 1) {
        uint64_t o = (uint64_t)(int64_t)*k - (uint64_t)m->dbase;
        if (o < (uint64_t)m->nidx) {
            @@VC@@ *vp = vu_mdv_@@M@@(m, o);
            if (vu_mdhas_@@M@@(m, o)) { *vp = v; (void)take; return; }
            if (m->dmode == 1 ? vu_mdfresh_@@M@@(m, o, k) : vu_mvfresh_@@M@@(m, o, k)) { *vp = v; return; }
        }
    }
    vu_mputxp_@@M@@(m, k, v, take);
}
#endif
static inline void vu_msetp_@@M@@(@@M@@ *m, const @@KC@@ *k, @@VC@@ v, int line) { (void)line; vu_mputp_@@M@@(m, (@@KC@@ *)k, v, false); }
static @@VC@@ *vu_mslotxp_@@M@@(@@M@@ *m, @@KC@@ *k, @@VC@@ d, bool take) {
    uint64_t h = 0;
    int64_t e;
    uint64_t at = UINT64_MAX;
    if (m->dmode & 1) {   /* (as in vu_mputx) */
        e = vu_mdfind_@@M@@(m, (int64_t)*k);
        if (e < 0 && (e = vu_mdadd_@@M@@(m, k)) >= 0) { @@VC@@ *vp = vu_mvnew_@@M@@(m, e); *vp = d; return vp; }
        if (e >= 0) { (void)take; return vu_mvp_@@M@@(m, e); }
    }
    if (m->nidx) { h = vu_mhash_@@M@@(m, k); e = vu_mfindh_at_@@M@@(m, k, h, &at); }
    else e = -1;
    if (e >= 0) { (void)take; return @@DR@@&m->ents[e].val; }
    e = vu_maddp_@@M@@(m, k, h, at, take);
    @@VC@@ *vp = vu_mvnew_@@M@@(m, e);   /* (the map may be dense now) */
    *vp = d;
    return vp;
}
static inline @@VC@@ *vu_mslotp_@@M@@(@@M@@ *m, @@KC@@ *k, @@VC@@ d, bool take) {
    if (m->dmode & 1) {
        uint64_t o = (uint64_t)(int64_t)*k - (uint64_t)m->dbase;
        if (o < (uint64_t)m->nidx) {
            @@VC@@ *vp = vu_mdv_@@M@@(m, o);
            if (vu_mdhas_@@M@@(m, o)) { (void)take; return vp; }
            if (m->dmode == 1 ? vu_mdfresh_@@M@@(m, o, k) : vu_mvfresh_@@M@@(m, o, k)) {
#if @@BIG@@
                vp = vu_mvnew_@@M@@(m, (int64_t)o);
#endif
                *vp = d; return vp; }
        }
    }
    return vu_mslotxp_@@M@@(m, k, d, take);
}
/* copy(src) into r, an empty map: src's table, order list and far keys as they are, in the layout it has;
   no key is hashed or inserted. The values are src's own, bit for bit (in blocks of their own when kept
   outside): vu_cp_ (c3b_calls.vu) then puts a copy of each in its place. A table much bigger than its
   keys need now (most of them removed) isn't copied: its keys are inserted one by one. */
static inline void *vu_mdup_@@M@@(const void *p, size_t n) { void *d = vu_lalloc(n); memcpy(d, p, n); return d; }
static void vu_mclone_@@M@@(@@M@@ *r, const @@M@@ *src) {
    if (src->live == 0) return;
    if ((uint64_t)src->nidx > 2 * vu_dsp_@@M@@() * (uint64_t)src->live + 64 || src->nents > 4 * src->live + 64) {
        for (int64_t i = 0; i < src->nents; i++) {
            @@KC@@ k;
            @@VC@@ const *vp = vu_mentkv_@@M@@(src, i, &k);
            if (vp) vu_mset_@@M@@(r, &k, *vp, 0);
        }
        return;
    }
    *r = *src;
    const size_t n = (size_t)src->nidx;
    if (src->cap) r->ord = (uint32_t *)vu_mdup_@@M@@(src->ord, (size_t)src->cap * sizeof(uint32_t));
    if (src->dmode & 1) {
        r->ents = (ME_@@M@@ *)vu_mdup_@@M@@(src->ents, n * sizeof(@@VS@@));
        r->bits = vu_mbnew_@@M@@(src->nidx);
        memcpy(r->bits, src->bits, vu_mdbits_@@M@@(src->nidx));
        if (src->idx) r->idx = (uint32_t *)vu_mdup_@@M@@(src->idx, n * sizeof(uint32_t));
        if (src->far) {
            const vu_mfr_@@M@@ *f = vu_mfr_of_@@M@@(src);
            *(vu_mfr_@@M@@ **)(void *)(r->bits - 1) = (vu_mfr_@@M@@ *)vu_mdup_@@M@@(f, vu_mfr_sz_@@M@@(f->cap));
        }
    } else {
        r->ctrl = (uint8_t *)vu_mdup_@@M@@(src->ctrl, vu_mtbytes_@@M@@(src->nidx));
        r->ents = (ME_@@M@@ *)(void *)(r->ctrl + vu_mtoff_@@M@@(src->nidx));
    }
#if @@BIG@@
    for (int64_t i = 0; i < r->nents; i++) {
        @@VS@@ *sp;
        if (r->dmode == 3) { if (!vu_mdhas_@@M@@(r, (uint64_t)i)) continue; sp = vu_mvals_@@M@@(r) + i; }
        else {
            uint32_t b = r->ord[i];
            if (r->dmode & 1) {
                if (!vu_mdlive_@@M@@(r, i)) continue;
                sp = b >= VU_FARB ? &vu_mfr_e_@@M@@(vu_mfr_of_@@M@@(r))[b - VU_FARB].val : vu_mvals_@@M@@(r) + b;
            } else { if (r->ctrl[b] & 0x80) continue; sp = &r->ents[b].val; }
        }
        @@VC@@ *np = (@@VC@@ *)vu_lalloc(sizeof(@@VC@@));
        *np = **sp;
        *sp = np;
    }
#endif
}