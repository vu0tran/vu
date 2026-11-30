// distinct with the best algorithm for the keys, picked at run time: a bitmap when the keys' range
// is small; otherwise the keys are partitioned by the top bits of key - min and each partition's
// keys counted in a small hash set that stays in cache.
#include "best.h"

static size_t count_distinct(const Row *rows, size_t n) {
  if (n == 0) return 0;
  int64_t lo, hi;
  minmax(rows, n, &lo, &hi);
  uint64_t range = (uint64_t)hi - (uint64_t)lo + 1;
  size_t d = 0;
  if (range <= 64 * (uint64_t)n + 4096 && range <= ((uint64_t)1 << 32)) {
    uint64_t *bits = calloc(range / 64 + 1, 8);
    for (size_t i = 0; i < n; i++) {
      uint64_t k = rows[i].key - lo;
      bits[k >> 6] |= (uint64_t)1 << (k & 63);
    }
    for (size_t w = 0; w <= range / 64; w++) d += __builtin_popcountll(bits[w]);
    free(bits);
    return d;
  }
  int kbits = range == 0 ? 64 : 64 - __builtin_clzll(range - 1);
  int bits = 0;
  while (((size_t)1 << bits) * 8192 < n && bits < kbits) bits++;
  int shift = kbits - bits;
  size_t np = (size_t)1 << bits;
  size_t *off = calloc(np + 1, sizeof(size_t));
  for (size_t i = 0; i < n; i++) off[(((uint64_t)rows[i].key - lo) >> shift) + 1]++;
  for (size_t p = 0; p < np; p++) off[p + 1] += off[p];
  size_t *pos = malloc(np * sizeof(size_t));
  memcpy(pos, off, np * sizeof(size_t));
  uint64_t *part = malloc(n * sizeof(uint64_t) + 1);   // just the keys, as key - lo + 1
  for (size_t i = 0; i < n; i++) {
    uint64_t k = (uint64_t)rows[i].key - lo;
    part[pos[k >> shift]++] = k + 1;
  }
  free(pos);
  size_t maxc = 0;
  for (size_t p = 0; p < np; p++) if (off[p + 1] - off[p] > maxc) maxc = off[p + 1] - off[p];
  int lg = 4;
  while (((size_t)1 << lg) < 2 * maxc) lg++;
  uint64_t *t = malloc(((size_t)1 << lg) * sizeof(uint64_t));
  for (size_t p = 0; p < np; p++) {
    size_t c = off[p + 1] - off[p];
    int l = 4;
    while (((size_t)1 << l) < 2 * c) l++;
    size_t sz = (size_t)1 << l;
    memset(t, 0, sz * sizeof(uint64_t));
    for (size_t i = off[p]; i < off[p + 1]; i++) {
      uint64_t k = part[i];
      size_t h = (k * 0x9E3779B97F4A7C15ULL) >> (64 - l);
      while (t[h] != 0 && t[h] != k) h = (h + 1) & (sz - 1);
      d += t[h] == 0;
      t[h] = k;
    }
  }
  free(part); free(off); free(t);
  return d;
}

int main(int argc, char **argv) {
  size_t n = argc > 1 ? strtoull(argv[1], 0, 10) : 10000000;
  int mode = argc > 2 ? atoi(argv[2]) : 0;
  double t = now();
  Row *rows = gen(n, mode);
  lap("gen", &t);
  size_t d = count_distinct(rows, n);
  lap("distinct", &t);
  printf("%zu distinct\n", d);
}
