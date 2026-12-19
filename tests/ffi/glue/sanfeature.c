/* Code standing for a foreign library (its own value in x28 while it runs, saved and restored, written
   as encodings), in a text section of its own, calling a glue helper that makes Vu strings. */
#include <stdint.h>
static int64_t xw_key(int64_t k) {
    char buf[48];
    for (int i = 0; i < 48; i++) buf[i] = (char)('a' + (k + i) % 26);
    vu_str x = vu_str_from(buf, 48);
    int64_t r = (int64_t)x.data[47];
    drop_Str(&x);
    r += (int64_t)(vu_th_p()->lo & 1);
    return r;
}
#if defined(__has_feature)
#if __has_feature(address_sanitizer) || __has_feature(thread_sanitizer)
#define XW_SAN 1
#endif
#endif
#if defined(XW_SAN) && defined(__aarch64__)
__attribute__((noinline)) static int64_t xw_foreign(int64_t k) {
    static uint64_t xw_saved;
    int64_t r;
    { register uint64_t *p __asm__("x10") = &xw_saved;
      __asm__ volatile(".inst 0xf900015c\n" /* (that register stored at [x10]) */
                       ".inst 0xd280081c\n" /* (64 put in it) */
                       : : "r"(p) : "memory"); }
    r = xw_key(k);
    { register uint64_t *p __asm__("x10") = &xw_saved;
      __asm__ volatile(".inst 0xf940015c\n" /* (and loaded back) */
                       : : "r"(p) : "memory"); }
    return r;
}
#else
__attribute__((noinline)) static int64_t xw_foreign(int64_t k) { return xw_key(k); }
#endif
static int64_t xw_call(int64_t k) { return xw_foreign(k); }
static int64_t xw_mode(void) {
#if defined(VU_FTL_X28)
    return 0;
#else
    return 1;
#endif
}
