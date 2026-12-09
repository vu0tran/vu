/* Test glue: a library loaded with dlopen (the C library itself) is handed a comparator that makes Vu
   strings and isn't a VU_CALLBACK. The library may hold anything in the register the program keeps
   each thread's table in when it calls it, so the program must not keep it there (c5_build.vu). */
#include <dlfcn.h>
#include <stdlib.h>
#include <string.h>
/* 1 where the program doesn't keep the table in a register (VU_FTL_X28 not defined) */
static int64_t plain_mode(void) {
#if defined(VU_FTL_X28)
    return 0;
#else
    return 1;
#endif
}
static int neg_cmp(const void *a, const void *b) {
    char buf[48];
    memset(buf, *(const char *)a, sizeof buf);
    vu_str x = vu_str_from(buf, 48);
    memset(buf, *(const char *)b, sizeof buf);
    vu_str y = vu_str_from(buf, 48);
    int c = (int)x.data[47] - (int)y.data[47];
    drop_Str(&x);
    drop_Str(&y);
    return c;
}
typedef void (*neg_sort_fn)(void *, size_t, size_t, int (*)(const void *, const void *));
static vu_str sorted_loaded(const vu_str *s) {
    static void *loaded = NULL;   /* (tasks on several threads: loaded once each, kept atomically) */
    neg_sort_fn sortf = NULL;
    void *f = __atomic_load_n(&loaded, __ATOMIC_ACQUIRE);
    if (!f) {
        const char *names[] = {"libc.so.6", "/usr/lib/libSystem.B.dylib", NULL};
        void *h = NULL;
        for (int i = 0; names[i] && !h; i++) h = dlopen(names[i], RTLD_NOW);
        if (h) f = dlsym(h, "qsort");
        if (f) __atomic_store_n(&loaded, f, __ATOMIC_RELEASE);
    }
    *(void **)&sortf = f;
    vu_str r = vu_str_from(s->data, s->len);
    if (r.len > 1) {
        if (sortf) sortf(r.data, (size_t)r.len, 1, neg_cmp);
        else qsort(r.data, (size_t)r.len, 1, neg_cmp);
    }
    return r;
}
