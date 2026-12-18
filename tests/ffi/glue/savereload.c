#include <stdint.h>
static int64_t sr_mode(void) {
#if defined(VU_FTL_X28)
    return 1;
#else
    return 0;
#endif
}
/* saves the register, loads it back from the stack, then sets it to the argument (the encodings: no
   x28 in the asm's text) */
__attribute__((noinline)) static int64_t sr_poke(int64_t v) {
#if defined(__APPLE__) && defined(__aarch64__)
    __asm__ volatile(
        ".inst 0xf81f0ffc\n\t"   /* str x28, [sp, #-16]! */
        ".inst 0xf94003fc\n\t"   /* ldr x28, [sp] */
        ".inst 0x910043ff\n\t"   /* add sp, sp, #16 */
        ".inst 0xaa0003fc\n\t"   /* mov x28, x0 */
        ::: "memory"
#if !defined(VU_FTL_X28)
        , "x28" /* (where it isn't reserved, the C compiler keeps the caller's) */
#endif
        );
#endif
    return v;
}
