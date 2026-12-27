#!/bin/sh
set -eu
cd "$(dirname "$0")/../.."
[ -x ./vuc ] || sh bootstrap.sh
d=x64/direct
w=$(mktemp -d)
trap 'rm -rf "$w"' EXIT
./vuc run ../tools/gen_runtime.vu
sed -e 's/^fn main(fs: Fs, os: Os):/fn original_driver(fs: Fs, os: Os):/' -e 's/^  g.ety_on = .*/  g.ety_on = true/' -e 's/^  g.pc_off = .*/  g.pc_off = true/' c5_build.vu >"$w/driver.0"
# The rewrite of lists of plain structs into a list per field (c4b_soa.vu) gives a second program: it
# and its types are what's kept. (The rewrite takes the first one's types: a copy stays.)
awk '/^    swap\(&ety, &g.ety\)$/ && !n++ {print; print "    for key, v in ety: g.ety[key] = v + \"\""; next}
     /^      g2.file_caps = / {print; print "      g2.ety_on = true"; print "      g2.pc_off = true"; 
       n2 = split("c_off lean nl_on scan_on fj_on pf_on par_omp ce_on cse_on", same, " ")
       for (i = 1; i <= n2; i++) print "      g2." same[i] " = g." same[i]
       next}
     /^      swap\(&g, &g2\)$/ {print; print "      swap(&items, &items2)"; print "      g.split = true"; next} {print}' "$w/driver.0" >"$w/driver"
awk '/^fn ety_put\(/{print;print "  g.ety[e.id] = t + \"\"";skip=1;next} /^fn place\(/{skip=0} !skip{print}' c3_expr.vu >"$w/expr"
# What a loop's own test proves of its index (lt_facts), kept by node for front.vu. Its proofs of ranges
# (rprove) aren't used: nearly all need a test before the loop, and the ones that don't took out none of
# the 385 overflow checks in dev.py's 33 programs.
awk '/^type G:$/{print; print "  fits: {Int: Int} = {}"; print "  split: Bool = false"; print "  once_at: {Int: Int} = {}"; print "  once_in: {Int: Str} = {}"; n++; next} {print} END{if(n!=1) exit 1}' c2_types.vu >"$w/types"
# (pure calls a loop repeats, found where the LLVM path looks for them: once_calls in front.vu)
awk '/ph = ph_enter\(&g, n, &decls\)$/{print "    if not n.is_par and not g.par_on: once_calls(&g, n)"; n++} {print} END{if(n!=1) exit 1}' c4_stmt.vu >"$w/stmt"
awk '/^    vf_prepare\(&g, items\)$/{c++} {print} /^  var consts = gen_consts\(&g, items\)$/{print "  if g.lean: ph_prepare(&g, items)"; c++}
     /^  var sig = ""$/{c+=0} END{if(c!=2) exit 1}' "$w/driver" >"$w/driver.1"
awk '/^  var sig = ""$/{print "  let lt = lt_facts(g, node.kids[1], params)"; print "  for id, x in lt: g.fits[id] = x"; print; a++; next}
     /^    for id, x in w.plain_idx: g.plain_idx\[id\] = x \+ ""$/{print; print "    for id, x in w.fits: g.fits[id] = x"; print "    for id, x in w.once_at: g.once_at[id] = x"; print "    for id, x in w.once_in: g.once_in[id] = x + \"\""; b++; next}
     {print} END{if(a!=1||b!=1) exit 1}' "$w/driver.1" >"$w/driver.2"
cat c1_front.vu "$w/types" "$w/expr" c3b_calls.vu "$w/stmt" c4[a-z]*.vu "$w/driver.2" c6_pkg.vu c7_fmt.vu c8_report.vu runtime_gen.vu "$d/front.vu" >"$w/front.vu"
VU_PARMAP_OFF=pm,pr,pf,pp ./vuc build "$w/front.vu" -o "$d/front"
./vuc build "$d/emit.vu" -o "$d/emit"
"$d/emit" --version
./vuc build "$d/arm64.vu" -o "$d/arm64"
