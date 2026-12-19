/* Test glue: glue registering 41 exit functions with plain atexit */
#include <stdlib.h>
#include <stdio.h>
#include <unistd.h>
#if defined(__has_feature)
#if __has_feature(address_sanitizer) || __has_feature(thread_sanitizer)
#define VU_TEST_SAN 1   /* (a sanitizer's build: glue never keeps x28 there) */
#endif
#endif
static int64_t mode(void) {
#if defined(VU_FTL_X28) || defined(VU_TEST_SAN) || !(defined(__APPLE__) && defined(__aarch64__))
    return 1;
#else
    return 0;
#endif
}
static int ran = 0;
static void one(void) { ran++; }
static void last(void) { char b[64]; int n = snprintf(b, sizeof b, "exit functions run: %d\n", ran); ssize_t w = write(1, b, (size_t)n); (void)w; }
/* registers the report first (it runs last), then n cleanups; returns how many atexit calls failed */
static int64_t reg(void) {
    int64_t bad = 0;
    bad += atexit(last) != 0;
    for (int i = 0; i < 40; i++) bad += atexit(one) != 0;
    return bad;
}
