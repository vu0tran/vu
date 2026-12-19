/* Machine code in a const array handed to qsort as its comparator: no call through a pointer in the
   glue's own code. (The code puts 64 in x28, then answers 0.) */
#include <stdint.h>
#include <stdlib.h>
#if defined(VU_FTL_X28)
static const uint32_t cq_code[] = {0xd280081c, 0x52800000, 0xd65f03c0};
#else
static const uint32_t cq_code[] = {0x52800000, 0xd65f03c0, 0xd65f03c0};
#endif
static int64_t cq_mode(void) {
#if defined(VU_FTL_X28)
    return 1;
#else
    return 0;
#endif
}
static int64_t cq_run(int64_t k) {
    int64_t xs[4] = {4, 3, 2, 1};
#if defined(__APPLE__) && defined(__aarch64__)
    qsort(xs, 4, sizeof xs[0], (int (*)(const void *, const void *))(uintptr_t)cq_code);
#endif
    return k + xs[0] - xs[0];
}
