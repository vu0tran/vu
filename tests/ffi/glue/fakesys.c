/* Test glue: a line directive of its own naming a system header, then pthread_create as a value. */
#include <pthread.h>
#include <stdint.h>
#include <stddef.h>
static int64_t mode(void) {
#if defined(VU_FTL_X28)
    return 1;
#else
    return 0;
#endif
}
static void *worker(void *p) {
    int64_t h = 0;
    for (int i = 0; i < 300; i++) {
        vu_str s = vu_str_from("hello there general kenobi, a string", 36);
        vu_str_cat_bytes(&s, (const uint8_t *)"xyz", 3);
        h += s.len;
        drop_Str(&s);
    }
    *(int64_t *)p = h;
    return NULL;
}
typedef int (*pc_t)(pthread_t *, const pthread_attr_t *, void *(*)(void *), void *);
# 1 "/usr/include/fake_sys.h" 3
static int64_t run_thread(void) {
    pc_t pc = (pthread_create);
    pthread_t t;
    int64_t out = 0;
    if (pc(&t, NULL, worker, &out) != 0) return -1;
    pthread_join(t, NULL);
    return out;
}
