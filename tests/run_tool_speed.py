"""Compare optimized and ordinary code and exercise cross-process invalidation."""
import os
from pathlib import Path
import subprocess
import tempfile

from nettest import VU

src = Path(__file__).parent / "tool_speed" / "tools.vu"
with tempfile.TemporaryDirectory() as work:
    d = Path(work)
    ref, opt, c = d / "ordinary", d / "optimized", d / "out.c"
    subprocess.run(VU + ["build", str(src), "--debug", "-o", str(ref)], check=True)
    build = subprocess.run(VU + ["build", str(src), "--explain", "--emit-c", str(c), "-o", str(opt)],
                           env=dict(os.environ, VU_MEMO_REPORT="auto"), check=True,
                           capture_output=True, text=True)
    code = c.read_text()
    for mark in ["vu_lix_startswith(&", "vu_lix_endswith(&", "_bytes[128]", "transient cache key"]:
        assert mark in code, mark
    assert "score: CACHED" in build.stderr, build.stderr
    for n, a, b in [(0, "", ""), (300000, "RepeatedIdentifier123", "tail"),
                    (512, "x" * 64, "Y" * 64), (1024, "x" * 64, "y" * 65)]:
        argv = [str(n), a, b]
        expected = subprocess.check_output([ref, *argv], timeout=30)
        for threads in ["1", "4"]:
            got = subprocess.check_output([opt, *argv], timeout=30,
                                          env=dict(os.environ, VU_THREADS=threads))
            assert got == expected, (got, expected)

    env = dict(os.environ, XDG_CACHE_HOME=work, VU_INC_TRACE="1")
    main = d / "main.vu"
    main.write_text("".join(f"import lib{i}\n" for i in range(12)) +
                    "\nfn main():\n" + "".join(f"  print(lib{i}.msg())\n" for i in range(12)))
    for i in range(12):
        (d / f"lib{i}.vu").write_text('fn msg() -> Str:\n  return "hello"\n')

    def check(expected, ok=True):
        result = subprocess.run(VU + ["check", str(main)], env=env, capture_output=True, text=True)
        assert (result.returncode == 0) == ok and expected in result.stderr, result.stderr

    check("full")
    check("unchanged dependencies")
    original = main.read_text()
    main.write_text(original + "  print(unknown_name)\n")
    check("incremental", False)
    main.write_text(original)
    check("unchanged dependencies")
    lib = d / "lib7.vu"
    lib.write_text('fn msg() -> Str:\n  return "changed"\n')
    check("incremental")
    lib.write_text('fn msg() -> Str:\n  return 42\n')
    check("incremental", False)
    lib.write_text('fn msg() -> Int:\n  return 42\n')
    check("full", False)
    (d / "lib6.vu").write_text('fn msg() -> Str:\n  return "different"\n')
    check("multiple files changed", False)
print("5 passed, 0 failed")
