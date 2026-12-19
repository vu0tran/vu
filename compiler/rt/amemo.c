/* -- Adaptive memoization (vu build --memo-train, --memo-use): see "adaptive memoization" in
   c5_build.vu. Only a program with a cached (or, in a training build, an instrumented) function
   includes this; every other program's C is as it was.
   The state is VU_G, one for all of a split build's parts (functions cached by default split as any).
   A cached function's wrapper keeps a cache per thread (VU_TL: a plain static in a program whose Vu
   code runs on one thread): 4-way sets of entries, CLOCK eviction within a set, keys compared in
   full (a hash only picks the set and rejects most entries early). Over each window of lookups, a
   hit rate below the function's threshold turns the cache off for every thread (one relaxed load
   and a well-predicted branch per call afterwards) and frees this thread's cache. */
static inline uint64_t vu_am_mix(uint64_t h, uint64_t v) { h = (h ^ v) * 0x9E3779B97F4A7C15ull; return h ^ (h >> 31); }
static inline uint64_t vu_am_bytes(uint64_t h, const uint8_t *p, int64_t n) {
    h = vu_am_mix(h, (uint64_t)n);
    while (n >= 8) { uint64_t w; memcpy(&w, p, 8); h = vu_am_mix(h, w); p += 8; n -= 8; }
    if (n > 0) { uint64_t w = 0; memcpy(&w, p, (size_t)n); h = vu_am_mix(h, w); }
    return h;
}
static inline uint64_t vu_am_dbits(double d) { uint64_t w; memcpy(&w, &d, 8); return w; }
/* (never 0: an entry whose hash is 0 is empty) */
static inline uint64_t vu_am_fin(uint64_t h) { h ^= h >> 33; h *= 0x9E3779B97F4A7C15ull; h ^= h >> 33; return h | 1; }
static uint8_t *vu_am_keep(const void *p, int64_t n) {
    if (n <= 0) return NULL;
    uint8_t *q = (uint8_t *)malloc((size_t)n);
    if (!q) vu_oom();
    memcpy(q, p, (size_t)n);
    return q;
}
static inline bool vu_am_same(const uint8_t *a, int64_t an, const void *b, int64_t bn) {
    return an == bn && (an == 0 || memcmp(a, b, (size_t)an) == 0);
}
static vu_str vu_am_str(const uint8_t *p, int64_t n) { vu_str r = {0}; if (n > 0) vu_str_cat_bytes(&r, p, n); return r; }
/* The launcher defines these only for its own single-threaded cached
   executable. A slot belongs to the whole build, not just a source path.
   Compare the complete function number and integer input after indexing. */
#ifdef VU_RUN_VALUES
typedef struct { int64_t fn, arg, result; } vu_run_entry;
typedef struct {
    char build[64];
    vu_run_entry entries[128];
    uint64_t check;
} vu_run_table;
static vu_run_table vu_run_data;
static bool vu_run_loaded, vu_run_dirty;

static uint64_t vu_run_checksum(void) {
    return vu_am_bytes(0, (const uint8_t *)&vu_run_data, __builtin_offsetof(vu_run_table, check));
}
static void vu_run_flush(void) {
    if (!vu_run_dirty) return;
    char tmp[] = VU_RUN_VALUES ".XXXXXX";
    int fd = mkstemp(tmp);
    if (fd < 0) return;
    vu_run_data.check = vu_run_checksum();
    bool ok = write(fd, &vu_run_data, sizeof vu_run_data) == (ssize_t)sizeof vu_run_data;
    if (close(fd) || !ok || rename(tmp, VU_RUN_VALUES)) unlink(tmp);
}
static vu_run_entry *vu_run_probe(int64_t fn, int64_t arg) {
    if (!vu_run_loaded) {
        vu_run_loaded = true;
        int fd = open(VU_RUN_VALUES, O_RDONLY | O_CLOEXEC | O_NOFOLLOW | O_NONBLOCK);
        struct stat st;
        bool ok = fd >= 0 && !fstat(fd, &st) && S_ISREG(st.st_mode) &&
            st.st_uid == geteuid() && !(st.st_mode & 077) && st.st_size == (off_t)sizeof vu_run_data &&
            read(fd, &vu_run_data, sizeof vu_run_data) == (ssize_t)sizeof vu_run_data &&
            !memcmp(vu_run_data.build, VU_RUN_BUILD, 64) && vu_run_data.check == vu_run_checksum();
        if (fd >= 0) close(fd);
        if (!ok) {
            memset(&vu_run_data, 0, sizeof vu_run_data);
            memcpy(vu_run_data.build, VU_RUN_BUILD, 64);
        }
        atexit(vu_run_flush);
    }
    return &vu_run_data.entries[vu_am_mix((uint64_t)fn, (uint64_t)arg) & 127];
}
static double vu_run_seconds(void) {
    struct timespec t;
    if (clock_gettime(CLOCK_MONOTONIC, &t)) return 0;
    return (double)t.tv_sec + t.tv_nsec * 1e-9;
}
#endif

