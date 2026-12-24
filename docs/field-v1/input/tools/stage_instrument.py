#!/usr/bin/env python3
"""Diagnostic only: patch emitted C so a field program reports where its input
time goes. Usage: instrument.py IN.c OUT.c. Never used for scored builds."""
import re, sys
src = open(sys.argv[1]).read()
HDR = r'''
#include <libproc.h>
#include <sys/resource.h>
#include <time.h>
typedef struct { uint64_t ins, cyc, ns, flt, usr, sys; } vu_dg_snap;
static vu_dg_snap vu_dg_s[8]; static int vu_dg_n;
static uint64_t vu_dg_reads, vu_dg_read_bytes, vu_dg_read_min = UINT64_MAX, vu_dg_read_max, vu_dg_cat_calls, vu_dg_cat_bytes, vu_dg_direct;
static uint64_t vu_dg_read_hist[8];
static uint64_t vu_dg_str_grow, vu_dg_str_grow_bytes, vu_dg_fill, vu_dg_loop, vu_dg_fallback, vu_dg_lgrow, vu_dg_lgrow_bytes, vu_dg_cap0;
static void vu_dg_mark(void) {
    struct rusage_info_v4 ri; struct rusage ru; struct timespec ts;
    proc_pid_rusage(getpid(), RUSAGE_INFO_V4, (rusage_info_t *)&ri);
    getrusage(RUSAGE_SELF, &ru); clock_gettime(CLOCK_MONOTONIC, &ts);
    vu_dg_s[vu_dg_n++] = (vu_dg_snap){ri.ri_instructions, ri.ri_cycles, (uint64_t)ts.tv_sec * 1000000000ull + (uint64_t)ts.tv_nsec, (uint64_t)ru.ru_minflt,
        (uint64_t)ru.ru_utime.tv_sec * 1000000ull + (uint64_t)ru.ru_utime.tv_usec, (uint64_t)ru.ru_stime.tv_sec * 1000000ull + (uint64_t)ru.ru_stime.tv_usec};
}
static void vu_dg_report(void) {
    static const char *nm[] = {"startup", "read", "parse", "rest"};
    vu_dg_mark();
    fprintf(stderr, "{");
    fprintf(stderr, "\"startup_ins\": %llu, ", (unsigned long long)vu_dg_s[0].ins);
    for (int i = 1; i < vu_dg_n; i++) fprintf(stderr, "\"%s\": {\"ins\": %llu, \"cyc\": %llu, \"ns\": %llu, \"faults\": %llu, \"user_us\": %llu, \"sys_us\": %llu}, ", nm[i],
        (unsigned long long)(vu_dg_s[i].ins - vu_dg_s[i-1].ins), (unsigned long long)(vu_dg_s[i].cyc - vu_dg_s[i-1].cyc), (unsigned long long)(vu_dg_s[i].ns - vu_dg_s[i-1].ns),
        (unsigned long long)(vu_dg_s[i].flt - vu_dg_s[i-1].flt), (unsigned long long)(vu_dg_s[i].usr - vu_dg_s[i-1].usr), (unsigned long long)(vu_dg_s[i].sys - vu_dg_s[i-1].sys));
    fprintf(stderr, "\"reads\": %llu, \"read_bytes\": %llu, \"read_min\": %llu, \"read_max\": %llu, \"direct_reads\": %llu, \"cat_calls\": %llu, \"cat_bytes\": %llu, ",
        (unsigned long long)vu_dg_reads, (unsigned long long)vu_dg_read_bytes, (unsigned long long)(vu_dg_reads ? vu_dg_read_min : 0), (unsigned long long)vu_dg_read_max, (unsigned long long)vu_dg_direct, (unsigned long long)vu_dg_cat_calls, (unsigned long long)vu_dg_cat_bytes);
    fprintf(stderr, "\"read_hist_le_512_1k_4k_16k_32k_64k\": [%llu, %llu, %llu, %llu, %llu, %llu], ", (unsigned long long)vu_dg_read_hist[0], (unsigned long long)vu_dg_read_hist[1], (unsigned long long)vu_dg_read_hist[2], (unsigned long long)vu_dg_read_hist[3], (unsigned long long)vu_dg_read_hist[4], (unsigned long long)vu_dg_read_hist[5]);
    fprintf(stderr, "\"str_grows\": %llu, \"str_grow_old_bytes\": %llu, \"hint_cap\": %llu, \"fill_tokens\": %llu, \"loop_tokens\": %llu, \"fallback_tokens\": %llu, \"list_grows\": %llu, \"list_grow_old_bytes\": %llu}\n",
        (unsigned long long)vu_dg_str_grow, (unsigned long long)vu_dg_str_grow_bytes, (unsigned long long)vu_dg_cap0, (unsigned long long)vu_dg_fill, (unsigned long long)vu_dg_loop, (unsigned long long)vu_dg_fallback, (unsigned long long)vu_dg_lgrow, (unsigned long long)vu_dg_lgrow_bytes);
}
'''
def sub1(pat, rep, s, flags=0):
    out, n = re.subn(pat, rep, s, count=1, flags=flags)
    assert n == 1, pat
    return out
