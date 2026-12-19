/* Test glue: the C library's free under another name, by an asm label. */
#include <stdint.h>
#ifdef __APPLE__
extern void af_rel(void *) __asm__("_free");
#else
extern void af_rel(void *) __asm__("free");
#endif
static int64_t take(void) {
    vu_str s = vu_str_from("abcdefghijklmnopqrstuvwxyz0123456789", 36);
    int64_t n = s.len;
    af_rel(s.data);
    return n;
}
