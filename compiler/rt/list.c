/* The buffer's allocator: the runtime's free lists, or the region on for this list type (vu_rgnl in the
   runtime; VU_RGNL_M is defined for a list type some region carves, see rgn_box in the compiler). Every
   allocation, free and growth of this type's buffers goes through these, so one made in a region is
   never handed to the free lists, nor one made outside it to the region. */
#if defined(VU_RGN) && defined(VU_RGNL_@@M@@)
#define vu_rl_@@M@@ (vu_tl.rl_@@M@@)
static inline void *vu_la_@@M@@(size_t b) { if (vu_rl_@@M@@.on) return vu_rgnl_alloc(&vu_rl_@@M@@, b); return vu_lalloc(b); }
static inline void *vu_lai_@@M@@(size_t b) { if (vu_rl_@@M@@.on) return vu_rgnl_alloc(&vu_rl_@@M@@, b); return vu_lalloc_in(b); }
static inline void vu_lf_@@M@@(void *p, size_t b) { if (vu_rl_@@M@@.on) vu_rgnl_free(&vu_rl_@@M@@, p, b); else vu_lfree(p, b); }
static inline void vu_lfi_@@M@@(void *p, size_t b) { if (vu_rl_@@M@@.on) vu_rgnl_free(&vu_rl_@@M@@, p, b); else vu_lfree_in(p, b); }
static inline void *vu_lg_@@M@@(void *p, size_t ob, size_t nb, size_t used) { if (vu_rl_@@M@@.on) return vu_rgnl_grow(&vu_rl_@@M@@, p, ob, nb, used); return vu_lgrow(p, ob, nb, used); }
/* (a deferred drop's buffer, VU_NEST: its size isn't known there, so in a region it stays until the drop) */
static inline void vu_lff_@@M@@(void *p) { if (!vu_rl_@@M@@.on) free(p); }
#define VU_PRESIZE_@@M@@(L, n) do { if (vu_rl_@@M@@.on) vu_reserve_@@M@@(&(L), (int64_t)(n), 0); else VU_PRESIZE(L, n); } while (0)
#define VU_RLON_@@M@@ (vu_rl_@@M@@.on)
#else
#define vu_la_@@M@@ vu_lalloc
#define vu_lai_@@M@@ vu_lalloc_in
#define vu_lf_@@M@@ vu_lfree
#define vu_lfi_@@M@@ vu_lfree_in
#define vu_lg_@@M@@ vu_lgrow
#define vu_lff_@@M@@ free
#define VU_PRESIZE_@@M@@ VU_PRESIZE
#define VU_RLON_@@M@@ 0
#endif
/* An index plus a nonnegative literal can only overflow upward.
   Its unsigned sum then has the high bit set. Recover the precise
   overflow or bounds error on the failing path. */
static inline @@E@@ *vu_at_add_@@M@@(@@L@@ *l, int64_t a, int64_t b, int add_line, int line) {
    uint64_t i = (uint64_t)a + (uint64_t)b;
    if (__builtin_expect(i >= (uint64_t)l->len, 0)) {
        int64_t index = vu_add(a, b, add_line);
        VU_OOB(index, l->len, line);
    }
    return &l->data[i];
}
static inline @@E@@ *vu_at_@@M@@(@@L@@ *l, int64_t i, int line) {
    /* one unsigned comparison: also catches i < 0, and measured faster than two signed ones (n-body 17%) */
    if (__builtin_expect((uint64_t)i >= (uint64_t)l->len, 0)) VU_OOB(i, l->len, line);
    return &l->data[i];
}
/* An index the compiler knows is never negative (nn_names). Checked unsigned all the same, like vu_at_:
   a signed i >= l->len (once chosen so the C compiler could drop it under `if i < xs.len`) is the
   shape Apple clang 21 miscompiles in a loop up to a bound known >= 0 whose body starts with a break
   (vu_len in the runtime; CHANGELOG "Round 14C"). Measured: no program slower for it. */
static inline @@E@@ *vu_atn_@@M@@(@@L@@ *l, int64_t i, int line) {
    if (__builtin_expect((uint64_t)i >= (uint64_t)l->len, 0)) VU_OOB(i, l->len, line);
    return &l->data[i];
}
/* A read in a tried loop (vu_vf_add in the runtime): out of range records a failure and reads a zero. */
/* (const after the element type: for a list of pointers, the pointers are what's const) */
static inline @@E@@ const *vu_vfat_@@M@@(const @@L@@ *l, int64_t i, uint64_t *f) {
    static @@E@@ const zero;
    int in = (uint64_t)i < (uint64_t)l->len;
    *f |= (uint64_t)!in;
    return in ? &l->data[i] : &zero;
}
/* xs[a..b] (let part = xs[a..b]): the elements in place, read-only and never freed; the list it's
   part of is frozen while the view lives. */
