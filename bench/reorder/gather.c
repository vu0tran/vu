/* Prototype: s += ys[ix[i]] over a big list, in three orders. Usage: gather LEN Q VARIANT
   (plain: 8 partial sums in pass order, as an unordered loop runs; pf: in pass order, ys[ix[i + 16]]
   prefetched; pB: ix partitioned by its top B bits (of LEN's), then gathered in that order). */
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>
static double now(void) { struct timespec t; clock_gettime(CLOCK_MONOTONIC, &t); return t.tv_sec + t.tv_nsec * 1e-9; }
int main(int argc, char **argv) {
    int64_t len = atoll(argv[1]), q = atoll(argv[2]);
    const char *v = argv[3];
    int64_t *ys = malloc(len * 8), *ix = malloc(q * 8);
    uint64_t x = 12345;
    for (int64_t i = 0; i < len; i++) ys[i] = i * 3 + 1;
    for (int64_t i = 0; i < q; i++) { x = x * 6364136223846793005ULL + 1442695040888963407ULL; ix[i] = (int64_t)((x >> 11) % (uint64_t)len); }
    double t0 = now();
    int64_t s = 0;
    if (!strcmp(v, "plain")) {
        int64_t p[8] = {0};
        int64_t i = 0;
        for (; i + 8 <= q; i += 8) for (int k = 0; k < 8; k++) p[k] += ys[ix[i + k]];
        for (int k = 0; k < 8; k++) s += p[k];
        for (; i < q; i++) s += ys[ix[i]];
    } else if (!strcmp(v, "pf")) {
        for (int64_t i = 0; i < q; i++) { if (i + 16 < q) __builtin_prefetch(&ys[ix[i + 16]]); s += ys[ix[i]]; }
    } else {
        int pb = atoi(v + 1);
        int r = 64 - __builtin_clzll((uint64_t)len - 1);
        int sh = r > pb ? r - pb : 0;
        int64_t P = (int64_t)1 << pb;
        int64_t *cnt = calloc(P + 1, 8), *buf = malloc(q * 8);
        for (int64_t i = 0; i < q; i++) cnt[((uint64_t)ix[i] >> sh) + 1]++;
        for (int64_t p = 0; p < P; p++) cnt[p + 1] += cnt[p];
        for (int64_t i = 0; i < q; i++) buf[cnt[(uint64_t)ix[i] >> sh]++] = ix[i];
        for (int64_t i = 0; i < q; i++) { if (i + 16 < q) __builtin_prefetch(&ys[buf[i + 16]]); s += ys[buf[i]]; }
    }
    fprintf(stderr, "lookup loop %.3f s\n", now() - t0);
    printf("%lld\n", (long long)s);
}
