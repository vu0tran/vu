/* vknip's terminal and file-watching glue: isatty, the terminal's width, and inotify (Linux) for
   --watch. Elsewhere vk_watch_open returns -1 and vknip polls. */
#include <unistd.h>
#include <sys/ioctl.h>
#include <poll.h>
#include <string.h>
#include <strings.h>
#include <stdlib.h>
#include <stdio.h>
#ifdef __linux__
#include <sys/inotify.h>
#endif

bool vk_isatty(int64_t fd) { return isatty((int)fd) == 1; }

/* A turn for the other tasks on this thread, when one is ready to run (a hint, read without the
   loop's lock): new tasks go to the threads in turn, the main thread's too, and a worker that never
   waits keeps whatever else is on its thread from running. vu_task_yield goes through the timers, so
   it is only worth calling when something is waiting. (This file is compiled with the runtime.) */
void vk_yield_if_ready(void) {
    vu_loop *l = vu_my;
    if (!l || !vu_cur_task) return;
    if (__atomic_load_n(&l->rhead, __ATOMIC_RELAXED) || __atomic_load_n(&l->qhead, __ATOMIC_RELAXED)) vu_task_yield();
}

/* Read-ahead of the files the parse workers are about to read (vk_readahead, then vk_take per file):
   a few threads of their own read them while the workers parse. A file not read yet when asked for
   is the worker's to read (vk_take's "\0" answer), as is one too big or past the memory cap.
   With the speculative parse's queue (vk_jobs_init right after vk_readahead, for the same files)
   the two are one: the readers read in the queue's order (the files vk_jobs_first names first), and
   vk_job_next gives out the files read so far. On macOS a worker with nothing read to take waits for
   the readers instead of opening files itself: the kernel serializes open (and each open is slow:
   about 27 us on an M1 Max), so more threads opening at once only make every open slower (38,000
   files took 0.35 s on 4 threads, 0.85 s on 10), while parsing a file takes a fraction of that. On
   Linux, where open scales with threads, such a worker reads the next file itself.
   Locks: the readers pick their next file under vkr_pmu, and an entry leaves the queued state (0)
   by a compare-and-swap, so they don't wait on the workers, who take files under vkr_mu (a file's
   text is handed over with its index: vk_job_text). Lock order: vkq_mu, vkr_mu, vkr_pmu. */
#include <pthread.h>
#include <fcntl.h>
#include <sys/stat.h>
#include <stdatomic.h>
#include <time.h>
#define VKR_THREADS 3
#define VKR_CAP ((size_t)512 << 20)   /* bytes read and not taken yet, at most (VKNIP_READAHEAD_CAP) */
static size_t vkr_cap = VKR_CAP;
#define VKR_BIG ((off_t)8 << 20)      /* larger files are left to the workers */
/* st: 0 queued, 1 reading, 2 read, 3 taken (or the worker's), 4 the worker's to read (failed, too
   big, past the cap, a duplicate) */
