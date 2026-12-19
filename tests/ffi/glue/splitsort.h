/* A glue header: in a split build's other parts, it hands the comparator another part defines to qsort. */
#include <stdlib.h>
static vu_str sp_sorted(const vu_str *s) {
    extern int sp_real(const void *a, const void *b);
    vu_str r = vu_str_from(s->data, s->len);
#ifdef VU_PART
    if (r.len > 1) qsort(r.data, (size_t)r.len, 1, sp_real);
#else
    for (int64_t i = 1; i < r.len; i++)
        for (int64_t j = i; j > 0 && sp_real(r.data + j - 1, r.data + j) > 0; j--) {
            char t = r.data[j]; r.data[j] = r.data[j - 1]; r.data[j - 1] = t;
        }
#endif
    return r;
}
