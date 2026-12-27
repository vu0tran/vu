/* Scans kept between calls (c4e_keep.vu): what a loop over the whole of a list in a struct's field found
   in each block of 64 elements, so that the next time it computes only the blocks stored into since.
   The struct's hidden word for the list is 0 or twice the elements its scans have read (even), until
   that has paid for a table, then the table's address plus 1. A table has a place for each scan of the list.
   For each: a bit a block for "stored into since", one for "something passes the test", and for a sum
   or a best value 8 bytes a block and 8 for each 64 blocks (up). So a scan that keeps values takes an
   eighth of a byte an element, and one that only skips 1/256.
   Blocks from nb on were never computed, or lie past a point the list was pushed to from.
   A scan that finds more than a quarter of its blocks marked gives its table back and stays off while
   scans read 64 times the length, twice that the next time, and so on: a list that changes all over
   costs one more pass in 64, then in 128. */
typedef struct {
    uint64_t *mark, *some, *upok;
    int64_t *val, *up;
    int64_t nb, cap, rest, seen, redo, key[3];
    uint64_t most;            /* no value kept is larger, sign aside */
    uint32_t epoch, good;
    uint8_t on, built, strikes;
} vu_kp_site;
/* live: some scan has blocks to mark. Not once every block is to be computed again anyway, so the stores
   of a list that changes all over test one word */
typedef struct { int64_t stores, len, n, live; vu_kp_site s[]; } vu_kp;
#define VU_KP(w) ((vu_kp *)(uintptr_t)((w) & ~(int64_t)1))
static inline int64_t vu_kp_add(int64_t a, int64_t b, bool *bad) { int64_t r; *bad |= __builtin_add_overflow(a, b, &r); return r; }
static inline int64_t vu_kp_sub(int64_t a, int64_t b, bool *bad) { int64_t r; *bad |= __builtin_sub_overflow(a, b, &r); return r; }
static inline int64_t vu_kp_mul(int64_t a, int64_t b, bool *bad) { int64_t r; *bad |= __builtin_mul_overflow(a, b, &r); return r; }
static void vu_kp_off(vu_kp_site *s) {
    free(s->mark); free(s->val);
    s->mark = s->some = s->upok = NULL; s->val = s->up = NULL;
    s->nb = s->cap = 0; s->on = 0; s->built = 0; s->epoch++;
}
static __attribute__((noinline)) void vu_kp_drop(int64_t w) {
    if (!(w & 1)) return;
    vu_kp *k = VU_KP(w);
    for (int i = 0; i < k->n; i++) vu_kp_off(&k->s[i]);
    free(k);
}
static __attribute__((noinline)) void vu_kp_all(int64_t w) {
    vu_kp *k = VU_KP(w);
    k->stores = 0; k->live = 0;
    for (int i = 0; i < k->n; i++) { k->s[i].nb = 0; k->s[i].most = 0; }
}
static __attribute__((noinline)) void vu_kp_from(int64_t w, int64_t len) {
    vu_kp *k = VU_KP(w);
    for (int i = 0; i < k->n; i++) if (k->s[i].nb > len >> 6) k->s[i].nb = len >> 6;
}
static inline void vu_kp_mark(vu_kp_site *s, int64_t b) {
    if (b >= s->nb) return;
    s->mark[b >> 6] |= (uint64_t)1 << (b & 63);
    if (s->up) s->upok[b >> 12] &= ~((uint64_t)1 << (b >> 6 & 63));
}
static __attribute__((noinline)) void vu_kp_at_(int64_t w, int64_t i) {
    vu_kp *k = VU_KP(w);
    /* (more stores than elements/16 since the last scan: it's as well to start over) */
    if (++k->stores > (k->len >> 4) + 1024) { vu_kp_all(w); return; }
    for (int j = 0; j < k->n; j++) vu_kp_mark(&k->s[j], i >> 6);
}
static inline void vu_kp_at(int64_t w, int64_t i) { if (VU_KP(w)->live) vu_kp_at_(w, i); }
static __attribute__((noinline)) void vu_kp_range(int64_t w, int64_t a, int64_t b) {
    vu_kp *k = VU_KP(w);
    if (a < 0) a = 0;
    if (a >= b) return;
    for (int j = 0; j < k->n; j++) {
        vu_kp_site *s = &k->s[j];
        for (int64_t x = a >> 6; x <= (b - 1) >> 6 && x < s->nb; x++) vu_kp_mark(s, x);
    }
}
#ifndef VU_ONE_THREAD
/* (only the first thread that scans enough keeps anything: a loop on several threads may read the same
   struct on all of them. The others go by nothing in the word, so they don't read it either; a store
   is made by whoever holds the struct alone) */