typedef struct { char *key; size_t klen; int st; char *buf; size_t len; } vkr_ent;
static vkr_ent *vkr_e = NULL;
static int64_t vkr_n = 0;
static size_t vkr_hcap = 0;
static size_t *vkr_h = NULL;          /* open addressing: entry index + 1, 0 empty */
static char *vkr_root = NULL;
static size_t vkr_rlen = 0;
static atomic_size_t vkr_held = 0;
static atomic_bool vkr_on = false;
static bool vkr_fresh = false;        /* started and not yet joined to a queue */
static pthread_mutex_t vkr_mu = PTHREAD_MUTEX_INITIALIZER;
static pthread_mutex_t vkr_pmu = PTHREAD_MUTEX_INITIALIZER;  /* the readers' picking */
static pthread_cond_t vkr_cv = PTHREAD_COND_INITIALIZER;    /* a file read (for vk_take) */
static pthread_cond_t vkr_wcv = PTHREAD_COND_INITIALIZER;   /* one more file to give out (for vk_job_next) */
/* (vkr_pmu) the readers' place in the queue's firsts (when joined), then in the rest */
static int64_t vkr_ifirst = 0, vkr_seq = 0;
/* (joined to the queue) the files done reading, to give out, in the order they were done */
static int64_t *vkr_ready = NULL;
static int64_t vkr_rhead = 0, vkr_rtail = 0;
static bool vkr_joined = false;       /* (changed with vkr_mu and vkr_pmu held) */
static int vkr_alive = 0;            /* readers not done */
static int64_t *vkq_first = NULL;     /* (the queue's, below: the readers' firsts too when joined) */
static int64_t vkq_nfirst = 0, vkq_ifirst = 0;
static uint64_t vkr_hash(const char *p, size_t n) {
    uint64_t h = 1469598103934665603ULL;
    for (size_t i = 0; i < n; i++) { h ^= (uint8_t)p[i]; h *= 1099511628211ULL; }
    return h;
}
static vkr_ent *vkr_find(const char *p, size_t n) {
    if (!vkr_hcap) return NULL;
    size_t h = (size_t)vkr_hash(p, n) & (vkr_hcap - 1);
    while (vkr_h[h]) {
        vkr_ent *e = &vkr_e[vkr_h[h] - 1];
        if (e->klen == n && memcmp(e->key, p, n) == 0) return e;
        h = (h + 1) & (vkr_hcap - 1);
    }
    return NULL;
}
/* (vkr_mu held) the entry leaves the queued state: to the ready list when joined to the queue */
static void vkr_settle(int64_t i) {
    if (!vkr_ready) return;
    vkr_ready[vkr_rtail++] = i;
    pthread_cond_signal(&vkr_wcv);   /* (one file: one worker, not all of them) */
}
static int vkr_st(int64_t i) { return __atomic_load_n(&vkr_e[i].st, __ATOMIC_ACQUIRE); }
/* an entry out of the queued state (to `to`): false when another thread had it first */
static bool vkr_claim(int64_t i, int to) {
    int z = 0;
    return __atomic_compare_exchange_n(&vkr_e[i].st, &z, to, false, __ATOMIC_ACQ_REL, __ATOMIC_ACQUIRE);
}
/* (vkr_pmu held) the next file to read, claimed (its state set to `to`); -1 when none is left */
static int64_t vkr_pick(int to) {
    while (vkr_joined && vkr_ifirst < vkq_nfirst) {
        int64_t i = vkq_first[vkr_ifirst++];
        if (vkr_st(i) == 0 && vkr_claim(i, to)) return i;
    }
    while (vkr_seq < vkr_n) {
        int64_t i = vkr_seq++;
        if (vkr_st(i) == 0 && vkr_claim(i, to)) return i;
    }
    return -1;
}
static void *vkr_run(void *arg) {
    (void)arg;
    char path[4096];
    for (;;) {
        pthread_mutex_lock(&vkr_pmu);
        int64_t i = vkr_pick(1);
        pthread_mutex_unlock(&vkr_pmu);
        if (i >= 0 && atomic_load_explicit(&vkr_held, memory_order_relaxed) >= vkr_cap) {
            /* (past the cap: the worker's) */
            pthread_mutex_lock(&vkr_mu);
            __atomic_store_n(&vkr_e[i].st, 4, __ATOMIC_RELEASE);
            vkr_settle(i);
            pthread_cond_broadcast(&vkr_cv);
            pthread_mutex_unlock(&vkr_mu);
            continue;
        }
        if (i < 0) {
            pthread_mutex_lock(&vkr_mu);
            /* (VKNIP_PHASES: when the last reader is done, as vknip's phases are timed) */
            if (--vkr_alive == 0) pthread_cond_broadcast(&vkr_wcv);
            if (vkr_alive == 0 && getenv("VKNIP_PHASES")) {
                struct timespec ts;
                clock_gettime(CLOCK_MONOTONIC, &ts);
                fprintf(stderr, "PHASE %.6f readahead done\n", (double)ts.tv_sec + (double)ts.tv_nsec / 1e9);
            }
            pthread_mutex_unlock(&vkr_mu);
            return NULL;
        }
        vkr_ent *e = &vkr_e[i];
        bool ok = false;
        char *buf = NULL;
        size_t len = 0;
        if (vkr_rlen + e->klen + 1 < sizeof path) {
            memcpy(path, vkr_root, vkr_rlen);
            memcpy(path + vkr_rlen, e->key, e->klen);
            path[vkr_rlen + e->klen] = 0;
            int fd = open(path, O_RDONLY | O_CLOEXEC);
            struct stat st;
            if (fd >= 0 && fstat(fd, &st) == 0 && S_ISREG(st.st_mode) && st.st_size <= VKR_BIG) {
                buf = malloc((size_t)st.st_size + 1);
                size_t want = (size_t)st.st_size;
                ok = true;
                while (len < want) {
                    ssize_t r = read(fd, buf + len, want - len);
                    if (r < 0) { ok = false; break; }
                    if (r == 0) break;
                    len += (size_t)r;
                }
                if (ok) {   /* (a file that grew since fstat: the rest too) */
                    char extra[4096];
                    ssize_t r;
                    while ((r = read(fd, extra, sizeof extra)) > 0) {
                        buf = realloc(buf, len + (size_t)r + 1);
                        memcpy(buf + len, extra, (size_t)r);
                        len += (size_t)r;
                    }
                    if (r < 0) ok = false;
                }
            }
            if (fd >= 0) close(fd);
        }
        pthread_mutex_lock(&vkr_mu);
        if (ok) { e->buf = buf; e->len = len; atomic_fetch_add(&vkr_held, len); __atomic_store_n(&e->st, 2, __ATOMIC_RELEASE); }
        else { free(buf); __atomic_store_n(&e->st, 4, __ATOMIC_RELEASE); }   /* (the worker reads it, and reports the error as it would) */
        vkr_settle(i);
        pthread_cond_broadcast(&vkr_cv);
        pthread_mutex_unlock(&vkr_mu);
    }
}
/* paths: one per line, relative to root (a prefix: "" or "dir/"); once per run */
void vk_readahead(const vu_str *root, const vu_str *paths) {
    if (atomic_load(&vkr_on) || getenv("VKNIP_NO_READAHEAD")) return;
    int64_t n = 0;
    for (int64_t i = 0; i < paths->len; i++) if (paths->data[i] == '\n') n++;
    if (paths->len && paths->data[paths->len - 1] != '\n') n++;
    if (!n) return;
    vkr_e = calloc((size_t)n, sizeof(vkr_ent));
    vkr_hcap = 16;
    while (vkr_hcap < (size_t)n * 2) vkr_hcap *= 2;
    vkr_h = calloc(vkr_hcap, sizeof(size_t));
    vkr_root = malloc((size_t)root->len + 1);
    memcpy(vkr_root, root->data, (size_t)root->len);
    vkr_rlen = (size_t)root->len;
    vkr_ready = NULL;   /* (vk_jobs_init makes it, joining the queue) */
    const char *d = (const char *)paths->data;
    size_t a = 0;
    int64_t k = 0;
    /* (entry k is line k, so that it is also the queue's index k; a repeated path is the worker's) */
    for (size_t i = 0; i <= (size_t)paths->len && k < n; i++) {
        if (i < (size_t)paths->len && d[i] != '\n') continue;
        size_t len = i - a;
        vkr_ent *e = &vkr_e[k];
        e->key = malloc(len + 1);
        memcpy(e->key, d + a, len);
        e->key[len] = 0;
        e->klen = len;
        if (!len || vkr_find(d + a, len)) e->st = 4;
        else {
            size_t h = (size_t)vkr_hash(e->key, len) & (vkr_hcap - 1);
            while (vkr_h[h]) h = (h + 1) & (vkr_hcap - 1);
            vkr_h[h] = (size_t)k + 1;
        }
        k++;
        a = i + 1;
    }
    vkr_n = k;
    vkr_fresh = true;
    atomic_store(&vkr_on, true);
    int nt = VKR_THREADS;
    const char *ev = getenv("VKNIP_READAHEAD_THREADS");
    if (ev && atoi(ev) > 0) nt = atoi(ev);
    vkr_alive = nt;
    const char *ec = getenv("VKNIP_READAHEAD_CAP");
    if (ec && *ec) vkr_cap = (size_t)strtoull(ec, NULL, 10);
    for (int t = 0; t < nt; t++) {
        pthread_t th;
        pthread_attr_t at;
        pthread_attr_init(&at);
        pthread_attr_setdetachstate(&at, PTHREAD_CREATE_DETACHED);
        pthread_create(&th, &at, vkr_run, NULL);
        pthread_attr_destroy(&at);
    }
}
/* a file read ahead (waiting while a reader has it), once; "\0" when it wasn't: the caller reads it */
vu_str vk_take(const vu_str *path) {
    if (!atomic_load(&vkr_on)) return vu_str_from("\0", 1);
    pthread_mutex_lock(&vkr_mu);
    vkr_ent *e = vkr_find((const char *)path->data, (size_t)path->len);
    int64_t i = e ? e - vkr_e : -1;
    for (;;) {
        if (!e || vkr_st(i) == 3) { pthread_mutex_unlock(&vkr_mu); return vu_str_from("\0", 1); }
        if (vkr_st(i) == 1) { pthread_cond_wait(&vkr_cv, &vkr_mu); continue; }
        if (vkr_st(i) == 0) {
            if (!vkr_claim(i, 3)) continue;   /* (a reader has it now) */
            vkr_settle(i);   /* (the queue still gives it out) */
            pthread_mutex_unlock(&vkr_mu);
            return vu_str_from("\0", 1);
        }
        break;
    }
    if (vkr_st(i) != 2) {
        __atomic_store_n(&e->st, 3, __ATOMIC_RELEASE);
        pthread_mutex_unlock(&vkr_mu);
        return vu_str_from("\0", 1);
    }
    char *buf = e->buf;
    size_t len = e->len;
    e->buf = NULL;
    __atomic_store_n(&e->st, 3, __ATOMIC_RELEASE);
    atomic_fetch_sub(&vkr_held, len);
    pthread_mutex_unlock(&vkr_mu);
    vu_str r = vu_str_from(buf ? buf : "", (int64_t)len);
    free(buf);
    return r;
}

/* The speculative parse's queue (vk_jobs_init, vk_job_next): the files in order, except those the
   main thread asks for first (vk_jobs_first: the first wave's, once it is known, so it waits less).
   Joined to the read-ahead (see above) when that was started for the same files. */