static inline @@L@@ vu_view_@@M@@(const @@L@@ *l, int64_t a, int64_t b, int line) {
    if (a < 0 || b < a || b > l->len)
        vu_fail(line, "slice %lld..%lld out of bounds for a list of length %lld", (long long)a, (long long)b, (long long)l->len);
    @@L@@ r = { .data = l->data ? l->data + a : NULL, .len = b - a, .cap = 0 };   /* (NULL + 0 is undefined) */
    return r;
}
/* var part = xs[a..b]: a copy (plain values only, checked by the compiler). */
static @@L@@ vu_sub_@@M@@(const @@L@@ *l, int64_t a, int64_t b, int line) {
    if (a < 0 || b < a || b > l->len)
        vu_fail(line, "slice %lld..%lld out of bounds for a list of length %lld", (long long)a, (long long)b, (long long)l->len);
    @@L@@ r = {0};
    if (b > a) {
        r.data = (@@E@@ *)vu_la_@@M@@((size_t)(b - a) * sizeof(@@E@@));
        memcpy(r.data, l->data + a, (size_t)(b - a) * sizeof(@@E@@));
        r.len = r.cap = b - a;
    }
    return r;
}
/* (left to the C compiler to inline or not: forced out of line, marked cold, or with the push's
   test marked unlikely, it measured 7% slower in nsieve and 8-13% in bench/mem recs, which makes
   many short lists; fasta is 17% better with it out of line, but still 21% better than before the
   push was inlined. Static in every part of a split build too, not VU_ONCE: there the parts saw only
   a declaration, so the C compiler could neither inline it nor tell what it leaves alone, as it can in
   one file: made extern in one file, the two cost bench/pipeline 0.15G instructions) */
static void vu_grow_@@M@@(@@L@@ *l);
static void vu_grow_@@M@@(@@L@@ *l) {
    if (l->cap > (int64_t)(PTRDIFF_MAX / sizeof(@@E@@) / 2)) vu_oom();
    int64_t c = l->cap ? l->cap * 2 : VU_CAP0(sizeof(@@E@@));
    @@E@@ *d = (@@E@@ *)vu_lg_@@M@@(l->data, (size_t)l->cap * sizeof(@@E@@), (size_t)c * sizeof(@@E@@), (size_t)l->len * sizeof(@@E@@));
    l->data = d;
    l->cap = c;
}
/* A list literal's buffer (the list is empty): the capacity pushes would have reached, so the same
   sizes come from the free lists, but in one allocation. */
static inline void vu_litres_@@M@@(@@L@@ *l, int64_t n) {
    int64_t c = VU_CAP0(sizeof(@@E@@));
    while (c < n) c *= 2;
    l->data = (@@E@@ *)vu_lai_@@M@@((size_t)c * sizeof(@@E@@));
    l->cap = c;
}
VU_ONCE void vu_reserve_@@M@@(@@L@@ *l, int64_t n, int line);
#ifndef VU_PART
VU_ONCE void vu_reserve_@@M@@(@@L@@ *l, int64_t n, int line) {
    if (n < 0) vu_fail(line, "reserve(%lld): the count can't be negative", (long long)n);
    if (n <= l->cap - l->len) return;
    if (n > (int64_t)(PTRDIFF_MAX / sizeof(@@E@@)) - l->len) vu_oom();
    int64_t c = l->len + n;
    @@E@@ *d = (@@E@@ *)vu_lg_@@M@@(l->data, (size_t)l->cap * sizeof(@@E@@), (size_t)c * sizeof(@@E@@), (size_t)l->len * sizeof(@@E@@));
    l->data = d;
    l->cap = c;
}
#endif
static inline @@E@@ vu_pop_@@M@@(@@L@@ *l, int line) {
    if (__builtin_expect(l->len == 0, 0)) vu_fail(line, "pop() from an empty list");
    return l->data[--l->len];
}
static inline __attribute__((always_inline)) void vu_push_@@M@@(@@L@@ *l, @@E@@ v) {
    if (l->len == l->cap) vu_grow_@@M@@(l);
    l->data[l->len++] = v;
}
/* A push to the header a loop holds in a local (hdr_hold in c4_stmt.vu): the grow gets a copy, so the
   local's address goes nowhere and it stays in registers, its length not read back from memory after
   each store of an element, which a byte's store could have changed as far as the C compiler knows
   (bench/lib/revcomp's 60-byte lines 2x faster). Not for every push: where the list lives in memory
   anyway, the copy measured 3-7% more instructions (bench/intent/distinct, bench/strmap/dict). */
