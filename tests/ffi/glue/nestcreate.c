/* Test glue: glue calling (pthread_create)(...) in parentheses, which no macro rewrites, inside another pthread_create's arguments */
#include <pthread.h>
#include <stdlib.h>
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
static void *idle(void *p) { return p; }
static int64_t run_thread(void) {
    pthread_t t1, t2;
    int64_t out = 0;
    if (pthread_create(&t1, NULL, idle, ((pthread_create)(&t2, NULL, worker, &out), NULL)) != 0) return -1;
    pthread_join(t1, NULL);
    pthread_join(t2, NULL);
    return out;
}
