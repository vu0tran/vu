/* How many Float divisions a core finishes per nanosecond, one value at a time and two at a time.
   out[i] = a[i] / b[i] over arrays that fit in the first-level cache, so the divider is the limit.
   Built twice from this file: -DSCALAR with the vectorizer off, and without it with NEON's
   two-lane division written out. */
#include <stdio.h>
#include <stdlib.h>
#include <time.h>
#include <arm_neon.h>
#define N 2048
static double a[N], b[N], out[N];
__attribute__((noinline)) static void pass(void) {
#ifdef SCALAR
    for (int i = 0; i < N; i++) out[i] = a[i] / b[i];
#else
    for (int i = 0; i < N; i += 2) vst1q_f64(out + i, vdivq_f64(vld1q_f64(a + i), vld1q_f64(b + i)));
#endif
}
int main(int argc, char **argv) {
    int reps = argc > 1 ? atoi(argv[1]) : 200000;
    for (int i = 0; i < N; i++) { a[i] = 1.0 + i * 0.37; b[i] = 3.0 + i * 1.91; }
    struct timespec t0, t1;
    clock_gettime(CLOCK_MONOTONIC, &t0);
    for (int r = 0; r < reps; r++) { pass(); __asm__ volatile("" ::: "memory"); }
    clock_gettime(CLOCK_MONOTONIC, &t1);
    double ns = (t1.tv_sec - t0.tv_sec) * 1e9 + (t1.tv_nsec - t0.tv_nsec);
    double s = 0; for (int i = 0; i < N; i++) s += out[i];
    printf("%.3f ns per division (checksum %.6f)\n", ns / ((double)reps * N), s);
    return 0;
}
