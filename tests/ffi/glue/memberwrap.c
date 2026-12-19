/* Test glue: a struct member that shares the runtime wrapper's name starts a thread. */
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
static void *mw_worker(void *p) {
    int64_t h = 0;
    for (int i = 0; i < 300; i++) {
        vu_str s = vu_str_from("hello there general kenobi, a string", 36);
        vu_str_cat_bytes(&s, (const uint8_t *)"xyz", 3);
        h += s.len;
        drop_Str(&s);
    }
    __atomic_store_n((int64_t *)p, h, __ATOMIC_RELEASE);
    return NULL;
}
typedef int (*mw_fn)(pthread_t *, const pthread_attr_t *, void *(*)(void *), void *);
struct mw_ops { mw_fn vu_thread_create; };
#if defined(__APPLE__)
#include <mach/mach.h>
#include <sched.h>
static int64_t run_thread(void) {
    pthread_t t;
    struct mw_ops s = { pthread_create_suspended_np };
    int64_t out = 0;
    if (s.vu_thread_create(&t, NULL, mw_worker, &out) != 0) return -1;
    thread_resume(pthread_mach_thread_np(t));
    /* (waited for by its result: the sanitizers don't see a thread started suspended, nor join it) */
    while (__atomic_load_n(&out, __ATOMIC_ACQUIRE) == 0) sched_yield();
    return out;
}
#else
/* (elsewhere: the member holds plain pthread_create, where no mode keeps x28 either) */
static int64_t run_thread(void) {
    pthread_t t;
    struct mw_ops s = { pthread_create };
    int64_t out = 0;
    if (s.vu_thread_create(&t, NULL, mw_worker, &out) != 0) return -1;
    pthread_join(t, NULL);
    return out;
}
#endif