VU_G uintptr_t vu_kp_owner;
VU_G VU_TL char vu_kp_me;
static bool vu_kp_mine(void) {
    uintptr_t me = (uintptr_t)&vu_kp_me, o = __atomic_load_n(&vu_kp_owner, __ATOMIC_ACQUIRE);
    if (o == me) return true;
    return !o && __atomic_compare_exchange_n(&vu_kp_owner, &o, me, false, __ATOMIC_ACQ_REL, __ATOMIC_ACQUIRE);
}
#endif
static void vu_kp_room(vu_kp_site *s, int64_t nb, bool vals) {
    int64_t c = s->cap ? s->cap : 64;
    while (c < nb) c *= 2;
    int64_t w = (c >> 6) + 1, u = (c >> 12) + 1, ow = (s->cap >> 6) + 1, ou = (s->cap >> 12) + 1;
    uint64_t *m = (uint64_t *)calloc((size_t)(2 * w + u), 8);
    int64_t *v = vals ? (int64_t *)calloc((size_t)(c + w), 8) : NULL;
    if (!m || (vals && !v)) vu_oom();
    if (s->cap) {
        memcpy(m, s->mark, (size_t)ow * 8); memcpy(m + w, s->some, (size_t)ow * 8); memcpy(m + 2 * w, s->upok, (size_t)ou * 8);
        if (vals) { memcpy(v, s->val, (size_t)s->cap * 8); memcpy(v + c, s->up, (size_t)ow * 8); }
        free(s->mark); free(s->val);
    }
    s->mark = m; s->some = m + w; s->upok = m + 2 * w; s->val = v; s->up = vals ? v + c : NULL; s->cap = c;
}
/* Whether this is inside a loop on several threads. Its body gets the structs around it as copies of
   their words, dropped by no one: a table made there would be lost with the copy. (One made before is
   the struct's own, whichever copy points to it) */
#ifdef _OPENMP
extern int omp_in_parallel(void);
#endif
static inline bool vu_kp_inside(void) {
#if defined(vu_par_inside)
    if (vu_par_inside) return true;
#endif
#ifdef _OPENMP
    if (omp_in_parallel()) return true;
#endif
    return false;
}
static __attribute__((noinline)) bool vu_kp_begin(int64_t *word, int site, int sites, int vals, int64_t len, int64_t span, int64_t k0, int64_t k1, int64_t k2, uint32_t *epoch) {
#ifndef VU_ONE_THREAD
    if (!vu_kp_mine()) return false;
#endif
    if (!(*word & 1)) {
        if (vu_kp_inside()) return false;
        *word += 2 * span;
        if (*word < 2 * (4 * len + 8192)) return false;
        vu_kp *n = (vu_kp *)calloc(1, sizeof *n + (size_t)sites * sizeof(vu_kp_site));
        if (!n) vu_oom();
        n->n = sites;
        for (int i = 0; i < sites; i++) if (i != site) n->s[i].rest = 2 * len;
        *word = (int64_t)(uintptr_t)n | 1;
    }
    vu_kp *k = VU_KP(*word);
    vu_kp_site *s = &k->s[site];
    k->stores = 0; k->len = len;
    if (!s->on) {
        if ((s->rest -= span) > 0) return false;
        s->on = 1;
    } else if (s->built) {
        if (s->redo * 4 > s->seen) {
            s->rest = span > INT64_MAX >> 24 ? INT64_MAX : span * ((int64_t)64 << (s->strikes < 16 ? s->strikes : 16));
            s->strikes++; s->good = 0;
            vu_kp_off(s);
            k->live = 0;
            for (int i = 0; i < k->n; i++) k->live |= k->s[i].nb > 0;
            return false;
        }
        if (++s->good == 256) { s->strikes = 0; s->good = 0; }
    }
    if (s->on && s->cap) s->built = 1;
    if (s->key[0] != k0 || s->key[1] != k1 || s->key[2] != k2) { s->nb = 0; s->most = 0; s->epoch++; s->key[0] = k0; s->key[1] = k1; s->key[2] = k2; }
    int64_t nb = len >> 6;
    if (nb > s->cap) vu_kp_room(s, nb, vals);
    for (int64_t b = s->nb; b < nb; ) {
        if (!(b & 63) && b + 64 <= nb) { s->mark[b >> 6] = ~(uint64_t)0; b += 64; }
        else { s->mark[b >> 6] |= (uint64_t)1 << (b & 63); b++; }
    }
    if (vals && s->nb < nb) for (int64_t b = s->nb >> 6; b <= (nb - 1) >> 6; b++) s->upok[b >> 6] &= ~((uint64_t)1 << (b & 63));
    if (s->nb < nb) s->nb = nb;
    s->seen = span >> 6; s->redo = 0; k->live = 1;
    *epoch = s->epoch;
    return true;
}
/* The table a scan began with, or NULL: its body may have replaced the struct, or run the scan again
   with other values. The blocks left are then gone over as written. */
