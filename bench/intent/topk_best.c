// topk with the best algorithm for k much smaller than n: one pass keeping the k best so far in a
// heap with the worst of them on top, so almost every row costs one well-predicted comparison with
// the threshold. Stable: among equal keys the earlier row ranks higher (it's admitted first, and a
// later equal key never displaces it).
#include "best.h"

typedef struct { int64_t key; size_t idx; } Ent;

// a before b in the heap: a is worse (a smaller key, or the same key and a later row)
static inline int worse(Ent a, Ent b) { return a.key < b.key || (a.key == b.key && a.idx > b.idx); }

static void sift_down(Ent *h, size_t n, size_t i) {
  Ent x = h[i];
  for (;;) {
    size_t c = 2 * i + 1;
    if (c >= n) break;
    if (c + 1 < n && worse(h[c + 1], h[c])) c++;
    if (!worse(h[c], x)) break;
    h[i] = h[c];
    i = c;
  }
  h[i] = x;
}

int main(int argc, char **argv) {
  size_t n = argc > 1 ? strtoull(argv[1], 0, 10) : 10000000;
  int mode = argc > 2 ? atoi(argv[2]) : 2;
  double t = now();
  Row *rows = gen(n, mode);
  lap("gen", &t);
  size_t k = n < 100 ? n : 100, m = 0;
  Ent h[100];
  for (size_t i = 0; i < n; i++) {
    if (m < k) {
      h[m] = (Ent){rows[i].key, i};
      size_t j = m++;
      while (j > 0 && worse(h[j], h[(j - 1) / 2])) { Ent x = h[j]; h[j] = h[(j - 1) / 2]; h[(j - 1) / 2] = x; j = (j - 1) / 2; }
    } else if (rows[i].key > h[0].key) {
      h[0] = (Ent){rows[i].key, i};
      sift_down(h, k, 0);
    }
  }
  // best first: pop the worst to the end
  for (size_t e = m; e > 1; e--) { Ent x = h[0]; h[0] = h[e - 1]; h[e - 1] = x; sift_down(h, e - 1, 0); }
  lap("topk", &t);
  int64_t chk = 0;
  for (size_t i = 0; i < m; i++) chk = (int64_t)((uint64_t)chk * 31 + (uint64_t)h[i].key);
  printf("top %zu: last %lld, checksum %lld\n", m, (long long)h[m - 1].key, (long long)chk);
}
