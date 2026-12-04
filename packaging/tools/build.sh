#!/bin/sh
# Builds and packs one of the drop-in tools for one platform, from the checked-out source:
#   packaging/tools/build.sh TOOL VERSION PLATFORM [MARCH]
#     TOOL      vlint (oxlint), vgolint (golangci-lint), vsc (ShellCheck), vjq (jq) or vknip (knip)
#     VERSION   0.1.0 (a leading v or TOOL-v is dropped)
#     PLATFORM  linux-x64, linux-arm64, darwin-x64 or darwin-arm64
#     MARCH     the CPU to build for (default: x86-64-v2 for x64, armv8-a for arm64), never native
# into dist/ (each archive holds one folder, named as the archive, or for vsc vsc-vVERSION as in
# ShellCheck's archives, with the binary, LICENSE, NOTICE and README.md; the original's name is a
# symbolic link to the binary):
#   vlint:    vlint-VERSION-PLATFORM.tar.gz               vlint, vtsc -> vlint
#   vgolint:  vgolint-VERSION-GOOS-GOARCH.tar.gz          vgolint (golangci-lint's names: linux-amd64, darwin-arm64, ...)
#   vsc:      vsc-vVERSION.OS.ARCH.tar.xz                 vsc, shellcheck -> vsc (ShellCheck's names:
#             linux.x86_64, linux.aarch64, darwin.x86_64, darwin.aarch64)
#   vjq:      vjq-VERSION-OS-ARCH.tar.gz                  vjq, jq -> vjq (jq's names: linux-amd64, linux-arm64,
#             macos-amd64, macos-arm64), and the bare binary as jq-OS-ARCH (jq's release asset names)
#   vknip:    vknip-VERSION-PLATFORM.tar.gz               vknip, knip -> vknip
#   sums-TOOL-PLATFORM.txt                                the SHA-256 sums of what was made
#
# Linux binaries are linked statically (no glibc version floor: they run on any Linux with kernel
# 3.2 or later, musl distributions such as Alpine included). macOS binaries link only libSystem and
# run on macOS 12 or later (MACOSX_DEPLOYMENT_TARGET). Both are stripped.
# The compiler is built from compiler/vuc_seed.c first if compiler/vuc isn't there (./vu does that).
# CC picks the C compiler (as for vu build); a cross compiler works for Linux (CC=aarch64-linux-gnu-gcc,
# with STRIP=aarch64-linux-gnu-strip).
set -eu
tool="$1"; v="$2"; platform="$3"; march="${4:-}"
v="${v#"$tool"-}"; v="${v#v}"
case "$platform" in
  linux-x64) goname=linux-amd64; scname=linux.x86_64; jqname=linux-amd64; os=linux ;;
  linux-arm64) goname=linux-arm64; scname=linux.aarch64; jqname=linux-arm64; os=linux ;;
  darwin-x64) goname=darwin-amd64; scname=darwin.x86_64; jqname=macos-amd64; os=darwin ;;
  darwin-arm64) goname=darwin-arm64; scname=darwin.aarch64; jqname=macos-arm64; os=darwin ;;
  *) echo "build.sh: unknown platform $platform (linux-x64, linux-arm64, darwin-x64, darwin-arm64)" >&2; exit 2 ;;
esac
if [ -z "$march" ]; then
  case "$platform" in *-x64) march=x86-64-v2 ;; *) march=armv8-a ;; esac
fi
[ "$march" = native ] && { echo "build.sh: -march=native makes a binary for this machine only" >&2; exit 2; }

root="$(cd "$(dirname "$0")/../.." && pwd)"
cd "$root"
./vu version >/dev/null
mkdir -p dist
out="$root/dist/.build-$tool-$platform"
rm -rf "$out"; mkdir -p "$out"