static pthread_mutex_t vkq_mu = PTHREAD_MUTEX_INITIALIZER;
static unsigned char *vkq_taken = NULL;
static int64_t vkq_n = 0, vkq_seq = 0, vkq_given = 0;
static char *vkq_paths = NULL;        /* the files, one per line (vk_job_path), and where each starts */
static int64_t *vkq_poff = NULL;
/* paths: the n files, one per line */
void vk_jobs_init(const vu_str *paths) {
    int64_t n = 0;
    for (int64_t i = 0; i < paths->len; i++) if (paths->data[i] == '\n') n++;
    if (paths->len && paths->data[paths->len - 1] != '\n') n++;
    pthread_mutex_lock(&vkq_mu);
    free(vkq_taken);
    free(vkq_first);
    free(vkq_paths);
    free(vkq_poff);
    vkq_paths = malloc((size_t)paths->len + 1);
    memcpy(vkq_paths, paths->data, (size_t)paths->len);
    vkq_paths[paths->len] = '\n';
    vkq_poff = malloc(sizeof(int64_t) * (size_t)(n + 1));
    int64_t k = 0;
    vkq_poff[0] = 0;
    for (int64_t i = 0; i <= paths->len && k < n; i++)
        if (vkq_paths[i] == '\n') vkq_poff[++k] = i + 1;
    vkq_taken = calloc((size_t)(n > 0 ? n : 1), 1);
    vkq_first = NULL;
    vkq_n = n; vkq_seq = 0; vkq_given = 0; vkq_nfirst = vkq_ifirst = 0;
    pthread_mutex_lock(&vkr_mu);
    pthread_mutex_lock(&vkr_pmu);
    bool joined = vkr_fresh && n == vkr_n && !getenv("VKNIP_NO_JOIN");
    vkr_fresh = false;
    if (joined) {
        vkr_ready = malloc(sizeof(int64_t) * (size_t)(n > 0 ? n : 1));
        vkr_rhead = vkr_rtail = 0;
        /* (the files settled so far: those settled later go to the list as they settle) */
        for (int64_t i = 0; i < n; i++)
            if (vkr_st(i) != 0 && vkr_st(i) != 1) vkr_ready[vkr_rtail++] = i;
    }
    vkr_joined = joined;
    pthread_mutex_unlock(&vkr_pmu);
    pthread_mutex_unlock(&vkr_mu);
    pthread_mutex_unlock(&vkq_mu);
}
/* (joined) the text of the file vk_job_next gave this thread last (vk_job_text) */
static __thread char *vkq_tbuf = NULL;
static __thread size_t vkq_tlen = 0;
static __thread bool vkq_thave = false;
/* (vkr_mu held) file i given out: its text, when read, kept for vk_job_text */
static int64_t vkq_give(int64_t i) {
    vkq_taken[i] = 1;
    vkq_given++;
    vkr_ent *e = &vkr_e[i];
    if (vkr_st(i) == 2) {
        vkq_tbuf = e->buf;
        vkq_tlen = e->len;
        vkq_thave = true;
        e->buf = NULL;
        atomic_fetch_sub(&vkr_held, e->len);
    }
    __atomic_store_n(&e->st, 3, __ATOMIC_RELEASE);
    return i;
}
/* (joined) the next index to parse; vkr_mu held */
static int64_t vkq_next_joined(void) {
    for (;;) {
        /* a first one that is read, then the first read */
        while (vkq_ifirst < vkq_nfirst && vkq_taken[vkq_first[vkq_ifirst]]) vkq_ifirst++;
        for (int64_t j = vkq_ifirst; j < vkq_nfirst && j < vkq_ifirst + 64; j++) {
            int64_t i = vkq_first[j];
            int st = vkr_st(i);
            if (!vkq_taken[i] && st != 0 && st != 1) return vkq_give(i);
        }
        while (vkr_rhead < vkr_rtail) {
            int64_t i = vkr_ready[vkr_rhead++];
            if (!vkq_taken[i]) return vkq_give(i);
        }
        if (vkq_given >= vkq_n) return -1;
#ifndef __APPLE__
        /* (opening scales here: the next file not being read is this worker's to read) */
        pthread_mutex_lock(&vkr_pmu);
        int64_t i = vkr_pick(3);
        pthread_mutex_unlock(&vkr_pmu);
        if (i >= 0) {
            vkq_taken[i] = 1;
            vkq_given++;
            return i;
        }
#endif
        /* nothing read yet: a turn for this thread's other tasks when one is ready, else a wait for
           the readers (a short one: a task may be given to this thread meanwhile) */
        vu_loop *l = vu_my;
        if (l && vu_cur_task && (__atomic_load_n(&l->rhead, __ATOMIC_RELAXED) || __atomic_load_n(&l->qhead, __ATOMIC_RELAXED))) {
            pthread_mutex_unlock(&vkr_mu);
            vu_task_yield();
            pthread_mutex_lock(&vkr_mu);
            continue;
        }
        struct timespec ts;
        clock_gettime(CLOCK_REALTIME, &ts);
        ts.tv_nsec += 2000000;
        if (ts.tv_nsec >= 1000000000) { ts.tv_sec++; ts.tv_nsec -= 1000000000; }
        pthread_cond_timedwait(&vkr_wcv, &vkr_mu, &ts);
    }
}
/* the path of the queue's file i (set once by vk_jobs_init: read without the lock) */
vu_str vk_job_path(int64_t i) {
    if (i < 0 || i >= vkq_n || !vkq_poff) return vu_str_from("", 0);
    return vu_str_from(vkq_paths + vkq_poff[i], vkq_poff[i + 1] - vkq_poff[i] - 1);
}
/* the text of the file vk_job_next just gave this thread, when it was read ahead; "\0" otherwise
   (then vk_take, or the worker reads it) */
vu_str vk_job_text(void) {
    if (!vkq_thave) return vu_str_from("\0", 1);
    vu_str r = vu_str_from(vkq_tbuf ? vkq_tbuf : "", (int64_t)vkq_tlen);
    free(vkq_tbuf);
    vkq_tbuf = NULL;
    vkq_thave = false;
    return r;
}
/* the next index to parse, -1 when every one was given out */
int64_t vk_job_next(void) {
    int64_t r = -1;
    if (vkq_thave) { free(vkq_tbuf); vkq_tbuf = NULL; vkq_thave = false; }   /* (one not asked for) */
    pthread_mutex_lock(&vkq_mu);
    if (vkr_joined) {
        pthread_mutex_unlock(&vkq_mu);
        pthread_mutex_lock(&vkr_mu);
        r = vkq_next_joined();
        pthread_mutex_unlock(&vkr_mu);
        return r;
    }
    while (vkq_ifirst < vkq_nfirst) {
        int64_t i = vkq_first[vkq_ifirst++];
        if (i >= 0 && i < vkq_n && !vkq_taken[i]) { r = i; break; }
    }
    if (r < 0) {
        while (vkq_seq < vkq_n && vkq_taken[vkq_seq]) vkq_seq++;
        if (vkq_seq < vkq_n) r = vkq_seq++;
    }
    if (r >= 0) vkq_taken[r] = 1;
    pthread_mutex_unlock(&vkq_mu);
    return r;
}
/* idxs: indexes, one per line, to give out before the rest (in that order), and to read first */
void vk_jobs_first(const vu_str *idxs) {
    pthread_mutex_lock(&vkq_mu);
    bool joined = vkr_joined;
    if (joined) { pthread_mutex_lock(&vkr_mu); pthread_mutex_lock(&vkr_pmu); }
    int64_t cnt = 0;
    for (int64_t i = 0; i < idxs->len; i++) if (idxs->data[i] == '\n') cnt++;
    int64_t *nf = malloc(sizeof(int64_t) * (size_t)(vkq_nfirst - vkq_ifirst + cnt + 1));
    int64_t m = 0;
    for (int64_t i = vkq_ifirst; i < vkq_nfirst; i++) nf[m++] = vkq_first[i];
    int64_t v = 0;
    bool any = false;
    for (int64_t i = 0; i < idxs->len; i++) {
        unsigned char c = idxs->data[i];
        if (c >= '0' && c <= '9') { v = v * 10 + (c - '0'); any = true; }
        else if (c == '\n') { if (any && v < vkq_n) nf[m++] = v; v = 0; any = false; }
    }
    free(vkq_first);
    vkq_first = nf; vkq_nfirst = m; vkq_ifirst = 0;
    if (joined) { vkr_ifirst = 0; pthread_mutex_unlock(&vkr_pmu); pthread_mutex_unlock(&vkr_mu); }
    pthread_mutex_unlock(&vkq_mu);
}

/* the processors online (Linux and macOS alike) */
int64_t vk_cpus(void) { long n = sysconf(_SC_NPROCESSORS_ONLN); return n < 1 ? 1 : (int64_t)n; }

