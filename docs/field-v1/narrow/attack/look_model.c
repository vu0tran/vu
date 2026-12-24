/* The model test of the look at an [Int] kept narrow: look_model.sh puts the runtime's functions
   where the mark is. */
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
typedef struct { void *p; int64_t len, cap; } vu_nl;
#define VU_ONCE static
/*@RUNTIME@*/
static uint64_t rs = 0x9E3779B97F4A7C15ull;
static uint64_t rnd(void) { rs ^= rs << 13; rs ^= rs >> 7; rs ^= rs << 17; return rs; }
static int64_t edge(unsigned w) {
    /* a value that needs width w, often at its very edge */
    static const int64_t top[4] = { 127, 32767, 2147483647, INT64_MAX };
    int64_t hi = top[w], lo = -hi - 1;
    switch (rnd() % 6) {
    case 0: return hi;
    case 1: return lo;
    case 2: return w ? top[w - 1] + 1 : 0;      /* the smallest that needs this width */
    case 3: return w ? -top[w - 1] - 2 : -1;
    case 4: return (int64_t)(rnd() % 7) - 3;
    default: { uint64_t r = rnd(); return w == 3 ? (int64_t)r : lo + (int64_t)(r % ((uint64_t)hi - (uint64_t)lo + 1)); }
    }
}
static unsigned need(int64_t v) { return v >= -128 && v <= 127 ? 0 : v >= -32768 && v <= 32767 ? 1 : v >= -2147483648LL && v <= 2147483647LL ? 2 : 3; }
static int64_t at(const void *p, unsigned w, int64_t i) {
    if (w == 0) { int8_t v; memcpy(&v, (const char *)p + i, 1); return v; }
    if (w == 1) { int16_t v; memcpy(&v, (const char *)p + 2 * i, 2); return v; }
    if (w == 2) { int32_t v; memcpy(&v, (const char *)p + 4 * i, 4); return v; }
    int64_t v; memcpy(&v, (const char *)p + 8 * i, 8); return v;
}
int main(int argc, char **argv) {
    long cases = argc > 1 ? atol(argv[1]) : 100000, bad = 0;
    for (long c = 0; c < cases; c++) {
        static const int64_t around[] = { 31, 32, 33, 63, 64, 65, 1023, 1024, 1025, 2047, 2048, 2080, 3072 + 17 };
        int64_t n = rnd() % 4 ? (int64_t)(rnd() % 200) : around[rnd() % 13];
        unsigned w = (unsigned)(rnd() % 4);            /* most values need at most w */
        int which = (int)(rnd() % 2);                  /* 0: vu_nl_look, 1: vu_nl_look12 */
        int64_t *src = malloc((size_t)n * 8 + 1), *keep = malloc((size_t)n * 8 + 1);
        int64_t lo = 0, hi = 0;
        for (int64_t i = 0; i < n; i++) src[i] = edge((unsigned)(rnd() % (w + 1)));
        if (n > 0 && rnd() % 3 == 0) src[rnd() % (uint64_t)n] = edge((unsigned)(rnd() % 4));   /* one that may be wider */
        for (int64_t i = 0; i < n; i++) { if (src[i] < lo) lo = src[i]; if (src[i] > hi) hi = src[i]; }
        unsigned want = need(lo) > need(hi) ? need(lo) : need(hi);
        memcpy(keep, src, (size_t)n * 8);
        if (vu_nl_span(src, n, 3) != want && bad++ < 5) printf("DIFF span n=%lld got %u want %u\n", (long long)n, vu_nl_span(src, n, 3), want);
        if (vu_nl_span(src, n, 2) != (want > 2 ? 2 : want) && bad++ < 5) printf("DIFF span to 2 n=%lld got %u want %u\n", (long long)n, vu_nl_span(src, n, 2), want > 2 ? 2 : want);
        vu_nl l = { src, n, n };
        unsigned got = which ? vu_nl_look12(&l) : vu_nl_look(&l);
        unsigned exp = want >= 3 || (which && want >= 2) ? 4 : want;
        int ok = got == exp && l.len == n && l.p == (void *)src && l.cap == (exp == 4 ? n : (n << 3) >> exp);
        for (int64_t i = 0; ok && i < n; i++) ok = at(l.p, exp == 4 ? 3 : exp, i) == keep[i];
        if (!ok && bad++ < 5) printf("DIFF look%s n=%lld width got %u want %u cap %lld\n", which ? "12" : "", (long long)n, got, exp, (long long)l.cap);
        free(src); free(keep);
    }
    printf("%ld cases, %ld differ\n", cases, bad);
    return bad != 0;
}
