/* 32-bit index vs 64-bit pointer references for an owned BST (Vu's Node{key: Int, left, right: Node?}).
   Build with -DIDX for indexes into one per-type arena, without it for pointers carved the way
   compiler/rt/box.c carves nodes (consecutive in allocation order). Same keys, same output.
   Usage: ./ptr N Q   (N nodes inserted in pseudo-random order, Q lookups, half of them hits) */
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#ifdef IDX
typedef uint32_t ref;           /* 0 = nil; node i lives at arena[i] */
typedef struct { int64_t key; ref left, right; } Node;   /* 16 bytes */
static Node *arena; static uint32_t used = 1;
#define AT(r) (&arena[r])
#define NIL 0
static ref mk(int64_t k) { ref r = used++; arena[r] = (Node){k, NIL, NIL}; return r; }
#else
typedef struct Node Node; typedef Node *ref;
struct Node { int64_t key; ref left, right; };            /* 24 bytes */
static Node *arena; static size_t used = 0;
#define AT(r) (r)
#define NIL NULL
static ref mk(int64_t k) { ref r = &arena[used++]; *r = (Node){k, NIL, NIL}; return r; }
#endif
#define LCG(x) ((x) * 6364136223846793005ULL + 1442695040888963407ULL)
static void insert(ref *t, int64_t k) {
    while (*t != NIL) { Node *n = AT(*t); if (k < n->key) t = &n->left; else if (k > n->key) t = &n->right; else return; }
    *t = mk(k);
}
static int has(ref t, int64_t k) {
    while (t != NIL) { Node *n = AT(t); if (k < n->key) t = n->left; else if (k > n->key) t = n->right; else return 1; }
    return 0;
}
int main(int argc, char **argv) {
    long n = argc > 1 ? atol(argv[1]) : 10000000, q = argc > 2 ? atol(argv[2]) : 20000000;
    arena = malloc((n + 2) * sizeof(Node));
    ref root = NIL; uint64_t x = 12345, y = 12345;
    for (long i = 0; i < n; i++) { x = LCG(x); insert(&root, (int64_t)(x >> 24)); }
    long hits = 0;
    for (long i = 0; i < q; i++) {
        int64_t k;
        if (i & 1) { x = LCG(x); k = (int64_t)(x >> 24); }   /* (almost surely a miss) */
        else { y = LCG(y); k = (int64_t)(y >> 24); }         /* a key that was inserted */
        hits += has(root, k);
    }
    printf("hits %ld\n", hits);
    return 0;
}