int64_t vk_columns(int64_t fd) {
    struct winsize w;
    if (ioctl((int)fd, TIOCGWINSZ, &w) == 0 && w.ws_col > 0) return w.ws_col;
    return 0;
}

int64_t vk_watch_open(void) {
#ifdef __linux__
    return inotify_init1(IN_CLOEXEC);
#else
    return -1;
#endif
}

int64_t vk_watch_add(int64_t fd, const vu_str *path) {
#ifdef __linux__
    char buf[4096];
    if (path->len >= (int64_t)sizeof buf) return -1;
    memcpy(buf, path->data, path->len);
    buf[path->len] = 0;
    return inotify_add_watch((int)fd, buf, IN_CREATE | IN_DELETE | IN_MODIFY | IN_MOVED_FROM | IN_MOVED_TO | IN_CLOSE_WRITE | IN_DELETE_SELF | IN_ONLYDIR);
#else
    (void)fd; (void)path;
    return -1;
#endif
}

/* Waits up to timeout_ms for events; returns them as lines "wd \t kind \t name \n" (kind: c created,
   d deleted, m modified, D a created folder, X a deleted folder), "" when none came. */
vu_str vk_watch_read(int64_t fd, int64_t timeout_ms) {
#ifdef __linux__
    struct pollfd p = { (int)fd, POLLIN, 0 };
    if (poll(&p, 1, (int)timeout_ms) <= 0) return vu_str_from("", 0);
    char buf[65536] __attribute__((aligned(__alignof__(struct inotify_event))));
    ssize_t n = read((int)fd, buf, sizeof buf);
    if (n <= 0) return vu_str_from("", 0);
    size_t cap = 1024, len = 0;
    char *out = malloc(cap);
    for (char *q = buf; q < buf + n;) {
        struct inotify_event *e = (struct inotify_event *)q;
        char kind = 'm';
        bool dir = (e->mask & IN_ISDIR) != 0;
        if (e->mask & (IN_CREATE | IN_MOVED_TO)) kind = dir ? 'D' : 'c';
        else if (e->mask & (IN_DELETE | IN_MOVED_FROM)) kind = dir ? 'X' : 'd';
        else if (e->mask & IN_DELETE_SELF) kind = 'X';
        size_t nl = e->len ? strlen(e->name) : 0;
        size_t need = len + nl + 48;
        if (need > cap) { while (need > cap) cap *= 2; out = realloc(out, cap); }
        len += (size_t)snprintf(out + len, cap - len, "%d\t%c\t", e->wd, kind);
        memcpy(out + len, e->name, nl);
        len += nl;
        out[len++] = '\n';
        q += sizeof(struct inotify_event) + e->len;
    }
    vu_str r = vu_str_from(out, (int64_t)len);
    free(out);
    return r;
#else
    (void)fd;
    usleep((useconds_t)(timeout_ms * 1000));
    return vu_str_from("", 0);
#endif
}

/* A cache of the file system for one run: each folder is read once (its names as fs.list gives
   them, sorted by bytes with "/" after folders, and which of them are symbolic links) and each path
   is stat-ed once. vknip writes files only after the analysis (--fix, --cache), and nothing it
   reads is looked at again after that. */
#include <dirent.h>
#include <errno.h>
#include <sys/stat.h>
#include <limits.h>
#include <pthread.h>
typedef struct { char *key; size_t klen; int kind; bool listed, list_ok; char *list; size_t list_len; char *links; size_t links_len; } vk_fent;
static vk_fent *vkf_tab = NULL;
static size_t vkf_cap = 0, vkf_n = 0;
static pthread_mutex_t vkf_mu = PTHREAD_MUTEX_INITIALIZER;
static uint64_t vkf_hash(const char *p, size_t n) {
    uint64_t h = 1469598103934665603ULL;
    for (size_t i = 0; i < n; i++) { h ^= (uint8_t)p[i]; h *= 1099511628211ULL; }
    return h;
}
static vk_fent *vkf_get(const char *p, size_t n) {
    if (vkf_n * 2 >= vkf_cap) {
        size_t nc = vkf_cap ? vkf_cap * 2 : 4096;
        vk_fent *nt = calloc(nc, sizeof(vk_fent));
        for (size_t i = 0; i < vkf_cap; i++) {
            if (!vkf_tab[i].key) continue;
            size_t h = (size_t)vkf_hash(vkf_tab[i].key, vkf_tab[i].klen) & (nc - 1);
            while (nt[h].key) h = (h + 1) & (nc - 1);
            nt[h] = vkf_tab[i];
        }
        free(vkf_tab);
        vkf_tab = nt;
        vkf_cap = nc;
    }
    size_t h = (size_t)vkf_hash(p, n) & (vkf_cap - 1);
    while (vkf_tab[h].key) {
        if (vkf_tab[h].klen == n && memcmp(vkf_tab[h].key, p, n) == 0) return &vkf_tab[h];
        h = (h + 1) & (vkf_cap - 1);
    }
    vk_fent *e = &vkf_tab[h];
    e->key = malloc(n + 1);
    memcpy(e->key, p, n);
    e->key[n] = 0;
    e->klen = n;
    e->kind = -1;
    vkf_n++;
    return e;
}
typedef struct { char *s; size_t n; } vkf_name;
static int vkf_cmp(const void *a, const void *b) {
    const vkf_name *x = a, *y = b;
    size_t n = x->n < y->n ? x->n : y->n;
    int c = n ? memcmp(x->s, y->s, n) : 0;
    return c ? c : (x->n < y->n ? -1 : x->n > y->n);
}
/* (the folder's names, "\0" after each, and its links, "\n" after each) */
static void vkf_list(vk_fent *e, const char *path) {
    e->listed = true;
    DIR *d = opendir(path);
    if (!d) return;
    e->list_ok = true;
    size_t n = 0, cap = 64, lcap = 64, llen = 0;
    vkf_name *names = malloc(cap * sizeof(vkf_name));
    char *links = malloc(lcap);
    struct dirent *ent;
    size_t plen = strlen(path);
    while ((ent = readdir(d))) {
        if (!strcmp(ent->d_name, ".") || !strcmp(ent->d_name, "..")) continue;
        size_t nl = strlen(ent->d_name);
        bool dir = ent->d_type == DT_DIR;
        bool link = ent->d_type == DT_LNK;
        if (ent->d_type == DT_UNKNOWN || ent->d_type == DT_LNK) {
            char *full = malloc(plen + nl + 2);
            memcpy(full, path, plen);
            full[plen] = '/';
            memcpy(full + plen + 1, ent->d_name, nl + 1);
            struct stat st;
            dir = stat(full, &st) == 0 && S_ISDIR(st.st_mode);
            if (ent->d_type == DT_UNKNOWN) link = lstat(full, &st) == 0 && S_ISLNK(st.st_mode);
            free(full);
        }
        if (n == cap) { cap *= 2; names = realloc(names, cap * sizeof(vkf_name)); }
        names[n].s = malloc(nl + 2);
        memcpy(names[n].s, ent->d_name, nl);
        if (dir) names[n].s[nl++] = '/';
        names[n].s[nl] = 0;
        names[n].n = nl;
        n++;
        if (link) {
            size_t ln = strlen(ent->d_name);
            while (llen + ln + 1 > lcap) { lcap *= 2; links = realloc(links, lcap); }
            memcpy(links + llen, ent->d_name, ln);
            llen += ln;
            links[llen++] = '\n';
        }
    }
    closedir(d);
    qsort(names, n, sizeof(vkf_name), vkf_cmp);
    size_t tot = 0;
    for (size_t i = 0; i < n; i++) tot += names[i].n + 1;
    e->list = malloc(tot + 1);
    size_t k = 0;
    for (size_t i = 0; i < n; i++) { memcpy(e->list + k, names[i].s, names[i].n); k += names[i].n; e->list[k++] = 0; free(names[i].s); }
    free(names);
    e->list_len = k;
    e->links = links;
    e->links_len = llen;
}
static bool vkf_cpath(const vu_str *path, char *buf, size_t size) {
    if (path->len >= (int64_t)size - 1) return false;
    memcpy(buf, path->data, path->len);
    buf[path->len] = 0;
    if (path->len == 0) { buf[0] = '.'; buf[1] = 0; }
    return true;
}
/* Lists a folder outside the lock and puts the listing in the cache (unless another thread did
   first), with the kinds of the entries the listing tells (a folder, a plain file: what stat would
   say). Returns with vkf_mu held and the folder's entry. */
