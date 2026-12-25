#!/usr/bin/env python3
"""A C compiler stand-in for the probe: wrap.py MODE... -- REAL_CC ARGS. Modes: int (spectral-norm's
matrix element computed in Int arithmetic instead of double: the .c file is rewritten first),
nsr (clang told not to vectorize loops whose Float sum must stay in order), novec."""
import os, sys
at = sys.argv.index('--')
modes, cc, args = sys.argv[1:at], sys.argv[at + 1], sys.argv[at + 2:]
OLD = "(1.0 / (((__builtin_trunc(((((double)(v_i)) + ((double)(v_j))) * ((((double)(v_i)) + ((double)(v_j))) + ((double)1))) * (1.0 / 2)) + ((double)(v_i))) + ((double)1))))"
NEW = "(1.0 / ((double)((((v_i + v_j) * ((v_i + v_j) + 1)) / 2 + v_i) + 1)))"
if 'int' in modes:
    for a in args:
        if a.endswith('.c') and os.path.exists(a):
            s = open(a).read()
            if OLD in s:
                open(a, 'w').write(s.replace(OLD, NEW))
                sys.stderr.write(f"wrap: {s.count(OLD)} rewritten in {a}\n")
if 'nsr' in modes: args += ['-mllvm', '-enable-strict-reductions=false']
if 'novec' in modes: args += ['-fno-vectorize', '-fno-slp-vectorize']
os.execvp(cc, [cc] + args)
