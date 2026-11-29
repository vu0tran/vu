/* Lookups in a 10M-node random BST (Vu's Node{key: Int, left, right: Node?}, 24-byte nodes carved
   consecutively in insertion order as compiler/rt/box.c does), plain loop against AMAC interleaving
   (-DG=4/8/16: G searches in flight, each advanced one hop per turn, its next node prefetched).
   The tree is the one inserting the keys in LCG order makes (bench/repr_index/bst_ref.c), built
   faster as the Cartesian tree of (key, insertion time): same shape, same node addresses.
   Usage: ./bst N Q [amac]   (N nodes, Q lookups from a list, half of them hits; amac: interleaved,
   G=16 unless built with -DG, which also makes it the default). Prints the hit count and
   the sum of the found nodes' insertion ranks; the lookup loop's time goes to stderr. */
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>
#ifdef G
#define AMAC_DEFAULT 1
#else
#define G 16
#define AMAC_DEFAULT 0
#endif
typedef struct Node Node;
struct Node { int64_t key; Node *left, *right; };
#define LCG(x) ((x) * 6364136223846793005ULL + 1442695040888963407ULL)
static double now(void) { struct timespec t; clock_gettime(CLOCK_MONOTONIC, &t); return t.tv_sec + t.tv_nsec * 1e-9; }
static Node *arena;
static int bykey(const void *a, const void *b) {
    uint32_t i = *(const uint32_t *)a, j = *(const uint32_t *)b;
    int64_t x = arena[i].key, y = arena[j].key;
    return x != y ? (x > y) - (x < y) : (i > j) - (i < j);
}
static Node *build(long n) {
    uint64_t x = 12345;
    long m = 0;
    /* (duplicate keys: the first insert wins; drop later ones) */
    for (long i = 0; i < n; i++) { x = LCG(x); arena[m++] = (Node){(int64_t)(x >> 24), NULL, NULL}; }
    uint32_t *ord = malloc(m * sizeof *ord), *st = malloc((m + 1) * sizeof *st);
    for (long i = 0; i < m; i++) ord[i] = (uint32_t)i;
    qsort(ord, m, sizeof *ord, bykey);
    long sp = 0;
    for (long j = 0; j < m; j++) {
        uint32_t i = ord[j];
        if (j > 0 && arena[ord[j - 1]].key == arena[i].key) continue;   /* (a later duplicate: insert keeps the first) */
        uint32_t last = UINT32_MAX;
        while (sp > 0 && st[sp - 1] > i) last = st[--sp];
        if (last != UINT32_MAX) arena[i].left = &arena[last];
        if (sp > 0) arena[st[sp - 1]].right = &arena[i];
        st[sp++] = i;
    }
    Node *root = sp ? &arena[st[0]] : NULL;
    free(ord); free(st);
    return root;
}
static inline Node *find(Node *t, int64_t k) {
    while (t) { if (k < t->key) t = t->left; else if (k > t->key) t = t->right; else return t; }
    return NULL;
}
int main(int argc, char **argv) {
    long n = argc > 1 ? atol(argv[1]) : 10000000, q = argc > 2 ? atol(argv[2]) : 4000000;
    arena = malloc((n + 2) * sizeof(Node));
    Node *root = build(n);
    int64_t *keys = malloc(q * sizeof *keys);
    uint64_t x = 999, y = 12345;
    for (long i = 0; i < q; i++) {
        if (i & 1) { x = LCG(x); keys[i] = (int64_t)(x >> 24); }   /* (almost surely a miss) */
        else { for (int s = 0; s < 1 + (int)(i % 5); s++) y = LCG(y); keys[i] = (int64_t)(y >> 24); }   /* a key that was inserted */
    }
    int64_t hits = 0, sum = 0;
    double t0 = now();
    int amac = argc > 3 ? strcmp(argv[3], "amac") == 0 : AMAC_DEFAULT;
    if (!amac) {
        for (long i = 0; i < q; i++) {
            Node *f = find(root, keys[i]);
            if (f) { hits++; sum += f - arena; }
        }
    } else {
        Node *cur[G]; int64_t key[G];
        long next = 0;
        int live = 0;
        for (int j = 0; j < G; j++) {
            if (next < q) { cur[j] = root; key[j] = keys[next++]; live++; } else cur[j] = NULL, key[j] = 0;
        }
        char on[G];
        for (int j = 0; j < G; j++) on[j] = j < live;
        while (live) {
            for (int j = 0; j < G; j++) {
                if (!on[j]) continue;
                Node *t = cur[j];
                int64_t k = key[j];
                if (t && k != t->key) {
                    t = k < t->key ? t->left : t->right;
                    __builtin_prefetch(t);
                    cur[j] = t;
                    continue;
                }
                if (t) { hits++; sum += t - arena; }
                if (next < q) { cur[j] = root; key[j] = keys[next++]; }
                else { on[j] = 0; live--; }
            }
        }
    }
    fprintf(stderr, "lookup loop %.3f s\n", now() - t0);
    printf("hits %lld sum %lld\n", (long long)hits, (long long)sum);
    return 0;
}
