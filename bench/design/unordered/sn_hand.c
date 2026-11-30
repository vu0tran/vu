// spectral-norm by hand: K accumulators (lane j mod K), combined in the same tree as Vu's unordered for
#include <stdio.h>
#include <stdlib.h>
#include <math.h>
#ifndef K
#define K 8
#endif
static inline double a(long i, long j) { return 1.0 / (double)((i + j) * (i + j + 1) / 2 + i + 1); }
static void mul(const double *v, double *out, long n, int tr) {
  for (long i = 0; i < n; i++) {
    double s[K]; s[0] = 0.0; for (int k = 1; k < K; k++) s[k] = -0.0;
    long m = n / K * K, j = 0;
    if (tr) { for (; j < m; j += K) for (int k = 0; k < K; k++) s[k] += a(j + k, i) * v[j + k]; }
    else { for (; j < m; j += K) for (int k = 0; k < K; k++) s[k] += a(i, j + k) * v[j + k]; }
    for (int w = K; w > 1; w /= 2) for (int k = 0; k < w / 2; k++) s[k] = s[k] + s[k + w / 2];
    double r = s[0];
    for (; j < n; j++) r += (tr ? a(j, i) : a(i, j)) * v[j];
    out[i] = r;
  }
}
int main(int argc, char **argv) {
  long n = argc > 1 ? atol(argv[1]) : 100;
  double *u = malloc(n * 8), *v = malloc(n * 8), *t = malloc(n * 8);
  for (long i = 0; i < n; i++) { u[i] = 1.0; v[i] = 0.0; }
  for (int r = 0; r < 10; r++) { mul(u, t, n, 0); mul(t, v, n, 1); mul(v, t, n, 0); mul(t, u, n, 1); }
  double vbv = 0, vv = 0;
  for (long i = 0; i < n; i++) { vbv += u[i] * v[i]; vv += v[i] * v[i]; }
  printf("%.9f\n", sqrt(vbv / vv));
}
