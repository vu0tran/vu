// binary-trees with a bump arena reset per tree: pointer nodes (16 bytes) vs 32-bit index nodes (8)
#include <stdio.h>
#include <stdlib.h>
#include <stdint.h>
typedef struct P { struct P *l, *r; } P;
static P *pa; static int64_t pn;
static P *pmake(int d) { P *n = &pa[pn++]; if (d) { n->l = pmake(d - 1); n->r = pmake(d - 1); } else n->l = n->r = 0; return n; }
static int64_t pcheck(P *n) { return 1 + (n->l ? pcheck(n->l) + pcheck(n->r) : 0); }
typedef struct { uint32_t l, r; } I;
static I *ia; static uint32_t in_;
static uint32_t imake(int d) { uint32_t k = ++in_; if (d) { uint32_t a = imake(d - 1), b = imake(d - 1); ia[k].l = a; ia[k].r = b; } else ia[k].l = ia[k].r = 0; return k; }
static int64_t icheck(uint32_t k) { I n = ia[k]; return 1 + (n.l ? icheck(n.l) + icheck(n.r) : 0); }
int main(int c, char **v) {
    int n = atoi(v[1]); int idx = c > 2; int mx = n < 6 ? 6 : n;
    pa = malloc(sizeof(P) << (mx + 2)); ia = malloc(sizeof(I) << (mx + 2));
    for (int d = 4; d <= mx; d += 2) {
        int it = 1 << (mx - d + 4); int64_t ck = 0;
        for (int i = 0; i < it; i++) { if (idx) { in_ = 0; ck += icheck(imake(d)); } else { pn = 0; ck += pcheck(pmake(d)); } }
        printf("%d\t trees of depth %d\t check: %lld\n", it, d, (long long)ck);
    }
}
