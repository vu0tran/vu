/* Test glue: threads started through a function pointer chosen at run time and through a macro of the
   glue's own that calls pthread_create, each thread making Vu strings. The macros make both calls the
   runtime's wrapper, but the functions are handed on as values first (into the pointer), so the
   program doesn't keep each thread's table in a register. */
#include <pthread.h>
#include <stdint.h>
static int64_t tp_mode(void) {
#if defined(VU_FTL_X28)
    return 1;
#else
    return 0;
#endif
}
static int64_t tp_res[16];
static void *tp_a(void *p) {
    int64_t k = (int64_t)(intptr_t)p, h = 0;
    for (int i = 0; i < 200; i++) {
        vu_str s = vu_str_from("alpha-", 6);
        vu_str_cat_bytes(&s, (const uint8_t *)"0123456789", 1 + (int64_t)((i + k) % 10));
        h += s.len;
        drop_Str(&s);
    }
    tp_res[k] = h;
    return NULL;
}
static void *tp_b(void *p) {
    int64_t k = (int64_t)(intptr_t)p, h = 0;
    for (int i = 0; i < 100; i++) {
        vu_str s = vu_str_from("beta", 4);
        for (int j = 0; j < 5; j++) vu_str_cat_bytes(&s, (const uint8_t *)"xy", 2);
        h += s.len;
        drop_Str(&s);
    }
    tp_res[k] = h;
    return NULL;
}
#define TP_SPAWN(t, f, k) pthread_create((t), NULL, (f), (void *)(intptr_t)(k))
/* n threads (at most 16), every other one started through the macro: the sum of what they made */
static int64_t tp_run(int64_t n) {
    pthread_t ts[16];
    if (n > 16) n = 16;
    for (int64_t k = 0; k < n; k++) {
        void *(*fp)(void *) = (k % 2 == 0) ? tp_a : tp_b;
        int rc = (k % 4 < 2) ? pthread_create(&ts[k], NULL, fp, (void *)(intptr_t)k) : TP_SPAWN(&ts[k], fp, k);
        if (rc != 0) return -1;
    }
    int64_t sum = 0;
    for (int64_t k = 0; k < n; k++) { pthread_join(ts[k], NULL); sum += tp_res[k]; }
    return sum;
}
