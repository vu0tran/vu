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
    ucontext_t uc;
    if (getcontext(&uc) != 0) return -1;
    return k;
}
