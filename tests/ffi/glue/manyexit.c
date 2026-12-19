/* Test glue: twenty exit functions registered with plain atexit (in a program that keeps each thread's
   table in a register, the runtime's vu_atexit, which keeps up to 32), each making a Vu string; they
   run last first. And a qsort comparator whose call hides behind a macro of the glue's own, which turns
   that mode off in the macro comparator test (glue_fn_pure). */
#include <stdlib.h>
#include <string.h>
#include <unistd.h>
#if defined(__has_feature)
#if __has_feature(address_sanitizer) || __has_feature(thread_sanitizer)
#define VU_TEST_SAN 1   /* (a sanitizer's build: glue never keeps x28 there) */
#endif
#endif
static int64_t many_mode(void) {
#if defined(VU_FTL_X28) || defined(VU_TEST_SAN) || !(defined(__APPLE__) && defined(__aarch64__))
    return 1;
#else
    return 0;
#endif
}
static char me_out[256];
static int me_n = 0;
#define ME_FN(i) static void me_##i(void) { \
    vu_str s = vu_str_from(#i, (int64_t)strlen(#i)); \
    vu_str_cat_bytes(&s, (const uint8_t *)",", 1); \
    memcpy(me_out + me_n, s.data, (size_t)s.len); me_n += (int)s.len; \
    drop_Str(&s); \
    if (me_n > 0 && memcmp(#i, "0", 2) == 0) { me_out[me_n - 1] = '\n'; ssize_t w = write(1, me_out, (size_t)me_n); (void)w; } }
ME_FN(0) ME_FN(1) ME_FN(2) ME_FN(3) ME_FN(4) ME_FN(5) ME_FN(6) ME_FN(7) ME_FN(8) ME_FN(9)
ME_FN(10) ME_FN(11) ME_FN(12) ME_FN(13) ME_FN(14) ME_FN(15) ME_FN(16) ME_FN(17) ME_FN(18) ME_FN(19)
/* the number registered (20 when every atexit worked) */
static int64_t many_exits(void) {
    int64_t k = 0;
    k += atexit(me_0) == 0; k += atexit(me_1) == 0; k += atexit(me_2) == 0; k += atexit(me_3) == 0;
    k += atexit(me_4) == 0; k += atexit(me_5) == 0; k += atexit(me_6) == 0; k += atexit(me_7) == 0;
    k += atexit(me_8) == 0; k += atexit(me_9) == 0; k += atexit(me_10) == 0; k += atexit(me_11) == 0;
    k += atexit(me_12) == 0; k += atexit(me_13) == 0; k += atexit(me_14) == 0; k += atexit(me_15) == 0;
    k += atexit(me_16) == 0; k += atexit(me_17) == 0; k += atexit(me_18) == 0; k += atexit(me_19) == 0;
    return k;
}
