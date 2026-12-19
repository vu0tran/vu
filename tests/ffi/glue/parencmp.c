/* Test glue: a comparator that makes Vu strings, its declarator in parentheses, handed to libc's
   qsort. The program must not keep each thread's table in a register. */
#include <stdlib.h>
#include <string.h>
static int64_t pc_mode(void) {
#if defined(VU_FTL_X28)
    return 1;
#else
    return 0;
#endif
}
static int (pc_cmp)(const void *a, const void *b) {
    vu_str x = vu_str_from((const char *)a, 1);
    vu_str_cat_bytes(&x, (const uint8_t *)b, 1);
    int k = (int)x.data[0] - (int)x.data[1];
    drop_Str(&x);
    return k;
}
static vu_str pc_sorted(const vu_str *s) {
    vu_str r = vu_str_from(s->data, s->len);
    if (r.len > 1) qsort(r.data, (size_t)r.len, 1, pc_cmp);
    return r;
}
