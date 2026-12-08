#define VU_NODE_@@X@@ (sizeof(@@T@@) < 2 * sizeof(void *) ? 2 * sizeof(void *) : sizeof(@@T@@))
/* This thread's free list: its first node, how many are on it, and (with several threads) how many
   nodes this thread holds, alive or on the list: those it carved or took from the shared pool, less
   those it gave back (own). In one thread-local, as on macOS each one's address is a call. A thread
   gives its list to the shared pool once it holds more than 4 * VU_TAKE nodes and more than it owns:
   nodes made on other threads (a task that receives values) go back, while a thread that frees the
   trees it made (par workers building and dropping their own) keeps them for its next ones instead of
   handing them over and taking them back VU_TAKE at a time. (The counts change only on the slow paths.) */
/* (struct vu_fls_@@X@@ { @@T@@ *head; int64_t n, own; }, a field of vu_tl: the compiler declares them
   all in that one thread-local, with the drops' stack floor, so a drop finds both with one lookup) */
#define vu_fl_@@X@@ (vu_tl.fl_@@X@@)
/* Free nodes shared between threads (see vu_share_free): chunks, each a whole free list whose first
   node links the next chunk in its second word. */
VU_G void *vu_chunks_@@X@@;
VU_G pthread_mutex_t vu_chunks_lock_@@X@@ VU_GI(PTHREAD_MUTEX_INITIALIZER);
/* Takes up to VU_TAKE nodes from the first chunk (the rest of it stays shared), so that threads
   share a big list instead of one of them taking all of it. */
__attribute__((noinline)) VU_ONCE void vu_take_chunk_@@X@@(void);
#ifndef VU_PART
__attribute__((noinline)) VU_ONCE void vu_take_chunk_@@X@@(void) {
    pthread_mutex_lock(&vu_chunks_lock_@@X@@);
    char *c = (char *)vu_chunks_@@X@@;
    if (c) {
        void *next_chunk, *rest;
        VU_UNPOISON(c, 2 * sizeof(void *));
        memcpy(&next_chunk, c + sizeof(void *), sizeof(void *));
        VU_POISON(c, 2 * sizeof(void *));
        char *p = c;
        for (int i = 1;; i++) {
            VU_UNPOISON(p, sizeof(void *));
            memcpy(&rest, p, sizeof(void *));
            if (!rest || i == VU_TAKE) {
                memset(p, 0, sizeof(void *));   /* p ends the list this thread takes */
                VU_POISON(p, sizeof(void *));
                break;
            }
            VU_POISON(p, sizeof(void *));
            p = (char *)rest;
        }
        if (rest) {
            VU_UNPOISON((char *)rest + sizeof(void *), sizeof(void *));
            memcpy((char *)rest + sizeof(void *), &next_chunk, sizeof(void *));
            VU_POISON((char *)rest + sizeof(void *), sizeof(void *));
            next_chunk = rest;
        }
        __atomic_store_n(&vu_chunks_@@X@@, next_chunk, __ATOMIC_RELAXED);
        vu_fl_@@X@@.head = (@@T@@ *)c;
        vu_fl_@@X@@.n = VU_TAKE;   /* (at most; it only decides when to give some back) */
        vu_fl_@@X@@.own += VU_TAKE;
    }
    pthread_mutex_unlock(&vu_chunks_lock_@@X@@);
}
#endif
/* (out of line: inlined into vu_release it made every drop bigger, and the C compiler stopped inlining
   a type's drop into its list's: 4% more instructions in a parser that builds and drops trees) */
__attribute__((noinline, cold)) VU_ONCE void vu_give_chunk_@@X@@(void);
#ifndef VU_PART
__attribute__((noinline, cold)) VU_ONCE void vu_give_chunk_@@X@@(void) {
    char *c = (char *)vu_fl_@@X@@.head;
    if (!c) return;
    pthread_mutex_lock(&vu_chunks_lock_@@X@@);
    VU_UNPOISON(c + sizeof(void *), sizeof(void *));
    memcpy(c + sizeof(void *), &vu_chunks_@@X@@, sizeof(void *));
    VU_POISON(c + sizeof(void *), sizeof(void *));
    __atomic_store_n(&vu_chunks_@@X@@, (void *)c, __ATOMIC_RELAXED);
    pthread_mutex_unlock(&vu_chunks_lock_@@X@@);
    vu_fl_@@X@@.own -= vu_fl_@@X@@.n;
    vu_fl_@@X@@.head = NULL;
    vu_fl_@@X@@.n = 0;
}
#endif
VU_G vu_pool vu_pool_@@X@@ VU_GI({ vu_give_chunk_@@X@@, NULL });
#ifndef VU_PART
__attribute__((constructor)) static void vu_pool_init_@@X@@(void) { vu_pool_@@X@@.next = vu_pools; vu_pools = &vu_pool_@@X@@; }
#endif
#define VU_RNODE_@@X@@ ((VU_NODE_@@X@@ + 7) & ~(size_t)7)
#if defined(VU_RGN) && defined(VU_RGNT_@@X@@)
/* A region for this node type (see vu_rgn in the runtime): on, until the call it's for returns, the
   one it interrupts (a nested one) saved in r; then off again, its chunks kept in r for the drop. */
