#!/usr/bin/env python3
"""nap.py VARIANT CASE...: the committed compiler's C with the read loop given a pause after small
reads from a pipe, compiled as diag/CASE.VARIANT"""
import re, subprocess, sys, os
import os
S = os.environ["FIELD_WORK"]
OLD_TAIL = '''        if (si && !si->off && s.len >= VU_SINTS_MIN) vu_sints_feed(si, &s);
    }
    *out = s;
    return true;
}'''
def variant(first, lo, hi, small, big, start_at):
    return f'''        if (si && !si->off && s.len >= VU_SINTS_MIN) vu_sints_feed(si, &s);
        /* small pieces arriving fast: let some gather before the next read */
        if (vu_nap_us > 0 && vu_napped) {{
            if (k >= {big}) {{ if (vu_nap_us > {lo}) vu_nap_us /= 2; vu_nap_idle = 0; }}
            else if (k < {small}) {{ if (vu_nap_us < {hi}) vu_nap_us *= 2; else if (++vu_nap_idle >= 8) vu_nap_us = 0; }}
            else vu_nap_idle = 0;
        }}
        vu_napped = false;
        if (k < {small} && vu_nap_us && s.len >= {start_at}) {{
            if (vu_nap_us < 0) {{ struct stat vu_st; vu_nap_us = (fstat(0, &vu_st) == 0 && (S_ISFIFO(vu_st.st_mode) || S_ISSOCK(vu_st.st_mode))) ? {first} : 0; }}
            if (vu_nap_us > 0) {{ struct timespec vu_ts = {{0, vu_nap_us * 1000L}}; nanosleep(&vu_ts, NULL); vu_napped = true; }}
        }}
    }}
    *out = s;
    return true;
}}'''
V = {"napA": (20, 10, 100, 2048, 8192, 4096), "napB": (10, 5, 50, 1024, 8192, 4096), "napC": (30, 10, 60, 2048, 6144, 4096), "nap": (50, 20, 200, 4096, 32768, 4096), "nap100": (100, 25, 400, 4096, 32768, 4096), "nap25": (25, 12, 100, 4096, 32768, 4096)}
name = sys.argv[1]
for case in sys.argv[2:]:
    s = open(f"{S}/new/{case}.cand.c").read()
    assert s.count(OLD_TAIL) == 1, case
    s = s.replace(OLD_TAIL, variant(*V[name]))
    s = s.replace("    vu_str s = {0};\n    uint8_t buf[65536];\n    for (;;) {\n        /* Fill spare capacity directly.", "    vu_str s = {0};\n    uint8_t buf[65536];\n    long vu_nap_us = -1; int vu_nap_idle = 0; bool vu_napped = false;\n    for (;;) {\n        /* Fill spare capacity directly.", 1)
    assert "vu_nap_us = -1" in s
    open(f"{S}/new/{case}.{name}.c", "w").write(s)
    r = subprocess.run([f"{S}/diag/ccd.sh", f"{S}/new/{case}.{name}.c", f"{S}/diag/{case}.{name}"], capture_output=True)
    assert r.returncode == 0, r.stderr[-800:]
