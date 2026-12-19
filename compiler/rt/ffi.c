/* The C side of extern blocks (SPEC.md, Calling C). A glue file can use these, vu_str, and
   vu_errf(fmt, ...) to build error messages. */
/* Inside a par loop? Only programs with par loops are built with OpenMP (VU_PAR is defined then;
   without an OpenMP compiler, as Apple's clang without libomp, par loops run on one thread). */
#if defined(VU_PAR) && defined(_OPENMP)
#include <omp.h>
#define vu_in_par() omp_in_parallel()
#elif defined(VU_PAR)
#define vu_in_par() vu_par_inside   /* (Vu's pool) */
#else
#define vu_in_par() 0
#endif
/* A new Str holding a copy of n bytes at p. */
static vu_str vu_str_from(const void *p, int64_t n) {
    vu_str s = {0};
    if (n > 0) vu_str_cat_bytes(&s, (const uint8_t *)p, n);
    return s;
}
/* A NUL-terminated copy of s for C APIs (free it with free()); NULL if s contains a zero byte. */
static char *vu_cstr(const vu_str *s) {
    if (s->len && memchr(s->data, 0, (size_t)s->len)) return NULL;
    char *p = (char *)vu_malloc((size_t)s->len + 1);
    if (s->len) memcpy(p, s->data, (size_t)s->len);
    p[s->len] = 0;
    return p;
}
__attribute__((noreturn, cold, noinline)) VU_ONCE void vu_ffi_in_par(const char *fn, int line);
#ifndef VU_PART
__attribute__((noreturn, cold, noinline)) VU_ONCE void vu_ffi_in_par(const char *fn, int line) {
    char m[300];
    int n = snprintf(m, sizeof m, "%.200s() is C code, which can't be called inside a par loop", fn);
    vu_panic(line, m, n);
}
#endif
/* A call in a par loop's own body: asked each time. */
static inline void vu_ffi_here(const char *fn, int line) {
    if (vu_in_par()) vu_ffi_in_par(fn, line);
}
/* Any other call: its function asked once, at its start (OpenMP only while some par loop runs), since
   whether a frame runs inside a par loop doesn't change while it runs. */
__attribute__((noinline)) VU_ONCE bool vu_ffi_par_slow(void);
#ifndef VU_PART
__attribute__((noinline)) VU_ONCE bool vu_ffi_par_slow(void) { return vu_in_par(); }
#endif
static inline bool vu_ffi_par_entry(void) {
    return __atomic_load_n(&vu_par_live, __ATOMIC_RELAXED) != 0 && vu_ffi_par_slow();
}
#define VU_FFI_ENTRY const bool vu_inpar = vu_ffi_par_entry()
/* A function no par loop can reach (ffi_reach in c5_build.vu): no check. */
#define VU_FFI_OFF const bool vu_inpar = false
#define VU_FFI_CK(fn, line) (vu_inpar ? vu_ffi_in_par(fn, line) : (void)0)
__attribute__((noreturn)) static void vu_ffi_null(const char *fn, int line) {
    char m[300];
    int n = snprintf(m, sizeof m, "%.200s() returned no handle (NULL) without reporting an error", fn);
    vu_panic(line, m, n);
}/* Glue whose code C calls back: a thread it starts, a function run at exit, or a function it hands to
   a library (a sort's comparator, a callback of a library it loads with dlopen). On macOS arm64 a
   program may keep each thread's table of thread-locals in register x28 (VU_FTL_X28 in runtime.c), and
   code not built with -ffixed-x28 (libc, a loaded library) may hold anything there when it calls the
   glue. These set x28 for the code they run and give the caller's back after; elsewhere they are the
   plain call. vu build keeps the x28 mode for a program whose glue starts threads and registers exit
   functions only through them, and hands a library only functions written with VU_CALLBACK, or
   ones that touch no thread state (glue_choose in c5_build.vu, on the glue as the C compiler sees it).
   - vu_thread_create(&t, attr, fn, arg): pthread_create, with fn run with x28 set.
   - vu_atexit(fn): atexit, with fn run with x28 set.
   - VU_CALLBACK(static, int, name, (int a, void *p), (a, p)) { ...body... }, and VU_CALLBACK_VOID(static,
     name, (params), (args)) for none: a function that sets x28 around its body.
   When the program keeps x28 (-DVU_X28_GLUE), the glue's own calls of pthread_create and atexit are
   made the first two by macros around its #includes (c5_build.vu), so glue written for plain C keeps it. */
#define VU_CALLBACK(L, R, name, params, args) VU_X28_FN(L, R, name, params, args)
#define VU_CALLBACK_VOID(L, name, params, args) VU_X28_VOID(L, name, params, args)
#ifndef __wasi__
typedef struct { void *(*fn)(void *); void *arg; } vu_gthr;
VU_X28_FN(static, void *, vu_gthr_main, (void *p), (p)) {
    vu_gthr t = *(vu_gthr *)p;
    free(p);
    return t.fn(t.arg);
}
__attribute__((unused)) static int vu_thread_create(pthread_t *t, const pthread_attr_t *attr, void *(*fn)(void *), void *arg) {
    vu_gthr *g = (vu_gthr *)malloc(sizeof *g);
    if (!g) return ENOMEM;
    g->fn = fn;
    g->arg = arg;
    int rc = pthread_create(t, attr, vu_gthr_main, g);
    if (rc != 0) free(g);
    return rc;
}
#endif
/* vu_atexit: the functions, newest last, in a stack that grows (one for the whole program: a glue
   header is in every part of a split build, so its parts share the stack part 0 defines). Each call
   registers vu_atx_run with atexit once more and pushes fn, under a lock, so the stack's order is
   the registrations' order; at exit each run of vu_atx_run (the C library runs them newest first)
   pops the newest and runs it with x28 set. So the glue's exit functions run in the order they would
   have, among the others registered with atexit, and as many can be registered as atexit takes. */
#ifdef VU_PART
extern void (**vu_atx_fn)(void);
extern int vu_atx_n, vu_atx_cap, vu_atx_lock;
#else
__attribute__((visibility("hidden"))) void (**vu_atx_fn)(void);
__attribute__((visibility("hidden"))) int vu_atx_n, vu_atx_cap, vu_atx_lock;
#endif
static void vu_atx_take(void) { while (__atomic_exchange_n(&vu_atx_lock, 1, __ATOMIC_ACQUIRE)) { } }
static void vu_atx_give(void) { __atomic_store_n(&vu_atx_lock, 0, __ATOMIC_RELEASE); }
VU_X28_VOID(static, vu_atx_run, (void), ()) {
    vu_atx_take();
    void (*fn)(void) = vu_atx_n > 0 ? vu_atx_fn[--vu_atx_n] : NULL;
    vu_atx_give();
    if (fn) fn();
}
__attribute__((unused)) static int vu_atexit(void (*fn)(void)) {
    vu_atx_take();
    if (vu_atx_n == vu_atx_cap) {
        int cap = vu_atx_cap ? 2 * vu_atx_cap : 16;
        void (**t)(void) = (void (**)(void))realloc(vu_atx_fn, (size_t)cap * sizeof *t);
        if (!t) { vu_atx_give(); return -1; }
        vu_atx_fn = t;
        vu_atx_cap = cap;
    }
    vu_atx_fn[vu_atx_n++] = fn;
    int rc = atexit(vu_atx_run);
    if (rc != 0) vu_atx_n--;
    vu_atx_give();
    return rc;
}
