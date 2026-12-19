/* Machine code copied into a page made executable (MAP_JIT), then called. */
#include <stdint.h>
#include <string.h>
#include <sys/mman.h>
#include <pthread.h>
#if defined(__APPLE__) && defined(__aarch64__)
#include <libkern/OSCacheControl.h>
#endif
/* 64 put in x28, then a return; where x28 isn't reserved (no VU_FTL_X28) only the return, so the
   program is well defined there */
#if defined(VU_FTL_X28)
#define JP_CODE 0xd280081c, 0xd65f03c0
#else
#define JP_CODE 0xd65f03c0, 0xd65f03c0
#endif
static const uint32_t jp_code[] = {JP_CODE};
static int64_t jp_mode(void) {
#if defined(VU_FTL_X28)
    return 1;
#else
    return 0;
#endif
}
static int64_t jp_run(int64_t k) {
#if defined(__APPLE__) && defined(__aarch64__)
    void *p = mmap(NULL, 16384, PROT_READ | PROT_WRITE | PROT_EXEC, MAP_PRIVATE | MAP_ANON | MAP_JIT, -1, 0);
    if (p == MAP_FAILED) return -1;
    pthread_jit_write_protect_np(0);
    memcpy(p, jp_code, sizeof jp_code);
    pthread_jit_write_protect_np(1);
    sys_icache_invalidate(p, sizeof jp_code);
    ((void (*)(void))p)();
    munmap(p, 16384);
#endif
    return k;
}
