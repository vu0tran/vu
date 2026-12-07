/* Glue with its own buffers (malloc, realloc, free) next to the program's carved ones: copies of
   strings kept in a growable array, given back as new Strs, and freed. */
typedef struct { char *p; int64_t n; } kept;
static kept *keep_v = NULL;
static int64_t keep_n = 0, keep_cap = 0;
static int64_t keep_add(const vu_str *s) {
    if (keep_n == keep_cap) {
        keep_cap = keep_cap ? keep_cap * 2 : 2;
        keep_v = (kept *)realloc(keep_v, (size_t)keep_cap * sizeof *keep_v);
    }
    char *p = (char *)malloc((size_t)s->len + 1);
    if (s->len) memcpy(p, s->data, (size_t)s->len);
    keep_v[keep_n].p = p;
    keep_v[keep_n].n = s->len;
    return keep_n++;
}
static vu_str keep_get(int64_t i) {
    if (i < 0 || i >= keep_n) return vu_str_from("", 0);
    return vu_str_from(keep_v[i].p, keep_v[i].n);
}
/* a Str grown on the C side: a copy made with vu_str_from, then reallocated past its size (to more
   than 256 bytes, a size no free list keeps: its capacity is then all the runtime assumes) */
static vu_str keep_twice(const vu_str *s) {
    vu_str r = vu_str_from(s->data, s->len);
    if (r.len == 0) return r;
    int64_t cap = r.len * 2 + 300;
    uint8_t *d = (uint8_t *)realloc(r.data, (size_t)cap);
    memcpy(d + r.len, d, (size_t)r.len);
    r.data = d;
    r.len *= 2;
    r.cap = cap;
    return r;
}
static int64_t keep_clear(void) {
    int64_t n = keep_n;
    for (int64_t i = 0; i < keep_n; i++) free(keep_v[i].p);
    free(keep_v);
    keep_v = NULL;
    keep_n = keep_cap = 0;
    return n;
}
