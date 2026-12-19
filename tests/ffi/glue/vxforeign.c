/* Stands for a C library compiled apart that calls back: a bsearch that puts 64 in x28 (where a Vu
   program built with VU_FTL_X28 keeps its table) before each call of the comparator, as code built
   without -ffixed-x28 may. run_ffi.py builds it as a dylib and inserts it (DYLD_INSERT_LIBRARIES) into
   ffi 52's release build, whose VU_CALLBACK wrapper must set x28 again. macOS arm64 only. */
#include <stddef.h>
#include <stdlib.h>
static void *vxf_bsearch(const void *key, const void *base, size_t n, size_t sz, int (*cmp)(const void *, const void *)) {
    for (size_t i = 0; i < n; i++) {
        const void *e = (const char *)base + i * sz;
        int c;
        __asm__ volatile("mov x28, #64\n\tmov x0, %1\n\tmov x1, %2\n\tblr %3\n\tmov %w0, w0"
                         : "=r"(c)
                         : "r"(key), "r"(e), "r"(cmp)
                         : "x0", "x1", "x2", "x3", "x4", "x5", "x6", "x7", "x8", "x9", "x10", "x11", "x12", "x13",
                           "x14", "x15", "x16", "x17", "x28", "x30", "memory", "cc");
        if (c == 0) return (void *)e;
    }
    return NULL;
}
int vxf_calls;
__attribute__((used, section("__DATA,__interpose"))) static struct { const void *a, *b; } vxf_ip[] = {
    {(const void *)vxf_bsearch, (const void *)bsearch},
};
