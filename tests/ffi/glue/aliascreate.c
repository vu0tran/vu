/* Test glue: threads started through an object-like macro of the glue's own that names pthread_create
   (START(&t, ...)): the preprocessor rescans it into the program's wrapper macro, so the program keeps
   each thread's table in a register (or has no such mode), and the threads' strings are right. */
#include <pthread.h>
#include <stdint.h>
#define START pthread_create
#if defined(__has_feature)
#if __has_feature(address_sanitizer) || __has_feature(thread_sanitizer)
#define VU_TEST_SAN 1   /* (a sanitizer's build: glue never keeps x28 there) */
#endif
#endif
static int64_t ac_mode(void) {
#if defined(VU_FTL_X28) || defined(VU_TEST_SAN) || !(defined(__APPLE__) && defined(__aarch64__))
    return 1;
#else
    return 0;
#endif
}
static int64_t ac_res[8];
static void *ac_work(void *p) {
    int64_t k = (int64_t)(intptr_t)p, h = 0;
    for (int i = 0; i < 200; i++) {
        vu_str s = vu_str_from("gamma-", 6);
        vu_str_cat_bytes(&s, (const uint8_t *)"0123456789", 1 + (int64_t)((i + k) % 10));
        h += s.len;
        drop_Str(&s);
    }
    ac_res[k] = h;
    return NULL;
}
static int64_t ac_run(void) {
    pthread_t ts[8];
    for (int64_t k = 0; k < 8; k++)
        if (START(&ts[k], NULL, ac_work, (void *)(intptr_t)k) != 0) return -1;
    int64_t sum = 0;
    for (int k = 0; k < 8; k++) { pthread_join(ts[k], NULL); sum += ac_res[k]; }
    return sum;
}
