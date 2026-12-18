/* Test glue: a thread started with the runtime's vu_thread_create, its function cast on the way in
   (a value with more around it than the wrapper's argument): the program doesn't keep each thread's
   table in a register, and the thread's strings are right. */
#include <pthread.h>
#include <stdint.h>
static int64_t ct_mode(void) {
#if defined(VU_FTL_X28)
    return 1;
#else
    return 0;
#endif
}
static int64_t ct_out;
static void *ct_work(void *p) {
    int64_t h = 0;
    for (int i = 0; i < 300; i++) {
        vu_str s = vu_str_from("delta-", 6);
        vu_str_cat_bytes(&s, (const uint8_t *)"xyz", 3);
        h += s.len;
        drop_Str(&s);
    }
    ct_out = h;
    return p;
}
typedef void *(*ct_fn)(void *);
static int64_t ct_run(void) {
    pthread_t t;
    if (vu_thread_create(&t, NULL, (ct_fn)(void *)ct_work, NULL) != 0) return -1;
    pthread_join(t, NULL);
    return ct_out;
}
