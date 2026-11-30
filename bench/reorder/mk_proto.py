"""Put proto.c (or the file given third) into vuc's C for rd.vu: before fn_total's definition, with
main calling ro_total instead. Usage: python3 mk_proto.py IN.c OUT.c [PROTO.c]"""
import sys
src = open(sys.argv[1]).read()
proto = open(sys.argv[3] if len(sys.argv) > 3 else 'proto.c').read()
anchor = '/* vu-part */\nVU_FN int64_t fn_total('
assert src.count(anchor) == 1
src = src.replace(anchor, proto + anchor)
call = 'int64_t _t56 = fn_total('
assert src.count(call) == 1, 'the call of total moved'
src = src.replace(call, 'int64_t _t56 = ro_total(')
open(sys.argv[2], 'w').write(src)
