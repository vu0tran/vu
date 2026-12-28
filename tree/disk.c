/* What tree.vu needs of the system and Vu's own library doesn't have: copy-on-write clones, the
   space a file has for itself, times to the nanosecond, which processes use a folder, and a command's
   exit code with its output. Nothing here decides anything: that is all in tree.vu. */
#include <dirent.h>
#include <errno.h>
#include <fcntl.h>
#include <fts.h>
#include <pthread.h>
#include <signal.h>
#include <stdatomic.h>
#include <spawn.h>
#include <sys/file.h>
#include <sys/stat.h>
#include <sys/statvfs.h>
#include <sys/time.h>
#include <sys/wait.h>
#ifdef __APPLE__
#include <copyfile.h>
#include <libproc.h>
#include <sys/attr.h>
#include <sys/clonefile.h>
#include <sys/proc_info.h>
#include <sys/vnode.h>
#define MTIME(s) ((s).st_mtimespec)
#define CTIME(s) ((s).st_ctimespec)
#else
#include <linux/fiemap.h>
#include <linux/fs.h>
#include <sys/ioctl.h>
#define T_FICLONE _IOW(0x94, 9, int)
#define MTIME(s) ((s).st_mtim)
#define CTIME(s) ((s).st_ctim)
#endif
extern char **environ;

#define T_NS(t) ((int64_t)(t).tv_sec * 1000000000LL + (t).tv_nsec)
static char t_kind(mode_t m) { return S_ISDIR(m) ? 'd' : S_ISREG(m) ? 'f' : S_ISLNK(m) ? 'l' : 'o'; }

/* text that grows */
typedef struct { char *p; size_t n, room; } t_text;
static void t_add(t_text *t, const char *s, size_t n) {
    if (t->n + n > t->room) {
        t->room = (t->n + n) * 2 + 4096;
        t->p = realloc(t->p, t->room);
        if (!t->p) { fputs("tree: out of memory\n", stderr); exit(1); }
    }
    memcpy(t->p + t->n, s, n); t->n += n;
}
static vu_str t_done(t_text *t) { vu_str s = vu_str_from(t->p ? t->p : "", t->n); free(t->p); return s; }

static vu_str t_why(const char *what, const char *path) {
    int e = errno;
    const char *name = e == ENOSPC ? "the disk is full" : e == ENOTSUP || e == EXDEV || e == ENOTTY || e == EINVAL ? "can't share blocks here" : strerror(e);
    return vu_errf("%s %s: %s", what, path, name);
}
#define PATH1(a, s) char *a = vu_cstr(s); if (!a) { *err = vu_errf("a path with a zero byte"); return false; }
#define PATH2(a, s, b, t) PATH1(a, s) char *b = vu_cstr(t); if (!b) { free(a); *err = vu_errf("a path with a zero byte"); return false; }

/* ---- clones ---- */
#ifdef __APPLE__
static int t_clone(const char *from, const char *to) { return clonefile(from, to, CLONE_NOFOLLOW); }
#else
/* One file at a time, sharing blocks (btrfs, xfs, bcachefs). A file system that can't says so at the first file with contents. */
static int t_clone_file(const char *from, const char *to, const struct stat *s) {
    int in = open(from, O_RDONLY | O_NOFOLLOW | O_CLOEXEC), r = -1, e;
    if (in < 0) return -1;
    int out = open(to, O_WRONLY | O_CREAT | O_EXCL | O_CLOEXEC, 0600);
    if (out >= 0) {
        struct timespec t[2] = {s->st_atim, s->st_mtim};
        r = s->st_size ? ioctl(out, T_FICLONE, in) : 0;
        if (!r) r = fchmod(out, s->st_mode & 07777);
        if (!r) r = futimens(out, t);
        e = errno; close(out); if (r) unlink(to); errno = e;
    }
    e = errno; close(in); errno = e;
    return r;
}
static int t_clone(const char *from, const char *to) {
    char *roots[] = {(char *)from, NULL}, into[8192];
    size_t skip = strlen(from);
    FTS *w = fts_open(roots, FTS_PHYSICAL | FTS_NOCHDIR, NULL);
    if (!w) return -1;
    int r = 0; FTSENT *f;
    while (!r && (f = fts_read(w))) {
        if (snprintf(into, sizeof into, "%s%s", to, f->fts_path + skip) >= (int)sizeof into) { errno = ENAMETOOLONG; r = -1; break; }
        struct stat *s = f->fts_statp;
        if (f->fts_info == FTS_D) r = mkdir(into, 0700);
        else if (f->fts_info == FTS_DP) { struct timespec t[2] = {s->st_atim, s->st_mtim}; r = chmod(into, s->st_mode & 07777) || utimensat(AT_FDCWD, into, t, 0); }
        else if (f->fts_info == FTS_F) r = t_clone_file(f->fts_path, into, s);
        else if (f->fts_info == FTS_SL || f->fts_info == FTS_SLNONE) {
            char at[8192]; ssize_t n = readlink(f->fts_path, at, sizeof at - 1);
            if (n < 0) r = -1; else { at[n] = 0; r = symlink(at, into); }
        } else if (f->fts_info == FTS_DNR || f->fts_info == FTS_ERR || f->fts_info == FTS_NS) { errno = f->fts_errno; r = -1; }
    }
    int e = errno; fts_close(w); errno = e;
    return r;
}
#endif
static bool clone_path(const vu_str *from, const vu_str *to, vu_str *err) {
    PATH2(a, from, b, to)
    bool ok = t_clone(a, b) == 0;
    if (!ok) *err = t_why("can't clone", a);
    free(a); free(b); return ok;
}

