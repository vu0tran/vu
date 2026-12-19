/* asm that clears x28, on a path only an optimizing build keeps (__builtin_constant_p is 0 at -O0),
   written as an encoded instruction (mov x28, xzr). */
#include <stdint.h>
static int64_t ia_mode(void) {
#if defined(VU_FTL_X28)
    return 1;
#else
    return 0;
#endif
}
static inline __attribute__((always_inline)) void ia_clobber(int k) {
#if defined(__APPLE__) && defined(__aarch64__)
#if defined(VU_FTL_X28)
    if (__builtin_constant_p(k) && k == 1) __asm__ volatile(".inst 0xaa1f03fc" ::: "memory");
#else
    /* (where it isn't reserved, the C compiler keeps the caller's) */
    if (__builtin_constant_p(k) && k == 1) __asm__ volatile(".inst 0xaa1f03fc" ::: "memory", "x28");
#endif
#else
    (void)k;
#endif
}
static int64_t ia_poke(int64_t v) { ia_clobber(1); return v; }