/* A cache's header: misses (look) and hits in the current window, and where the window ends */
typedef struct vu_am_reg vu_am_reg;
typedef struct { uint64_t look, hit, win, mask; uint32_t thr; vu_am_reg *reg; } vu_am_hdr;
/* Whether the window just ended with too few hits (thr: the hits needed per 65536 lookups) */
static bool vu_am_window(vu_am_hdr *h) {
    if (h->hit * 65536u < (h->look + h->hit) * (uint64_t)h->thr) return true;
    h->look = h->hit = 0;
    return false;
}
/* VU_MEMO_DEBUG=1: say when a cache turns off */
static void vu_am_note_off(const char *name, const vu_am_hdr *h) {
    const char *d = getenv("VU_MEMO_DEBUG");
    if (d && *d == '1') fprintf(stderr, "vu: memo: %s turned off: %llu hits in %llu lookups\n", name, (unsigned long long)h->hit, (unsigned long long)(h->look + h->hit));
}
/* Whether this call is past the first 64th of the stack it runs on (vu_t_lo..vu_t_hi: this thread's, or
   this task's): a cached function then calls its body directly (see memo_pass). On one thread the
   limit is worked out once, when a cache is made; with tasks, each call reads its task's. */
/* (the stack pointer: read without making a frame, so the wrapper that tests it needs none) */
static inline __attribute__((always_inline)) uintptr_t vu_am_sp(void) {
    uintptr_t sp;
#if defined(__aarch64__)
    __asm__ volatile("mov %0, sp" : "=r"(sp));
#elif defined(__x86_64__)
    __asm__ volatile("mov %%rsp, %0" : "=r"(sp));
#else
    sp = (uintptr_t)__builtin_frame_address(0);
#endif
    return sp;
}
#if defined(VU_ONE_THREAD) && !defined(VU_MT) && !defined(_OPENMP) && !defined(VU_PROF)
VU_G uintptr_t vu_am_lim;
static void vu_am_deep_init(void) { if (!vu_am_lim && vu_t_hi > vu_t_lo) vu_am_lim = vu_t_hi - (vu_t_hi - vu_t_lo) / 64; }
static inline bool vu_am_deep(void) { return vu_am_sp() < vu_am_lim; }
#else
static void vu_am_deep_init(void) {}
static inline bool vu_am_deep(void) {
    uintptr_t hi = vu_t_hi;
    return hi && vu_am_sp() < hi - (hi - vu_t_lo) / 64;
}
#endif
/* A recursion cached within each outer call (memo_inv_find in c5_build.vu): the number of the outer call
   this thread is in, and the last number given out. Its parameters passed on as they are aren't in the
   key; this number is. Numbers are never given out twice, so an entry made in one outer call never
   matches in another (the caches are per thread, and so are these: a task that has started never
   moves to another thread). */
VU_G VU_TL uint64_t vu_am_gcur;
VU_G VU_TL uint64_t vu_am_gnext;
/* A second level shared by every thread (a function whose key and result are numbers, in a program that
   runs threads): a value one thread computed is found by the others instead of computed again in each
   thread's own cache. Open addressing, 8 probes; an entry's tag is 0 (empty), 2 (being written) or its
   key's hash (odd: vu_am_fin), stored with release after the key and value, so a reader that sees the
   hash sees them. Entries are never removed or changed; when the probes find no room, the value is
   only in the thread's own cache. The functions are pure, so which thread wrote an entry never
   changes what it holds. */