/* ---- small file operations ---- */
/* An empty folder with the rights of another one. */
static bool folder_like(const vu_str *from, const vu_str *to, vu_str *err) {
    PATH2(a, from, b, to)
    struct stat s; bool ok = lstat(a, &s) == 0 && mkdir(b, 0700) == 0 && chmod(b, (s.st_mode & 07777) | 0700) == 0;
    if (!ok) *err = t_why("can't make", b);
    free(a); free(b); return ok;
}
/* A new folder, of which exactly one caller becomes the owner; and gives it back, if nobody put anything in it. */
static bool take_folder(const vu_str *at, vu_str *err) {
    PATH1(a, at)
    bool ok = mkdir(a, 0777) == 0;
    if (!ok) *err = t_why("can't make", a);
    free(a); return ok;
}
static void leave_folder(const vu_str *at) {
    char *a = vu_cstr(at);
    if (a) rmdir(a);
    free(a);
}
/* Waits until no other tree holds the folder. The lock goes with this process at the latest. -1: this disk has no locks. */
static int64_t hold(const vu_str *at) {
    char *a = vu_cstr(at); int f = a ? open(a, O_RDONLY | O_DIRECTORY | O_CLOEXEC) : -1, r = -1; free(a);
    if (f < 0) return -1;
    while ((r = flock(f, LOCK_EX)) && errno == EINTR) { }
    if (r) { close(f); return -1; }
    return f;
}
static void let_go(int64_t held) { if (held >= 0) close((int)held); }
static bool link_to(const vu_str *target, const vu_str *at, vu_str *err) {
    PATH2(a, target, b, at)
    bool ok = symlink(a, b) == 0;
    if (!ok) *err = t_why("can't link", b);
    free(a); free(b); return ok;
}
static vu_str link_target(const vu_str *path) {
    char *a = vu_cstr(path), b[8192]; ssize_t n = a ? readlink(a, b, sizeof b) : -1;
    free(a); return vu_str_from(b, n < 0 ? 0 : (size_t)n);
}
static vu_str real_path(const vu_str *path) {
    char *a = vu_cstr(path), *r = a ? realpath(a, NULL) : NULL;
    vu_str s = vu_str_from(r ? r : "", r ? strlen(r) : 0);
    free(a); free(r); return s;
}
/* rename(2): over an empty folder it is one step, over a full one it fails. */
static bool move_path(const vu_str *from, const vu_str *to, vu_str *err) {
    PATH2(a, from, b, to)
    bool ok = rename(a, b) == 0;
    if (!ok) *err = t_why("can't move to", b);
    free(a); free(b); return ok;
}
static bool set_time(const vu_str *path, int64_t ns, vu_str *err) {
    PATH1(a, path)
    struct timespec t[2] = {{ns / 1000000000, ns % 1000000000}, {ns / 1000000000, ns % 1000000000}};
    bool ok = utimensat(AT_FDCWD, a, t, AT_SYMLINK_NOFOLLOW) == 0;
    if (!ok) *err = t_why("can't set the time of", a);
    free(a); return ok;
}
/* Everything under a path, itself too. Follows no link and enters no other disk. */
static bool remove_all(const vu_str *path, vu_str *err) {
    PATH1(a, path)
    char *roots[] = {a, NULL}; FTSENT *f; bool ok = true;
    FTS *w = fts_open(roots, FTS_PHYSICAL | FTS_NOCHDIR | FTS_XDEV, NULL);
    while (w && (f = fts_read(w))) {
        int r = 0;
        if (f->fts_info == FTS_D) { if ((f->fts_statp->st_mode & 0700) != 0700) chmod(f->fts_path, 0700); }
        else if (f->fts_info == FTS_DP) r = rmdir(f->fts_path);
        else r = unlink(f->fts_path);
        if (r && errno != ENOENT && ok) { ok = false; *err = t_why("can't remove", f->fts_path); }
    }
    if (w) fts_close(w);
    free(a); return ok;
}

/* Makes b share a's blocks when both hold the same bytes; b keeps its name, times and rights. The clone is made beside
   b and moved over it in one step, and only if b is still the very file that was compared: a crash at any moment
   leaves b whole. False if they differ, if b changed meanwhile, or if b has other names (hard links). */
