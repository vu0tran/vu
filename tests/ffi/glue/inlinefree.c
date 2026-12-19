/* A string's buffer handed to sl_free(sl, 1) (macOS), on a path only an optimizing build keeps:
   __builtin_constant_p(k) is 0 at -O0, 1 once the inline function is inlined at -O2. */
#include <stdint.h>
#if defined(__APPLE__)
#include <stringlist.h>
#endif
static inline __attribute__((always_inline)) int64_t ib_give(vu_str s, int k) {
#if defined(__APPLE__)
    if (__builtin_constant_p(k) && k == 1) {
        StringList *sl = sl_init();
        sl_add(sl, (char *)s.data);
        sl_free(sl, 1);
        return 1;
    }
#endif
    (void)s;
    (void)k;
    return 0;
}
static int64_t ib_take(void) {
    int64_t n = 0;
    for (int i = 0; i < 1000; i++) {
        vu_str s = vu_str_from("abcdefghijklmnopqrstuvwxyz0123456789\0", 37);
        n += s.len - 1;
        if (!ib_give(s, 1)) drop_Str(&s);
    }
    return n;
}
