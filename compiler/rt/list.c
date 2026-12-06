static inline @@E@@ *vu_at_@@M@@(@@L@@ *l, int64_t i, int line) {
    /* one unsigned comparison: also catches i < 0, and measured faster than two signed ones (n-body 17%) */
    if (__builtin_expect((uint64_t)i >= (uint64_t)l->len, 0)) vu_oob(i, l->len, line);
    return &l->data[i];
}
/* An index the compiler knows is never negative (nn_names): one signed comparison, which the C
   compiler drops under a test of the same index against the length (if i < xs.len: xs[i]) */
static inline @@E@@ *vu_atn_@@M@@(@@L@@ *l, int64_t i, int line) {
    if (__builtin_expect(i >= l->len, 0)) vu_oob(i, l->len, line);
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
        r.data = (@@E@@ *)vu_lalloc((size_t)(b - a) * sizeof(@@E@@));
        memcpy(r.data, l->data + a, (size_t)(b - a) * sizeof(@@E@@));
        r.len = r.cap = b - a;
    }
    return r;
}
/* (left to the C compiler to inline or not: forced out of line, marked cold, or with the push's
   test marked unlikely, it measured 7% slower in nsieve and 8-13% in bench/mem recs, which makes
   many short lists; fasta is 17% better with it out of line, but still 21% better than before the
   push was inlined) */
static void vu_grow_@@M@@(@@L@@ *l) {
    if (l->cap > (int64_t)(PTRDIFF_MAX / sizeof(@@E@@) / 2)) vu_oom();
    /* (4 elements first, at least 16 bytes: a size the free lists keep) */
    int64_t c = l->cap ? l->cap * 2 : sizeof(@@E@@) >= 4 ? 4 : (int64_t)(16 / (sizeof(@@E@@) ? sizeof(@@E@@) : 1));
    @@E@@ *d = (@@E@@ *)vu_lgrow(l->data, (size_t)l->cap * sizeof(@@E@@), (size_t)c * sizeof(@@E@@), (size_t)l->len * sizeof(@@E@@));
    l->data = d;
    l->cap = c;
}
/* A list literal's buffer (the list is empty): the capacity pushes would have reached, so the same
   sizes come from the free lists, but in one allocation. */
static inline void vu_litres_@@M@@(@@L@@ *l, int64_t n) {
    int64_t c = sizeof(@@E@@) >= 4 ? 4 : (int64_t)(16 / (sizeof(@@E@@) ? sizeof(@@E@@) : 1));
    while (c < n) c *= 2;
    l->data = (@@E@@ *)vu_lalloc_in((size_t)c * sizeof(@@E@@));
    l->cap = c;
}
static void vu_reserve_@@M@@(@@L@@ *l, int64_t n, int line) {
    if (n < 0) vu_fail(line, "reserve(%lld): the count can't be negative", (long long)n);
    if (n <= l->cap - l->len) return;
    if (n > (int64_t)(PTRDIFF_MAX / sizeof(@@E@@)) - l->len) vu_oom();
    int64_t c = l->len + n;
    @@E@@ *d = (@@E@@ *)vu_lgrow(l->data, (size_t)l->cap * sizeof(@@E@@), (size_t)c * sizeof(@@E@@), (size_t)l->len * sizeof(@@E@@));
    l->data = d;
    l->cap = c;
}
static inline @@E@@ vu_pop_@@M@@(@@L@@ *l, int line) {
    if (__builtin_expect(l->len == 0, 0)) vu_fail(line, "pop() from an empty list");
    return l->data[--l->len];
}
static inline __attribute__((always_inline)) void vu_push_@@M@@(@@L@@ *l, @@E@@ v) {
    if (l->len == l->cap) vu_grow_@@M@@(l);
    l->data[l->len++] = v;
}
static @@L@@ vu_rep_@@M@@(@@L@@ src, int64_t n, int line) {
    @@L@@ r = {0};
    if (n > 0 && src.len > 0) {
        if (n > INT64_MAX / src.len || src.len * n > (int64_t)(PTRDIFF_MAX / sizeof(@@E@@))) {
            /* (src freed first: with the push that built it inlined, nothing else may point to it
               when the program stops, and LeakSanitizer would call it a leak) */
            int64_t sl = src.len;
            vu_lfree(src.data, (size_t)src.cap * sizeof(@@E@@));
            vu_fail(line, "list of %lld x %lld elements is too large", (long long)sl, (long long)n);
        }
        int64_t total = src.len * n;
        r.data = (@@E@@ *)vu_lalloc((size_t)total * sizeof(@@E@@));
        r.len = r.cap = total;
        if (src.len == 1) { @@E@@ v = src.data[0]; for (int64_t k = 0; k < total; k++) r.data[k] = v; }
        else for (int64_t k = 0; k < n; k++) memcpy(r.data + k * src.len, src.data, (size_t)src.len * sizeof(@@E@@));
    }
    vu_lfree(src.data, (size_t)src.cap * sizeof(@@E@@));
    return r;
}