static bool same_file(const struct stat *a, const struct stat *b) {
    return a->st_ino == b->st_ino && a->st_dev == b->st_dev && a->st_size == b->st_size && T_NS(MTIME(*a)) == T_NS(MTIME(*b)) && T_NS(CTIME(*a)) == T_NS(CTIME(*b));
}
static int t_equal(int x, int y, off_t size) {
    enum { N = 1 << 20 };
    char *p = malloc(2 * N); int same = p != NULL;
    for (off_t at = 0; same == 1 && at < size; ) {
        ssize_t want = size - at < N ? (ssize_t)(size - at) : N, n = pread(x, p, want, at), m = pread(y, p + N, want, at);
        if (n < 0 || m < 0) same = -1; else if (n != want || m != want || memcmp(p, p + N, n)) same = 0;
        at += want;
    }
    free(p); return same;
}
static bool equal_files(const vu_str *one, const vu_str *other) {
    char *a = vu_cstr(one), *b = vu_cstr(other); struct stat s, t; bool same = false;
    int x = a ? open(a, O_RDONLY | O_NOFOLLOW | O_CLOEXEC) : -1, y = b ? open(b, O_RDONLY | O_NOFOLLOW | O_CLOEXEC) : -1;
    if (x >= 0 && y >= 0 && !fstat(x, &s) && !fstat(y, &t) && S_ISREG(s.st_mode) && S_ISREG(t.st_mode) && s.st_size == t.st_size) same = t_equal(x, y, s.st_size) == 1;
    if (x >= 0) close(x);
    if (y >= 0) close(y);
    free(a); free(b); return same;
}
static bool share_equal(const vu_str *from, const vu_str *to, bool *out, vu_str *err) {
    PATH2(a, from, b, to)
    *out = false; bool ok = true; struct stat s, before, after; char tmp[8300];
    snprintf(tmp, sizeof tmp, "%s.tree-%d", b, (int)getpid());
    int y = open(b, O_RDONLY | O_NOFOLLOW | O_CLOEXEC), x = -1;
    if (y >= 0 && !fstat(y, &before) && S_ISREG(before.st_mode) && before.st_nlink == 1 && !lstat(a, &s) && S_ISREG(s.st_mode) && s.st_size == before.st_size && s.st_ino != before.st_ino) {
        if (t_clone(a, tmp)) { ok = errno == ENOENT; if (!ok) *err = t_why("can't clone", a); }
        else {
            /* The clone itself is compared, not a: nobody else can write to it. */
            struct timespec t[2] = {{before.st_atime, 0}, MTIME(before)};
            chmod(tmp, 0600); x = open(tmp, O_RDONLY | O_NOFOLLOW | O_CLOEXEC);
            bool fits = x >= 0 && t_equal(x, y, before.st_size) == 1
#ifdef __APPLE__
                && fcopyfile(y, x, NULL, COPYFILE_XATTR | COPYFILE_ACL) == 0
#endif
                && fchmod(x, before.st_mode & 07777) == 0 && futimens(x, t) == 0 && !lstat(b, &after) && same_file(&before, &after);
            if (fits && rename(tmp, b) == 0) *out = true; else unlink(tmp);
        }
    }
    if (x >= 0) close(x);
    if (y >= 0) close(y);
    free(a); free(b); return ok;
}

/* ---- looking ---- */
/* The names in a folder, each after its kind (d, f, l, or o for others) and ended by a zero byte. */
static bool names_in(const vu_str *dir, vu_str *out, vu_str *err) {
    PATH1(a, dir)
    DIR *d = opendir(a); struct dirent *e; t_text t = {0};
    if (!d) { *err = t_why("can't read", a); free(a); return false; }
    while ((e = readdir(d))) {
        if (!strcmp(e->d_name, ".") || !strcmp(e->d_name, "..")) continue;
        char k = e->d_type == DT_DIR ? 'd' : e->d_type == DT_REG ? 'f' : e->d_type == DT_LNK ? 'l' : 'o';
        if (e->d_type == DT_UNKNOWN) { struct stat s; if (!fstatat(dirfd(d), e->d_name, &s, AT_SYMLINK_NOFOLLOW)) k = t_kind(s.st_mode); }
        t_add(&t, &k, 1); t_add(&t, e->d_name, strlen(e->d_name) + 1);
    }
    closedir(d); free(a); *out = t_done(&t); return true;
}

/* lstat of many paths under a folder, ten numbers each: whether it is there, mode, size, mtime (s, ns),
   ctime (s, ns), device, inode, user and group in one. */
typedef struct { const vu_str *root; const char **names; int64_t *out, n; _Atomic int64_t *next; pthread_t id; } t_stats;
static void *t_stat_some(void *arg) {
    t_stats *me = arg; char at[8192]; size_t n = me->root->len;
    if (n + 2 > sizeof at) return NULL;
    memcpy(at, me->root->data, n); if (n) at[n++] = '/';
    enum { AT_ONCE = 64 };
    for (int64_t from; (from = atomic_fetch_add(me->next, AT_ONCE)) < me->n; )
        for (int64_t i = from; i < from + AT_ONCE && i < me->n; i++) {
            const char *p = me->names[i]; size_t k = me->names[i + 1] - p - 1; struct stat s;
            if (n + k >= sizeof at) continue;
            memcpy(at + n, p, k); at[n + k] = 0;
            if (lstat(n ? at : "/", &s)) continue;
            int64_t v[10] = {1, s.st_mode, s.st_size, MTIME(s).tv_sec, MTIME(s).tv_nsec, CTIME(s).tv_sec, CTIME(s).tv_nsec, (int64_t)s.st_dev, (int64_t)s.st_ino, ((int64_t)s.st_uid << 32) | (uint32_t)s.st_gid};
            memcpy(me->out + i * 10, v, sizeof v);
        }
    return NULL;
}
static void stats_of(const vu_str *root, const vu_str *paths, int64_t *out, int64_t room) {
    enum { MOST = 8 }; t_stats all[MOST]; _Atomic int64_t next = 0; int64_t n = 0; int m = 1;
    const char *end = paths->data + paths->len, **names = malloc((room / 10 + 1) * sizeof *names);
    memset(out, 0, room * sizeof *out);
    if (!names) return;
    for (const char *p = paths->data, *z; p < end && n < room / 10; p = z + 1) { z = memchr(p, 0, end - p); if (!z) break; names[n++] = p; names[n] = z + 1; }
    for (int i = 0; i < MOST; i++) all[i] = (t_stats){.root = root, .names = names, .out = out, .n = n, .next = &next};
    while (n > 1000 && m < MOST && !pthread_create(&all[m].id, NULL, t_stat_some, &all[m])) m++;
    t_stat_some(&all[0]);
    for (int i = 1; i < m; i++) pthread_join(all[i].id, NULL);
    free(names);
}

