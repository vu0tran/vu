#!/bin/bash
# Edge cases against rg on a small git repository built in a temporary folder: nested .gitignore
# and .ignore files, negation, anchored and folder-only rules, hidden files, binary files, CRLF, a
# byte-order mark, context, globs, and patterns that exercise the literal prefilters.
#   grep/tests/fixture.sh VUGREP [RG]
V=$(cd "$(dirname "$1")" && pwd)/$(basename "$1"); RG=${2:-rg}
rgc() { if [ -n "$RG_ARGV0" ]; then (exec -a rg "$RG" "$@"); else "$RG" "$@"; fi; }
T=$(mktemp -d); trap 'rm -rf "$T"' EXIT
cd "$T" && git init -q . && mkdir -p a/b/c build sub/dist .hid d2/x
printf 'build/\n*.log\n!keep.log\n/top.txt\nsub/**/*.tmp\n!.hf2\n' > .gitignore
printf '*.skip\n!a/b/c/x.skip\n' > a/.gitignore
printf 'c/\n' > a/b/.ignore
for f in a/x.txt a/b/y.txt a/b/c/z.txt build/o.txt keep.log other.log top.txt a/top.txt sub/q.tmp sub/r/s.tmp .hid/h.txt .hf a/w.skip a/b/c/x.skip d2/x/y.txt sub/dist/z.txt .hf2 .hid/x.json .y.json; do
  mkdir -p "$(dirname $f)"; printf 'alpha line one\nbeta two\nfoo bar\ngamma foo foo\n\nlast foo' > $f
done
printf 'foo\0bin\n' > bin.dat; printf 'foo\r\nbar foo\r\n' > crlf.txt; printf '\xef\xbb\xbffoo first\n' > bom.txt
seq 1 30 | sed 's/^/n/' > ctx.txt; printf 'x\n' >> ctx.txt; echo "foo 5 foo" >> ctx.txt
printf 'Error: E1\nerror\nERROR\nfoo.len\nfoo_len len(x)\nabcd abd ad\nself.x = selfish\n' > words.txt
pass=0; fail=0
cmp() {
  a=$(rgc --color never --no-heading "$@" 2>/dev/null </dev/null | LC_ALL=C sort); b=$("$V" --color never --no-heading "$@" 2>/dev/null </dev/null | LC_ALL=C sort)
  ea=$(rgc "$@" >/dev/null 2>&1 </dev/null; echo $?); eb=$("$V" "$@" >/dev/null 2>&1 </dev/null; echo $?)
  if [ "$a" == "$b" ] && [ "$ea" == "$eb" ]; then pass=$((pass+1)); else fail=$((fail+1)); echo "DIFF: $* (exit $ea vs $eb)"; diff <(echo "$a") <(echo "$b") | head -6; fi
}
cmp -n foo; cmp -n foo a; cmp -n foo a/b; cmp foo sub; cmp -n --hidden foo; cmp --no-ignore -l foo
cmp -n -C2 'n1[05]' ctx.txt; cmp -n -A3 'n2[89]' ctx.txt; cmp -n -B2 '^n[12]$' ctx.txt; cmp -n -C1 foo; cmp -c foo
cmp -l -g '*.txt' foo; cmp -l -g '!a/**' foo; cmp -l -g 'a/b/*' foo; cmp -n '' ctx.txt; cmp -n '$' crlf.txt
cmp -n 'foo$' crlf.txt; cmp -n first bom.txt; cmp -n -w foo; cmp -i FOO -n; cmp -n 'oo b'; cmp -n -F 'a.'
cmp -n '^$'; cmp -n 'foo\s*$'; cmp -n foo bin.dat; cmp -c foo bin.dat; cmp -n nothing_here; cmp -n foo missing.txt
for p in 'error' 'Error' 'ERROR' 'len' '\.len' 'self' 'ab?c?d' 'a(bc)?d' 'abc|abd' 'x{0,2}len' 'fo+\.len' '(?i)error' 'E[0-9]' 'sel(f)ish' 'len\(' '[a-z]+_len'; do
  cmp -n "$p" words.txt; cmp -n -i "$p" words.txt; cmp -n -w "$p" words.txt; cmp -n -w -i "$p" words.txt
done
cmp -l foo; cmp -l -t json foo; cmp -l -t txt foo; cmp -l -g '*.json' foo; cmp -l -g '.hid/*' foo
cmp -n -F -i 'FOO.LEN' words.txt; cmp -n -F 'len(' words.txt; cmp -n -F -w 'len' words.txt
echo "passed $pass, failed $fail"