# counters live before the first runtime function that needs them
src = sub1(r'(static bool vu_os_read_stdin_all_now\()', None, src) if False else src
anchor = src.index('static inline void vu_str_reserve(vu_str *s, int64_t extra) {')
src = src[:anchor] + HDR + src[anchor:]
# string growth: count a growth and the bytes live at that moment (an upper bound on bytes copied)
i = src.index('static inline void vu_str_reserve(vu_str *s, int64_t extra) {')
j = src.index('\n}', i)
body = src[i:j]
src = sub1(r'(        ssize_t k = read\(0, direct \? s\.data \+ s\.len : buf, sizeof buf\);\n)',
           r'\1        if (k > 0) { vu_dg_reads++; vu_dg_read_bytes += (uint64_t)k; if ((uint64_t)k < vu_dg_read_min) vu_dg_read_min = (uint64_t)k; if ((uint64_t)k > vu_dg_read_max) vu_dg_read_max = (uint64_t)k; vu_dg_read_hist[k <= 512 ? 0 : k <= 1024 ? 1 : k <= 4096 ? 2 : k <= 16384 ? 3 : k <= 32768 ? 4 : 5]++; if (direct) vu_dg_direct++; else { vu_dg_cat_calls++; vu_dg_cat_bytes += (uint64_t)k; if (s.cap - s.len < k) { vu_dg_str_grow++; vu_dg_str_grow_bytes += (uint64_t)s.len; } } }\n', src)
# stage marks in main
src = sub1(r'(R_Str (_t\d+) = \(\{ R_Str _t\d+ = \{0\}; _t\d+\.bad = !vu_os_read_stdin_all\(v_os, [^\n]*\n)', r'vu_dg_mark();\n\1vu_dg_mark();\n', src)
# the fill and the loop
m = re.search(r'int64_t (_t\d+) = vu_fill_words\(&\(v_text\), (v_a)\.data, &v_a\.len, v_a\.cap\);', src)
if m:
    src = src.replace(m.group(0), 'vu_dg_cap0 = (uint64_t)v_a.cap; ' + m.group(0) + ' vu_dg_fill = (uint64_t)v_a.len;', 1)
src = sub1(r'(vu_str (_t\d+); vu_word_int (_t\d+); if \(!vu_word_next\(&\(v_text\), &_t\d+, &_t\d+, &_t\d+\)\)) break;', r'\1 { vu_dg_mark(); break; } vu_dg_loop++; if (!\3.valid) vu_dg_fallback++;', src)
# list growth in the hinted push
src = src.replace("    if (l->len == l->cap) vu_growh_L_Int(l, h);\n    l->data[l->len++] = v;", "    if (l->len == l->cap) { vu_dg_lgrow++; vu_dg_lgrow_bytes += (uint64_t)l->len * 8; vu_growh_L_Int(l, h); }\n    l->data[l->len++] = v;", 1)
src = sub1(r'(VU_FN (?:VU_CLONE )?R_Void fn_main\(vu_cap v_os\) \{\n)', r'\1    atexit(vu_dg_report);\n', src)
open(sys.argv[2], 'w').write(src)