/* Whether a name is one of those asked for: "x" exactly, "x*" by its start, "*x" by its end; each ended by a zero byte. */
static bool t_asked(const char *name, const vu_str *asked) {
    size_t n = strlen(name);
    for (const char *p = asked->data, *end = p + asked->len; p < end; ) {
        const char *z = memchr(p, 0, end - p); if (!z) z = end;
        size_t k = z - p;
        if (k > 1 && p[k - 1] == '*' ? n >= k - 1 && !memcmp(name, p, k - 1) : k > 1 && *p == '*' ? n >= k - 1 && !memcmp(name + n - (k - 1), p + 1, k - 1) : n == k && !memcmp(name, p, k)) return true;
        p = z + 1;
    }
    return false;
}

/* What a walk looks for (see walk_under), and what it found. */
typedef struct { const vu_str *asked, *skip; int64_t since, big; double end; bool by_mtime, dirs, sizes, late; dev_t disk; int64_t files, own, all, newest, blind; t_text found; } t_walk;
typedef struct { char kind; const char *path, *name; int64_t mtime, ctime, size, own, all, inode; } t_seen;
static double t_now(void) { struct timespec t; clock_gettime(CLOCK_MONOTONIC, &t); return t.tv_sec + t.tv_nsec / 1e9; }
static void t_see(t_walk *w, t_seen e, size_t skip) {
    int64_t at = w->by_mtime ? e.mtime : e.ctime;
    if (e.kind != 'd') { w->files++; w->own += e.own; w->all += e.all; if (at > w->newest) w->newest = at; }
    bool new_ = w->since >= 0 && at > w->since, asked = t_asked(e.name, w->asked);
    bool told = asked || e.kind == 'o' || e.kind == 'l' || (new_ && (e.kind != 'd' || w->dirs)) || (e.kind == 'd' && w->dirs) || (e.kind == 'f' && w->big >= 0 && e.size >= w->big);
    if (!told) return;
    char b[160]; int n = snprintf(b, sizeof b, "%c%c%c %lld %lld %lld %lld ", e.kind, new_ ? 'n' : '-', asked ? 'a' : '-', (long long)e.mtime, (long long)e.size, (long long)e.own, (long long)e.inode);
    t_add(&w->found, b, n); t_add(&w->found, e.path + skip, strlen(e.path + skip) + 1);
}
/* Folders the caller doesn't want entered, by their whole path below the root. */
static bool t_skipped(t_walk *w, const char *rel) {
    size_t n = strlen(rel);
    for (const char *p = w->skip->data, *end = p + w->skip->len; p < end; ) {
        const char *z = memchr(p, 0, end - p); if (!z) z = end;
        if ((size_t)(z - p) == n && !memcmp(p, rel, n)) return true;
        p = z + 1;
    }
    return false;
}
#ifdef __APPLE__
/* getattrlistbulk: names, kinds, times and sizes of a whole folder at once, several times faster than a stat for each. */
typedef struct { pthread_mutex_t lock; pthread_cond_t more; char **dirs; size_t n, room; int busy; } t_queue;
/* A folder to look into. One that can't even be remembered counts as not looked into. */
static bool t_later(t_queue *q, char *dir) {
    bool ok = dir != NULL;
    pthread_mutex_lock(&q->lock);
    if (ok && q->n == q->room) {
        size_t room = q->room ? q->room * 2 : 256; char **p = realloc(q->dirs, room * sizeof *p);
        if (p) { q->dirs = p; q->room = room; } else ok = false;
    }
    if (ok) { q->dirs[q->n++] = dir; pthread_cond_signal(&q->more); }
    pthread_mutex_unlock(&q->lock);
    if (!ok) free(dir);
    return ok;
}
static void t_enter(t_walk *w, t_queue *q, char *path, size_t n, size_t skip, size_t room) {
    if (w->late || (w->late = t_now() > w->end)) return;
    int d = open(path, O_RDONLY | O_DIRECTORY | O_NOFOLLOW | O_CLOEXEC);
    struct stat top;
    if (d < 0) { w->blind += errno != ENOENT; return; }
    if (fstat(d, &top) || top.st_dev != w->disk) { w->blind++; close(d); return; }     /* another disk hangs there */
    struct attrlist al = {ATTR_BIT_MAP_COUNT, 0, ATTR_CMN_RETURNED_ATTRS | ATTR_CMN_NAME | ATTR_CMN_OBJTYPE | ATTR_CMN_MODTIME | ATTR_CMN_CHGTIME | ATTR_CMN_FILEID, 0, 0, ATTR_FILE_ALLOCSIZE | ATTR_FILE_DATALENGTH, w->sizes ? ATTR_CMNEXT_PRIVATESIZE : 0};
    size_t size = 64 * 1024; char *buf = malloc(size); int got = -1;
    while (buf && (got = getattrlistbulk(d, &al, buf, size, w->sizes ? FSOPT_ATTR_CMN_EXTENDED : 0)) > 0) {
        char *e = buf;
        for (int i = 0; i < got; i++) {
            uint32_t len; memcpy(&len, e, 4);
            char *p = e + 4; attribute_set_t has; memcpy(&has, p, sizeof has); p += sizeof has;
            attrreference_t ref = {0}; char *name = ""; fsobj_type_t type = 0; struct timespec m = {0}, c = {0}; off_t all = 0, size = 0, own = 0; uint64_t inode = 0;
            if (has.commonattr & ATTR_CMN_NAME) { memcpy(&ref, p, sizeof ref); name = p + ref.attr_dataoffset; p += sizeof ref; }
            if (has.commonattr & ATTR_CMN_OBJTYPE) { memcpy(&type, p, 4); p += 4; }
            if (has.commonattr & ATTR_CMN_MODTIME) { memcpy(&m, p, sizeof m); p += sizeof m; }
            if (has.commonattr & ATTR_CMN_CHGTIME) { memcpy(&c, p, sizeof c); p += sizeof c; }
            if (has.commonattr & ATTR_CMN_FILEID) { memcpy(&inode, p, 8); p += 8; }
            if (has.fileattr & ATTR_FILE_ALLOCSIZE) { memcpy(&all, p, 8); p += 8; }
            if (has.fileattr & ATTR_FILE_DATALENGTH) { memcpy(&size, p, 8); p += 8; }
            if (has.forkattr & ATTR_CMNEXT_PRIVATESIZE) { memcpy(&own, p, 8); p += 8; }
            size_t k = strlen(name);
            if (!k || !(has.commonattr & ATTR_CMN_OBJTYPE) || n + k + 2 >= room) w->blind++;
            else {
                path[n] = '/'; memcpy(path + n + 1, name, k + 1);
                char kind = type == VDIR ? 'd' : type == VREG ? 'f' : type == VLNK ? 'l' : 'o';
                if (kind != 'd' || !t_skipped(w, path + skip)) {
                    t_see(w, (t_seen){kind, path, name, m.tv_sec * 1000000000LL + m.tv_nsec, c.tv_sec * 1000000000LL + c.tv_nsec, size, own, all, (int64_t)inode}, skip);
                    if (kind == 'd' && !t_later(q, strdup(path))) w->blind++;
                }
                path[n] = 0;
            }
            e += len;
        }
    }
    if (got < 0) w->blind++;      /* the list broke off: what is missing isn't known */
    free(buf); close(d);
}
typedef struct { t_walk w; t_queue *q; size_t skip; pthread_t id; } t_walker;
static void *t_walks(void *arg) {
    t_walker *me = arg; t_queue *q = me->q; char *path = malloc(16384);
    pthread_mutex_lock(&q->lock);
    for (;;) {
        while (!q->n && q->busy) pthread_cond_wait(&q->more, &q->lock);
        if (!q->n) break;
        char *dir = q->dirs[--q->n]; q->busy++; pthread_mutex_unlock(&q->lock);
        size_t n = strlen(dir);
        if (path && n < 16384) { memcpy(path, dir, n + 1); t_enter(&me->w, q, path, n, me->skip, 16384); } else me->w.blind++;
        free(dir);
        pthread_mutex_lock(&q->lock); q->busy--;
        if (!q->busy && !q->n) pthread_cond_broadcast(&q->more);
    }
    pthread_mutex_unlock(&q->lock); free(path);
    return NULL;
}
/* Everything below the folder `path`, by several threads: in what order things are found is left to chance. */
static void t_below(t_walk *w, char *path, size_t skip) {
    enum { MOST = 8 };
    t_queue q = {.lock = PTHREAD_MUTEX_INITIALIZER, .more = PTHREAD_COND_INITIALIZER}; t_walker all[MOST]; int n = 1;
    if (!t_later(&q, strdup(path))) { w->blind++; free(q.dirs); return; }
    for (int i = 0; i < MOST; i++) { all[i] = (t_walker){.w = *w, .q = &q, .skip = skip}; all[i].w.found = (t_text){0}; all[i].w.files = all[i].w.own = all[i].w.all = all[i].w.newest = all[i].w.blind = 0; }
    while (n < MOST && !pthread_create(&all[n].id, NULL, t_walks, &all[n])) n++;
    t_walks(&all[0]);
    for (int i = 0; i < n; i++) {
        if (i) pthread_join(all[i].id, NULL);
        t_walk *x = &all[i].w; w->files += x->files; w->own += x->own; w->all += x->all; w->blind += x->blind; w->late |= x->late;
        if (x->newest > w->newest) w->newest = x->newest;
        if (x->found.n) t_add(&w->found, x->found.p, x->found.n);
        free(x->found.p);
    }
    free(q.dirs);
}
#else
/* The bytes of a file that it shares with no other, by its extents; all it takes where the disk doesn't tell. */
static int64_t t_own(const char *path, const struct stat *s) {
    int64_t own = 0, all = s->st_blocks * 512; uint64_t at = 0; bool last = false;
    union { struct fiemap map; char room[sizeof(struct fiemap) + 64 * sizeof(struct fiemap_extent)]; } u;
    int d = S_ISREG(s->st_mode) && all ? open(path, O_RDONLY | O_NOFOLLOW | O_NONBLOCK | O_CLOEXEC) : -1;
    if (d < 0) return all;
    while (!last) {
        memset(&u, 0, sizeof u); u.map.fm_start = at; u.map.fm_length = FIEMAP_MAX_OFFSET - at; u.map.fm_extent_count = 64;
        if (ioctl(d, FS_IOC_FIEMAP, &u.map)) { own = all; break; }
        if (!u.map.fm_mapped_extents) break;
        for (uint32_t i = 0; i < u.map.fm_mapped_extents; i++) {
            struct fiemap_extent *e = &u.map.fm_extents[i];
            if (!(e->fe_flags & FIEMAP_EXTENT_SHARED)) own += e->fe_length;
            at = e->fe_logical + e->fe_length; last = e->fe_flags & FIEMAP_EXTENT_LAST;
        }
    }
    close(d); return own;
}
static void t_below(t_walk *w, char *path, size_t skip) {
    char *roots[] = {path, NULL}; FTSENT *f;
    FTS *t = fts_open(roots, FTS_PHYSICAL | FTS_NOCHDIR | FTS_XDEV, NULL);
    if (!t) w->blind++;
    while (t && (errno = 0, f = fts_read(t))) {
        if (f->fts_info == FTS_NS) { w->blind += f->fts_errno != ENOENT; continue; }
        if (f->fts_info == FTS_DNR || f->fts_info == FTS_ERR || f->fts_info == FTS_DC || (f->fts_info == FTS_D && f->fts_statp->st_dev != w->disk)) w->blind++;
        if (f->fts_level == 0 || f->fts_info == FTS_DP || !f->fts_statp) continue;
        if ((w->files & 255) == 0 && t_now() > w->end) { w->late = true; break; }
        if (f->fts_info == FTS_D && t_skipped(w, f->fts_path + skip)) { fts_set(t, f, FTS_SKIP); continue; }
        struct stat *s = f->fts_statp;
        t_see(w, (t_seen){t_kind(s->st_mode), f->fts_path, f->fts_name, T_NS(MTIME(*s)), T_NS(CTIME(*s)), s->st_size, w->sizes ? t_own(f->fts_path, s) : 0, s->st_blocks * 512, (int64_t)s->st_ino}, skip);
    }
    if (t && errno && !w->late) w->blind++;      /* the list broke off: what is missing isn't known */
    if (t) fts_close(t);
}
#endif
/* Everything under a folder (or one file), not entering `skip`. First "files own all newest late blind", then what stands
   out: links, sockets, names asked for, files of at least `big` bytes (-1: none), what changed after `since` (ns; -1:
   none; by_mtime: was written after it), and with `dirs` every folder. Each is "KNA mtime size own inode path": kind,
   n if new, a if asked for. All are ended by a zero byte. It stops after some seconds: then late is 1. `blind` counts folders that can't be
   read, or lie on another disk. */
