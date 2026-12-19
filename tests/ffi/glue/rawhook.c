/* Test glue: a raw string (gnu11 takes R"(...)") before a thread hook installed with
   pthread_introspection_hook_install: the hook runs on threads the runtime didn't start. */
#include <pthread.h>
#include <stdint.h>
#include <stddef.h>
#include <string.h>
static int64_t mode(void) {
#if defined(VU_FTL_X28)
    return 1;
#else
    return 0;
#endif
}
static int64_t rh_seen;
#ifdef __APPLE__
#include <pthread/introspection.h>
static void rh_hook(unsigned int event, pthread_t thread, void *addr, size_t size) {
    (void)thread; (void)addr; (void)size;
    if (event != PTHREAD_INTROSPECTION_THREAD_START) return;
    vu_str s = vu_str_from("a string made in a thread hook", 30);
    __atomic_fetch_add(&rh_seen, s.len > 0 ? 1 : 0, __ATOMIC_RELAXED);
    drop_Str(&s);
}
#endif
static void *rh_worker(void *p) { (void)p; return NULL; }
static int64_t hook_threads(void) {
#ifdef __APPLE__
    const char *rh_quote = R"(")"; pthread_introspection_hook_install(rh_hook);
#else
    const char *rh_quote = "\""; /* (the raw string only where x28 is: clang off Apple rejects it in C) */
#endif
    for (int i = 0; i < 4; i++) {
        pthread_t t;
        if (pthread_create(&t, NULL, rh_worker, NULL) != 0) return -1;
        pthread_join(t, NULL);
    }
    return (int64_t)strlen(rh_quote) + 3;
}