static inline void vu_rgn_on_@@X@@(vu_rgn *r) {
    struct vu_fls_@@X@@ *fl = &vu_fl_@@X@@;
    *r = (vu_rgn){fl->rcur, fl->rend, fl->rchunks, fl->rfree, fl->ron};
    fl->rcur = fl->rend = NULL;
    fl->rchunks = fl->rfree = NULL;
    fl->ron = 1;
}
static inline void vu_rgn_off_@@X@@(vu_rgn *r) {
    struct vu_fls_@@X@@ *fl = &vu_fl_@@X@@;
    void *mine = fl->rchunks;
    fl->rcur = r->cur; fl->rend = r->end; fl->rchunks = r->chunks; fl->rfree = r->free; fl->ron = r->on;
    r->chunks = mine;
}
#endif
/* A node, not yet filled (a boxing copy of a function fills it: see box_variants). */
static inline @@T@@ *vu_slot_@@X@@(void) {
#ifdef VU_MALLOC
    @@T@@ *p = (@@T@@ *)vu_malloc(sizeof(@@T@@));
#else
    struct vu_fls_@@X@@ *fl = &vu_fl_@@X@@;
#if defined(VU_RGN) && defined(VU_RGNT_@@X@@)
    if (fl->ron) {
        @@T@@ *q = (@@T@@ *)fl->rfree;
        if (q) { VU_UNPOISON(q, VU_NODE_@@X@@); memcpy(&fl->rfree, q, sizeof(void *)); }
        else {
            if ((size_t)(fl->rend - fl->rcur) < VU_RNODE_@@X@@) vu_rgn_more(&fl->rcur, &fl->rend, &fl->rchunks, VU_RNODE_@@X@@);
            q = (@@T@@ *)fl->rcur;
            fl->rcur += VU_RNODE_@@X@@;
        }
        return q;
    }
#endif
#if defined(VU_SEVERAL)
    if (!fl->head && __atomic_load_n(&vu_chunks_@@X@@, __ATOMIC_RELAXED)) vu_take_chunk_@@X@@();
#endif
    @@T@@ *p = fl->head;
    if (p) {
        VU_UNPOISON(p, VU_NODE_@@X@@);
        memcpy(&fl->head, p, sizeof(void *));
#if defined(VU_SEVERAL)
        fl->n--;
#endif
    }
    else {
        p = (@@T@@ *)vu_bump(VU_NODE_@@X@@, _Alignof(@@T@@) > 8 ? _Alignof(@@T@@) : 8);
#if defined(VU_SEVERAL)
        fl->own++;
#endif
    }
#endif
    return p;
}
static inline @@T@@ *vu_box_@@X@@(@@T@@ v) { @@T@@ *p = vu_slot_@@X@@(); *p = v; return p; }
static inline void vu_release_@@X@@(@@T@@ *p) {
#ifdef VU_MALLOC
    free(p);
#else
    struct vu_fls_@@X@@ *fl = &vu_fl_@@X@@;
#if defined(VU_RGN) && defined(VU_RGNT_@@X@@)
    /* (freed while its region is on: made in it, since nothing older is reachable then) */
    if (fl->ron) { memcpy(p, &fl->rfree, sizeof(void *)); fl->rfree = p; VU_POISON(p, VU_NODE_@@X@@); return; }
#endif
    memcpy(p, &fl->head, sizeof(void *));
    fl->head = p;
    VU_POISON(p, VU_NODE_@@X@@);   /* any later access to this freed node is reported */
#if defined(VU_SEVERAL)
    /* nodes made on other threads and freed here (a task receiving values from another thread)
       would pile up on this list: past a limit the list goes to the shared pool */
    if (++fl->n >= 4 * VU_TAKE && fl->n > fl->own) vu_give_chunk_@@X@@();
#endif
#endif
}