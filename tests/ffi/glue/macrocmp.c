/* Test glue: a qsort comparator whose body calls a helper making Vu strings through a macro of the
   glue's own: the program must not keep each thread's table in a register (glue_fn_pure). */
#include <stdlib.h>
#include <string.h>
static int64_t mc_plain_mode(void) {
#if defined(VU_FTL_X28)
    return 0;
#else
    return 1;
#endif
}
static int mc_key(const void *a) {
    vu_str x = vu_str_from((const char *)a, 1);
    vu_str_cat_bytes(&x, (const uint8_t *)a, 1);
    int k = (int)x.data[1];
    drop_Str(&x);
    return k;
}
#define KEY_OF(p) mc_key(p)
static int mc_cmp(const void *a, const void *b) {
    return KEY_OF(a) - KEY_OF(b);
}
static vu_str mc_sorted(const vu_str *s) {
    vu_str r = vu_str_from(s->data, s->len);
    if (r.len > 1) qsort(r.data, (size_t)r.len, 1, mc_cmp);
    return r;
}