static void vkf_set_kind(const char *dir, size_t dl, const char *name, size_t nl, int kind) {
    char kb[4096];
    size_t n = 0;
    if (!(dl == 0 || (dl == 1 && dir[0] == '.'))) {
        if (dl + nl + 2 > sizeof kb) return;
        memcpy(kb, dir, dl);
        n = dl;
        if (kb[n - 1] != '/') kb[n++] = '/';
    } else if (nl + 1 > sizeof kb) return;
    memcpy(kb + n, name, nl);
    n += nl;
    vk_fent *c = vkf_get(kb, n);
    if (c->kind < 0) c->kind = kind;
}
static vk_fent *vkf_listed_locked(const char *key, size_t klen, const char *cpath) {
    pthread_mutex_lock(&vkf_mu);
    vk_fent *e = vkf_get(key, klen);
    if (e->listed) return e;
    pthread_mutex_unlock(&vkf_mu);
    vk_fent t;
    memset(&t, 0, sizeof t);
    vkf_list(&t, cpath);
    pthread_mutex_lock(&vkf_mu);
    e = vkf_get(key, klen);
    if (e->listed) { free(t.list); free(t.links); return e; }
    e->listed = true;
    e->list_ok = t.list_ok;
    e->list = t.list;
    e->list_len = t.list_len;
    e->links = t.links;
    e->links_len = t.links_len;
    if (t.list_ok) {
        /* (links' kinds are left to stat: it follows them) */
        size_t a = 0;
        for (size_t i = 0; i < t.list_len; i++) {
            if (t.list[i] != 0) continue;
            size_t nl = i - a;
            const char *nm = t.list + a;
            a = i + 1;
            if (nl == 0) continue;
            bool dir = nm[nl - 1] == '/';
            size_t bl = dir ? nl - 1 : nl;
            bool link = false;
            for (size_t q = 0; q < t.links_len;) {
                size_t z = q;
                while (z < t.links_len && t.links[z] != '\n') z++;
                if (z - q == bl && memcmp(t.links + q, nm, bl) == 0) { link = true; break; }
                q = z + 1;
            }
            if (!link) vkf_set_kind(key, klen, nm, bl, dir ? 2 : 1);
        }
        e = vkf_get(key, klen); /* (the table may have grown) */
    }
    return e;
}
/* The small files the resolvers read again and again (package.json, tsconfig.json), read once per
   run: each resolver thread has caches of its own, and each loaded them all again (on a monorepo of
   100 workspaces and 400 packages: the root tsconfig.json opened 1,200 times, each package's
   package.json 25 times, a quarter of all the files opened). Another thread asking for a file being
   read waits for it. */
typedef struct { char *key; size_t klen; int st; char *txt; size_t len; } vkm_ent;   /* st: 0 new, 1 reading, 2 read, 3 failed */
static vkm_ent *vkm_tab = NULL;
static size_t vkm_cap = 0, vkm_n = 0;
static pthread_mutex_t vkm_mu = PTHREAD_MUTEX_INITIALIZER;
static pthread_cond_t vkm_cv = PTHREAD_COND_INITIALIZER;
/* (vkm_mu held; the table may grow, so an entry is looked up again after the lock was let go) */
static vkm_ent *vkm_get(const char *p, size_t n) {
    if (vkm_n * 2 >= vkm_cap) {
        size_t nc = vkm_cap ? vkm_cap * 2 : 1024;
        vkm_ent *nt = calloc(nc, sizeof(vkm_ent));
        for (size_t i = 0; i < vkm_cap; i++) {
            if (!vkm_tab[i].key) continue;
            size_t h = (size_t)vkf_hash(vkm_tab[i].key, vkm_tab[i].klen) & (nc - 1);
            while (nt[h].key) h = (h + 1) & (nc - 1);
            nt[h] = vkm_tab[i];
        }
        free(vkm_tab);
        vkm_tab = nt;
        vkm_cap = nc;
    }
    size_t h = (size_t)vkf_hash(p, n) & (vkm_cap - 1);
    while (vkm_tab[h].key) {
        if (vkm_tab[h].klen == n && memcmp(vkm_tab[h].key, p, n) == 0) return &vkm_tab[h];
        h = (h + 1) & (vkm_cap - 1);
    }
    vkm_ent *e = &vkm_tab[h];
    e->key = malloc(n + 1);
    memcpy(e->key, p, n);
    e->key[n] = 0;
    e->klen = n;
    vkm_n++;
    return e;
}
/* fs.read, once per run: "1" then the text, or "0" when it can't be read */
vu_str vk_read_meta(const vu_str *path) {
    char buf[4096];
    if (path->len == 0 || !vkf_cpath(path, buf, sizeof buf)) return vu_str_from("0", 1);
    const char *k = (const char *)path->data;
    size_t kl = (size_t)path->len;
    pthread_mutex_lock(&vkm_mu);
    vkm_ent *e = vkm_get(k, kl);
    while (e->st == 1) { pthread_cond_wait(&vkm_cv, &vkm_mu); e = vkm_get(k, kl); }
    if (e->st == 0) {
        e->st = 1;
        pthread_mutex_unlock(&vkm_mu);
        bool ok = false;
        char *t = NULL;
        size_t len = 0, cap = 0;
        int fd;
        do fd = open(buf, O_RDONLY | O_CLOEXEC); while (fd < 0 && errno == EINTR);
        struct stat st;
        if (fd >= 0 && fstat(fd, &st) == 0 && !S_ISDIR(st.st_mode)) {
            cap = (size_t)(st.st_size > 0 ? st.st_size : 0) + 2;
            t = malloc(cap);
            t[0] = '1';
            len = 1;
            ok = true;
            for (;;) {
                if (len == cap) { cap *= 2; t = realloc(t, cap); }
                ssize_t r = read(fd, t + len, cap - len);
                if (r < 0) { if (errno == EINTR) continue; ok = false; break; }
                if (r == 0) break;
                len += (size_t)r;
            }
        }
        if (fd >= 0) close(fd);
        pthread_mutex_lock(&vkm_mu);
        e = vkm_get(k, kl);
        if (ok) { e->txt = t; e->len = len; e->st = 2; }
        else { free(t); e->st = 3; }
        pthread_cond_broadcast(&vkm_cv);
    }
    vu_str r = e->st == 2 ? vu_str_from(e->txt, (int64_t)e->len) : vu_str_from("0", 1);
    pthread_mutex_unlock(&vkm_mu);
    return r;
}
/* fs.list, cached: "1" then each name and "\0", or "0" when the folder can't be read */
vu_str vk_list(const vu_str *path) {
    char buf[4096];
    if (!vkf_cpath(path, buf, sizeof buf)) return vu_str_from("0", 1);
    vk_fent *e = vkf_listed_locked((const char *)path->data, (size_t)path->len, buf);
    vu_str r;
    if (!e->list_ok) r = vu_str_from("0", 1);
    else {
        char *t = malloc(e->list_len + 1);
        t[0] = '1';
        memcpy(t + 1, e->list, e->list_len);
        r = vu_str_from(t, (int64_t)e->list_len + 1);
        free(t);
    }
    pthread_mutex_unlock(&vkf_mu);
    return r;
}
/* The names of a folder's entries that are symbolic links, one per line ("" none or unreadable). */
vu_str vk_links(const vu_str *path) {
    char buf[4096];
    if (!vkf_cpath(path, buf, sizeof buf)) return vu_str_from("", 0);
    vk_fent *e = vkf_listed_locked((const char *)path->data, (size_t)path->len, buf);
    vu_str r = e->list_ok ? vu_str_from(e->links, (int64_t)e->links_len) : vu_str_from("", 0);
    pthread_mutex_unlock(&vkf_mu);
    return r;
}
/* The folders below root listed ahead of the walk, on a few threads of their own (the walk is one
   folder at a time, each listing a system call or two): breadth first, not node_modules or .git, at
   most VKP_MAX folders. The walk then mostly finds its listings in the cache. Detached: a run that
   ends first just stops them. */