static vu_str walk_under(const vu_str *root, const vu_str *skip, const vu_str *asked, int64_t since, bool by_mtime, bool dirs, int64_t big, bool sizes, double seconds) {
    t_walk w = {.asked = asked, .skip = skip, .since = since, .big = big, .end = t_now() + seconds, .by_mtime = by_mtime, .dirs = dirs, .sizes = sizes};
    char *path = calloc(1, 16384); struct stat s; t_text t = {0};
    if (path && root->len < 8000) {
        memcpy(path, root->data, root->len);
        const char *name = strrchr(path, '/') ? strrchr(path, '/') + 1 : path;
        if (!lstat(path, &s)) {
            w.disk = s.st_dev;
            if (S_ISDIR(s.st_mode)) t_below(&w, path, root->len + 1);
            else {
                int64_t own = s.st_blocks * 512;
#ifdef __APPLE__
                struct attrlist al = {ATTR_BIT_MAP_COUNT, 0, 0, 0, 0, 0, ATTR_CMNEXT_PRIVATESIZE}; struct { uint32_t n; off_t own; } __attribute__((packed)) a;
                if (!getattrlist(path, &al, &a, sizeof a, FSOPT_NOFOLLOW | FSOPT_ATTR_CMN_EXTENDED)) own = a.own;
#else
                own = t_own(path, &s);
#endif
                t_see(&w, (t_seen){t_kind(s.st_mode), path, name, T_NS(MTIME(s)), T_NS(CTIME(s)), s.st_size, own, s.st_blocks * 512, (int64_t)s.st_ino}, root->len);
            }
        } else w.blind += errno != ENOENT;
    } else w.blind++;
    char b[160]; int n = snprintf(b, sizeof b, "%lld %lld %lld %lld %d %lld", (long long)w.files, (long long)w.own, (long long)w.all, (long long)w.newest, w.late, (long long)w.blind);
    t_add(&t, b, n + 1); if (w.found.n) t_add(&t, w.found.p, w.found.n);
    free(w.found.p); free(path); return t_done(&t);
}

