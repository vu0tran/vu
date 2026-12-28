#!/bin/sh
# The C runtime as one object, runtime.sh OUT.o [FILE.c...], with every function callable by name. The
# files are a program's own (its extern blocks): they see the runtime.
# VU_TARGET=macos (the default on a Mac) with VU_X64_CC builds it for ARM64 macOS.
set -eu
cd "$(dirname "$0")/../../.."
d=compiler/x64/direct
w=$(mktemp -d)
trap 'rm -rf "$w"' EXIT
[ "$(uname)" != Darwin ] || VU_TARGET=macos
defs="-w -fwrapv -DVU_MT -DVU_PAR -DVU_MEMO -DVU_NO_LIB -DVU_NO_CARVE -DVU_MALLOC -DVU_NO_CLONES"
# (os.signals(): a text is passed on a channel by its address here. Not malloc, the prelude's: that needs
# a thread of the program's)
sed -e 's/vu_chan_new(16, sizeof(vu_str), NULL, line)/vu_chan_new(16, sizeof(vu_str *), NULL, line)/' \
  -e 's/^        vu_chan_offer(vu_sig_chan, &s);/        vu_str *kept = (vu_str *)aligned_alloc(16, 32);\n        if (!kept) continue;\n        *kept = s;\n        vu_chan_offer(vu_sig_chan, \&kept);/' \
  compiler/rt/tasks.c >"$w/tasks.c"
[ "$(grep -c 'sizeof(vu_str \*), NULL, line\|vu_sig_chan, &kept' "$w/tasks.c")" = 2 ] || { echo "runtime.sh: os.signals() in tasks.c has changed" >&2; exit 1; }
parts=
for f in compiler/rt/runtime.c compiler/rt/case.c compiler/rt/norm.c compiler/rt/pow10.c \
  compiler/rt/float.c compiler/rt/memo.c compiler/rt/smap.c "$w/tasks.c" compiler/rt/ffi.c compiler/rt/crypto.c compiler/rt/json.c std/dir_glue.c std/stdio_glue.c; do
  parts="$parts -include $f"
done
# (A function that's always inlined has no code of its own unless something takes its address. These are
# called by name from outside, however the runtime declares them.)
cat >"$w/keep.h" <<'END'
void *const dxkeep[] = {(void *)vu_str_cat, (void *)vu_str_cmp, (void *)vu_str_cat_int, (void *)vu_jdec_Int, (void *)vu_jdec_Str, (void *)vu_jarr_next};
/* (a Float by its address) */
/* (par loops run on one thread here, but what the runtime forbids inside one stays forbidden) */
static __thread int64_t vu_par_here;
static int64_t vu_par_mark(int64_t on) { int64_t was = vu_par_here; vu_par_here = on; return was; }
static void vu_par_guard(const vu_str *what, int64_t line) {
    if (!vu_par_here) return;
    char m[300];
    int n = snprintf(m, sizeof m, "%.*s can't be %s inside a par loop", (int)(what->len < 200 ? what->len : 200), (const char *)what->data,
                     what->data[what->len - 1] == 'h' ? "called" : "used");
    vu_panic(line, m, n);
}
/* What's still in a channel, taken out by whoever has its last handle: one value (its address), false when
   there's none, or when somebody else has the channel too. */
static bool vu_chan_left(vu_chan *c, int64_t *out) {
    if (__atomic_load_n(&c->refs, __ATOMIC_ACQUIRE) > 1 || c->len == 0 || c->esz != 8) return false;
    memcpy(out, c->buf + (size_t)vu_chan_at(c, 0) * 8, 8);
    c->head = vu_chan_at(c, 1);
    c->len--;
    return true;
}
static void vu_word_cat_float(vu_str *s, const double *p) { vu_str_cat_float(s, *p); }
#if defined(__linux__)
/* A program without tasks and par loops: main gets its big stack without a second thread, as in C builds of one
   thread (vu_start, VU_ONE_THREAD). It starts 0.2 ms sooner, and malloc takes no locks. */