#if !(defined(VU_ONE_THREAD) && !defined(VU_MT) && !defined(_OPENMP) && !defined(VU_PROF))
#define VU_AMS_ON 1
#else
#define VU_AMS_ON 0
#endif
static void *vu_ams_table(void **slot, size_t n, size_t esz) {
    void *t = __atomic_load_n(slot, __ATOMIC_ACQUIRE);
    if (t) return t;
    void *mine = calloc(n, esz);
    if (!mine) vu_oom();
    void *none = NULL;
    if (__atomic_compare_exchange_n(slot, &none, mine, false, __ATOMIC_ACQ_REL, __ATOMIC_ACQUIRE)) return mine;
    free(mine);
    return none;
}
#if defined(VU_ONE_THREAD) && !defined(VU_MT) && !defined(_OPENMP) && !defined(VU_PROF)
/* (one thread: the caches are statics, reachable until the program ends) */
static vu_am_reg *vu_am_register(void *c, void (*drop)(void *)) { (void)c; (void)drop; return NULL; }
static void vu_am_unregister(vu_am_reg *r) { (void)r; }
#else
/* Each thread's caches, freed when the thread ends (a pthread key's destructor gets the list) */
struct vu_am_reg { void *c; void (*drop)(void *); vu_am_reg *next; };
VU_G pthread_key_t vu_am_key;
VU_G pthread_once_t vu_am_once VU_GI(PTHREAD_ONCE_INIT);
VU_G VU_TL vu_am_reg *vu_am_regs;
VU_X28_VOID(static, vu_am_thread_end, (void *p), (p)) {
    for (vu_am_reg *r = (vu_am_reg *)p, *nx; r; r = nx) {
        nx = r->next;
        if (r->c) r->drop(r->c);
        free(r);
    }
}
static void vu_am_key_init(void) { pthread_key_create(&vu_am_key, vu_am_thread_end); }
static vu_am_reg *vu_am_register(void *c, void (*drop)(void *)) {
    pthread_once(&vu_am_once, vu_am_key_init);
    vu_am_reg *r = (vu_am_reg *)malloc(sizeof *r);
    if (!r) vu_oom();
    r->c = c;
    r->drop = drop;
    r->next = vu_am_regs;
    vu_am_regs = r;
    pthread_setspecific(vu_am_key, r);
    return r;
}
static void vu_am_unregister(vu_am_reg *r) { if (r) r->c = NULL; }
#endif

#ifdef VU_MEMO_TRAIN
/* -- The training build: each candidate's wrapper counts its calls, the hits a cache of 16384 entries
   (the same sets and CLOCK) would have had, the time the calls that would have hit took (inclusive,
   less the instrumentation of the calls inside them), the time hashing the arguments took, and the
   key's bytes. At exit each function's totals are appended to $VU_MEMO_PROFILE (vu-memo.profile), one
   line each. */
#include <fcntl.h>
#ifdef __APPLE__
#include <mach/mach_time.h>
#endif
static inline uint64_t vu_at_now(void) {
#ifdef __APPLE__
    static mach_timebase_info_data_t tb;
    if (!tb.denom) mach_timebase_info(&tb);
    return mach_absolute_time() * tb.numer / tb.denom;
#else
    struct timespec ts;
    clock_gettime(CLOCK_MONOTONIC, &ts);
    return (uint64_t)ts.tv_sec * 1000000000u + (uint64_t)ts.tv_nsec;
#endif
}
#define VU_AT_SETS 4096
#define VU_AT_SEEN 65536
typedef struct vu_at_stat {
    const char *name;
    int sret;             /* it returns a Str (a hit copies it) */
    pthread_mutex_t mu;
    uint64_t calls, hits, t_hash, kbytes, kmax, seen_n;
    int64_t s_incl;       /* the calls' inclusive time, summed (signed: each a small error either way) */
    uint64_t s_cnt, h_cnt;   /* the calls they made (their own and those inside), all and the would-be hits' */
    void *started;        /* set once its counters are ready */
    int id;               /* its simulated caches' index in every thread's vu_at_sims */
    uint64_t *seen;       /* a sample of the distinct keys (1 in 16), for the entry budget */
    struct vu_at_stat *next;
} vu_at_stat;
typedef struct { uint64_t t1, own, over0, n0; bool hit, on; } vu_at_frame;
/* The cache a function would have had, simulated: one per thread, as the real ones are (a shared one
   made what hit depend on how the threads interleaved: one task's top-level call hit what another
   had computed, and the measured saving of the same program varied twelvefold run to run). Kept until
   the program ends (a training build only). */
