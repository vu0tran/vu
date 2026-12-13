#!/bin/bash
# Compares vugrep with rg (sorted output, and the exit code) on folders of this repository.
#   grep/tests/compare.sh VUGREP [RG]
# RG defaults to `rg` on PATH. Run from the repository's root.
V=${1:?vugrep binary}
RG=${2:-rg}
rgc() { if [ -n "$RG_ARGV0" ]; then (exec -a rg "$RG" "$@"); else "$RG" "$@"; fi; }
pass=0; fail=0
check() {
  local a b ea eb
  a=$(rgc --no-heading --color never "$@" 2>/dev/null </dev/null | LC_ALL=C sort); ea=${PIPESTATUS[0]}
  b=$("$V" --no-heading --color never "$@" 2>/dev/null </dev/null | LC_ALL=C sort); eb=${PIPESTATUS[0]}
  ea=$(rgc --no-heading --color never "$@" >/dev/null 2>&1 </dev/null; echo $?)
  eb=$("$V" --no-heading --color never "$@" >/dev/null 2>&1 </dev/null; echo $?)
  if [ "$a" == "$b" ] && [ "$ea" == "$eb" ]; then pass=$((pass+1))
  else
    fail=$((fail+1))
    echo "DIFF: $* (exit rg $ea, vugrep $eb; lines rg $(printf '%s' "$a" | grep -c ''), vugrep $(printf '%s' "$b" | grep -c ''))"
    diff <(printf '%s\n' "$a") <(printf '%s\n' "$b") | head -${DIFFLINES:-6}
  fi
}
for d in compiler ts golint knip std jq tests/targeted .; do
  for p in fn_call 'struct' 'TODO' 'vu_str_from' 'xyzzy_none'; do check -n "$p" "$d"; done
  check -n 'fn [a-z_]+\(' "$d"
  check -n '[0-9]{4,}' "$d"
  check -n '^import ' "$d"
  check -n ';$' "$d"
  check -i -n 'error' "$d"
  check -w -n 'len' "$d"
  check -F -n 'a.b' "$d"
  check -c 'return' "$d"
  check -l 'panic' "$d"
  check -n -C 2 'xyzzy|deadlock' "$d"
  check -n -A 1 -B 3 'unreachable' "$d"
  check -t c -n 'malloc' "$d"
  check -g '*.md' -n 'Vu' "$d"
  check -g '!*.vu' -n 'match' "$d"
  check -i -w -n 'self' "$d"
  check -n '\bnil\b' "$d"
  check -n -e fn_call -e '^import' "$d"
  check -l -g '*.{c,h}' malloc "$d"
  check -l -g 'compiler/*.vu' -g '!*seed*' fn_call "$d"
  check -c -i -F 'A.B' "$d"
  check -n '[A-Z][a-z]+Error' "$d"
  check -c -v 'e' "$d"
  check -n -v -C1 '[a-z]' "$d"
  check -n -o 'fn_[a-z]+' "$d"
  check -o -i -w 'nil|self' "$d"
  check -q fn_call "$d"
  check -n -m 2 -A 1 'return' "$d"
  check -c -m 3 -i 'error' "$d"
  check -l -a 'ELF' "$d"
  check -l -t json -t yaml 'name' "$d"
  check -n -i 'deadlock|panic|FN_CALL' "$d"
  check -c -w 'len|nil' "$d"
  check -c -o '[a-z]+_[a-z]+' "$d"
  check -n -e 'struct' -e 'enum' -e 'a.b' "$d"
  check -q xyzzy_none "$d"
done
echo "passed $pass, failed $fail"
