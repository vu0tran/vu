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
    /* (room for all that getcontext writes: macOS declares ucontext_t as 56 bytes unless _XOPEN_SOURCE is
       set before its first header, which the runtime includes, but its getcontext writes 880, the
       registers too: over the stack, and the program crashed where the C compiler hadn't inlined this) */
    union { ucontext_t uc; char room[2048]; } u;
    if (getcontext(&u.uc) != 0) return -1;
    return k;
}
