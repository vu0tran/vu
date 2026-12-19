/* Test glue: a qsort comparator whose only call is a macro from a header one folder down, which calls a
   helper that makes Vu strings: the program must not keep each thread's table in a register. */
#include <stdlib.h>
#include "hdr/keyof.h"
static int64_t hc_mode(void) {
#if defined(VU_FTL_X28)
    return 1;
#else
    return 0;
#endif
}
static int hc_cmp(const void *a, const void *b) { return HK_KEY(a) - HK_KEY(b); }
static vu_str hc_sorted(const vu_str *s) {
    vu_str r = vu_str_from(s->data, s->len);
    if (r.len > 1) qsort(r.data, (size_t)r.len, 1, hc_cmp);
    return r;
}
