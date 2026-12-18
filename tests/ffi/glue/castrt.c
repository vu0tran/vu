/* Test glue: a runtime function taken as a value behind a cast, and a string-making thread. */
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
static void *cr_worker(void *p) {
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
#include <string.h>
static int64_t run_thread(void) {
    pthread_t t;
    int64_t out = 0;
    void (*rel)(vu_str *) = (void (*)(vu_str *))drop_Str;
    const char *m = "a string freed through a pointer to the runtime's drop";
    vu_str s = vu_str_from(m, (int64_t)strlen(m));
    rel(&s);
    if (pthread_create(&t, NULL, cr_worker, &out) != 0) return -1;
    pthread_join(t, NULL);
    return out;
}
