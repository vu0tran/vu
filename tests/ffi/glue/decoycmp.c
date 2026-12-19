/* Test glue: glue with a byte-comparing qsort comparator under an #ifdef that is off and, in the #else the compiler sees, one that makes Vu strings */
#include <stdlib.h>
#include <string.h>
static int64_t mode(void) {
#if defined(VU_FTL_X28)
    return 1;
#else
    return 0;
#endif
}
static int ic_key(const void *a) {
    char buf[48];
    memset(buf, *(const char *)a, sizeof buf);
    vu_str x = vu_str_from(buf, 48);
    int k = (int)x.data[47];
    drop_Str(&x);
    return k;
}
#ifdef SOME_OTHER_PLATFORM
static int ic_cmp(const void *a, const void *b) { return memcmp(a, b, 1); }
#else
static int ic_cmp(const void *a, const void *b) {
    return ic_key(a) - ic_key(b);
}
#endif
static vu_str gsort(const vu_str *s) {
    vu_str r = vu_str_from(s->data, s->len);
    if (r.len > 1) qsort(r.data, (size_t)r.len, 1, ic_cmp);
    return r;
}
