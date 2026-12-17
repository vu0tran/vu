/* Compile separately on a native accelerator host. This contains no user
   code. Charge allocation, transfers, launch and synchronization to the
   device. A host fallback is never evidence that a device is available. */
#include <stdint.h>
#include <stdlib.h>
#include <omp.h>

enum { N = 262144 };
#pragma omp declare target
static inline uint64_t mix(uint64_t x) {
    for (int j = 0; j < 128; ++j) x = (x * 1664525u + 1013904223u) ^ (x >> 13);
    return x;
}

#pragma omp end declare target

int main(void) {
    if (omp_get_num_devices() < 1) return 1;
    int host = 1;
    #pragma omp target map(from:host)
    { host = omp_is_initial_device(); }
    if (host) return 1;
    uint64_t *a = malloc(N * sizeof *a), *b = malloc(N * sizeof *b);
    if (!a || !b) { free(a); free(b); return 1; }
    int wins = 0;
    for (int pass = 0; pass < 3; ++pass) {
        for (int i = 0; i < N; ++i) a[i] = b[i] = (uint64_t)i + (uint64_t)pass;
        double start = omp_get_wtime();
        for (int i = 0; i < N; ++i) a[i] = mix(a[i]);
        double mid = omp_get_wtime();
        #pragma omp target teams distribute parallel for map(tofrom:b[0:N])
        for (int i = 0; i < N; ++i) b[i] = mix(b[i]);
        double end = omp_get_wtime();
        for (int i = 0; i < N; ++i)
            if (a[i] != b[i]) { free(a); free(b); return 1; }
        if (end - mid < 0.75 * (mid - start)) ++wins;
    }
    free(a);
    free(b);
    return wins >= 2 ? 0 : 1;
}
