/* getcontext, which saves the registers (and setcontext would load them, x28 among them) */
#include <stdint.h>
#if defined(__APPLE__)
#include <sys/ucontext.h>
int getcontext(ucontext_t *);
#else
#include <ucontext.h>
#endif
static int64_t gc_mode(void) {
#if defined(VU_FTL_X28)
    return 1;
#else
    return 0;
#endif
}
static int64_t gc_run(int64_t k) {
    /* (macOS's ucontext_t is 56 bytes unless _XOPEN_SOURCE was defined before its header, and getcontext
       writes the registers after it either way, some 500 bytes: with a ucontext_t alone it wrote over
       the stack, and quick builds crashed) */
    union { ucontext_t uc; char room[8192]; } u;
    if (getcontext(&u.uc) != 0) return -1;
    return k;
}
