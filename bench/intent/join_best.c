// join with the best algorithm for the keys, picked at run time: when the build side's ids have a
// small range, an array indexed by id (plus a bitmap of the ids present); otherwise the fact rows are
// probed through one hash table with a filter in front of it (most misses never touch the table)
// and prefetches (JOIN_PARTITION=1: a radix-partitioned join instead, slower here: 0.13 s vs 0.09).
#include "best.h"

typedef struct { uint64_t k; int64_t w; } Slot;   // k = id - lo + 1; 0 is an empty slot

static void join(const Row *dim, size_t nd, const Row *rows, size_t n, int64_t *matches, int64_t *sum) {
  int64_t m = 0, s = 0;
  if (nd == 0) { *matches = 0; *sum = 0; return; }
  int64_t lo, hi;
  minmax(dim, nd, &lo, &hi);
  uint64_t range = (uint64_t)hi - (uint64_t)lo + 1;
  if (range <= 4 * (uint64_t)nd + 1024 && range <= ((uint64_t)1 << 28)) {
    int64_t *w = malloc(range * sizeof(int64_t));
    uint64_t *have = calloc(range / 64 + 1, 8);
    for (size_t i = 0; i < nd; i++) {
      uint64_t k = dim[i].key - lo;
      w[k] = dim[i].val;
      have[k >> 6] |= (uint64_t)1 << (k & 63);
    }
    for (size_t i = 0; i < n; i++) {
      uint64_t k = (uint64_t)rows[i].key - lo;
      if (k < range && (have[k >> 6] >> (k & 63) & 1)) { m++; s += w[k] * rows[i].val; }
    }
    free(w); free(have);
    *matches = m; *sum = s;
    return;
  }
  if (!getenv("JOIN_PARTITION")) {
    int l = 4;
    while (((size_t)1 << l) < 2 * nd) l++;
    size_t sz = (size_t)1 << l;
    Slot *t = calloc(sz, sizeof(Slot));
    for (size_t i = 0; i < nd; i++) {
      uint64_t k = dim[i].key - lo + 1;
      size_t h = (k * 0x9E3779B97F4A7C15ULL) >> (64 - l);
      while (t[h].k != 0 && t[h].k != k) h = (h + 1) & (sz - 1);
      t[h].k = k; t[h].w = dim[i].val;
    }
    // A filter of 8 bits a slot (2 MB for 1M ids: it stays in L2) turns most misses away before
    // they touch the table; the probes that pass go in blocks of 32, each slot prefetched first.
    int fl = l + 3;
    uint64_t *filt = calloc(((size_t)1 << fl) / 64 + 1, 8);
    for (size_t i = 0; i < nd; i++) {
      uint64_t f = ((uint64_t)(dim[i].key - lo + 1) * 0x9E3779B97F4A7C15ULL) >> (64 - fl);
      filt[f >> 6] |= (uint64_t)1 << (f & 63);
    }
    size_t hs[32], is[32];
    for (size_t b = 0; b < n; b += 32) {
      size_t e = b + 32 < n ? b + 32 : n, c = 0;
      for (size_t i = b; i < e; i++) {
        uint64_t k = (uint64_t)rows[i].key - lo + 1;
        uint64_t hh = k * 0x9E3779B97F4A7C15ULL, f = hh >> (64 - fl);
        hs[c] = hh >> (64 - l);
        is[c] = i;
        c += (filt[f >> 6] >> (f & 63)) & 1;
      }
      for (size_t j = 0; j < c; j++) __builtin_prefetch(&t[hs[j]]);
      for (size_t j = 0; j < c; j++) {
        uint64_t k = (uint64_t)rows[is[j]].key - lo + 1;
        size_t h = hs[j];
        while (t[h].k != 0 && t[h].k != k) h = (h + 1) & (sz - 1);
        if (t[h].k) { m++; s += t[h].w * rows[is[j]].val; }
      }
    }
    free(t); free(filt);
    *matches = m; *sum = s;
    return;
  }
  int kbits = 64 - __builtin_clzll(range - 1);
  int bits = 0;
  while (((size_t)1 << bits) * 2048 < nd && bits < kbits) bits++;
  int shift = kbits - bits;
  size_t np = (size_t)1 << bits;
  // the build side, partitioned
  size_t *doff = calloc(np + 1, sizeof(size_t)), *pos = malloc(np * sizeof(size_t));
  for (size_t i = 0; i < nd; i++) doff[((dim[i].key - lo) >> shift) + 1]++;
  for (size_t p = 0; p < np; p++) doff[p + 1] += doff[p];
  memcpy(pos, doff, np * sizeof(size_t));
  Slot *dp = malloc(nd * sizeof(Slot));
  for (size_t i = 0; i < nd; i++) {
    uint64_t k = dim[i].key - lo;
    Slot *d = &dp[pos[k >> shift]++];
    d->k = k + 1; d->w = dim[i].val;
  }
  // the probe side, partitioned (rows outside the build side's range dropped here)
  size_t *off = calloc(np + 1, sizeof(size_t));
  for (size_t i = 0; i < n; i++) {
    uint64_t k = (uint64_t)rows[i].key - lo;
    if (k < range) off[(k >> shift) + 1]++;
  }
  for (size_t p = 0; p < np; p++) off[p + 1] += off[p];
  memcpy(pos, off, np * sizeof(size_t));
  Slot *fp = malloc(off[np] * sizeof(Slot) + 1);
  for (size_t i = 0; i < n; i++) {
    uint64_t k = (uint64_t)rows[i].key - lo;
    if (k < range) { Slot *f = &fp[pos[k >> shift]++]; f->k = k + 1; f->w = rows[i].val; }
  }
  size_t maxc = 16;
  for (size_t p = 0; p < np; p++) if (doff[p + 1] - doff[p] > maxc) maxc = doff[p + 1] - doff[p];
  int lg = 4;
  while (((size_t)1 << lg) < 2 * maxc) lg++;
  Slot *t = malloc(((size_t)1 << lg) * sizeof(Slot));
  for (size_t p = 0; p < np; p++) {
    size_t c = doff[p + 1] - doff[p];
    int l = 4;
    while (((size_t)1 << l) < 2 * c) l++;
    size_t sz = (size_t)1 << l;
    memset(t, 0, sz * sizeof(Slot));
    for (size_t i = doff[p]; i < doff[p + 1]; i++) {
      uint64_t k = dp[i].k;
      size_t h = (k * 0x9E3779B97F4A7C15ULL) >> (64 - l);
      while (t[h].k != 0 && t[h].k != k) h = (h + 1) & (sz - 1);
      t[h] = dp[i];
    }
    for (size_t i = off[p]; i < off[p + 1]; i++) {
      uint64_t k = fp[i].k;
      size_t h = (k * 0x9E3779B97F4A7C15ULL) >> (64 - l);
      while (t[h].k != 0 && t[h].k != k) h = (h + 1) & (sz - 1);
      if (t[h].k) { m++; s += t[h].w * fp[i].w; }
    }
  }
  free(doff); free(pos); free(dp); free(off); free(fp); free(t);
  *matches = m; *sum = s;
}

int main(int argc, char **argv) {
  size_t n = argc > 1 ? strtoull(argv[1], 0, 10) : 10000000;
  int mode = argc > 2 ? atoi(argv[2]) : 1;
  double t = now();
  Row *rows = gen(n, mode);
  lap("gen", &t);
  size_t nd = 1000000;
  Row *dim = malloc(nd * sizeof(Row));
  for (size_t i = 0; i < nd; i++) {
    dim[i].key = mode == 1 ? (int64_t)i : scatter((int64_t)i);
    dim[i].val = ((int64_t)i * 7919) % 1000;
  }
  int64_t m, s;
  lap("dim", &t);
  join(dim, nd, rows, n, &m, &s);
  lap("join", &t);
  printf("%lld matches, sum %lld\n", (long long)m, (long long)s);
}
