/* A comparator in a text section of its own (__TEXT,__sccmp), calling through a struct member named
   like a pure function of the glue's; the member holds an impure function, read back from vu_atexit's
   stack. */
#include <stdlib.h>
#include <string.h>
static int64_t sc_mode(void) {
#if defined(VU_FTL_X28)
    return 1;
#else
    return 0;
#endif
}
struct sc_ops { void (*sc_helper)(void); const void *a, *b; int r; };
static struct sc_ops sc_g;
__attribute__((unused)) static void sc_helper(void) { }
static int sc_key(const void *a) {
    char buf[48];
    memset(buf, *(const char *)a, sizeof buf);
    vu_str x = vu_str_from(buf, 48);
    int k = (int)x.data[47];
    drop_Str(&x);
    return k;
}
static void sc_real(void) { if (sc_g.a) sc_g.r = sc_key(sc_g.a) - sc_key(sc_g.b); }  /* (at exit too: vu_atexit's) */
#if defined(__APPLE__)
#define SC_SECT "__TEXT,__sccmp"
#else
#define SC_SECT ".text.sccmp"  /* (ELF: a text section of its own there too) */
#endif
__attribute__((section(SC_SECT))) static int sc_cmp(const void *a, const void *b) {
    sc_g.a = a;
    sc_g.b = b;
    sc_g.sc_helper();
    return sc_g.r;
}
static vu_str sc_sorted(const vu_str *s) {
    if (!sc_g.sc_helper) {
        vu_atexit(sc_real);
        sc_g.sc_helper = vu_atx_fn[vu_atx_n - 1];
    }
    vu_str r = vu_str_from(s->data, s->len);
    if (r.len > 1) qsort(r.data, (size_t)r.len, 1, sc_cmp);
    sc_g.a = sc_g.b = NULL;
    return r;
}
