/* iodelay.c: a measurement-only shim that makes every open and stat slow, as on a network disk
 * (a CI pod's cold volume). macOS only (dyld interposing):
 *
 *   cc -O2 -dynamiclib -o iodelay.dylib iodelay.c
 *   DYLD_INSERT_LIBRARIES=$PWD/iodelay.dylib VLINT_IO_DELAY_US=300 vlint ...
 *
 * Each open, fopen, stat, lstat, access, opendir and realpath of the process (and of the processes
 * it starts, which inherit the variables: vlint's workers, node) sleeps VLINT_IO_DELAY_US
 * microseconds first; a call made inside another (realpath's own lstats, fopen's open) isn't
 * delayed again. VLINT_IO_DELAY_TRACE=F writes each call (time, thread,
 * function, path) to F.PID. VLINT_IO_DELAY_COUNT=1 prints the calls counted (delayed or not) at exit, per process, to stderr.
 * Nothing in vlint reads these variables: the shim is the whole knob. (SIP strips DYLD_* from
 * system binaries such as /bin/sh: set it in the environment of the process that execs vlint.) */
#include <dirent.h>
#include <fcntl.h>
#include <stdarg.h>
#include <stdatomic.h>
#include <stdio.h>
#include <stdlib.h>
#include <sys/stat.h>
#include <pthread.h>
#include <stdint.h>
#include <time.h>
#include <unistd.h>

static long delay_us = -1;
static _Thread_local int depth;
static atomic_long ncalls;

static void report(void) { fprintf(stderr, "iodelay: pid %d: %ld calls\n", (int)getpid(), atomic_load(&ncalls)); }

static FILE *trace;
static int enter_p(const char *fn, const char *p) {
  if (delay_us < 0) {
    const char *e = getenv("VLINT_IO_DELAY_US");
    long d = e ? atol(e) : 0;
    const char *c = getenv("VLINT_IO_DELAY_COUNT");
    if (c && *c == '1') atexit(report);
    const char *t = getenv("VLINT_IO_DELAY_TRACE");
    if (t && *t) { depth++; char b[4096]; snprintf(b, sizeof b, "%s.%d", t, (int)getpid()); trace = fopen(b, "w"); depth--; }
    delay_us = d;
  }
  if (depth++ == 0) {
    atomic_fetch_add(&ncalls, 1);
    if (delay_us > 0) usleep((useconds_t)delay_us);
    if (trace && fn) {
      struct timespec ts;
      clock_gettime(CLOCK_MONOTONIC, &ts);
      uint64_t tid;
      pthread_threadid_np(NULL, &tid);
      fprintf(trace, "%.6f %llu %s %s\n", ts.tv_sec + ts.tv_nsec / 1e9, (unsigned long long)tid, fn, p);
    }
  }
  return 0;
}
static void leave(void) { depth--; }

static int d_open(const char *p, int fl, ...) {
  mode_t m = 0;
  if (fl & O_CREAT) { va_list ap; va_start(ap, fl); m = (mode_t)va_arg(ap, int); va_end(ap); }
  enter_p("open", p); int r = open(p, fl, m); leave(); return r;
}
static FILE *d_fopen(const char *p, const char *mode) { enter_p("fopen", p); FILE *r = fopen(p, mode); leave(); return r; }
static int d_stat(const char *p, struct stat *st) { enter_p("stat", p); int r = stat(p, st); leave(); return r; }
static int d_lstat(const char *p, struct stat *st) { enter_p("lstat", p); int r = lstat(p, st); leave(); return r; }
static int d_access(const char *p, int m) { enter_p("access", p); int r = access(p, m); leave(); return r; }
static DIR *d_opendir(const char *p) { enter_p("opendir", p); DIR *r = opendir(p); leave(); return r; }
static char *d_realpath(const char *p, char *buf) { enter_p("realpath", p); char *r = realpath(p, buf); leave(); return r; }

#define INTERPOSE(n, o) __attribute__((used)) static struct { const void *a; const void *b; } ip_##n \
  __attribute__((section("__DATA,__interpose"))) = { (const void *)(n), (const void *)(o) };
INTERPOSE(d_open, open)
INTERPOSE(d_fopen, fopen)
INTERPOSE(d_stat, stat)
INTERPOSE(d_lstat, lstat)
INTERPOSE(d_access, access)
INTERPOSE(d_opendir, opendir)
INTERPOSE(d_realpath, realpath)