typedef struct { uint64_t *e; uint8_t *ref, *hand; } vu_at_sim;
static VU_TL vu_at_sim *vu_at_sims;
static VU_TL int vu_at_nsims;
static int vu_at_nids;
static vu_at_sim *vu_at_mysim(int id) {
    if (id >= vu_at_nsims) {
        int n = vu_at_nsims ? vu_at_nsims : 8;
        while (n <= id) n *= 2;
        vu_at_sim *a = (vu_at_sim *)realloc(vu_at_sims, (size_t)n * sizeof *a);
        if (!a) vu_oom();
        memset(a + vu_at_nsims, 0, (size_t)(n - vu_at_nsims) * sizeof *a);
        vu_at_sims = a;
        vu_at_nsims = n;
    }
    vu_at_sim *m = &vu_at_sims[id];
    if (!m->e) {
        m->e = (uint64_t *)calloc(VU_AT_SETS * 4, 8);
        m->ref = (uint8_t *)calloc(VU_AT_SETS * 4, 1);
        m->hand = (uint8_t *)calloc(VU_AT_SETS, 1);
        if (!m->e || !m->ref || !m->hand) vu_oom();
    }
    return m;
}
static pthread_mutex_t vu_at_lock = PTHREAD_MUTEX_INITIALIZER;
static vu_at_stat *vu_at_all;
static uint64_t vu_at_tick;   /* what reading the clock costs */
static VU_TL uint64_t vu_at_over;   /* this thread's time spent instrumenting, so far */
static VU_TL uint64_t vu_at_ncall;  /* this thread's instrumented calls, so far */
VU_X28_VOID(static, vu_at_dump, (void), ()) {
    const char *path = getenv("VU_MEMO_PROFILE");
    if (!path || !*path) path = "vu-memo.profile";
    int fd = open(path, O_WRONLY | O_CREAT | O_APPEND, 0644);
    if (fd < 0) return;
    pthread_mutex_lock(&vu_at_lock);
    for (vu_at_stat *t = vu_at_all; t; t = t->next) {
        pthread_mutex_lock(&t->mu);
        /* What a would-be hit saved: the calls it made, counted (exact), times what a call of this
           function takes on average (its calls' inclusive time over the calls they made). Not each
           call's own measured time: a call of a few ns, timed with a clock that costs about as much,
           left most recursive calls at 0 or not, depending on the core the clock was calibrated on,
           and the same training run saved 270 ns a hit or 10. */
        double per = t->s_cnt && t->s_incl > 0 ? (double)t->s_incl / (double)t->s_cnt : 0.0;
        uint64_t t_all = t->s_incl > 0 ? (uint64_t)t->s_incl : 0;
        uint64_t t_hit = (uint64_t)(per * (double)t->h_cnt);
        char line[512];
        int n = snprintf(line, sizeof line, "%s %d %llu %llu %llu %llu %llu %llu %llu %llu\n", t->name, t->sret,
            (unsigned long long)t->calls, (unsigned long long)t->hits, (unsigned long long)t_all,
            (unsigned long long)t_hit, (unsigned long long)t->t_hash, (unsigned long long)t->kbytes,
            (unsigned long long)t->kmax, (unsigned long long)(t->seen_n * 16));
        uint64_t calls = t->calls;
        pthread_mutex_unlock(&t->mu);
        if (n > 0 && n < (int)sizeof line && calls > 0 && write(fd, line, (size_t)n) < 0) break;
    }
    pthread_mutex_unlock(&vu_at_lock);
    close(fd);
}
static void vu_at_start(vu_at_stat *t) {
    pthread_mutex_lock(&vu_at_lock);
    if (!t->started) {
        if (!vu_at_all) {
            atexit(vu_at_dump);
            /* (the least of 50 batches: one batch's mean, taken while the thread was descheduled,
               made the clock's cost seem large, and subtracting it from every call made the
               training's savings tenfold too small on a loaded machine, run to run) */
            uint64_t best = UINT64_MAX;
            for (int k = 0; k < 50; k++) {
                uint64_t a = vu_at_now(), b = a;
                for (int i = 0; i < 100; i++) b = vu_at_now();
                if ((b - a) / 100 < best) best = (b - a) / 100;
            }
            vu_at_tick = best;
        }
        pthread_mutex_init(&t->mu, NULL);
        t->seen = (uint64_t *)calloc(VU_AT_SEEN, 8);
        if (!t->seen) vu_oom();
        t->id = vu_at_nids++;
        t->next = vu_at_all;
        vu_at_all = t;
        __atomic_store_n(&t->started, (void *)t->seen, __ATOMIC_RELEASE);
    }
    pthread_mutex_unlock(&vu_at_lock);
}
/* A call whose key has more than VU_AT_BIG bytes isn't hashed (hashing megabytes a call would make the
   training run take hours): counted as a miss, its hashing's cost estimated (4 bytes a ns). Its bytes
   don't count toward the most a key had, so the cached build doesn't look such keys up either. */
