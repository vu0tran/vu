#!/bin/sh
set -eu
cd "$(dirname "$0")/../.."
[ -x ./vuc ] || sh bootstrap.sh
d=x64/direct
w=$(mktemp -d)
trap 'rm -rf "$w"' EXIT
./vuc run ../tools/gen_runtime.vu
sed -e 's/^fn main(fs: Fs, os: Os):/fn original_driver(fs: Fs, os: Os):/' -e 's/^  g.ety_on = .*/  g.ety_on = true/' -e 's/^  g.pc_off = .*/  g.pc_off = true/' c5_build.vu >"$w/driver.0"
# (a split's pieces kept as places in its text, spl_inline, need built-ins that emit.vu has other ways for)
sed -i.bak '/^ *spl_inline(&g/d' "$w/driver.0"
# The rewrite of lists of plain structs into a list per field (c4b_soa.vu) gives a second program: it
# and its types are what's kept. (The rewrite takes the first one's types: a copy stays.)
awk '/^    swap\(&ety, &g.ety\)$/ && !n++ {print; print "    for key, v in ety: g.ety[key] = v + \"\""; next}
     /^      g2.file_caps = / {print; print "      g2.ety_on = true"; print "      g2.pc_off = true"; 
       n2 = split("c_off lean nl_on scan_on fj_on pf_on par_omp ce_on cse_on", same, " ")
       for (i = 1; i <= n2; i++) print "      g2." same[i] " = g." same[i]
       next}
     /^      swap\(&g, &g2\)$/ {print; print "      swap(&items, &items2)"; print "      g.split = true"; next} {print}' "$w/driver.0" >"$w/driver"
