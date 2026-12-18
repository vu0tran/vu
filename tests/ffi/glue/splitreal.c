/* The comparator: a global function of the glue's that makes Vu strings. */
#include <string.h>
int sp_real(const void *a, const void *b);
static int sp_key(const void *a) {
    char buf[48];
    memset(buf, *(const char *)a, sizeof buf);
    vu_str x = vu_str_from(buf, 48);
    int k = (int)x.data[47];
    drop_Str(&x);
    return k;
}
int sp_real(const void *a, const void *b) { return sp_key(a) - sp_key(b); }
/* 1 where the program keeps x28, or can't (another machine, a sanitizer's build); 0 if the glue turned it off */
#if defined(__has_feature)
#if __has_feature(address_sanitizer) || __has_feature(thread_sanitizer)
#define SP_SAN 1
#endif
#endif
static int64_t sp_mode(void) {
#if defined(VU_FTL_X28) || defined(SP_SAN) || !(defined(__APPLE__) && defined(__aarch64__))
    return 1;
#else
    return 0;
#endif
}