#define VU_AT_BIG 65536
static void vu_at_big(vu_at_stat *t, int64_t kb) {
    if (!__atomic_load_n(&t->started, __ATOMIC_ACQUIRE)) vu_at_start(t);
    pthread_mutex_lock(&t->mu);
    t->calls++;
    t->t_hash += (uint64_t)kb / 4;
    t->kbytes += (uint64_t)kb;
    pthread_mutex_unlock(&t->mu);
}
/* t0: before the key was hashed */
static void vu_at_begin(vu_at_stat *t, uint64_t h, int64_t kb, uint64_t t0, vu_at_frame *f) {
    if (!__atomic_load_n(&t->started, __ATOMIC_ACQUIRE)) vu_at_start(t);
    uint64_t t1 = vu_at_now();
    pthread_mutex_lock(&t->mu);
    t->calls++;
    uint64_t hc = t1 - t0;
    t->t_hash += hc > vu_at_tick ? hc - vu_at_tick : 0;
    t->kbytes += (uint64_t)kb;
    if ((uint64_t)kb > t->kmax) t->kmax = (uint64_t)kb;
    uint64_t s = (h >> 1) & (VU_AT_SETS - 1);
    vu_at_sim *m = vu_at_mysim(t->id);
    uint64_t *e = m->e + s * 4;
    uint8_t *ref = m->ref + s * 4;
    f->hit = false;
    f->on = true;
    for (int w = 0; w < 4; w++)
        if (e[w] == h) { ref[w] = 1; f->hit = true; t->hits++; break; }
    if (!f->hit) {
        int w = 0;
        while (w < 4 && e[w]) w++;
        if (w == 4) {
            w = m->hand[s];
            while (ref[w]) { ref[w] = 0; w = (w + 1) & 3; }
            m->hand[s] = (uint8_t)((w + 1) & 3);
        }
        e[w] = h;
        ref[w] = 0;
    }
    if (((h >> 40) & 15) == 0 && t->seen_n < VU_AT_SEEN / 2) {
        uint64_t i = (h >> 13) & (VU_AT_SEEN - 1);
        while (t->seen[i] && t->seen[i] != h) i = (i + 1) & (VU_AT_SEEN - 1);
        if (!t->seen[i]) { t->seen[i] = h; t->seen_n++; }
    }
    pthread_mutex_unlock(&t->mu);
    f->t1 = vu_at_now();
    f->own = f->t1 - t0 + vu_at_tick;   /* this call's own instrumentation before its body */
    f->over0 = vu_at_over;
    vu_at_over += f->own;
    f->n0 = vu_at_ncall++;
}
static void vu_at_end(vu_at_stat *t, vu_at_frame *f) {
    uint64_t t2 = vu_at_now();
    uint64_t span = t2 - f->t1;
    /* (less instrumenting the calls inside the body, and the clock's own cost: what reading it twice
       around nothing measures. Without that a function that costs a nanosecond measured 31.) */
    uint64_t nested = vu_at_over - f->over0 - f->own + vu_at_tick;
    int64_t incl = (int64_t)span - (int64_t)nested;
    uint64_t made = vu_at_ncall - f->n0;   /* this call and the instrumented calls inside it */
    pthread_mutex_lock(&t->mu);
    t->s_incl += incl;
    t->s_cnt += made;
    if (f->hit) t->h_cnt += made;
    pthread_mutex_unlock(&t->mu);
    vu_at_over += vu_at_now() - t2 + vu_at_tick;
}
#endif
