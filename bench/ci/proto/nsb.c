#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <stdint.h>
static void nsieve(int64_t m) {
    uint64_t *f = malloc(((m + 63) / 64) * 8); memset(f, 0xff, ((m + 63) / 64) * 8);
    int64_t count = 0;
    for (int64_t i = 2; i < m; i++)
        if ((f[i >> 6] >> (i & 63)) & 1) {
            count++;
            for (int64_t j = i + i; j < m; j += i) f[j >> 6] &= ~((uint64_t)1 << (j & 63));
        }
    printf("Primes up to %8lld %8lld\n", (long long)m, (long long)count);
    free(f);
}
static void nsieve8(int64_t m) {
    char *f = malloc(m); memset(f, 1, m);
    int64_t count = 0;
    for (int64_t i = 2; i < m; i++)
        if (f[i]) { count++; for (int64_t j = i + i; j < m; j += i) f[j] = 0; }
    printf("Primes up to %8lld %8lld\n", (long long)m, (long long)count);
    free(f);
}
int main(int c, char **v) { int n = c > 1 ? atoi(v[1]) : 4; int bits = c > 2; for (int i = 0; i < 3; i++) { if (bits) nsieve(10000LL << (n - i)); else nsieve8(10000LL << (n - i)); } }
