#!/usr/bin/env python3
"""variants.py VARIANT CASE... : rewrite the new compiler's C for each case into a variant of the take,
compile it, and print instructions retired on file input against the baseline build."""
import re, subprocess, sys
import os
S = os.environ["FIELD_WORK"]
def ins(binary, case):
    best = None
    for _ in range(3):
        with open(f"{S}/in/{case}.work", "rb") as f:
            c = subprocess.run(["/usr/bin/time", "-l", binary], stdin=f, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
        v = int(re.search(rb"(\d+)\s+instructions retired", c.stderr)[1])
        best = v if best is None else min(best, v)
    return best
HOOK = 'static int vu_main(void);'
def addr(s):
    # the list and the position passed by address to calls the C compiler can't see into
    s = s.replace(HOOK, '''__attribute__((noinline)) static void vu_x_take_n(vu_sints *si, vu_nl *l, unsigned w, int64_t *p) { if (si->data) { if (!l->cap && w == 3) { l->p = si->data; l->len = si->len; l->cap = si->cap; *p = si->pos; si->data = NULL; } else vu_sints_free(si); } }
#ifdef VU_X_LINT
__attribute__((noinline)) static void vu_x_take(vu_sints *si, L_Int *l, bool rl, int64_t *p) { if (si->data) { if (!l->cap && !rl) { l->data = si->data; l->len = si->len; l->cap = si->cap; *p = si->pos; si->data = NULL; } else vu_sints_free(si); } }
#endif
''' + HOOK, 1)
    s = re.sub(r'VU_SINTS_TAKE_N\((_t\d+), (v_a), ([^,]+), (_t\d+)\);', r'vu_x_take_n(&\1, &\2, \3, &\4);', s)
    s = re.sub(r'VU_SINTS_TAKE\((_t\d+), (v_a), ([^,]+), ([^,]+), (_t\d+)\);', r'vu_x_take(&\1, &\2, \3, &\5);', s)
    return s
def addr_l(s):
    # the list by address, the position returned
    s = s.replace(HOOK, '''__attribute__((noinline)) static int64_t vu_x_take_n(vu_sints *si, vu_nl *l, unsigned w) { int64_t p = 0; if (si->data) { if (!l->cap && w == 3) { l->p = si->data; l->len = si->len; l->cap = si->cap; p = si->pos; si->data = NULL; } else vu_sints_free(si); } return p; }
#ifdef VU_X_LINT
__attribute__((noinline)) static int64_t vu_x_take(vu_sints *si, L_Int *l, bool rl) { int64_t p = 0; if (si->data) { if (!l->cap && !rl) { l->data = si->data; l->len = si->len; l->cap = si->cap; p = si->pos; si->data = NULL; } else vu_sints_free(si); } return p; }
#endif
''' + HOOK, 1)
    s = re.sub(r'int64_t (_t\d+) = 0; VU_SINTS_TAKE_N\((_t\d+), (v_a), ([^,]+), _t\d+\);', r'int64_t \1 = vu_x_take_n(&\2, &\3, \4);', s)
    s = re.sub(r'int64_t (_t\d+) = 0; VU_SINTS_TAKE\((_t\d+), (v_a), ([^,]+), ([^,]+), _t\d+\);', r'int64_t \1 = vu_x_take(&\2, &\3, \4);', s)
    return s
ORIG_NOW = '''static bool vu_os_read_stdin_all_now(vu_cap os, vu_str *out, vu_str *err) {
    (void)os;
    vu_str s = {0};
    uint8_t buf[65536];
    for (;;) {
        bool direct = s.cap - s.len >= (int64_t)sizeof buf && s.len <= INT64_MAX / 2 - (int64_t)sizeof buf;
        ssize_t k = read(0, direct ? s.data + s.len : buf, sizeof buf);
        if (k < 0 && errno == EINTR) continue;
        if (k < 0) { drop_Str(&s); *err = vu_errf("can't read standard input: %s", strerror(errno)); return false; }
        if (k == 0) break;
        if (direct) s.len += k;
        else vu_str_cat_bytes(&s, buf, k);
    }
    *out = s;
    return true;
}
'''
ORIG_FILL = '''static inline int64_t vu_fill_words(const vu_str *s, int64_t *a, int64_t *len, int64_t cap) {
    int64_t pos = 0, n = *len;
    while (n < cap) {
        vu_word_int num;
        vu_str word;
        int64_t next = pos;
        if (!vu_word_next(s, &next, &word, &num) || !num.valid) break;
        a[n++] = num.value;
        pos = next;
    }
    *len = n;
    return pos;
}
'''
def origread(s):
    # the plain read and the plain fill exactly as the baseline has them; the new reader beside them
    a = s.index('static bool vu_os_read_stdin_all_now(vu_cap os, vu_str *out, vu_str *err) {'); b = s.index('}\n', a) + 2
    s = s[:a] + ORIG_NOW + s[b:]
    a = s.index('static inline int64_t vu_fill_words(const vu_str *s, int64_t *a, int64_t *len, int64_t cap) {'); b = s.index('}\n', a) + 2
    return s[:a] + ORIG_FILL + s[b:]
def origread_noread(s): return noread(origread(s))
def merged(s):
    # no state in main's frame: the reader's state in a static, the take inside the presize call that was
    # already there, the start position a load
    m = re.search(r'    vu_sints (_t\d+) = \{0\}; \(void\)_t\d+;\n', s); name = m.group(1)
    s = s.replace(m.group(0), '')
    s = s.replace(HOOK, '''static vu_sints vu_si_g;
__attribute__((noinline)) static void vu_x_npresize(vu_nl *l, unsigned w, uint64_t n) {
    if (vu_si_g.data) { if (!l->cap && w == 3) { l->p = vu_si_g.data; l->len = vu_si_g.len; l->cap = vu_si_g.cap; vu_si_g.data = NULL; return; } vu_sints_free(&vu_si_g); }
    vu_npresize(l, w, n);
}
__attribute__((noinline)) static void *vu_x_presize(void *p, int64_t *len, int64_t *cap, size_t es, uint64_t n) {
    if (vu_si_g.data) { if (!*cap) { void *d = vu_si_g.data; *len = vu_si_g.len; *cap = vu_si_g.cap; vu_si_g.data = NULL; return d; } vu_sints_free(&vu_si_g); }
    return vu_presize(p, *len, cap, es, n);
}
static inline uint64_t vu_x_hint(const vu_str *s, int line) { return vu_si_g.data ? 1 : (uint64_t)vu_word_hint(s, line); }
''' + HOOK, 1)
    s = re.sub(r'vu_os_read_stdin_ints\(\(([^?]*)\) \? NULL : &' + name + ', ', r'vu_os_read_stdin_ints((\1) ? NULL : &vu_si_g, ', s)
    # narrow lists
    s, n1 = re.subn(r'int64_t (_t\d+) = 0; VU_SINTS_TAKE_N\(' + name + r', v_a, ([^,]+), _t\d+\);\n(\s*#line[^\n]*\n)?(\s*)if \(!v_a\.cap\) VU_NPRESIZE\(v_a, ([^,]+), vu_word_hint\(&\(v_text\), (VU_L\(\d+\))\)\);',
        r'\3\4if (!v_a.cap) { uint64_t vu_pn_ = vu_x_hint(&(v_text), \6); if ((uint64_t)(v_a.cap - v_a.len) < vu_pn_) (void)VU_NL_OUT(&v_a, (vu_x_npresize(&vu_lc_, \5, vu_pn_), 0u)); } int64_t \1 = vu_si_g.pos;', s)
    # wide lists
    s, n2 = re.subn(r'int64_t (_t\d+) = 0; VU_SINTS_TAKE\(' + name + r', v_a, [^;]*;\n(\s*#line[^\n]*\n)?(\s*)if \(!v_a\.cap\) VU_PRESIZE_L_Int\(v_a, vu_word_hint\(&\(v_text\), (VU_L\(\d+\))\)\);',
        r'\2\3if (!v_a.cap) { uint64_t vu_pn_ = vu_x_hint(&(v_text), \4); if ((uint64_t)(v_a.cap - v_a.len) < vu_pn_) v_a.data = (int64_t *)vu_x_presize(v_a.data, &v_a.len, &v_a.cap, sizeof(int64_t), vu_pn_); } int64_t \1 = vu_si_g.pos;', s)
    assert n1 + n2 > 0
    return s
def noread(s):
    # control: the plain read, so nothing is ever taken
    return re.sub(r'vu_os_read_stdin_ints\(\([^?]*\) \? NULL : &_t\d+, ', 'vu_os_read_stdin_all(', s)
V = {"merged": merged, "origread": origread, "origread_noread": origread_noread, "addr": addr, "addr_l": addr_l, "noread": noread, "asis": lambda s: s}
name = sys.argv[1]
for case in sys.argv[2:]:
    src = open(f"{S}/new/{case}.c").read()
    out = V[name](src)
    assert name in ("asis", "noread", "origread", "origread_noread") or "vu_x_" in out, case
    if "L_Int v_a" in src: out = "#define VU_X_LINT 1\n" + out
    assert name in ("asis",) or out != src, case
    open(f"{S}/new/{case}.{name}.c", "w").write(out)
    r = subprocess.run([f"{S}/diag/ccd.sh", f"{S}/new/{case}.{name}.c", f"{S}/new/{case}.{name}"], capture_output=True)
    assert r.returncode == 0, r.stderr[-600:]
    b = ins(f"{S}/diag/{case}.base", case); n = ins(f"{S}/new/{case}.{name}", case)
    print(f"{case:10s} {name:7s} {b:12d} {n:12d} {(n / b - 1) * 100:+6.2f}%", flush=True)