#define VKP_THREADS 3
#define VKP_MAX 200000
static pthread_mutex_t vkp_mu = PTHREAD_MUTEX_INITIALIZER;
static pthread_cond_t vkp_cv = PTHREAD_COND_INITIALIZER;
static char **vkp_q = NULL;
static size_t vkp_head = 0, vkp_len = 0, vkp_cap = 0, vkp_seen = 0;
static int vkp_active = 0;
static bool vkp_started = false;
static void vkp_push(char *d) {
    if (vkp_seen >= VKP_MAX) { free(d); return; }
    vkp_seen++;
    if (vkp_len == vkp_cap) { vkp_cap = vkp_cap ? vkp_cap * 2 : 1024; vkp_q = realloc(vkp_q, vkp_cap * sizeof(char *)); }
    vkp_q[vkp_len++] = d;
}
static void *vkp_run(void *arg) {
    (void)arg;
    for (;;) {
        pthread_mutex_lock(&vkp_mu);
        while (vkp_head == vkp_len && vkp_active > 0) pthread_cond_wait(&vkp_cv, &vkp_mu);
        if (vkp_head == vkp_len) { pthread_cond_broadcast(&vkp_cv); pthread_mutex_unlock(&vkp_mu); return NULL; }
        char *d = vkp_q[vkp_head++];
        vkp_active++;
        pthread_mutex_unlock(&vkp_mu);
        size_t dl = strlen(d);
        char cp[4096];
        if (dl + 1 < sizeof cp) {
            memcpy(cp, d, dl + 1);
            if (dl == 0) { cp[0] = '.'; cp[1] = 0; }
            /* (the subfolders, copied while the lock is held) */
            vk_fent *e = vkf_listed_locked(d, dl, cp);
            char *subs = NULL;
            size_t sl = 0;
            if (e->list_ok && e->list_len) { subs = malloc(e->list_len); memcpy(subs, e->list, e->list_len); sl = e->list_len; }
            pthread_mutex_unlock(&vkf_mu);
            size_t a = 0;
            pthread_mutex_lock(&vkp_mu);
            for (size_t i = 0; i < sl; i++) {
                if (subs[i] != 0) continue;
                size_t nl = i - a;
                const char *nm = subs + a;
                a = i + 1;
                if (nl < 2 || nm[nl - 1] != '/') continue;
                nl--;
                if ((nl == 12 && !memcmp(nm, "node_modules", 12)) || (nl == 4 && !memcmp(nm, ".git", 4))) continue;
                /* (the keys vknip's paths have: "." lists "name", "dir" lists "dir/name") */
                size_t o = dl == 0 || (dl == 1 && d[0] == '.') ? 0 : d[dl - 1] == '/' ? dl : dl + 1;
                char *c = malloc(o + nl + 1);
                if (o) { memcpy(c, d, dl); c[o - 1] = '/'; }
                memcpy(c + o, nm, nl);
                c[o + nl] = 0;
                vkp_push(c);
            }
            pthread_cond_broadcast(&vkp_cv);
            pthread_mutex_unlock(&vkp_mu);
            free(subs);
        }
        free(d);
        pthread_mutex_lock(&vkp_mu);
        vkp_active--;
        pthread_cond_broadcast(&vkp_cv);
        pthread_mutex_unlock(&vkp_mu);
    }
}
void vk_prelist(const vu_str *root) {
    if (getenv("VKNIP_NO_PRELIST") || root->len >= 4000) return;
    pthread_mutex_lock(&vkp_mu);
    if (vkp_started) { pthread_mutex_unlock(&vkp_mu); return; }
    vkp_started = true;
    char *d = malloc((size_t)root->len + 1);
    memcpy(d, root->data, (size_t)root->len);
    d[root->len] = 0;
    vkp_push(d);
    pthread_mutex_unlock(&vkp_mu);
    for (int i = 0; i < VKP_THREADS; i++) {
        pthread_t t;
        pthread_attr_t at;
        pthread_attr_init(&at);
        pthread_attr_setdetachstate(&at, PTHREAD_CREATE_DETACHED);
        pthread_create(&t, &at, vkp_run, NULL);
        pthread_attr_destroy(&at);
    }
}
/* stat, cached: 0 nothing there, 1 a file (or anything but a folder), 2 a folder */
int64_t vk_kind(const vu_str *path) {
    char buf[4096];
    if (path->len >= (int64_t)sizeof buf - 1) return 0;
    memcpy(buf, path->data, path->len);
    buf[path->len] = 0;
    pthread_mutex_lock(&vkf_mu);
    vk_fent *e = vkf_get(path->data, (size_t)path->len);
    if (e->kind < 0) {
        /* (a folder listed without links names every entry it has, with its kind: a name it lacks
           isn't there) */
        const char *pd = (const char *)path->data;
        size_t n = (size_t)path->len, sl = n;
        while (sl > 0 && pd[sl - 1] != '/') sl--;
        bool plain = n > 0 && pd[0] != '/' && sl < n && !memmem(pd, n, "//", 2) && !memmem(pd, n, "/./", 3) && !memmem(pd, n, "/../", 4)
            && !(n >= 2 && pd[0] == '.' && pd[1] == '/') && !(n >= 3 && pd[0] == '.' && pd[1] == '.' && pd[2] == '/');
        const char *nm = pd + sl;
        size_t nl = n - sl;
        if (plain && ((nl == 1 && nm[0] == '.') || (nl == 2 && nm[0] == '.' && nm[1] == '.'))) plain = false;
        for (size_t i = 0; plain && i < nl; i++) if ((unsigned char)nm[i] >= 128) plain = false;
        if (plain) {
            vk_fent *par = sl == 0 ? vkf_get(".", 1) : vkf_get(pd, sl - 1);
            /* (and no entry the same but for case: macOS's file systems ignore it, and stat would find it) */
            bool absent = par->listed && par->list_ok && par->links_len == 0;
            for (size_t a = 0, i = 0; absent && i < par->list_len; i++) {
                if (par->list[i] != 0) continue;
                size_t el = i - a;
                const char *en = par->list + a;
                a = i + 1;
                if (el > 0 && en[el - 1] == '/') el--;
                if (el == nl && strncasecmp(en, nm, nl) == 0) absent = false;
            }
            e = vkf_get(pd, n);   /* (the table may have grown) */
            if (absent && e->kind < 0) e->kind = 0;
        }
    }
    if (e->kind < 0) {
        struct stat st;
        e->kind = stat(buf, &st) != 0 ? 0 : S_ISDIR(st.st_mode) ? 2 : 1;
    }
    int64_t k = e->kind;
    pthread_mutex_unlock(&vkf_mu);
    return k;
}

