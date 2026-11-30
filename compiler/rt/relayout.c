/* Relayout (tree_layout in c4_stmt.vu): a tree that a loop only searches is copied, before the loop,
   into consecutive memory in search order, so a search touches far fewer cache lines and pages. The
   order is blocks of VU_RL_BLOCK nodes, each the top of a subtree taken breadth-first, with the
   subtrees under a block laid out after it, depth-first (so every subtree stays together, as in a tree
   built bottom-up). VU_RL_LINKS_@@X@@(F) names the fields that link a node to nodes of its own type and
   VU_RL_NL_@@X@@ counts them (the compiler defines both above). The copy is invisible: the same values
   and shape; each old node goes back to the free list as its copy is made, and the variable that owns
   the tree points at the new root. At every moment the tree is whole (copied nodes above, old subtrees
   still linked below them), so the copy can stop anywhere: after passes * VU_RL_RATIO nodes, which
   bounds its cost by the loop's. It starts only when the tree isn't laid out so already (the root's
   first block in place: a second loop over the same tree costs a few reads) and is big (VU_RL_BYTES
   of nodes or more, counted). */
#ifndef VU_RL_WHY
#ifdef VU_RL_DEBUG
#define VU_RL_WHY(s) fprintf(stderr, "vu: no relayout: %s\n", s)
#else
#define VU_RL_WHY(s) ((void)0)
#endif
#endif
typedef struct { @@T@@ *old; @@T@@ **fix; } vu_rli_@@X@@;
__attribute__((noinline, cold)) static void vu_rl_go_@@X@@(@@T@@ **rootp, uint64_t passes) {
    vu_rli_@@X@@ q[1 + VU_RL_BLOCK * VU_RL_NL_@@X@@];
    /* 0: laid out already? (the root's first block, breadth-first, is its next nodes in memory) */
    {
        int h = 0, t = 0, same = 1;
        q[t++].old = *rootp;
        while (h < t && h < VU_RL_BLOCK) {
            @@T@@ *p = q[h].old;
            if ((char *)p != (char *)*rootp + (size_t)h * VU_NODE_@@X@@) { same = 0; break; }
            h++;
#define VU_RL_F(f) if (p->f) q[t++].old = p->f;
            VU_RL_LINKS_@@X@@(VU_RL_F)
#undef VU_RL_F
        }
        if (same && h > 1) { VU_RL_WHY("laid out already"); return; }
    }
    uint64_t limit = passes > UINT64_MAX / VU_RL_RATIO ? UINT64_MAX : passes * VU_RL_RATIO;
    size_t cap = 1024, sp = 0;
    vu_rli_@@X@@ *st = (vu_rli_@@X@@ *)vu_malloc(cap * sizeof *st);
    /* 1: big enough? The nodes are counted, up to VU_RL_BYTES of them, and only when that's at most
       VU_RL_COUNT nodes a pass, so that a tree just too small costs the loop little. (An estimate from
       random paths down the tree, Knuth's, was tried first: on a random 400,000-node tree it said
       53,000; its mean is right but the walks that would show the big subtrees are rare.) */
    {
        uint64_t want = VU_RL_BYTES / VU_NODE_@@X@@, n = 0;
        if (passes < UINT64_MAX / VU_RL_COUNT && want > passes * VU_RL_COUNT) { VU_RL_WHY("too few passes"); free(st); return; }
        st[sp++].old = *rootp;
        while (sp && n < want) {
            @@T@@ *p = st[--sp].old;
            n++;
            if (sp + VU_RL_NL_@@X@@ > cap) {
                vu_rli_@@X@@ *g = (vu_rli_@@X@@ *)realloc(st, 2 * cap * sizeof *st);
                if (!g) vu_oom();
                st = g;
                cap *= 2;
            }
#define VU_RL_F(f) if (p->f) st[sp++].old = p->f;
            VU_RL_LINKS_@@X@@(VU_RL_F)
#undef VU_RL_F
        }
        if (n < want) { VU_RL_WHY("counted small"); free(st); return; }
        sp = 0;
    }
    /* 2: copy, block by block, each into the next nodes carved (the per-thread bump allocator's, or
       with VU_MALLOC one allocation each); each node's parent link (or the root) is pointed at its copy */
    uint64_t k = 0;
    st[sp++] = (vu_rli_@@X@@){*rootp, rootp};
    while (sp && k < limit) {
        int h = 0, t = 0, taken = 0;
        q[t++] = st[--sp];
        while (h < t && taken < VU_RL_BLOCK) {
            vu_rli_@@X@@ it = q[h++];
            taken++;
#ifdef VU_MALLOC
            @@T@@ *nw = vu_slot_@@X@@();
#else
            @@T@@ *nw = (@@T@@ *)vu_bump(VU_NODE_@@X@@, _Alignof(@@T@@) > 8 ? _Alignof(@@T@@) : 8);
#endif
            k++;
            memcpy(nw, it.old, sizeof(@@T@@));
            *it.fix = nw;
            vu_release_@@X@@(it.old);
#define VU_RL_F(f) if (nw->f) q[t++] = (vu_rli_@@X@@){nw->f, &nw->f};
            VU_RL_LINKS_@@X@@(VU_RL_F)
#undef VU_RL_F
        }
        if (sp + (size_t)(t - h) > cap) {
            size_t c2 = 2 * cap + (size_t)(t - h);
            vu_rli_@@X@@ *g = (vu_rli_@@X@@ *)realloc(st, c2 * sizeof *st);
            if (!g) vu_oom();
            st = g;
            cap = c2;
        }
        for (int i = t - 1; i >= h; i--) st[sp++] = q[i];
    }
    free(st);
#ifdef VU_RL_DEBUG
    fprintf(stderr, "vu: relayout of a @@X@@ tree: %llu nodes copied\n", (unsigned long long)k);
#endif
#if !defined(VU_MALLOC) && (defined(_OPENMP) || defined(VU_MT))
    vu_fl_@@X@@.own += (int64_t)k;   /* (carved here, as vu_slot counts them) */
#endif
}
static inline void vu_relayout_@@X@@(@@T@@ **rootp, uint64_t passes) {
    if (!*rootp || passes < VU_RL_PASSES) return;
#if defined(VU_RGN) && defined(VU_RGNT_@@X@@)
    if (vu_fl_@@X@@.ron) return;   /* (a region is on for this type: its nodes go with the region) */
#endif
    vu_rl_go_@@X@@(rootp, passes);
}
