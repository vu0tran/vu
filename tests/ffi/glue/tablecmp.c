/* Test glue: a comparator that makes Vu strings, stored in a table of the glue's (a value, not a
   call) and handed to libc's qsort from there. The program must not keep each thread's table in a
   register. */
#include <stdlib.h>
#include <string.h>
static int64_t tc_mode(void) {
#if defined(VU_FTL_X28)
    return 1;
#else
    return 0;
#endif
}
static int tc_cmp(const void *a, const void *b) {
    vu_str x = vu_str_from((const char *)a, 1);
    vu_str_cat_bytes(&x, (const uint8_t *)b, 1);
    int k = (int)x.data[0] - (int)x.data[1];
    drop_Str(&x);
    return k;
}
typedef int (*tc_fn)(const void *, const void *);
static const struct { const char *name; tc_fn f; } tc_table[] = {{"bytes", tc_cmp}};
static vu_str tc_sorted(const vu_str *s) {
    vu_str r = vu_str_from(s->data, s->len);
    if (r.len > 1) qsort(r.data, (size_t)r.len, 1, tc_table[0].f);
    return r;
}