/* The path with symbolic links resolved (absolute), "" when it doesn't exist. */
vu_str vk_realpath(const vu_str *path) {
    char buf[4096];
    if (path->len >= (int64_t)sizeof buf - 1) return vu_str_from("", 0);
    memcpy(buf, path->data, path->len);
    buf[path->len] = 0;
    if (path->len == 0) { buf[0] = '.'; buf[1] = 0; }
    char res[PATH_MAX];
    if (!realpath(buf, res)) return vu_str_from("", 0);
    return vu_str_from(res, (int64_t)strlen(res));
}

/* Long-lived node processes that load the JavaScript configs of a run (loader.vu). vknip writes a
   request (one line of JSON) to a process's fd 3 and reads the answer (one line) from its fd 4. Its
   standard output and error go to an unlinked temporary file, read back when it dies before
   answering. Process 0 serves requests one at a time (vk_node); a batch of independent requests
   (vk_node_par) is spread over up to VK_MAXW processes. Each is started when first needed and ends
   when its fd 3 closes: at vknip's exit, which waits for them (so their time is vknip's). */
#include <fcntl.h>
#include <signal.h>
#include <spawn.h>
#include <errno.h>
#include <sys/wait.h>
#include <pthread.h>
#include <time.h>
extern char **environ;
#define VK_MAXW 4
/* (warm: the answer to vk_node_warm's request is still to be read; used: it has answered a request) */
typedef struct { pid_t pid; int in, out, log; off_t from; char *buf; size_t len, cap; bool warm, used; } vk_worker;
static vk_worker vkw[VK_MAXW] = { { -1, -1, -1, -1, 0, NULL, 0, 0, false, false }, { -1, -1, -1, -1, 0, NULL, 0, 0, false, false }, { -1, -1, -1, -1, 0, NULL, 0, 0, false, false }, { -1, -1, -1, -1, 0, NULL, 0, 0, false, false } };

static void vk_node_stop(vk_worker *w) {
    if (w->pid < 0) return;
    /* (one that was only warmed up is stopped rather than waited for) */
    if (!w->used) kill(w->pid, SIGKILL);
    close(w->in);
    close(w->out);
    int st;
    while (waitpid(w->pid, &st, 0) < 0 && errno == EINTR) {}
    if (w->log >= 0) close(w->log);
    w->pid = -1; w->in = w->out = w->log = -1;
    w->warm = w->used = false;
}

static void vk_node_atexit(void) { for (int i = 0; i < VK_MAXW; i++) vk_node_stop(&vkw[i]); }

static bool vk_node_start(vk_worker *w, const vu_str *js) {
    static bool registered = false;
    if (!registered) { registered = true; atexit(vk_node_atexit); }
    int a[2], b[2];
    if (pipe(a) != 0) return false;
    if (pipe(b) != 0) { close(a[0]); close(a[1]); return false; }
    const char *tmp = getenv("TMPDIR");
    char lp[4096];
    snprintf(lp, sizeof lp, "%s/vknip-node-XXXXXX", tmp && *tmp ? tmp : "/tmp");
    int lf = mkstemp(lp);
    if (lf >= 0) unlink(lp);
    /* every descriptor moves above 10 and closes on exec; the child gets its copies by dup2 */
    int r3 = fcntl(a[0], F_DUPFD_CLOEXEC, 10), wp = fcntl(a[1], F_DUPFD_CLOEXEC, 10);
    int rp = fcntl(b[0], F_DUPFD_CLOEXEC, 10), w4 = fcntl(b[1], F_DUPFD_CLOEXEC, 10);
    int lg = lf >= 0 ? fcntl(lf, F_DUPFD_CLOEXEC, 10) : -1;
    close(a[0]); close(a[1]); close(b[0]); close(b[1]);
    if (lf >= 0) close(lf);
    lf = lg;
    posix_spawn_file_actions_t fa;
    posix_spawn_file_actions_init(&fa);
    posix_spawn_file_actions_addopen(&fa, 0, "/dev/null", O_RDONLY, 0);
    if (lf >= 0) { posix_spawn_file_actions_adddup2(&fa, lf, 1); posix_spawn_file_actions_adddup2(&fa, lf, 2); }
    else { posix_spawn_file_actions_addopen(&fa, 1, "/dev/null", O_WRONLY, 0); posix_spawn_file_actions_addopen(&fa, 2, "/dev/null", O_WRONLY, 0); }
    posix_spawn_file_actions_adddup2(&fa, r3, 3);
    posix_spawn_file_actions_adddup2(&fa, w4, 4);
    char *src = vu_cstr(js);
    if (!src) { posix_spawn_file_actions_destroy(&fa); close(r3); close(w4); close(wp); close(rp); if (lf >= 0) close(lf); return false; }
    char *argv[] = { "node", "--no-warnings", "--input-type=module", "-e", src, NULL };
    pid_t pid;
    int rc = posix_spawnp(&pid, "node", &fa, NULL, argv, environ);
    posix_spawn_file_actions_destroy(&fa);
    free(src);
    close(r3); close(w4);
    if (rc != 0) { close(wp); close(rp); if (lf >= 0) close(lf); return false; }
#ifdef F_SETNOSIGPIPE
    fcntl(wp, F_SETNOSIGPIPE, 1);
#endif
    w->pid = pid; w->in = wp; w->out = rp; w->log = lf;
    return true;
}

/* (a write to a node that died must not kill vknip with SIGPIPE) */
static bool vk_node_write(int fd, const char *p, size_t n) {
#ifndef F_SETNOSIGPIPE
    sigset_t set, old;
    sigemptyset(&set);
    sigaddset(&set, SIGPIPE);
    pthread_sigmask(SIG_BLOCK, &set, &old);
#endif
    bool ok = true;
    while (n > 0) {
        ssize_t w = write(fd, p, n);
        if (w < 0 && errno == EINTR) continue;
        if (w <= 0) { ok = false; break; }
        p += w; n -= (size_t)w;
    }
#ifndef F_SETNOSIGPIPE
    if (!ok) {
        struct timespec zero = { 0, 0 };
        sigset_t pend;
        sigpending(&pend);
        if (sigismember(&pend, SIGPIPE)) sigtimedwait(&set, NULL, &zero);
    }
    pthread_sigmask(SIG_SETMASK, &old, NULL);
#endif
    return ok;
}

static int vk_node_recv(vk_worker *w);

/* A config that never finishes loading (a promise that never settles: node then waits at 0% CPU, its
   fd 3 still open) would hang vknip; after VKNIP_NODE_TIMEOUT seconds (120; 0: no limit) without an
   answer the process is killed and its request fails, naming the limit. */
static double vk_now(void) { struct timespec t; clock_gettime(CLOCK_MONOTONIC, &t); return (double)t.tv_sec + (double)t.tv_nsec / 1e9; }
static double vk_node_limit(void) {
    const char *e = getenv("VKNIP_NODE_TIMEOUT");
    if (!e || !*e) return 120.0;
    return atof(e);
}
static void vk_node_timed_out(vk_worker *w, double limit) {
    w->used = false;   /* (so vk_node_stop kills it rather than waiting for it) */
    vk_node_stop(w);
    char msg[256];
    int m = snprintf(msg, sizeof msg, "!vknip: node didn't finish loading this in %g s (a promise that never settles?); VKNIP_NODE_TIMEOUT=SECONDS changes the limit", limit);
    if (w->cap < (size_t)m + 1) { w->cap = (size_t)m + 1 + 131072; w->buf = realloc(w->buf, w->cap); }
    memcpy(w->buf, msg, (size_t)m);
    w->len = (size_t)m;
}
/* reads until the answer is complete: 1, or -1 when the process died or didn't answer by the deadline
   (0: none); then w->buf holds "!" and why */
