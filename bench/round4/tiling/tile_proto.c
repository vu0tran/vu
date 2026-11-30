/* The C prototype behind NOTES.md's tile sizes: rows as separate allocations, as Vu and Rust have them.
   cc -O3 -mcpu=native -ffp-contract=off tile_proto.c -o tp; R=REPS ./tp VARIANT N [BI BJ BK]
   0 matmul i, j, k; 1 i, k, j; 2-4 i, k, j tiled; 10 transpose; 11, 14, 15 transpose tiled (j, i or
   i inner); 12 a[i][j] += b[j][i]; 13 tiled. */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>
typedef struct { double *data; long len, cap; } LF;
static double now(void) { struct timespec t; clock_gettime(CLOCK_MONOTONIC, &t); return t.tv_sec + t.tv_nsec * 1e-9; }
static LF *mat(long n, long seed) {
  LF *m = malloc(sizeof(LF) * n); unsigned long x = seed;
  for (long i = 0; i < n; i++) { m[i].data = malloc(8 * n); m[i].len = m[i].cap = n;
    for (long j = 0; j < n; j++) { x = x * 6364136223846793005ul + 1442695040888963407ul; m[i].data[j] = (double)(((long)x >> 33) % 1000) / 7.0; } }
  return m;
}
static double sum(LF *c, long n) { double s = 0; for (long i = 0; i < n; i++) for (long j = 0; j < n; j++) s += c[i].data[j] * (double)((i * 31 + j) % 17); return s; }
#define MIN(a,b) ((a)<(b)?(a):(b))
int main(int argc, char **argv) {
  long n = atol(argv[2]); int v = atoi(argv[1]); long BI = argc > 3 ? atol(argv[3]) : 64, BJ = argc > 4 ? atol(argv[4]) : 64, BK = argc > 5 ? atol(argv[5]) : 64;
  LF *restrict a = mat(n, 1), *restrict b = mat(n, 2), *restrict c = mat(n, 3);
  int R = getenv("R") ? atoi(getenv("R")) : 1; double t0 = now(); for (int r = 0; r < R; r++) {
  if (v == 0) { for (long i = 0; i < n; i++) for (long j = 0; j < n; j++) for (long k = 0; k < n; k++) c[i].data[j] += a[i].data[k] * b[k].data[j]; }
  else if (v == 1) { for (long i = 0; i < n; i++) for (long k = 0; k < n; k++) { double *restrict cr = c[i].data; double aik = a[i].data[k]; double *restrict br = b[k].data; for (long j = 0; j < n; j++) cr[j] += aik * br[j]; } }
  else if (v == 2) { /* ikj tiled on k and j */
    for (long kk = 0; kk < n; kk += BK) for (long jj = 0; jj < n; jj += BJ) for (long i = 0; i < n; i++) for (long k = kk; k < MIN(kk + BK, n); k++) {
      double *restrict cr = c[i].data; double aik = a[i].data[k]; double *restrict br = b[k].data; for (long j = jj; j < MIN(jj + BJ, n); j++) cr[j] += aik * br[j]; } }
  else if (v == 3) { /* all three tiled: ii kk jj, point ikj */
    for (long ii = 0; ii < n; ii += BI) for (long kk = 0; kk < n; kk += BK) for (long jj = 0; jj < n; jj += BJ) for (long i = ii; i < MIN(ii + BI, n); i++) for (long k = kk; k < MIN(kk + BK, n); k++) {
      double *restrict cr = c[i].data; double aik = a[i].data[k]; double *restrict br = b[k].data; for (long j = jj; j < MIN(jj + BJ, n); j++) cr[j] += aik * br[j]; } }
  else if (v == 4) { /* jj outer, then i, k, j */
    for (long jj = 0; jj < n; jj += BJ) for (long kk = 0; kk < n; kk += BK) for (long i = 0; i < n; i++) for (long k = kk; k < MIN(kk + BK, n); k++) {
      double *restrict cr = c[i].data; double aik = a[i].data[k]; double *restrict br = b[k].data; for (long j = jj; j < MIN(jj + BJ, n); j++) cr[j] += aik * br[j]; } }
  else if (v == 10) { for (long i = 0; i < n; i++) for (long j = 0; j < n; j++) c[j].data[i] = a[i].data[j]; }
  else if (v == 11) { for (long ii = 0; ii < n; ii += BI) for (long jj = 0; jj < n; jj += BJ) for (long i = ii; i < MIN(ii + BI, n); i++) for (long j = jj; j < MIN(jj + BJ, n); j++) c[j].data[i] = a[i].data[j]; }
  else if (v == 14) { for (long ii = 0; ii < n; ii += BI) for (long jj = 0; jj < n; jj += BJ) for (long j = jj; j < MIN(jj + BJ, n); j++) for (long i = ii; i < MIN(ii + BI, n); i++) c[j].data[i] = a[i].data[j]; }
  else if (v == 15) { for (long jj = 0; jj < n; jj += BJ) for (long ii = 0; ii < n; ii += BI) for (long j = jj; j < MIN(jj + BJ, n); j++) for (long i = ii; i < MIN(ii + BI, n); i++) c[j].data[i] = a[i].data[j]; }
  else if (v == 12) { for (long i = 0; i < n; i++) for (long j = 0; j < n; j++) c[i].data[j] += a[j].data[i]; }
  else if (v == 13) { for (long ii = 0; ii < n; ii += BI) for (long jj = 0; jj < n; jj += BJ) for (long i = ii; i < MIN(ii + BI, n); i++) for (long j = jj; j < MIN(jj + BJ, n); j++) c[i].data[j] += a[j].data[i]; }
  } fprintf(stderr, "loop %.3f s\n", now() - t0);
  printf("%.17g\n", sum(c, n));
}
