// Part of left.py: every block that a program takes, with who asked for it, until it's given back; what is left at
// the end goes to $VU_LEFT, a line for each place: bytes, blocks, the smallest and the largest, the callers.
#define _GNU_SOURCE
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <stdatomic.h>
#include <dlfcn.h>
#include <sys/mman.h>
#ifdef __APPLE__
#include <mach-o/getsect.h>
#include <mach-o/ldsyms.h>
#define NAME(f) "_" f
static void text_of(uintptr_t *lo, uintptr_t *hi) { unsigned long z = 0; *lo = (uintptr_t)getsectiondata(&_mh_execute_header, "__TEXT", "__text", &z); *hi = *lo + z; }
#else
#define NAME(f) f
extern char __executable_start[], etext[];
static void text_of(uintptr_t *lo, uintptr_t *hi) { *lo = (uintptr_t)__executable_start; *hi = (uintptr_t)etext; }
#endif
enum { N = 1 << 24, S = 1 << 16, D = 12 };
static struct { uintptr_t p; uint32_t size, site; } *t;   // (size: that and 1 more, 0 for a block given back)
static struct { uintptr_t pc[D]; uint64_t bytes, n; uint32_t least, most; } site[S];
static uint8_t *from_c;
static atomic_flag busy = ATOMIC_FLAG_INIT;
static int off;
static uint32_t slot(uintptr_t p) { uint32_t i = (uint32_t)((p >> 3) * 0x9E3779B97F4A7C15ull >> 40); while (t[i].p && t[i].p != p) i = (i + 1) & (N - 1); return i; }
static void lock(void) { while (atomic_flag_test_and_set(&busy)) ; }
static void unlock(void) { atomic_flag_clear(&busy); }
static void forget(uint32_t i) { if (t[i].size) { site[t[i].site].bytes -= t[i].size - 1; site[t[i].site].n--; t[i].size = 0; } }
static void put(uintptr_t *sp, uintptr_t size, uintptr_t p, int c) {
  static uintptr_t lo, hi;
  if (off || !p) return;
  lock();
  if (!t) {
    text_of(&lo, &hi);
    t = mmap(0, (size_t)N * sizeof *t, 3, MAP_PRIVATE | MAP_ANON, -1, 0); from_c = mmap(0, N, 3, MAP_PRIVATE | MAP_ANON, -1, 0);
  }
  uintptr_t pc[D] = {0}; int n = 0; uintptr_t fp = *(uintptr_t *)__builtin_frame_address(0); fp = *(uintptr_t *)fp ? *(uintptr_t *)fp : fp;
  // (the runtime's own functions keep no frame: what they return to lies between here and the last one)
  for (int k = 0; k < 24 && n < 4 && (!n || (uintptr_t)(sp + k) < fp); k++) if (sp[k] > lo && sp[k] <= hi && !(sp[k] & 3) && *(uint32_t *)(sp[k] - 4) >> 26 == 0x25) pc[n++] = sp[k];
  for (int k = 0; k < 40 && fp && !(fp & 7) && n < D; k++) { uintptr_t q = ((uintptr_t *)fp)[1], m = ((uintptr_t *)fp)[0]; if (!q) break; if (q != pc[0] && q != pc[1] && q != pc[2] && q != pc[3]) pc[n++] = q; if (m <= fp) break; fp = m; }
  uint64_t h = 0; for (int k = 0; k < D; k++) h = (h ^ pc[k]) * 0x9E3779B97F4A7C15ull;
  uint32_t s = h >> 48; while (site[s].pc[0] && memcmp(site[s].pc, pc, sizeof pc)) s = (s + 1) & (S - 1);
  memcpy(site[s].pc, pc, sizeof pc); site[s].bytes += size; site[s].n++;
  if (!site[s].most || size < site[s].least) site[s].least = (uint32_t)size;
  if (size > site[s].most) site[s].most = (uint32_t)size;
  uint32_t i = slot(p); forget(i); t[i].p = p; t[i].size = (uint32_t)size + 1; t[i].site = s; from_c[i] = (uint8_t)c;
  unlock();
}
__attribute__((used)) void took_c(uintptr_t *sp, uintptr_t size, uintptr_t p) { put(sp, size, p, 0); }
__attribute__((used)) void tookc_c(uintptr_t *sp, uintptr_t size, uintptr_t p) { put(sp, size, p, 1); }
// (a text with its room behind the header: the two parts can go one by one)
__attribute__((used)) void tooktext_c(uintptr_t *sp, uintptr_t size, uintptr_t p) { put(sp, 24, p, 0); put(sp, size + 8, p + 24, 0); }
// (size: -1 for a block that says its own; one of C's of these sizes fits no list and stays)
__attribute__((used)) void gave_c(uintptr_t p, uintptr_t size) {
  if (off || !t || !size || !p) return;
  lock();
  uint32_t i = slot(p);
  if (t[i].p && !(size != (uintptr_t)-1 && size > 1024 && size <= 262144 && from_c[i])) {
    uintptr_t had = t[i].size;
    forget(i);
    if (had == 25 && size != (uintptr_t)-1 && size > 24) { i = slot(p + 24); if (t[i].p) forget(i); }
  }
  unlock();
}
__attribute__((used)) void moved_c(uintptr_t *sp, uintptr_t old, uintptr_t size, uintptr_t p) {
  if (old == p && (!t || !t[slot(p)].size)) return;
  if (old != p) gave_c(old, (uintptr_t)-1);
  put(sp, size, p, 1);
}
static int more(const void *a, const void *b) { uint64_t x = site[*(uint32_t *)a].bytes, y = site[*(uint32_t *)b].bytes; return x < y ? 1 : x > y ? -1 : 0; }
__attribute__((destructor)) static void end(void) {
  char *to = getenv("VU_LEFT"); off = 1; if (!to) return;
  FILE *f = fopen(to, "w"); if (!f) return;
  static uint32_t o[S]; for (uint32_t i = 0; i < S; i++) o[i] = i;
  qsort(o, S, sizeof *o, more);
  for (int k = 0; k < S; k++) if (site[o[k]].n) {
    fprintf(f, "%llu %llu %u %u", (unsigned long long)site[o[k]].bytes, (unsigned long long)site[o[k]].n, site[o[k]].least, site[o[k]].most);
    Dl_info d; for (int j = 0; j < D; j++) if (site[o[k]].pc[j]) { if (dladdr((void *)site[o[k]].pc[j], &d) && d.dli_sname) fprintf(f, " %s+%lu", d.dli_sname, (unsigned long)(site[o[k]].pc[j] - (uintptr_t)d.dli_saddr)); else fprintf(f, " @%lx", (unsigned long)site[o[k]].pc[j]); }
    fprintf(f, "\n");
  }
  fclose(f);
}
#define SAVE "stp x29,x30,[sp,#-16]!\n mov x29,sp\n sub sp,sp,#672\n stp x0,x1,[sp]\n stp x2,x3,[sp,#16]\n stp x4,x5,[sp,#32]\n stp x6,x7,[sp,#48]\n stp x8,x9,[sp,#64]\n stp x10,x11,[sp,#80]\n stp x12,x13,[sp,#96]\n stp x14,x15,[sp,#112]\n stp x16,x17,[sp,#128]\n mrs x10,nzcv\n str x10,[sp,#144]\n stp q0,q1,[sp,#160]\n stp q2,q3,[sp,#192]\n stp q4,q5,[sp,#224]\n stp q6,q7,[sp,#256]\n stp q16,q17,[sp,#288]\n stp q18,q19,[sp,#320]\n stp q20,q21,[sp,#352]\n stp q22,q23,[sp,#384]\n stp q24,q25,[sp,#416]\n stp q26,q27,[sp,#448]\n stp q28,q29,[sp,#480]\n stp q30,q31,[sp,#512]\n"
#define BACK "ldp q0,q1,[sp,#160]\n ldp q2,q3,[sp,#192]\n ldp q4,q5,[sp,#224]\n ldp q6,q7,[sp,#256]\n ldp q16,q17,[sp,#288]\n ldp q18,q19,[sp,#320]\n ldp q20,q21,[sp,#352]\n ldp q22,q23,[sp,#384]\n ldp q24,q25,[sp,#416]\n ldp q26,q27,[sp,#448]\n ldp q28,q29,[sp,#480]\n ldp q30,q31,[sp,#512]\n ldr x10,[sp,#144]\n msr nzcv,x10\n ldp x0,x1,[sp]\n ldp x2,x3,[sp,#16]\n ldp x4,x5,[sp,#32]\n ldp x6,x7,[sp,#48]\n ldp x8,x9,[sp,#64]\n ldp x10,x11,[sp,#80]\n ldp x12,x13,[sp,#96]\n ldp x14,x15,[sp,#112]\n ldp x16,x17,[sp,#128]\n mov sp,x29\n ldp x29,x30,[sp],#16\n ret\n"
// (what is called gives %rax, which is x9, back in x0: left_gave gives %rdi)
#define BACK9 "ldr x9,[sp,#72]\n str x9,[sp]\n" BACK
#define TOOK(name, c) __attribute__((naked)) void name(void) { __asm__(SAVE "mov x1,x0\n mov x2,x9\n add x0,x29,#16\n bl " NAME(c) "\n" BACK9); }
TOOK(left_took, "took_c") TOOK(left_tookc, "tookc_c") TOOK(left_tooktext, "tooktext_c")
__attribute__((naked)) void left_gave(void) { __asm__(SAVE "bl " NAME("gave_c") "\n" BACK); }
__attribute__((naked)) void left_moved(void) { __asm__(SAVE "mov x2,x1\n mov x1,x0\n mov x3,x9\n add x0,x29,#16\n bl " NAME("moved_c") "\n" BACK9); }
