// Microbenchmark: the runtime's scalar fill against a branch-free 8-byte decode, on real field inputs.
#include <stdint.h>
#include <stdbool.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>
#include <libproc.h>
typedef struct { uint8_t *data; int64_t len; int64_t cap; } vu_str;
static inline bool vu_is_ws(uint8_t c) { return c == ' ' || (c >= '\t' && c <= '\r'); }
static inline int64_t vu_ws_skip(const uint8_t *d, int64_t i, int64_t n, bool ws) { while (i < n && vu_is_ws(d[i]) == ws) i++; return i; }
typedef struct { int64_t value; bool valid; } vu_word_int;
static inline __attribute__((always_inline)) bool vu_word_next(const vu_str *s, int64_t *pos, vu_str *word, vu_word_int *num) {
    uint8_t *d = s->data;
    int64_t i = *pos, n = s->len;
    if (i == n) return false;
    int64_t start = i, digits = i;
    bool neg = false;
    uint64_t v = (unsigned)d[i] - '0';
    if (v <= 9) ++i;
    else if (d[i] == '-') { neg = true; digits = ++i; v = 0; }
    else {
        while (i < n && vu_is_ws(d[i])) ++i;
        if (i == n) return false;
        start = i;
        neg = d[i] == '-';
        if (neg || d[i] == '+') ++i;
        digits = i;
        v = 0;
    }
    while (i < n) {
        unsigned c = (unsigned)d[i] - '0';
        if (c > 9) {
            if (!vu_is_ws(d[i])) { i = vu_ws_skip(d, i, n, false); digits = i; }
            break;
        }
        v = v * 10 + c;
        ++i;
    }
    uint64_t count = (uint64_t)(i - digits);
    bool valid = count - 1 < 18;
    *word = (vu_str){d + start, i - start, -1};
    *pos = i + (i < n);
    *num = (vu_word_int){(int64_t)(neg ? 0 - v : v), valid};
    return true;
}
__attribute__((noinline)) static int64_t fill_old(const vu_str *s, int64_t *a, int64_t *len, int64_t cap) {
    int64_t pos = 0, n = *len;
    while (n < cap) {
        vu_word_int num; vu_str word; int64_t next = pos;
        if (!vu_word_next(s, &next, &word, &num) || !num.valid) break;
        a[n++] = num.value;
        pos = next;
    }
    *len = n;
    return pos;
}
__attribute__((noinline)) static int64_t fill_new(const vu_str *s, int64_t *a, int64_t *len, int64_t cap) {
    int64_t pos = 0, n = *len;
    const uint8_t *d = s->data; int64_t end = s->len;
    while (n < cap) {
        if (__builtin_expect(end - pos >= 9, 1)) {
            uint64_t neg = d[pos] == '-';
            uint64_t x; memcpy(&x, d + pos + neg, 8);
            uint64_t t = x ^ 0x3030303030303030ULL;
            uint64_t m = ((t + 0x0606060606060606ULL) | t) & 0xF0F0F0F0F0F0F0F0ULL;
            if (__builtin_expect(m != 0, 1)) {
                unsigned sh = (unsigned)__builtin_ctzll(m) & 56;   /* 8 * digit count */
                uint8_t term = (uint8_t)(x >> sh);
                if (__builtin_expect(sh != 0 && vu_is_ws(term), 1)) {
                    uint64_t v = t << (64 - sh);
                    v = (v * 10 + (v >> 8)) & 0x00ff00ff00ff00ffULL;
                    v = (v * 100 + (v >> 16)) & 0x0000ffff0000ffffULL;
                    v = (uint32_t)v * 10000 + (v >> 32);
                    a[n++] = (int64_t)(neg ? 0 - v : v);
                    pos += (int64_t)(neg + (sh >> 3) + 1);
                    continue;
                }
            }
        }
        vu_word_int num; vu_str word; int64_t next = pos;
        if (!vu_word_next(s, &next, &word, &num) || !num.valid) break;
        a[n++] = num.value;
        pos = next;
    }
    *len = n;
    return pos;
}
static void snap(uint64_t *ins, uint64_t *cyc) { struct rusage_info_v4 ri; proc_pid_rusage(getpid(), RUSAGE_INFO_V4, (rusage_info_t *)&ri); *ins = ri.ri_instructions; *cyc = ri.ri_cycles; }
int main(int argc, char **argv) {
    FILE *f = fopen(argv[1], "rb"); fseek(f, 0, SEEK_END); long sz = ftell(f); fseek(f, 0, SEEK_SET);
    uint8_t *buf = malloc((size_t)sz); if (fread(buf, 1, (size_t)sz, f) != (size_t)sz) return 2; fclose(f);
    vu_str s = {buf, sz, sz};
    int64_t cap = sz / 2 + 16;
    int64_t *a = malloc((size_t)cap * 8), *b = malloc((size_t)cap * 8);
    memset(a, 1, (size_t)cap * 8); memset(b, 1, (size_t)cap * 8);
    int reps = 20;
    for (int which = 0; which < 2; which++) {
        int64_t *o = which ? b : a; int64_t len = 0, pos = 0;
        uint64_t i0, c0, i1, c1, bi = UINT64_MAX, bc = UINT64_MAX;
        for (int r = 0; r < reps; r++) {
            len = 0; snap(&i0, &c0);
            pos = which ? fill_new(&s, o, &len, cap) : fill_old(&s, o, &len, cap);
            snap(&i1, &c1);
            if (i1 - i0 < bi) bi = i1 - i0;
            if (c1 - c0 < bc) bc = c1 - c0;
        }
        printf("%s: tokens=%lld pos=%lld/%ld ins/token=%.1f cyc/token=%.1f\n", which ? "swar  " : "scalar", (long long)len, (long long)pos, sz, (double)bi / (double)len, (double)bc / (double)len);
        if (which) { int64_t la = 0; fill_old(&s, a, &la, cap); if (la != len || memcmp(a, b, (size_t)len * 8)) { printf("MISMATCH\n"); return 1; } }
    }
    return 0;
}
