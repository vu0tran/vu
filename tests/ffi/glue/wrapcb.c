/* Test glue for the runtime's wrappers (rt/ffi.c): threads started with vu_thread_create, a function
   given to vu_atexit, and VU_CALLBACK functions called by code not built for the program (libc's
   qsort, and vx_foreign below), each making and dropping Vu strings (the thread's pools). The program
   keeps the mode where each thread's table is in a register (VU_FTL_X28) on macOS arm64. */
#include <pthread.h>
#include <unistd.h>
#include <stdlib.h>
#include <string.h>
/* 1 where the program has that mode or the machine has no such mode; 0 if it was turned off */
#if defined(__has_feature)
#if __has_feature(address_sanitizer) || __has_feature(thread_sanitizer)
#define VU_TEST_SAN 1   /* (a sanitizer's build: glue never keeps x28 there) */
#endif
#endif
static int64_t wrap_mode(void) {
#if defined(VU_FTL_X28) || defined(VU_TEST_SAN) || !(defined(__APPLE__) && defined(__aarch64__))
    return 1;
#else
    return 0;
#endif
}
/* (some work with Vu strings: long enough to come from the pools, not kept inline) */
static int64_t vx_work(int64_t k) {
    int64_t h = k;
    for (int i = 0; i < 200; i++) {
        char buf[96];
        int n = 40 + (int)((k + i) % 50);
        for (int j = 0; j < n; j++) buf[j] = (char)('a' + (j * 7 + i + (int)k) % 26);
        vu_str s = vu_str_from(buf, n);
        vu_str t = vu_str_from(buf + 3, n - 3);
        h = (h * 31 + s.len * 3 + t.data[0] + s.data[n - 1]) % 1000000007;
        drop_Str(&s);
        drop_Str(&t);
    }
    return h;
}
typedef struct { int64_t k, out; } vx_job;
static void *vx_thread(void *p) {
    vx_job *j = p;
    j->out = vx_work(j->k);
    return NULL;
}
/* n threads (at most 16), each doing vx_work: the sum of their results */
static int64_t thread_sum(int64_t n) {
    pthread_t t[16];
    vx_job jobs[16];
    if (n > 16) n = 16;
    for (int64_t i = 0; i < n; i++) {
        jobs[i].k = i;
        if (vu_thread_create(&t[i], NULL, vx_thread, &jobs[i]) != 0) return -1;
    }
    int64_t s = 0;
    for (int64_t i = 0; i < n; i++) { pthread_join(t[i], NULL); s = (s + jobs[i].out) % 1000000007; }
    return s;
}
/* Code that wasn't built with the program's flags: it puts its own value in the register the
   program keeps its table in, as any C library may, while it calls fn back (macOS arm64; elsewhere a
   plain call). It stands for code compiled apart, so it is made at run time, its instructions copied
   into a page of their own (the glue scan judges the glue's compiled object, where no instruction may
   name that register but the C compiler's own save and restore). */
#if defined(__APPLE__) && defined(__aarch64__)
#include <sys/mman.h>
#include <libkern/OSCacheControl.h>
static const uint32_t vx_code[] = {
    0xa9be7bfd, /* stp x29, x30, [sp, #-32]! */
    0xf9000bfc, /* (that register stored at [sp, #16]) */
    0xaa0003f0, /* mov x16, x0 */
    0xaa0103e0, /* mov x0, x1 */
    0xd280081c, /* (64 put in it) */
    0xd63f0200, /* blr x16 */
    0xf9400bfc, /* (and loaded back) */
    0xa8c27bfd, /* ldp x29, x30, [sp], #32 */
    0xd65f03c0, /* ret */
};
static int64_t vx_foreign(int64_t (*fn)(int64_t), int64_t arg) {
    void *p = mmap(NULL, 16384, PROT_READ | PROT_WRITE | PROT_EXEC, MAP_PRIVATE | MAP_ANON | MAP_JIT, -1, 0);
    if (p == MAP_FAILED) return -1;
    pthread_jit_write_protect_np(0);
    memcpy(p, vx_code, sizeof vx_code);
    pthread_jit_write_protect_np(1);
    sys_icache_invalidate(p, sizeof vx_code);
    int64_t r = ((int64_t (*)(int64_t (*)(int64_t), int64_t))p)(fn, arg);
    munmap(p, 16384);
    return r;
}
#else
__attribute__((noinline)) static int64_t vx_foreign(int64_t (*fn)(int64_t), int64_t arg) { return fn(arg); }
#endif
VU_CALLBACK(static, int64_t, vx_cb, (int64_t k), (k)) {
    return vx_work(k);
}
static int64_t foreign_call(int64_t k) {
    return vx_foreign(vx_cb, k);
}
/* the bytes of s sorted by libc's qsort, whose comparator makes Vu strings */
VU_CALLBACK(static, int, vx_cmp, (const void *a, const void *b), (a, b)) {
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
static vu_str sorted_text(const vu_str *s) {
    vu_str r = vu_str_from(s->data, s->len);
    if (r.len > 1) qsort(r.data, (size_t)r.len, 1, vx_cmp);
    return r;
}
/* at exit: a Vu string made and written out */
static void vx_bye(void) {
    vu_str s = vu_str_from("exit function ran with its own strings, ", 40);
    vu_str_cat_bytes(&s, (const uint8_t *)"done\n", 5);
    ssize_t w = write(1, s.data, (size_t)s.len);
    (void)w;
    drop_Str(&s);
}
static int64_t at_end(void) { return vu_atexit(vx_bye); }
