/* Test glue header: frees a string's buffer itself only when compiled as a split build's part. */
#include <stdint.h>
#include <stdlib.h>
static int64_t sf_take(void) {
    vu_str s = vu_str_from("abcdefghijklmnopqrstuvwxyz0123456789", 36);
    int64_t n = s.len;
#if defined(VU_PART) || defined(VU_PART0)
    void (*rel)(void *) = free;
    rel(s.data);
#else
    drop_Str(&s);
#endif
    return n;
}
