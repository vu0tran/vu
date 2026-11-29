// The hand-tuned C versions of the intent benchmarks share this: the same rows as gen.vu, and the
// algorithms each one picks between (a dense array when the keys' range is small, radix-partitioned
// hashing otherwise, a threshold heap for top-k).
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>

// TIMING=1 prints how long a phase took to stderr.
static double now(void) {
  struct timespec t;
  clock_gettime(CLOCK_MONOTONIC, &t);
  return t.tv_sec + t.tv_nsec * 1e-9;
}
static void lap(const char *what, double *t) {
  double x = now();
  if (getenv("TIMING")) fprintf(stderr, "%s %.4f s\n", what, x - *t);
  *t = x;
}

typedef struct { int64_t key, val; } Row;

static inline int64_t next(uint64_t *s) {
  *s = *s * 6364136223846793005ULL + 1442695040888963407ULL;
  return (int64_t)(*s >> 16);
}

static inline int64_t scatter(int64_t x) { return (int64_t)(((uint64_t)x * 0x9E3779B97F4A7C15ULL) >> 20); }

static inline int64_t keyof(int64_t r, int mode) {
  if (mode == 0) return r % 1000;
  if (mode == 1) return r % 2000000;
  return scatter(r % 2000000);
}

static Row *gen(size_t n, int mode) {
  Row *rows = malloc(n * sizeof(Row) + 1);
  uint64_t seed = 42;
  for (size_t i = 0; i < n; i++) {
    int64_t r = next(&seed);
    rows[i].key = keyof(r, mode);
    rows[i].val = (r >> 24) % 1000;
  }
  return rows;
}

static inline uint64_t hmix(int64_t k) { return (uint64_t)k * 0x9E3779B97F4A7C15ULL; }

// Rows scattered into 2^bits partitions by the top bits of hmix(key): the partitions are laid end to
// end in *out, partition p from off[p] to off[p + 1].
static Row *partition(const Row *rows, size_t n, int bits, size_t **offp) {
  size_t np = (size_t)1 << bits;
  size_t *off = calloc(np + 1, sizeof(size_t));
  for (size_t i = 0; i < n; i++) off[(hmix(rows[i].key) >> (64 - bits)) + 1]++;
  for (size_t p = 0; p < np; p++) off[p + 1] += off[p];
  size_t *pos = malloc(np * sizeof(size_t));
  memcpy(pos, off, np * sizeof(size_t));
  Row *out = malloc(n * sizeof(Row) + 1);
  for (size_t i = 0; i < n; i++) {
    size_t p = hmix(rows[i].key) >> (64 - bits);
    out[pos[p]++] = rows[i];
  }
  free(pos);
  *offp = off;
  return out;
}

// LSD radix sort of (key, val) pairs by key (keys >= 0 below 2^kbits), 11 bits a pass.
static void radix_pairs(Row *a, size_t n, int kbits) {
  Row *tmp = malloc(n * sizeof(Row) + 1), *src = a, *dst = tmp;
  for (int sh = 0; sh < kbits; sh += 11) {
    size_t cnt[2049] = {0};
    for (size_t i = 0; i < n; i++) cnt[((uint64_t)src[i].key >> sh & 2047) + 1]++;
    for (int b = 0; b < 2048; b++) cnt[b + 1] += cnt[b];
    for (size_t i = 0; i < n; i++) dst[cnt[(uint64_t)src[i].key >> sh & 2047]++] = src[i];
    Row *t = src; src = dst; dst = t;
  }
  if (src != a) memcpy(a, src, n * sizeof(Row));
  free(tmp);
}

static void minmax(const Row *rows, size_t n, int64_t *lo, int64_t *hi) {
  int64_t a = INT64_MAX, b = INT64_MIN;
  for (size_t i = 0; i < n; i++) {
    int64_t k = rows[i].key;
    a = k < a ? k : a;
    b = k > b ? k : b;
  }
  *lo = a; *hi = b;
}
