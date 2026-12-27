# Tests that needn't run again (sourced by run_split.sh and run_differential.sh, and through same_c_key.sh by run_targeted.sh): a program whose whole
# build gives the C compiler, byte for byte, what it gave it in a run that passed does what it did then.
# So with VU_SAME=1 (a pull request's gate) such a test counts as passed without the C compiler or the
# program being run; VU_SAME=record runs every test and only notes what passed (main's gate); unset,
# neither. The notes are empty files, $VU_CACHE/results/KEY; gate.sh gives every part of CI's gate the notes
# of all the parts of earlier runs (GATE_NOTES).
#
# KEY hashes what the C compiler is given in every build of the test (same_c/cc), the test's text and
# arguments, the suite's scripts, the C compilers' versions, the system (GATE_SYSTEM) and, unless
# VU_MARCH names one, this CPU. Programs with threads always run, as a race is a matter of time.
same_c_here=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
export same_c_here
if [ -n "${SAME_SUITE:-}" ] && [ -n "${SAME_ALL:-}" ]; then :   # (set by same_c_key.sh --env)
elif [ -n "${VU_SAME:-}" ] && [ -n "${VU_CACHE:-}" ]; then
  export SAME_STORE="$VU_CACHE/results"; mkdir -p "$SAME_STORE"
  SAME_ALL=$( (cat "$same_c_here/same_c.sh" "$same_c_here/same_c/cc" "${SAME_SUITE:-$0}"; gcc --version; clang --version; uname -m; echo "${GATE_SYSTEM:-$(cat "$VU_CACHE/system" 2>/dev/null || uname -a)} ${VU_MARCH:-$(grep -m1 -E 'model name|CPU part' /proc/cpuinfo; grep -m1 -E '^(flags|Features)' /proc/cpuinfo)}") 2>&1 | sha256sum | cut -c1-64)
  export SAME_ALL
else export SAME_STORE="" SAME_ALL=""; fi

# same_c_threads FILE: whether it runs on several threads
same_c_threads() { grep -q 'par for\|spawn \|unordered for' "$1" || [ "${1#*parmap}" != "$1" ] || [ "${1#*_fj_}" != "$1" ]; }

# same_c_key TEXT... < commands: the key of builds, one to a line, each a shell command that prints the
# program's output (the stand-in's, its hash); nothing when any of them printed anything else
same_c_key() {
  local d r all="" c
  d=$(mktemp -d)
  while IFS= read -r c; do
    r=$(export PATH="$same_c_here/same_c:$PATH" XDG_CACHE_HOME="$d/cache" VU="${VU_REAL:-$VU}" VU_RUN_CACHE=off SAME_DIR="$d"; unset VU_CACHE VU_RECORD
        timeout 60 bash -c "$c" 2>&1)
    case "$r" in "same_c "[0-9a-f]*) [ ${#r} = 71 ] || { all=""; break; }; all="$all $r";; *) all=""; break;; esac
  done
  rm -rf "$d"
  [ -z "$all" ] || printf '%s\n' "$SAME_ALL" "$all" "$@" | sha256sum | cut -c1-40
}
export -f same_c_key same_c_threads
