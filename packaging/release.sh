#!/bin/sh
# Packs a release for one platform, from the checked-out source:
#   packaging/release.sh VERSION PLATFORM MARCH       e.g. packaging/release.sh v0.3.0 linux-x64 x86-64-v2
# makes vu-VERSION-PLATFORM.tar.gz (vu, compiler/vuc, std/, README.md, llms.txt), the MCP servers'
# archives mcp-NAME-VERSION-PLATFORM.tar.gz, and sums-PLATFORM.txt with their SHA-256 sums.
#
# The compiler is compiled from compiler/vuc_seed.c (the C vuc made of itself, so it is exactly the
# tagged compiler) for a CPU every machine of the platform has (MARCH, empty for the compiler's
# default), not for the machine building it. The release workflow runs this for Linux in an Ubuntu
# 22.04 container, so the binary needs only glibc 2.34 or later.
set -eu
v="${1#v}"; platform="$2"; march="${3:-}"
cc="${CC:-cc}"
flags="-std=gnu11 -fwrapv -fno-math-errno -fno-trapping-math -ffp-contract=off -w -O3"
[ -n "$march" ] && flags="$flags -march=$march"
# shellcheck disable=SC2086
$cc $flags compiler/vuc_seed.c -o compiler/vuc -lm

# the compiler works: it checks, builds and runs a program with the standard library
export VU_STD="$PWD/std"
compiler/vuc version
# a tag's release: the compiler must say it is that version (the version in compiler/c5_build.vu)
if [ -n "${VU_CHECK_VERSION:-}" ] && [ "$(compiler/vuc version)" != "vu $v" ]; then
  echo "release: the tag is v$v but the compiler says '$(compiler/vuc version)'"; exit 1
fi
t=$(mktemp -d)
# (http: a module every release has; json was built in before 0.3)
printf 'import http\n\nfn main():\n  let r = http.Response(200, [], "ok")\n  print(r.body)\n' > "$t/hello.vu"
[ "$(compiler/vuc run "$t/hello.vu")" = ok ] || { echo "release: the compiler can't run a program"; exit 1; }
# Profile-guided (vu build --pgo, where the tagged compiler has it): the compiler builds itself again,
# trained on checking three of the repository's big programs; checking runs 16-19% fewer instructions
# (CHANGELOG.md, "vu build --pgo"). Its C must be the seed's, so it's the same compiler.
if [ -n "$march" ] && [ -f compiler/vuc.vu ] && grep -q -- '--pgo' compiler/rt/help.txt; then
  r="$PWD"
  # (VU_PGO_CC: the C compiler for it; the release workflow names clang on Linux, where it made the
  # profile-guided compiler 23% faster than gcc's did, against 10.5% (bench/cflags.py, ARM64))
  # (VU_MEMO and VU_PARMAP_OFF as in compiler/build.sh, or its C can't be the seed's)
  pgo() { (cd compiler && CC="$1" VU_MARCH="$march" VU_MEMO=off VU_PARMAP_OFF=pm,pr,pf,pp ./vuc build vuc.vu -o "$t/vuc" --emit-c "$t/vuc.c" \
    --pgo "check $r/ts/vlint.vu" --pgo "check $r/knip/vknip.vu" --pgo "check $r/golint/main.vu"); }
  pgo "${VU_PGO_CC:-$cc}" || { [ "${VU_PGO_CC:-$cc}" != "$cc" ] && echo "release: no profile-guided build with $VU_PGO_CC; with $cc" && pgo "$cc"; } \
    || { echo "release: the profile-guided build failed"; exit 1; }
  compiler/seed.sh check "$t/vuc.c" compiler || { echo "release: compiler/vuc.vu doesn't make the seed's C"; exit 1; }
  [ "$("$t/vuc" run "$t/hello.vu")" = ok ] || { echo "release: the profile-guided compiler can't run a program"; exit 1; }
  mv "$t/vuc" compiler/vuc
fi
rm -rf "$t"

d="vu-$v-$platform"
rm -rf "$d"; mkdir -p "$d/compiler"
cp compiler/vuc "$d/compiler/"
cp -r std "$d/std"
for f in README.md llms.txt; do [ -f "$f" ] && cp "$f" "$d/"; done
for f in LICENSE NOTICE; do [ -f "$f" ] && cp "$f" "$d/"; done
cat > "$d/vu" <<'SH'
#!/bin/sh
# The Vu compiler. https://vulang.org
here="$(cd "$(dirname "$0")" && pwd)"
exec "$here/compiler/vuc" "$@"
SH
chmod +x "$d/vu"
tar czf "$d.tar.gz" "$d"
files="$d.tar.gz"

# the MCP servers, built by this compiler for the same CPU
for s in filesystem time fetch vu sqlite git; do
  [ -f "mcp/$s/main.vu" ] || continue
  m="mcp-$s-$v-$platform"
  rm -rf "$m"; mkdir "$m"
  VU_MARCH="$march" compiler/vuc build "mcp/$s/main.vu" -o "$m/mcp-$s"
  cp "mcp/$s/README.md" "$m/" 2>/dev/null || true
  tar czf "$m.tar.gz" "$m"
  files="$files $m.tar.gz"
done

# shellcheck disable=SC2086
if command -v sha256sum >/dev/null; then sha256sum $files; else shasum -a 256 $files; fi > "sums-$platform.txt"
cat "sums-$platform.txt"