# What the checker finds out of a call and a value, kept by node for front.vu: the function a call means
# (g.to; "@NAME" is one of an interface's, on a value of the interface's type), and an expression that's
# turned into another type where it stands (g.turn, "FROM>TO"): a struct into an interface's value, a
# number into an optional. g.own_f: whether x.f(y) means a function of the program's own (true) or what x has
# built in. g.chain: for x?.f, the node of f on what x holds, and its type (g.ety).
awk '/^fn ety_put\(/{print;print "  g.ety[e.id] = t + \"\"";skip=1;next} /^fn place\(/{skip=0} skip{next}
     /^  let p = place_at\(&g, e\)$/{print; print "  if e.k == \"name\" and p.ok and p.root >= 0: g.named[p.root] = e.id"; d++; next}
     /^fn coerce\(/{print "fn turned(var g: G, e: Node, t: Str, want: Str):"; print "  if want == \"\" or t == want or t == \"~nil\": g.turn.remove(e.id)"; print "  else: g.turn[e.id] = t + \">\" + want"; print ""}
     /^  return lambda_code\(&g, e, expect, \[\], false, false\)$/{print "  let made = lambda_code(&g, e, expect, [], false, false)"; print "  g.ety[e.id] = made.ty + \"\""; print "  return made"; a++; next}
     /^    name = instantiate_fn\(&g, name, targs, e\.line\)$/{print; print "    g.to[e.id] = name + \"\""; a++; next}
     /^fn method_call\(var g: G, e: Node\) -> Node\?:$/{print "fn method_call(var g: G, e: Node) -> Node?:"; print "  let made = method_call_of(&g, e)"
       print "  if e.k == \"call\" and e.kids[0].k == \"field\" and (made != nil or e.id not in g.own_f): g.own_f[e.id] = made != nil"
       print "  return made"; print ""; print "fn method_call_of(var g: G, e: Node) -> Node?:"; a++; next}
     /^  return coerce\(g, code, r\.ty, expect, e\.line\)$/{print "  turned(&g, e, r.ty, expect)"; a++}
     /^  # through the interface value.s table$/{print "  g.to[e.id] = \"@\" + n"; b++}
     /^    rt = oc_result\(g, ft\)$/{print "    g.chain[e.id] = fx.id"; print "    g.ety[fx.id] = ft + \"\""; c++}
     /^    rt = oc_result\(g, cr\.ty\)$/{print "    g.chain[e.id] = c.id"; print "    g.ety[c.id] = cr.ty + \"\""; c++}
     {print} END{if(a!=4||b!=1||c!=2||d!=1) exit 1}' c3_expr.vu >"$w/expr"
awk '/^fn call_user_or_spawn\(/{print; print "  g.to[e.id] = name + \"\""; a++; next}
     /^            c = box_iface\(g, mc, r\.ty, pt\)$/{print "            turned(&g, a, r.ty, pt)"; b++}
     /^          let co = coerce\(g, r\.code, r\.ty, pt, a\.line\)$/{print "          turned(&g, a, r.ty, pt)"; b++}
     /^      if tkind\(g, pt\) == "iface" and r\.ty != pt and implements\(g, r\.ty, pt\):$/{print "      if r.ty != pt: turned(&g, a, r.ty, pt)"; c++}
     {print} END{if(a!=1||b!=3||c!=1) exit 1}' c3b_calls.vu >"$w/calls"
awk '/^  return coerce\(g, rv \+ "\.val", inner_of\(cr\.ty\), expect, e\.line\)$/{print "  turned(&g, e, inner_of(cr.ty), expect)"; a++}
     /^    else: lc = coerce\(g, lc\.code, lc\.ty, ty, n\.line\)$/{print "    else:"; print "      turned(&g, e, lc.ty, ty)"; print "      lc = coerce(g, lc.code, lc.ty, ty, n.line)"; a++; next}
     /^    c = coerce\(g, code, r\.ty, ty, e\.line\)$/{print "    turned(&g, e, r.ty, ty)"; a++}
     /^  let c = g_lambda\(&g, lam, ""\)$/{print; print "  g.ety[lam.id] = c.ty + \"\""; a++; next}
     /^  lt.ty = t$/{print; print "  g.ety[e.id] = t + \"\""; a++; next}
     {print} END{if(a!=5) exit 1}' c4_stmt.vu >"$w/stmt"
# What a loop's own test proves of its index (lt_facts), kept by node for front.vu. Its proofs of ranges
# (rprove) aren't used: nearly all need a test before the loop, and the ones that don't took out none of
# the 385 overflow checks in dev.py's 33 programs.
awk '/^type G:$/{print; print "  fits: {Int: Int} = {}"; print "  split: Bool = false"; print "  to: {Int: Str} = {}"; print "  own_f: {Int: Bool} = {}"; print "  turn: {Int: Str} = {}"; print "  chain: {Int: Int} = {}"; print "  once_at: {Int: Int} = {}"; print "  once_in: {Int: Str} = {}"; print "  named: {Int: Int} = {}"; print "  gone: {Int: Bool} = {}"; n++; next}
     /^  return "VU_MV\(" \+ g\.vars\[v\]\.cname \+ "\)"$/{print "  if v in g.named: g.gone[g.named[v]] = true"; m++} {print} END{if(n!=1||m!=1) exit 1}' c2_types.vu >"$w/types"
# (pure calls a loop repeats, found where the LLVM path looks for them: once_calls in front.vu)
awk '/ph = ph_enter\(&g, n, &decls\)$/{print "    if not n.is_par and not g.par_on: once_calls(&g, n)"; n++} {print} END{if(n!=1) exit 1}' "$w/stmt" >"$w/stmt.1"
awk '/^    vf_prepare\(&g, items\)$/{c++} {print} /^  var consts = gen_consts\(&g, items\)$/{print "  if g.lean: ph_prepare(&g, items)"; c++}
     END{if(c!=2) exit 1}' "$w/driver" >"$w/driver.1"
awk '/^  var sig = ""$/{print "  let lt = lt_facts(g, node.kids[1], params)"; print "  for id, x in lt: g.fits[id] = x"; print; a++; next}
     /^    for id, x in w.plain_idx: g.plain_idx\[id\] = x \+ ""$/{print; print "    for id, x in w.fits: g.fits[id] = x"; print "    for id, x in w.to: g.to[id] = x + \"\""; print "    for id, x in w.own_f: g.own_f[id] = x"; print "    for id, x in w.turn: g.turn[id] = x + \"\""; print "    for id, x in w.chain: g.chain[id] = x"; print "    for id, x in w.gone: g.gone[id] = x"; print "    for id, x in w.once_at: g.once_at[id] = x"; print "    for id, x in w.once_in: g.once_in[id] = x + \"\""; b++; next}
     {print} END{if(a!=1||b!=1) exit 1}' "$w/driver.1" >"$w/driver.2"
cat c1_front.vu "$w/types" "$w/expr" "$w/calls" "$w/stmt.1" c4[a-z]*.vu "$w/driver.2" c6_pkg.vu c7_fmt.vu c8_report.vu runtime_gen.vu "$d/front.vu" >"$w/front.vu"
# (the three side by side: each is one long run of the C compiler)
VU_PARMAP_OFF=pm,pr,pf,pp ./vuc build "$w/front.vu" -o "$d/front" & front=$!
./vuc build "$d/emit.vu" -o "$d/emit" & emit=$!
./vuc build "$d/arm64.vu" -o "$d/arm64" & arm64=$!
bad=0
for p in $front $emit $arm64; do wait "$p" || bad=1; done
[ $bad = 0 ] || exit 1
"$d/emit" --version
