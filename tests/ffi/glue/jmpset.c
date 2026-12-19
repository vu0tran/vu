/* Sets x28 through longjmp: setjmp saves the callee-saved registers in the jmp_buf (x28 at its 9th
   8-byte slot on macOS arm64), the glue changes that slot, and longjmp loads it. No asm: setjmp and
   longjmp turn the mode off. (Only where x28 is reserved: elsewhere it's
   the caller's, and the slot is left alone.) */
#include <stdint.h>
#include <setjmp.h>
#include <string.h>
static int64_t lj_mode(void) {
#if defined(VU_FTL_X28)
    return 1;
#else
    return 0;
#endif
}
static int64_t lj_jump(int64_t v) {
    jmp_buf b;
    if (setjmp(b) == 0) {
#if defined(__APPLE__) && defined(__aarch64__) && defined(VU_FTL_X28)
        memcpy((char *)b + 72, &v, 8);
#endif
        longjmp(b, 1);
    }
    return v;
}
