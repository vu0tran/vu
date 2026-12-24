/* The model test of vu_ndot: ndot_model.sh puts the runtime's function where the mark is. */
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
/*@KERNEL@*/
static uint64_t rs = 88172645463325252ull;
static uint64_t rnd(void) { rs ^= rs << 13; rs ^= rs >> 7; rs ^= rs << 17; return rs; }
static int64_t model(const void *pa, unsigned wa, const void *pb, unsigned wb, int64_t n) {
    __int128 s = 0;
    for (int64_t i = 0; i < n; i++) {
        int64_t x, y;
        if (wa == 0) { int8_t v; memcpy(&v, (const char *)pa + i, 1); x = v; } else { int16_t v; memcpy(&v, (const char *)pa + 2 * i, 2); x = v; }
        if (wb == 0) { int8_t v; memcpy(&v, (const char *)pb + i, 1); y = v; } else { int16_t v; memcpy(&v, (const char *)pb + 2 * i, 2); y = v; }
        s += (__int128)x * y;
    }
    return (int64_t)s;
}
static void put(char *p, unsigned w, int64_t i, int64_t v, int mode) {
    if (w == 0) {
        /* (random: any byte; otherwise the value brought into a byte, the smallest as -128) */
        int8_t b = mode == 0 ? (int8_t)(uint8_t)v : v < -128 ? -128 : v > 127 ? 127 : (int8_t)v;
        memcpy(p + i, &b, 1);
    } else { int16_t h = (int16_t)v; memcpy(p + 2 * i, &h, 2); }
}
int main(int argc, char **argv) {
    long cases = argc > 1 ? atol(argv[1]) : 200000, bad = 0;
    for (long c = 0; c < cases; c++) {
        unsigned wa = rnd() & 1, wb = rnd() & 1;
        int64_t n = rnd() % 8 == 0 ? (int64_t)(rnd() % 600) : (int64_t)(rnd() % 70);
        if (c % 20000 == 7) n = 32768 * 2 + (int64_t)(rnd() % 40);
        if (c % 50000 == 11) n = 16 * 16384 + 16 + (int64_t)(rnd() % 40);
        int off_a = (int)(rnd() % 5), off_b = (int)(rnd() % 5);
        char *ba = malloc((size_t)((n + off_a) << wa) + 1), *bb = malloc((size_t)((n + off_b) << wb) + 1);
        /* (the element after the last is not part of the buffer the kernel may read: the +1 byte is
           only there so that malloc(0) isn't asked for; an 8- or 16-wide read past n would cross it) */
        char *pa = ba + ((size_t)off_a << wa), *pb = bb + ((size_t)off_b << wb);
        int mode = (int)(rnd() % 4);
        /* (once: bytes, every product the largest, enough of them to pass 32 bits in one lane of the
           kernel's partial sums were they not taken out every 2^14 steps) */
        if (c == 3) { free(ba); free(bb); wa = wb = 0; mode = 1; n = 16 * 65536 + 37; off_a = off_b = 0; ba = malloc((size_t)n + 1); bb = malloc((size_t)n + 1); pa = ba; pb = bb; }
        for (int64_t i = 0; i < n; i++) {
            int64_t x, y;
            if (mode == 0) { x = (int64_t)(rnd() % 65536) - 32768; y = (int64_t)(rnd() % 65536) - 32768; }
            else if (mode == 1) { x = -32768; y = -32768; }
            else if (mode == 2) { x = rnd() & 1 ? 32767 : -32768; y = rnd() & 1 ? 32767 : -32768; }
            else { x = (int64_t)(rnd() % 7) - 3; y = (int64_t)(rnd() % 7) - 3; }
            put(pa, wa, i, x, mode); put(pb, wb, i, y, mode);
        }
        int64_t got = vu_ndot(pa, wa, pb, wb, n), want = model(pa, wa, pb, wb, n);
        if (got != want && bad++ < 5) printf("DIFF wa=%u wb=%u n=%lld mode=%d got=%lld want=%lld\n", wa, wb, (long long)n, mode, (long long)got, (long long)want);
        free(ba); free(bb);
    }
    printf("%ld cases, %ld differ\n", cases, bad);
    return bad != 0;
}
