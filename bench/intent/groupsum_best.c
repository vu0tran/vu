// groupsum with the best algorithm for the keys, picked at run time: a dense array of sums when the
// keys' range is small (low cardinality, or ids in 0..2M); otherwise the rows are partitioned by the
// top bits of key - min (so the partitions come in key order), each partition is summed in a small
// hash table that stays in cache, and its groups are sorted (in cache) before the next one. Groups
// come out in key order, the order the intent operation promises.
#include "best.h"

typedef struct { uint64_t k; int64_t s; } Slot;   // k = key - lo + 1; 0 is an empty slot

// Sorts a[0..n) by k with LSD radix passes over the low kbits bits (8 bits a pass).
static void radix_slots(Slot *a, Slot *tmp, size_t n, int kbits) {
  Slot *src = a, *dst = tmp;
  for (int sh = 0; sh < kbits; sh += 8) {
    size_t cnt[257] = {0};
    for (size_t i = 0; i < n; i++) cnt[(src[i].k >> sh & 255) + 1]++;
    if (cnt[(src[0].k >> sh & 255) + 1] == n) continue;   // every key has this digit
    for (int b = 0; b < 256; b++) cnt[b + 1] += cnt[b];
    for (size_t i = 0; i < n; i++) dst[cnt[src[i].k >> sh & 255]++] = src[i];
    Slot *t = src; src = dst; dst = t;
  }
  if (src != a) memcpy(a, src, n * sizeof(Slot));
}

static Row *group_sum(Row *rows, size_t n, size_t *gp) {
  Row *out = malloc(n * sizeof(Row) + 1);
  size_t g = 0;
  if (n == 0) { *gp = 0; return out; }
  int64_t lo, hi;
  double t0 = now();
  minmax(rows, n, &lo, &hi);
  lap(" minmax", &t0);
  uint64_t range = (uint64_t)hi - (uint64_t)lo + 1;
  if (range <= 4 * (uint64_t)n + 1024 && range <= ((uint64_t)1 << 27)) {
    int64_t *sum = calloc(range, sizeof(int64_t));
    uint8_t *seen = calloc(range, 1);
    for (size_t i = 0; i < n; i++) {
      size_t k = rows[i].key - lo;
      sum[k] += rows[i].val;
      seen[k] = 1;
    }
    for (size_t i = 0; i < range; i++)
      if (seen[i]) { out[g].key = lo + (int64_t)i; out[g].val = sum[i]; g++; }
    free(sum); free(seen);
    *gp = g;
    return out;
  }
  int kbits = range == 0 ? 64 : 64 - __builtin_clzll(range - 1);
  int bits = 0;
  while (((size_t)1 << bits) * 4096 < n && bits < kbits) bits++;
  int shift = kbits - bits;
  size_t np = (size_t)1 << bits;
  size_t *off = calloc(np + 1, sizeof(size_t));
  for (size_t i = 0; i < n; i++) off[(((uint64_t)rows[i].key - lo) >> shift) + 1]++;
  for (size_t p = 0; p < np; p++) off[p + 1] += off[p];
  size_t *pos = malloc(np * sizeof(size_t));
  memcpy(pos, off, np * sizeof(size_t));
  Row *part = malloc(n * sizeof(Row) + 1);
  for (size_t i = 0; i < n; i++) part[pos[((uint64_t)rows[i].key - lo) >> shift]++] = rows[i];
  free(pos);
  lap(" partition", &t0);
  size_t cap = 1 << 20;
  Slot *t = malloc(cap * sizeof(Slot)), *grp = malloc(cap * sizeof(Slot)), *tmp = malloc(cap * sizeof(Slot));
  int lg = 10;
  for (size_t p = 0; p < np; p++) {
    size_t sz = (size_t)1 << lg, used = 0;
    memset(t, 0, sz * sizeof(Slot));
    for (size_t i = off[p]; i < off[p + 1]; i++) {
      uint64_t k = (uint64_t)part[i].key - lo + 1;
      size_t h = (k * 0x9E3779B97F4A7C15ULL) >> (64 - lg);
      while (t[h].k != 0 && t[h].k != k) h = (h + 1) & (sz - 1);
      used += t[h].k == 0;   // no branch on new against seen: the slot's sum starts at 0
      t[h].k = k;
      t[h].s += part[i].val;
      if (used * 4 > sz) {   // grow past a quarter full: rehash into a table twice the size
        size_t m = 0;
        for (size_t j = 0; j < sz; j++) if (t[j].k) grp[m++] = t[j];
        lg++; sz *= 2;
        if (sz > cap) { cap = sz; t = realloc(t, cap * sizeof(Slot)); grp = realloc(grp, cap * sizeof(Slot)); tmp = realloc(tmp, cap * sizeof(Slot)); }
        memset(t, 0, sz * sizeof(Slot));
        for (size_t j = 0; j < m; j++) {
          size_t q = (grp[j].k * 0x9E3779B97F4A7C15ULL) >> (64 - lg);
          while (t[q].k) q = (q + 1) & (sz - 1);
          t[q] = grp[j];
        }
      }
    }
    size_t m = 0;
    for (size_t j = 0; j < sz; j++) if (t[j].k) grp[m++] = t[j];
    radix_slots(grp, tmp, m, shift + 1);
    for (size_t j = 0; j < m; j++) { out[g].key = (int64_t)(grp[j].k - 1 + lo); out[g].val = grp[j].s; g++; }
    while (lg > 10 && (size_t)1 << (lg - 1) > 4 * m) lg--;   // the next partition starts near this one's size
  }
  lap(" sum parts", &t0);
  free(part); free(off); free(t); free(grp); free(tmp);
  *gp = g;
  return out;
}

int main(int argc, char **argv) {
  size_t n = argc > 1 ? strtoull(argv[1], 0, 10) : 10000000;
  int mode = argc > 2 ? atoi(argv[2]) : 0;
  double t = now();
  Row *rows = gen(n, mode);
  lap("gen", &t);
  size_t g;
  Row *out = group_sum(rows, n, &g);
  lap("group", &t);
  int64_t chk = 0;
  if (getenv("CHECK_ORDER"))
    for (size_t i = 1; i < g; i++) if (out[i - 1].key >= out[i].key) { printf("out of order at %zu\n", i); return 1; }
  for (size_t i = 0; i < g; i++) {
    uint64_t k = out[i].key, s = out[i].val;
    chk = (int64_t)((uint64_t)chk + (k * 1000003 + s) * (s * 2 + 1));
  }
  printf("%zu groups, checksum %lld\n", g, (long long)chk);
}