static inline __attribute__((always_inline)) void vu_pushl_@@M@@(@@L@@ *l, @@E@@ v) {
    if (l->len == l->cap) { @@L@@ g = *l; vu_grow_@@M@@(&g); *l = g; }
    l->data[l->len++] = v;
}
/* var xs: [T] = [] made in a function and filled by pushes (lh_site in c4_stmt.vu; tokenizers, a line's
   fields): its first buffer has the capacity the site's lists grew to before (*h, noted here), when
   the thread's free list holds a buffer of that size, so most lists grow no more. The buffer is one
   already freed, never new memory: while a site's lists are kept (pushed into a list of lists) the
   free list of that size stays empty and each grows as before, so memory isn't worse. Taken at the
   first push, so a list left empty takes nothing; out of line, so the function filling the list is
   compiled as before (inlined, clang compiled bench/llm wordfreq's word loop differently). (Taken where the list is declared instead, Haiku's
   calc was 6% faster still, but a list left empty held a buffer: bench/lib/json +2% memory and
   +1.2% instructions, the bracket checkers +3-6%.) (Haiku's calc in bench/llm: 1M lines, a list of
   tokens each, -11% instructions on top of the one-byte strings.) */
__attribute__((noinline)) static void vu_growh_@@M@@(@@L@@ *l, int64_t *h);
__attribute__((noinline)) static void vu_growh_@@M@@(@@L@@ *l, int64_t *h) {
    int64_t c = __atomic_load_n(h, __ATOMIC_RELAXED);
    if (c > l->cap && !l->data) {
#if defined(VU_RGN) && defined(VU_RGNL_@@M@@)
        if (!vu_rl_@@M@@.on)
#endif
        {
            void *p = vu_ltake((size_t)c * sizeof(@@E@@));
            if (p) { l->data = (@@E@@ *)p; l->cap = c; return; }
        }
    }
    vu_grow_@@M@@(l);
    vu_lh_note(h, l->cap, sizeof(@@E@@));
}
static inline __attribute__((always_inline)) void vu_pushh_@@M@@(@@L@@ *l, @@E@@ v, int64_t *h) {
    if (l->len == l->cap) vu_growh_@@M@@(l, h);
    l->data[l->len++] = v;
}
static inline __attribute__((always_inline)) void vu_pushlh_@@M@@(@@L@@ *l, @@E@@ v, int64_t *h) {
    if (l->len == l->cap) { @@L@@ g = *l; vu_growh_@@M@@(&g, h); *l = g; }
    l->data[l->len++] = v;
}
/* A scalar repeated into private scratch space. The caller has proved
   this list does not escape. Even a reused buffer is filled from scratch. */
static inline @@L@@ vu_refill_@@M@@(@@L@@ *spare, @@E@@ value, int64_t n, int line) {
    if (n > (int64_t)(PTRDIFF_MAX / sizeof(@@E@@)))
        vu_fail(line, "list of 1 x %lld elements is too large", (long long)n);
    if (n < 0) n = 0;
    @@L@@ r = *spare;
    *spare = (@@L@@){0};
    if (n > r.cap) vu_reserve_@@M@@(&r, n, line);
    for (int64_t i = 0; i < n; ++i) r.data[i] = value;
    r.len = n;
    return r;
}
static @@L@@ vu_rep_@@M@@(@@L@@ src, int64_t n, int line) {
    @@L@@ r = {0};
    if (n > 0 && src.len > 0) {
        if (n > INT64_MAX / src.len || src.len * n > (int64_t)(PTRDIFF_MAX / sizeof(@@E@@))) {
            /* (src freed first: with the push that built it inlined, nothing else may point to it
               when the program stops, and LeakSanitizer would call it a leak) */
            int64_t sl = src.len;
            vu_lf_@@M@@(src.data, (size_t)src.cap * sizeof(@@E@@));
            vu_fail(line, "list of %lld x %lld elements is too large", (long long)sl, (long long)n);
        }
        int64_t total = src.len * n;
        r.data = (@@E@@ *)vu_la_@@M@@((size_t)total * sizeof(@@E@@));
        r.len = r.cap = total;
        if (src.len == 1) { @@E@@ v = src.data[0]; for (int64_t k = 0; k < total; k++) r.data[k] = v; }
        else for (int64_t k = 0; k < n; k++) memcpy(r.data + k * src.len, src.data, (size_t)src.len * sizeof(@@E@@));
    }
    vu_lf_@@M@@(src.data, (size_t)src.cap * sizeof(@@E@@));
    return r;
}