#include <ucontext.h>
#include <sys/mman.h>
static ucontext_t dx_uc_main, dx_uc_vu;
static void dx_main_on_stack(void) { vu_main_rc = vu_main_fn(); vu_report_lock(); vu_oflush(); vu_lost_end(vu_main_rc); exit(vu_main_rc); }
static int dx_start(int argc, char **argv, int (*fn)(void), const char *const *files) {
    size_t guard = 1 << 16;
    char *mem = (char *)mmap(NULL, VU_MAIN_STACK + guard, PROT_READ | PROT_WRITE, MAP_PRIVATE | MAP_ANONYMOUS | MAP_NORESERVE | MAP_STACK, -1, 0);
    if (mem == MAP_FAILED || mprotect(mem, guard, PROT_NONE) != 0 || getcontext(&dx_uc_vu) != 0) return vu_start(argc, argv, fn, files);
    vu_argc = argc;
    vu_argv = argv;
    vu_files = files;
    const char *pj = getenv("VU_PANIC");
    vu_json = pj && strcmp(pj, "json") == 0;
    vu_seed_init();
    if (!isatty(1)) { vu_ocap = VU_OBUF; atexit(vu_oflush_atexit); }
    vu_guard_init(__builtin_frame_address(0));
    vu_main_fn = fn;
    vu_t_lo = (uintptr_t)(mem + guard);
    vu_t_hi = (uintptr_t)(mem + guard + VU_MAIN_STACK);
    vu_t_guarded = true;
    dx_uc_vu.uc_stack.ss_sp = mem + guard;
    dx_uc_vu.uc_stack.ss_size = VU_MAIN_STACK;
    dx_uc_vu.uc_link = &dx_uc_main;
    makecontext(&dx_uc_vu, (void (*)(void))dx_main_on_stack, 0);
    swapcontext(&dx_uc_main, &dx_uc_vu);
    return vu_main_rc;
}
#endif
END
parts="$parts -include $w/keep.h"
out=$1
shift
own=$#
for f in "$@"; do
  case $f in */std/dir_glue.c|*/std/stdio_glue.c|*/knip/term_glue.c) ;; *) parts="$parts -include $f";; esac
done
# VU_RT_OPT: -Og builds about 1 s faster, -O2 about 2 s slower (see RESULTS.md)
if [ "${VU_TARGET:-}" = macos ]; then
  # No objcopy and no --wrap there, so its assembly is edited: "used" keeps the static functions,
  # .globl makes them visible, and the runtime's malloc family becomes the prelude's.
  # (arm_neon.h comes before that: its functions have no code of their own)
  echo '#define static __attribute__((used)) static' >"$w/used.h"
  ${VU_X64_CC:-cc} ${VU_RT_OPT:--O1} $defs -include arm_neon.h -include "$w/used.h" $parts -S knip/term_glue.c -o "$w/base.s"
  awk -v own="$own" '/^_v[a-z]*_[A-Za-z0-9_]*:/ || (own > 0 && /^_[A-Za-z0-9_]*:/) {n = $1; sub(/:.*/, "", n); print "\t.globl\t" n}
       !/\.no_dead_strip/ {print}' "$w/base.s" |
    sed -E 's/([^A-Za-z0-9_$.])_(malloc|calloc|realloc|free)([^A-Za-z0-9_$]|$)/\1___wrap_\2\3/g' >"$w/lib.s"
  ${VU_X64_CC:-cc} -c "$w/lib.s" -o "$out"
  exit
fi
${VU_X64_CROSS:-}gcc $defs ${VU_RT_OPT:--O1} -fkeep-static-functions -fkeep-inline-functions -ffunction-sections -fdata-sections -pthread $parts -c knip/term_glue.c -o "$w/base.o"
${VU_X64_CROSS:-}nm "$w/base.o" | awk '$2=="t" && $3!~/\./ {print $3}' >"$w/public"
${VU_X64_CROSS:-}objcopy --globalize-symbols="$w/public" "$w/base.o" "$out"