static inline vu_kp_site *vu_kp_now(int64_t w, int site, uint32_t epoch) {
    if (!(w & 1)) return NULL;
    vu_kp_site *s = &VU_KP(w)->s[site];
    return s->on && s->epoch == epoch ? s : NULL;
}
/* The first block from b on that may have something in it, or end */
static int64_t vu_kp_next(int64_t w, int site, uint32_t epoch, int64_t b, int64_t end) {
    vu_kp_site *s = vu_kp_now(w, site, epoch);
    if (!s) return b;
    while (b < end) {
        if (b >= s->nb) return b;
        uint64_t x = (s->mark[b >> 6] | s->some[b >> 6]) >> (b & 63);
        if (x) { b += __builtin_ctzll(x); return b < end ? b : end; }
        b = (b | 63) + 1;
    }
    return end;
}
static inline bool vu_kp_dirty(int64_t w, int site, uint32_t epoch, int64_t b) {
    vu_kp_site *s = vu_kp_now(w, site, epoch);
    return s && b < s->nb && (s->mark[b >> 6] >> (b & 63) & 1);
}
static inline void vu_kp_set(int64_t w, int site, int64_t b, bool some) {
    vu_kp_site *s = &VU_KP(w)->s[site];
    uint64_t m = (uint64_t)1 << (b & 63);
    s->mark[b >> 6] &= ~m;
    if (some) s->some[b >> 6] |= m; else s->some[b >> 6] &= ~m;
    s->redo++;
}
/* The first marked block from b on, or end */
static int64_t vu_kp_stale(int64_t w, int site, int64_t b, int64_t end) {
    vu_kp_site *s = &VU_KP(w)->s[site];
    while (b < end) {
        uint64_t x = s->mark[b >> 6] >> (b & 63);
        if (x) { b += __builtin_ctzll(x); return b < end ? b : end; }
        b = (b | 63) + 1;
    }
    return end;
}
static inline void vu_kp_put(int64_t w, int site, int64_t b, int64_t v, uint64_t most) {
    vu_kp_site *s = &VU_KP(w)->s[site];
    s->val[b] = v;
    if (most > s->most) s->most = most;
    s->mark[b >> 6] &= ~((uint64_t)1 << (b & 63));
    s->upok[b >> 12] &= ~((uint64_t)1 << (b >> 6 & 63));
    s->redo++;
}
/* Adds the sums of blocks b0..b1 and rest to *acc: false, and *acc as it was, unless the sum can't
   overflow in any order (n values, none larger than the largest seen) */
static bool vu_kp_sum(int64_t w, int site, int64_t b0, int64_t b1, int64_t n, uint64_t most, int64_t rest, int64_t *acc) {
    vu_kp_site *s = &VU_KP(w)->s[site];
    if (s->most > most) most = s->most;
    const int64_t lim = (int64_t)1 << 62;
    if (n > 0 && most > (uint64_t)(lim / n)) return false;
    if (*acc > lim || *acc < -lim) return false;
    int64_t t = rest;
    for (int64_t b = b0; b < b1; ) {
        if (!(b & 63) && b + 64 <= b1) {
            int64_t g = b >> 6;
            if (!(s->upok[g >> 6] >> (g & 63) & 1)) {
                int64_t u = 0;
                for (int64_t i = b; i < b + 64; i++) u += s->val[i];
                s->up[g] = u;
                s->upok[g >> 6] |= (uint64_t)1 << (g & 63);
            }
            t += s->up[g]; b += 64;
        } else t += s->val[b++];
    }
    *acc += t;
    return true;
}
/* The first block of b0..b1 with the greatest (or least) value */
static int64_t vu_kp_best(int64_t w, int site, int64_t b0, int64_t b1, bool more) {
    vu_kp_site *s = &VU_KP(w)->s[site];
    int64_t at = b0, v = s->val[b0];
    for (int64_t b = b0; b < b1; ) {
        if (!(b & 63) && b + 64 <= b1) {
            int64_t g = b >> 6;
            if (!(s->upok[g >> 6] >> (g & 63) & 1)) {
                int64_t u = s->val[b];
                for (int64_t i = b + 1; i < b + 64; i++) if (more ? s->val[i] > u : s->val[i] < u) u = s->val[i];
                s->up[g] = u;
                s->upok[g >> 6] |= (uint64_t)1 << (g & 63);
            }
            if (!(more ? s->up[g] > v : s->up[g] < v)) { b += 64; continue; }
            for (int64_t i = b; i < b + 64; i++) if (more ? s->val[i] > v : s->val[i] < v) { v = s->val[i]; at = i; }
            b += 64;
        } else { if (more ? s->val[b] > v : s->val[b] < v) { v = s->val[b]; at = b; } b++; }
    }
    return at;
}
