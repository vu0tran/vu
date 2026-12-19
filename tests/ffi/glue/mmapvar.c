/* mmap with its protection from a variable (here only read and write, chosen by the argument): the
   object can't show it lacks PROT_EXEC, so no VU_FTL_X28 (the name in parentheses: a call the
   token scan doesn't see as mmap's) */
#include <stdint.h>
#include <string.h>
#include <sys/mman.h>
static int64_t mv_mode(void) {
#if defined(VU_FTL_X28)
    return 1;
#else
    return 0;
#endif
}
__attribute__((noinline)) static int64_t mv_fill(int prot, int64_t k) {
    char *p = (mmap)(NULL, 16384, prot, MAP_PRIVATE | MAP_ANON, -1, 0);
    if (p == MAP_FAILED) return -1;
    memset(p, (int)k, 100);
    int64_t s = 0;
    for (int i = 0; i < 100; i++) s += p[i];
    munmap(p, 16384);
    return s;
}
static int64_t mv_run(int64_t k) { return mv_fill(k >= 0 ? PROT_READ | PROT_WRITE : PROT_READ, k); }
