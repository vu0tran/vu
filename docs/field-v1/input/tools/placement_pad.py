import sys
import os
S=os.environ["FIELD_WORK"]   # a scratch folder: in/CASE.work (the fixtures), diag/ (binaries and C)
HOOK='static int vu_main(void);'
for case in sys.argv[1:]:
    s=open(f"{S}/diag/{case}.raw.c").read()
    assert HOOK in s
    for n in (0,3,7,13,29):
        pad=f'__attribute__((used, noinline)) static void vu_pad_fn(void) {{ __asm__ volatile(".rept {n}\\n nop\\n .endr"); }}\n' if n else ''
        open(f"{S}/pad/{case}.pad{n}.c","w").write(s.replace(HOOK,pad+HOOK,1))
