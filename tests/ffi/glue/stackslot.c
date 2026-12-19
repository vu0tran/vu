/* Code standing for a foreign library that runs with its own value in x28 and calls a glue helper:
   every write of x28 is a load from the stack (written as encodings), after a store of x28 there. */
#include <stdint.h>
static int64_t lw_key(int64_t k) {
    char buf[48];
    for (int i = 0; i < 48; i++) buf[i] = (char)('a' + (k + i) % 26);
    vu_str x = vu_str_from(buf, 48);
    int64_t r = (int64_t)x.data[47];
    drop_Str(&x);
    return r;
}
static uint64_t lw_saved;
/* (arm64 only: elsewhere a plain call, and mode 0 all the same) */
__attribute__((noinline)) static int64_t lw_foreign(int64_t k) {
#if defined(__aarch64__)
    __asm__ volatile(
        ".inst 0xd10083ff\n" /* sub sp, sp, #32 */
        ".inst 0xf90003fc\n" /* the register stored at [sp] */
        ".inst 0xd2800809\n" /* mov x9, #64 */
        ".inst 0xf90007e9\n" /* str x9, [sp, #8] */
        ".inst 0xf94007fc\n" /* the register loaded from [sp, #8]: 64 */
        ".inst 0xf94003e9\n" /* ldr x9, [sp]: its old value */
        ".inst 0x910083ff\n" /* add sp, sp, #32 */
        "str x9, [%0]\n"
        : : "r"(&lw_saved) : "x9", "memory");
#endif
    int64_t r = lw_key(k);
#if defined(__aarch64__)
    __asm__ volatile(
        "ldr x9, [%0]\n"
        ".inst 0xd10043ff\n" /* sub sp, sp, #16 */
        ".inst 0xf90003e9\n" /* str x9, [sp] */
        ".inst 0xf94003fc\n" /* the register loaded back from [sp] */
        ".inst 0x910043ff\n" /* add sp, sp, #16 */
        : : "r"(&lw_saved) : "x9", "memory");
#endif
    return r;
}
static int64_t lw_call(int64_t k) { return lw_foreign(k); }
static int64_t lw_mode(void) {
#if defined(VU_FTL_X28)
    return 1;
#else
    return 0;
#endif
}
