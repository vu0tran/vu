/* Test glue written for plain C: threads started with pthread_create and an exit function registered
   with atexit (the program's macros make them the runtime's wrappers when it keeps each thread's table
   in a register, VU_X28_GLUE), a condition variable signalled with pthread_cond_signal, and libc's
   qsort handed a comparator that only compares bytes. The threads and the exit function make and drop
   Vu strings, so they need the register set. */
#include <pthread.h>
#include <unistd.h>
#include <stdlib.h>
#include <string.h>
/* 1 where the program keeps that mode or the machine has no such mode; 0 if it was turned off */
#if defined(__has_feature)
#if __has_feature(address_sanitizer) || __has_feature(thread_sanitizer)
#define VU_TEST_SAN 1   /* (a sanitizer's build: glue never keeps x28 there) */
#endif
#endif
static int64_t plain_glue_mode(void) {
#if defined(VU_FTL_X28) || defined(VU_TEST_SAN) || !(defined(__APPLE__) && defined(__aarch64__))
    return 1;
#else
    return 0;
#endif
}
static pthread_mutex_t pg_mu = PTHREAD_MUTEX_INITIALIZER;
static pthread_cond_t pg_cv = PTHREAD_COND_INITIALIZER;
static int pg_done = 0;
static int64_t pg_sum = 0;
static int pg_exit_count = 0;   /* (a name with atexit's letters in it, not a call of it) */
static void *pg_thread(void *p) {
    int64_t k = (int64_t)(intptr_t)p, h = k;
    for (int i = 0; i < 300; i++) {
        char buf[80];
        int n = 30 + (int)((k + i) % 40);
        for (int j = 0; j < n; j++) buf[j] = (char)('a' + (j * 5 + i + (int)k) % 26);
        vu_str s = vu_str_from(buf, n);
        vu_str_cat_bytes(&s, (const uint8_t *)buf, n);
        h = (h * 31 + s.len + s.data[2 * n - 1]) % 1000000007;
        drop_Str(&s);
    }
    pthread_mutex_lock(&pg_mu);
    pg_sum = (pg_sum + h) % 1000000007;
    pg_done++;
    pthread_cond_signal(&pg_cv);
    pthread_mutex_unlock(&pg_mu);
    return NULL;
}
/* n threads (at most 16), each making strings: the sum of their hashes */
static int64_t plain_threads(int64_t n) {
    if (n > 16) n = 16;
    pg_done = 0;
    pg_sum = 0;
    for (int64_t i = 0; i < n; i++) {
        pthread_t t;
        pthread_attr_t at;
        pthread_attr_init(&at);
        pthread_attr_setdetachstate(&at, PTHREAD_CREATE_DETACHED);
        if (pthread_create(&t, &at, pg_thread, (void *)(intptr_t)i) != 0) return -1;
        pthread_attr_destroy(&at);
    }
    pthread_mutex_lock(&pg_mu);
    while (pg_done < n) pthread_cond_wait(&pg_cv, &pg_mu);
    pthread_mutex_unlock(&pg_mu);
    return pg_sum;
}
/* a comparator that only compares bytes (memcmp), handed to libc's qsort */
typedef struct { const char *s; size_t n; } pg_name;
static int pg_cmp(const void *a, const void *b) {
    const pg_name *x = a, *y = b;
    size_t n = x->n < y->n ? x->n : y->n;
    int c = n ? memcmp(x->s, y->s, n) : 0;
    return c ? c : (x->n < y->n ? -1 : x->n > y->n);
}
/* the words of s (split at spaces) sorted, joined by commas */
static vu_str sorted_words(const vu_str *s) {
    pg_name w[64];
    size_t nw = 0, i = 0;
    while (i < (size_t)s->len && nw < 64) {
        while (i < (size_t)s->len && s->data[i] == ' ') i++;
        size_t st = i;
        while (i < (size_t)s->len && s->data[i] != ' ') i++;
        if (i > st) { w[nw].s = (const char *)s->data + st; w[nw].n = i - st; nw++; }
    }
    qsort(w, nw, sizeof(pg_name), pg_cmp);
    vu_str r = vu_str_from("", 0);
    for (size_t k = 0; k < nw; k++) {
        if (k) vu_str_cat_bytes(&r, (const uint8_t *)",", 1);
        vu_str_cat_bytes(&r, (const uint8_t *)w[k].s, (int64_t)w[k].n);
    }
    return r;
}
/* at exit: a Vu string made and written out */
static void pg_bye(void) {
    vu_str s = vu_str_from("plain exit function ran, ", 25);
    vu_str_cat_bytes(&s, (const uint8_t *)"done\n", 5);
    ssize_t wr = write(1, s.data, (size_t)s.len);
    (void)wr;
    drop_Str(&s);
}
static int64_t plain_at_end(void) { pg_exit_count++; return atexit(pg_bye); }