static int vk_node_recv_by(vk_worker *w, double deadline, double limit) {
    for (;;) {
        if (deadline > 0) {
            double left = deadline - vk_now();
            if (left <= 0) { vk_node_timed_out(w, limit); return -1; }
            struct pollfd pf = { w->out, POLLIN, 0 };
            int ms = left > 3600.0 ? 3600000 : (int)(left * 1000.0) + 1;
            int pr = poll(&pf, 1, ms);
            if (pr < 0 && errno != EINTR) { vk_node_timed_out(w, limit); return -1; }
            if (pr <= 0) continue;
        }
        int r = vk_node_recv(w);
        if (r != 0) return r;
    }
}
static double vk_deadline(double limit) { return limit > 0 ? vk_now() + limit : 0; }

/* sends a request (starting the process if needed); false when that fails */
static bool vk_node_send(vk_worker *w, const vu_str *js, const char *req, size_t n) {
    if (w->warm) {
        w->warm = false;
        w->len = 0;
        double lim = vk_node_limit();
        vk_node_recv_by(w, vk_deadline(lim), lim);
    }
    if (w->pid < 0 && !vk_node_start(w, js)) return false;
    w->used = true;
    w->from = w->log >= 0 ? lseek(w->log, 0, SEEK_END) : 0;
    w->len = 0;
    if (vk_node_write(w->in, req, n) && vk_node_write(w->in, "\n", 1)) return true;
    vk_node_stop(w);
    return false;
}

/* reads what's there of the answer: 1 when it's complete (in w->buf, w->len, without the newline),
   0 when more is to come, -1 when the process died (then w->buf holds "!" and the first line it
   printed since the request) */
static int vk_node_recv(vk_worker *w) {
    if (w->cap - w->len < 65536) { w->cap = w->cap ? w->cap * 2 : 131072; w->buf = realloc(w->buf, w->cap); }
    ssize_t r;
    do r = read(w->out, w->buf + w->len, w->cap - w->len); while (r < 0 && errno == EINTR);
    if (r > 0) {
        size_t start = w->len;
        w->len += (size_t)r;
        char *nl = memchr(w->buf + start, '\n', (size_t)r);
        if (!nl) return 0;
        w->len = (size_t)(nl - w->buf);
        return 1;
    }
    w->len = 0;
    w->buf[w->len++] = '!';
    if (w->log >= 0 && w->from >= 0) {
        char tmp[4096];
        ssize_t k = pread(w->log, tmp, sizeof tmp, w->from);
        size_t m = 0;
        /* (the first line that isn't empty) */
        while (k > 0 && m < (size_t)k && (tmp[m] == '\n' || tmp[m] == ' ' || tmp[m] == '\t' || tmp[m] == '\r')) m++;
        while (k > 0 && m < (size_t)k && tmp[m] != '\n') w->buf[w->len++] = tmp[m++];
    }
    vk_node_stop(w);
    return -1;
}

/* Starts `workers` processes (if they aren't running) on a request that gets jiti ready, while vknip
   reads the project; the first real request reads its answer first. */
void vk_node_warm(const vu_str *js, const vu_str *req, int64_t workers) {
    for (int i = 0; i < workers && i < VK_MAXW; i++) {
        vk_worker *w = &vkw[i];
        if (w->pid >= 0 || !vk_node_start(w, js)) continue;
        w->from = w->log >= 0 ? lseek(w->log, 0, SEEK_END) : 0;
        if (vk_node_write(w->in, req->data, (size_t)req->len) && vk_node_write(w->in, "\n", 1)) w->warm = true;
        else vk_node_stop(w);
    }
}

/* The answer to one request (a line of JSON), or "!" and the first line node printed when it died
   before answering. An empty request stops the processes. */
vu_str vk_node(const vu_str *js, const vu_str *req) {
    vk_worker *w = &vkw[0];
    if (req->len == 0) { vk_node_atexit(); return vu_str_from("", 0); }
    if (!vk_node_send(w, js, req->data, (size_t)req->len)) return vu_str_from("!", 1);
    double lim = vk_node_limit();
    vk_node_recv_by(w, vk_deadline(lim), lim);
    return vu_str_from(w->buf, (int64_t)w->len);
}

/* Independent requests, one per line, spread over up to `workers` processes (each takes the next
   request when it has answered one); their answers, one per line in the same order. */
vu_str vk_node_par(const vu_str *js, const vu_str *reqs, int64_t workers) {
    size_t n = 0;
    const char *p = reqs->data, *e = reqs->data + reqs->len;
    for (const char *q = p; q < e; q++) if (*q == '\n') n++;
    if (reqs->len > 0 && e[-1] != '\n') n++;
    if (n == 0) return vu_str_from("", 0);
    const char **rs = malloc(n * sizeof *rs);
    size_t *rl = malloc(n * sizeof *rl);
    char **ans = calloc(n, sizeof *ans);
    size_t *al = calloc(n, sizeof *al);
    size_t k = 0;
    for (const char *q = p; q < e && k < n;) {
        const char *nl = memchr(q, '\n', (size_t)(e - q));
        if (!nl) nl = e;
        rs[k] = q; rl[k] = (size_t)(nl - q); k++;
        q = nl + 1;
    }
    int W = (int)(workers < 1 ? 1 : workers > VK_MAXW ? VK_MAXW : workers);
    if ((size_t)W > n) W = (int)n;
    long cur[VK_MAXW];
    double since[VK_MAXW];
    double lim = vk_node_limit();
    for (int i = 0; i < W; i++) { cur[i] = -1; since[i] = 0; }
    size_t next = 0, done = 0;
    while (done < n) {
        /* each idle process takes the next request */
        for (int i = 0; i < W && next < n; i++) {
            if (cur[i] >= 0) continue;
            size_t j = next++;
            if (vk_node_send(&vkw[i], js, rs[j], rl[j])) { cur[i] = (long)j; since[i] = vk_now(); }
            else { ans[j] = strdup("!"); al[j] = 1; done++; }
        }
        struct pollfd pf[VK_MAXW];
        int idx[VK_MAXW], np = 0;
        for (int i = 0; i < W; i++) if (cur[i] >= 0) { pf[np].fd = vkw[i].out; pf[np].events = POLLIN; pf[np].revents = 0; idx[np++] = i; }
        if (np == 0) continue;
        /* (a process that hasn't answered in time is killed, its request failed) */
        if (lim > 0) {
            double now = vk_now();
            bool any = false;
            for (int i = 0; i < W; i++) {
                if (cur[i] < 0 || now - since[i] < lim) continue;
                vk_node_timed_out(&vkw[i], lim);
                size_t j = (size_t)cur[i];
                ans[j] = malloc(vkw[i].len + 1);
                memcpy(ans[j], vkw[i].buf, vkw[i].len);
                al[j] = vkw[i].len;
                cur[i] = -1;
                done++;
                any = true;
            }
            if (any) continue;
        }
        if (poll(pf, (nfds_t)np, lim > 0 ? 1000 : -1) < 0) { if (errno == EINTR) continue; break; }
        for (int m = 0; m < np; m++) {
            if (!pf[m].revents) continue;
            int i = idx[m];
            int r = vk_node_recv(&vkw[i]);
            if (r == 0) continue;
            size_t j = (size_t)cur[i];
            ans[j] = malloc(vkw[i].len + 1);
            memcpy(ans[j], vkw[i].buf, vkw[i].len);
            al[j] = vkw[i].len;
            cur[i] = -1;
            done++;
        }
    }
    size_t tot = 0;
    for (size_t j = 0; j < n; j++) tot += (ans[j] ? al[j] : 1) + 1;
    char *out = malloc(tot + 1);
    size_t o = 0;
    for (size_t j = 0; j < n; j++) {
        if (ans[j]) { memcpy(out + o, ans[j], al[j]); o += al[j]; free(ans[j]); }
        else out[o++] = '!';
        out[o++] = '\n';
    }
    vu_str res = vu_str_from(out, (int64_t)o);
    free(out); free(ans); free(al); free(rs); free(rl);
    return res;
}
