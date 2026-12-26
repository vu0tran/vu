#!/bin/sh
set -eu
cd "$(dirname "$0")/../.."
[ -x ./vuc ] || sh bootstrap.sh
d=x64/direct
w=$(mktemp -d)
trap 'rm -rf "$w"' EXIT
./vuc run ../tools/gen_runtime.vu
sed -e 's/^fn main(fs: Fs, os: Os):/fn original_driver(fs: Fs, os: Os):/' -e 's/^  g.ety_on = .*/  g.ety_on = true/' -e 's/^  g.pc_off = .*/  g.pc_off = true/' c5_build.vu >"$w/driver"
awk '/^fn ety_put\(/{print;print "  g.ety[e.id] = t + \"\"";skip=1;next} /^fn place\(/{skip=0} !skip{print}' c3_expr.vu >"$w/expr"
cat c1_front.vu c2_types.vu "$w/expr" c3b_calls.vu c4*.vu "$w/driver" c6_pkg.vu c7_fmt.vu c8_report.vu runtime_gen.vu "$d/front.vu" >"$w/front.vu"
VU_PARMAP_OFF=pm,pr,pf,pp ./vuc build "$w/front.vu" -o "$d/front"
./vuc build "$d/emit.vu" -o "$d/emit"
"$d/emit" --version
./vuc build "$d/arm64.vu" -o "$d/arm64"