/* ---- processes ---- */
/* Which folder each process works in, which program it runs and, if asked, which files it has open: "pid how path",
   each ended by a zero byte; how is c (folder), x (program), r (file) or w (file, for writing). Of other users'
   processes the system says nothing. */
static void t_use(t_text *t, int pid, char how, const char *path) {
    char b[32]; if (*path != '/') return;
    t_add(t, b, snprintf(b, sizeof b, "%d %c ", pid, how)); t_add(t, path, strlen(path) + 1);
}
#ifdef __APPLE__
typedef struct { const int *pids; int n; _Atomic int *next; bool files; t_text found; pthread_t id; } t_asker;
static void *t_asks(void *arg) {
    t_asker *me = arg; struct proc_fdinfo *fds = NULL; int had = 0;
    for (int i; (i = atomic_fetch_add(me->next, 1)) < me->n; ) {
        struct proc_vnodepathinfo v; char exe[PROC_PIDPATHINFO_MAXSIZE]; int pid = me->pids[i];
        if (pid <= 0) continue;
        if (proc_pidinfo(pid, PROC_PIDVNODEPATHINFO, 0, &v, sizeof v) == sizeof v) t_use(&me->found, pid, 'c', v.pvi_cdir.vip_path);
        if (proc_pidpath(pid, exe, sizeof exe) > 0) t_use(&me->found, pid, 'x', exe);
        if (!me->files) continue;
        int need = proc_pidinfo(pid, PROC_PIDLISTFDS, 0, NULL, 0);
        if (need <= 0) continue;
        if (need > had) { struct proc_fdinfo *p = realloc(fds, need); if (!p) continue; fds = p; had = need; }
        int k = proc_pidinfo(pid, PROC_PIDLISTFDS, 0, fds, need) / (int)PROC_PIDLISTFD_SIZE;
        for (int j = 0; j < k; j++) {
            struct vnode_fdinfowithpath f;
            if (fds[j].proc_fdtype == PROX_FDTYPE_VNODE && proc_pidfdinfo(pid, fds[j].proc_fd, PROC_PIDFDVNODEPATHINFO, &f, sizeof f) == sizeof f)
                t_use(&me->found, pid, f.pfi.fi_openflags & FWRITE ? 'w' : 'r', f.pvip.vip_path);
        }
    }
    free(fds); return NULL;
}
#endif
static vu_str processes(bool files) {
    t_text t = {0};
#ifdef __APPLE__
    int room = proc_listpids(PROC_ALL_PIDS, 0, NULL, 0) + 256 * (int)sizeof(int); int *pids = calloc(1, room);
    int n = pids ? proc_listpids(PROC_ALL_PIDS, 0, pids, room) / (int)sizeof(int) : 0;
    enum { MOST = 8 }; t_asker all[MOST]; _Atomic int next = 0; int m = 1;
    for (int i = 0; i < MOST; i++) all[i] = (t_asker){.pids = pids, .n = n, .next = &next, .files = files};
    while (m < MOST && !pthread_create(&all[m].id, NULL, t_asks, &all[m])) m++;
    t_asks(&all[0]);
    for (int i = 0; i < m; i++) { if (i) pthread_join(all[i].id, NULL); if (all[i].found.n) t_add(&t, all[i].found.p, all[i].found.n); free(all[i].found.p); }
    free(pids);
#else
    DIR *d = opendir("/proc"); struct dirent *e; char at[300], to[8192]; ssize_t n;
    while (d && (e = readdir(d))) {
        int pid = atoi(e->d_name); if (pid <= 0) continue;
        snprintf(at, sizeof at, "/proc/%d/cwd", pid); if ((n = readlink(at, to, sizeof to - 1)) > 0) { to[n] = 0; t_use(&t, pid, 'c', to); }
        snprintf(at, sizeof at, "/proc/%d/exe", pid); if ((n = readlink(at, to, sizeof to - 1)) > 0) { to[n] = 0; t_use(&t, pid, 'x', to); }
        if (!files) continue;
        snprintf(at, sizeof at, "/proc/%d/fd", pid); DIR *q = opendir(at); struct dirent *g; struct stat s;
        while (q && (g = readdir(q))) {
            if (*g->d_name == '.') continue;
            if ((n = readlinkat(dirfd(q), g->d_name, to, sizeof to - 1)) <= 0) continue;
            to[n] = 0; t_use(&t, pid, !fstatat(dirfd(q), g->d_name, &s, AT_SYMLINK_NOFOLLOW) && s.st_mode & S_IWUSR ? 'w' : 'r', to);
        }
        if (q) closedir(q);
    }
    if (d) closedir(d);
#endif
    return t_done(&t);
}
static bool alive(int64_t pid) { return pid > 0 && (kill((pid_t)pid, 0) == 0 || errno == EPERM); }
/* Bytes a person can still write on the disk of this folder; 0 when that isn't known. */
static int64_t free_bytes(const vu_str *at) {
    char p[8192]; struct statvfs s;
    if (at->len >= sizeof p) return 0;
    memcpy(p, at->data, at->len); p[at->len] = 0;
    return statvfs(p, &s) ? 0 : (int64_t)s.f_bavail * (int64_t)s.f_frsize;
}
static int64_t own_pid(void) { return getpid(); }
static void nap(int64_t ms) { usleep((useconds_t)(ms * 1000)); }
/* A hook or an alias of git may have started us: its settings aren't meant for the other folders. And a look at a
   folder where somebody works must not take git's lock there. */