static=""
if [ "$os" = linux ]; then static="--static"; else export MACOSX_DEPLOYMENT_TARGET="${MACOSX_DEPLOYMENT_TARGET:-12.0}"; fi
export VU_MARCH="$march"
alias=""; ext=tar.gz; bare=""; folder=""
case "$tool" in
  vlint)
    # The React compiler crate is unpublished. Its upstream lockfile also
    # covers the parser used by the static-library example.
    rev=0db127cc16d28b97d84bac4ebeb302caf1a78c7e
    digest=b01cee2797c2c3fc734dfc70ae6190f06aebc9fe88fd7c486074c7a91a86ee5b
    curl --retry 3 --connect-timeout 20 --max-time 300 -fsSL "https://codeload.github.com/oxc-project/oxc/tar.gz/$rev" -o "$out/react.tgz"
    (cd "$out" && echo "$digest  react.tgz" | shasum -a 256 -c -)
    mkdir "$out/oxc"
    tar xf "$out/react.tgz" --strip-components=1 -C "$out/oxc"
    crate="$out/oxc/crates/oxc_react_compiler"
    python3 packaging/tools/react-library.py "$out/oxc"
    (cd "$out/oxc" && unset MACOSX_DEPLOYMENT_TARGET && cargo build --locked --release --target-dir "$out/rust" -p oxc_react_compiler --example vu_react)
    export VU_REACT_LIB="$out/rust/release/examples/libvu_react.a"
    export VU_REACT_CC="${CC:-cc}"
    export CC="$root/packaging/tools/react-cc"
    # one C file, profile-guided: trained on linting ts/vtests (1,449 files), it runs 11% fewer
    # instructions on ts/probes (CHANGELOG.md, "vu build --pgo")
    if [ "${VU_SPLIT:-}" = always ]; then
      (cd ts && ../vu build $static --release vlint.vu -o "$out/vlint")
    else
      (cd ts && ../vu build $static vlint.vu -o "$out/vlint" --pgo vtests)
    fi
    alias=vtsc; name="vlint-$v-$platform"; readme=packaging/npm/vlint/README.md ;;
  vgolint)
    # Strict checks need a module root. The tools directory has several independent modules.
    (cd golint/tools/astdump && ../../../vu build $static ../../main.vu -o "$out/vgolint" --pgo "run --no-cache ./...")
    name="vgolint-$v-$goname"; readme=golint/README.md ;;
  vsc)
    # Apple clang 17 crashes (a segfault in the compiler itself) on vsc's one big C file, on both
    # macOS runners; Linux's clang 18 and gcc build it. On macOS, without CC set, vsc is built with
    # Homebrew's gcc when the runner has one.
    if [ "$os" = darwin ] && [ -z "${CC:-}" ]; then
      for g in gcc-15 gcc-14 gcc-13; do command -v "$g" >/dev/null 2>&1 && { export CC="$g"; break; }; done
      echo "build.sh: vsc on macOS with CC=${CC:-cc}"
    fi
    # profile-guided, trained on checking tests/*.sh: the repository's other scripts then take 12.5%
    # fewer instructions (CHANGELOG.md, "vu build --pgo")
    ./vu build $static shellcheck/vsc.vu -o "$out/vsc" --pgo "$root/tests/*.sh"
    name="vsc-v$v.$scname"; folder="vsc-v$v"; readme=shellcheck/README.md; alias=shellcheck; ext=tar.xz ;;
  vjq)
    # profile-guided, trained on jq's own jq.test: man.test then runs 26% fewer instructions, `.` on
    # 22 MB of JSON 20% (CHANGELOG.md, "vu build --pgo")
    (cd jq && ../vu build $static vjq.vu -o "$out/vjq" --pgo "-L tests/modules --run-tests tests/jq.test")
    name="vjq-$v-$jqname"; readme=jq/README.md; alias=jq; bare="jq-$jqname" ;;
  vknip)
    # profile-guided, trained on a generated 20-package monorepo (knip/test/genmono.py): on a
    # 60-package one it then runs 7.7% fewer instructions (CHANGELOG.md, "vu build --pgo")
    python3 knip/test/genmono.py "$out/train" 20 50 0
    ./vu build $static knip/vknip.vu -o "$out/vknip" --pgo "--directory $out/train"
    rm -rf "$out/train"
    name="vknip-$v-$platform"; readme=knip/README.md; alias=knip ;;
  *) echo "build.sh: unknown tool $tool (vlint, vgolint, vsc, vjq, vknip)" >&2; exit 2 ;;
esac
bin="$tool"
"${STRIP:-strip}" "$out/$bin"

# what it needs where it runs
if [ "$os" = linux ]; then
  if command -v file >/dev/null; then file "$out/$bin"; fi
  if ldd "$out/$bin" 2>&1 | grep -q '=>'; then echo "build.sh: $bin isn't static:" >&2; ldd "$out/$bin" >&2; exit 1; fi
else
  otool -L "$out/$bin"
  if otool -L "$out/$bin" | tail -n +2 | grep -v '/usr/lib/libSystem\|/usr/lib/libc++' | grep -q .; then
    echo "build.sh: $bin links more than the system's libraries" >&2; exit 1
  fi
fi

[ -n "$folder" ] || folder="$name"
d="$out/$folder"
mkdir -p "$d"
cp "$out/$bin" "$d/"
[ -n "$alias" ] && ln -s "$bin" "$d/$alias"
cp LICENSE "$d/"
if [ "$tool" = vlint ]; then
  cat "$out/oxc/LICENSE" "$crate/LICENSE" "$out/oxc/THIRD-PARTY-LICENSE" >> "$d/LICENSE"
fi
[ -f NOTICE ] && cp NOTICE "$d/"
cp "$readme" "$d/README.md"
case "$ext" in
  tar.gz) (cd "$out" && tar czf "$root/dist/$name.$ext" "$folder") ;;
  tar.xz)
    # (xz where it's installed; else tar's own: macOS's bsdtar has liblzma built in)
    if command -v xz >/dev/null; then (cd "$out" && tar cf - "$folder" | xz -9 > "$root/dist/$name.$ext")
    else (cd "$out" && tar cJf "$root/dist/$name.$ext" "$folder"); fi ;;
esac
files="$name.$ext"
if [ -n "$bare" ]; then
  cp "$out/$bin" "$root/dist/$bare"
  files="$files $bare"
fi
cd dist
# shellcheck disable=SC2086
if command -v sha256sum >/dev/null; then sha256sum $files; else shasum -a 256 $files; fi > "sums-$tool-$platform.txt"
cat "sums-$tool-$platform.txt"
rm -rf "$out"
