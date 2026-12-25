/* The model test of vu_vf_dotn: vfdotn_model.sh puts the runtime's functions where the mark is. */
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
/*@KERNEL@*/
static uint64_t rs = 0x2545F4914F6CDD1Dull;
static uint64_t rnd(void) { rs ^= rs << 13; rs ^= rs >> 7; rs ^= rs << 17; return rs; }
static uint64_t mag(int64_t v) { return v < 0 ? 0 - (uint64_t)v : (uint64_t)v; }
int main(int argc, char **argv) {
    long cases = argc > 1 ? atol(argv[1]) : 200000, bad = 0, exact = 0;
    for (long c = 0; c < cases; c++) {
        unsigned wb = rnd() & 1;
        int64_t n = rnd() % 8 == 0 ? (int64_t)(rnd() % 300) : (int64_t)(rnd() % 40);
        int off_a = (int)(rnd() % 3), off_b = (int)(rnd() % 5);
        /* (buffers of exactly the elements' size: a read past the end is ASan's to report) */
        int64_t *ba = malloc((size_t)(n + off_a) * 8 + 1);
        char *bb = malloc((size_t)((n + off_b) << wb) + 1);
        int64_t *a = ba + off_a;
        char *pb = bb + ((size_t)off_b << wb);
        int ma = (int)(rnd() % 6), mb = (int)(rnd() % 4);
        uint64_t ora = 0, orb = 0, sum = 0;
        for (int64_t i = 0; i < n; i++) {
            int64_t x, y;
            if (ma == 0) x = (int64_t)(rnd() % 255) - 127;                                   /* small */
            else if (ma == 1) x = (int64_t)(rnd() % 4294967296ull) - 2147483648ll;            /* any 32 bits, the smallest too */
            else if (ma == 2) x = rnd() & 1 ? 2147483647 : -2147483647;                        /* the largest that fit */
            else if (ma == 3) x = rnd() % 16 == 0 ? (int64_t)rnd() : (int64_t)(rnd() % 2000) - 1000;   /* some past 32 bits */
            else if (ma == 4) x = rnd() % 32 == 0 ? INT64_MIN : (int64_t)(rnd() % 2000000) - 1000000;
            else x = (int64_t)(rnd() % 65536) - 32768;
            if (mb == 0) y = (int64_t)(rnd() % 65536) - 32768;
            else if (mb == 1) y = -32768;
            else if (mb == 2) y = rnd() & 1 ? 32767 : -32768;
            else y = (int64_t)(rnd() % 7) - 3;
            if (wb == 0) { int8_t v = mb == 0 ? (int8_t)(uint8_t)y : y < -128 ? -128 : y > 127 ? 127 : (int8_t)y; memcpy(pb + i, &v, 1); y = v; }
            else { int16_t v = (int16_t)y; memcpy(pb + 2 * i, &v, 2); y = v; }
            a[i] = x;
            ora |= mag(x); orb |= mag(y);
            sum += (uint64_t)x * (uint64_t)y;
        }
        uint64_t b0 = rnd() % 4 == 0 ? rnd() % 1000 : 0, bound = b0;
        uint64_t got = vu_vf_dotn(a, pb, wb, n, &bound);
        int ok = 1;
        /* the bound is no less than any operand's magnitude (as an OR is), keeps what it held, and
           holds nothing past the operands' own bits but a narrow element's 16 */
        if ((bound & ora) != ora || (bound & b0) != b0) ok = 0;
        if (bound < orb && n > 0) { for (int64_t i = 0; i < n && ok; i++) { int64_t y = wb == 0 ? ((int8_t *)pb)[i] : 0; if (wb) { int16_t v; memcpy(&v, pb + 2 * i, 2); y = v; } if (mag(y) > bound) ok = 0; } }
        if (bound & ~(ora | b0 | 0xFFFF)) ok = 0;
        /* where the caller's test would pass (every magnitude within 32 bits), the sum is the sum */
        if (bound <= INT32_MAX) { exact++; if (got != sum) ok = 0; }
        if (!ok && bad++ < 5) printf("DIFF wb=%u n=%lld ma=%d mb=%d got=%llu want=%llu bound=%llx ora=%llx orb=%llx\n", wb, (long long)n, ma, mb, (unsigned long long)got, (unsigned long long)sum, (unsigned long long)bound, (unsigned long long)ora, (unsigned long long)orb);
        free(ba); free(bb);
    }
    printf("%ld cases (%ld with every value within 32 bits: the sum compared), %ld differ\n", cases, exact, bad);
    return bad != 0;
}