static void own_git(void) {
    const char *gone[] = {"GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE", "GIT_PREFIX", "GIT_COMMON_DIR", "GIT_OBJECT_DIRECTORY", "GIT_NAMESPACE"};
    for (size_t i = 0; i < sizeof gone / sizeof *gone; i++) unsetenv(gone[i]);
    setenv("GIT_OPTIONAL_LOCKS", "0", 1);
    setenv("LANGUAGE", "en", 1);   // some of what git says is read; only its messages change, not a hook's locale
}

/* ---- commands ---- */
/* Runs a program (arguments ended by zero bytes) and gives what it wrote; fails with what it said on standard error
   when its exit code isn't 0. */
static bool run_command(const vu_str *args, const vu_str *input, vu_str *out, vu_str *err) {
    char *all = malloc(args->len + 1), *argv[512]; int n = 0, o[2], status = 0;
    memcpy(all, args->data, args->len); all[args->len] = 0;
    for (char *p = all; p < all + args->len && n < 511; p += strlen(p) + 1) argv[n++] = p;
    argv[n] = NULL;
    FILE *said = tmpfile(), *in = tmpfile();
    if (!n || !said || !in || pipe(o)) { *err = t_why("can't run", n ? argv[0] : ""); free(all); if (said) fclose(said); if (in) fclose(in); return false; }
    /* Several run at once: none may hold the ends of another's pipe. */
    fcntl(o[0], F_SETFD, FD_CLOEXEC); fcntl(o[1], F_SETFD, FD_CLOEXEC); fcntl(fileno(said), F_SETFD, FD_CLOEXEC); fcntl(fileno(in), F_SETFD, FD_CLOEXEC);
    fwrite(input->data, 1, input->len, in); fflush(in); lseek(fileno(in), 0, SEEK_SET);
    posix_spawn_file_actions_t a; posix_spawn_file_actions_init(&a); pid_t pid;
    posix_spawn_file_actions_adddup2(&a, fileno(in), 0); posix_spawn_file_actions_adddup2(&a, o[1], 1); posix_spawn_file_actions_adddup2(&a, fileno(said), 2);
    posix_spawn_file_actions_addclose(&a, o[0]); posix_spawn_file_actions_addclose(&a, o[1]);
    errno = posix_spawnp(&pid, argv[0], &a, NULL, argv, environ); posix_spawn_file_actions_destroy(&a); close(o[1]);
    if (errno) { *err = t_why("can't run", argv[0]); close(o[0]); fclose(said); fclose(in); free(all); return false; }
    t_text t = {0}, e = {0}; char b[65536]; ssize_t k;
    while ((k = read(o[0], b, sizeof b)) > 0 || (k < 0 && errno == EINTR)) if (k > 0) t_add(&t, b, k);
    close(o[0]);
    while (waitpid(pid, &status, 0) < 0 && errno == EINTR) {}
    rewind(said); while ((k = fread(b, 1, sizeof b, said)) > 0) t_add(&e, b, k);
    fclose(said); fclose(in); free(all);
    if (WIFEXITED(status) && WEXITSTATUS(status) == 0) { free(e.p); *out = t_done(&t); return true; }
    free(t.p); *err = t_done(&e); return false;
}
typedef struct { vu_str args, none, out, err; bool ok, own; pthread_t id; } t_job;
static void *t_runs(void *arg) { t_job *j = arg; j->ok = run_command(&j->args, &j->none, &j->out, &j->err); return NULL; }
/* Several at once: `counts` holds the length of each one's arguments. Gives "1 LENGTH TEXT" (0 for one that failed) for
   each, one behind the other. */
static vu_str run_several(const vu_str *args, const int64_t *counts, int64_t many) {
    enum { MOST = 8 }; t_job job[MOST]; int n = (int)many; size_t at = 0; t_text t = {0};
    if (n > MOST) n = MOST;
    for (int i = 0; i < n; i++) {
        job[i] = (t_job){.args = vu_str_from(args->data + at, counts[i]), .none = vu_str_from("", 0)}; at += counts[i];
        job[i].own = i > 0 && !pthread_create(&job[i].id, NULL, t_runs, &job[i]);
    }
    for (int i = 0; i < n; i++) {
        if (job[i].own) pthread_join(job[i].id, NULL); else t_runs(&job[i]);
        const vu_str *x = job[i].ok ? &job[i].out : &job[i].err; char b[40];
        t_add(&t, b, snprintf(b, sizeof b, "%d %lld ", job[i].ok, (long long)x->len)); if (x->len) t_add(&t, x->data, x->len);
    }
    return t_done(&t);
}
