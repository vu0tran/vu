/* Test glue: libc's qsort handed a comparator that isn't a VU_CALLBACK and calls a helper of the glue's
   own that makes Vu strings. libc may hold anything in the register the program keeps each thread's
   table in when it calls the comparator, so the program must not keep it there (x28_glue_ok's
   glue_fn_pure finds the helper's call). */
#include <stdlib.h>
#include <string.h>
static int64_t impure_plain_mode(void) {
#if defined(VU_FTL_X28)
    return 0;
#else
    return 1;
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
static int ic_cmp(const void *a, const void *b) {
    return ic_key(a) - ic_key(b);
}
static vu_str impure_sorted(const vu_str *s) {
    vu_str r = vu_str_from(s->data, s->len);
    if (r.len > 1) qsort(r.data, (size_t)r.len, 1, ic_cmp);
    return r;
}
