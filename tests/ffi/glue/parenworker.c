/* Test glue: a thread function whose declarator is in parentheses, started suspended and resumed. */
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
static void *(pw_worker)(void *p) {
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
#if defined(__APPLE__)
#include <mach/mach.h>
#include <sched.h>
static int64_t run_thread(void) {
    pthread_t t;
    int64_t out = 0;
    if (pthread_create_suspended_np(&t, NULL, pw_worker, &out) != 0) return -1;
    thread_resume(pthread_mach_thread_np(t));
    /* (waited for by its result: the sanitizers don't see a thread started suspended, nor join it) */
    while (__atomic_load_n(&out, __ATOMIC_ACQUIRE) == 0) sched_yield();
    return out;
}
#else
/* (elsewhere: pthread_create_suspended_np is macOS's; plain pthread_create with the same function,
   where no mode keeps x28 either) */
static int64_t run_thread(void) {
    pthread_t t;
    int64_t out = 0;
    if (pthread_create(&t, NULL, pw_worker, &out) != 0) return -1;
    pthread_join(t, NULL);
    return out;
}
#endif
