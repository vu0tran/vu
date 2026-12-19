/* Machine code in a const array (__TEXT,__const on Mach-O, executable with the rest of __TEXT),
   called through a pointer made from it: the object shows no instruction naming x28. */
#include <stdint.h>
/* 64 put in x28, then a return; where x28 isn't reserved (no VU_FTL_X28) only the return, so the
   program is well defined there */
#if defined(VU_FTL_X28)
#define CC_CODE 0xd280081c, 0xd65f03c0
#else
#define CC_CODE 0xd65f03c0, 0xd65f03c0
#endif
static const uint32_t cc_code[] = {CC_CODE};
static int64_t cc_mode(void) {
#if defined(VU_FTL_X28)
    return 1;
#else
    return 0;
#endif
}
static int64_t cc_run(int64_t k) {
#if defined(__APPLE__) && defined(__aarch64__)
    ((void (*)(void))(uintptr_t)cc_code)();
#endif
    return k;
}
