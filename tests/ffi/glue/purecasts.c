/* Test glue: qsort comparators that touch no thread state: plain casts, (int)(a - b), ctype calls,
   memcmp and a helper of the glue's that is pure too. The program keeps each thread's table in a
   register (or has no such mode), and the sorts are right. */
#include <stdlib.h>
#include <string.h>
#include <ctype.h>
static int64_t pc_mode(void) {
#if defined(VU_FTL_X28) || !(defined(__APPLE__) && defined(__aarch64__))
    return 1;
#else
    return 0;
#endif
}
static int pc_fold(int c) { return isupper(c) ? tolower(c) : c; }
static int pc_cmp(const void *a, const void *b) {
    int x = pc_fold(*(const unsigned char *)a), y = pc_fold(*(const unsigned char *)b);
    if (x != y) return (int)(x - y);
    return memcmp(a, b, 1);
}
static vu_str pc_sorted(const vu_str *s) {
    vu_str r = vu_str_from(s->data, s->len);
    if (r.len > 1) qsort(r.data, (size_t)r.len, 1, pc_cmp);
    return r;
}
