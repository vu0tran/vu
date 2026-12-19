#!/bin/bash
# Combine several feature branches into one integration branch with one compiler rebuild,
# so a batch of changes costs one CI run instead of one per branch.
#
#   tools/combine.sh [--no-build] [--prs 12,14] NEW_BRANCH BRANCH...
#
# 1. fetches origin and makes a worktree ../vu-NEW_BRANCH on a new branch off origin/main;
# 2. merges each origin/BRANCH in order: CHANGELOG.md conflicts keep both sides, the generated
#    files (vuc_seed.c, vuc.vu, runtime_gen.vu) take ours (the rebuild remakes them), and any
#    other conflict stops the script with the merge left in place for you to finish by hand;
# 3. renumbers new targeted tests whose number clashes with another test (above the highest
#    number in tests/targeted, keeping the name), updating mentions in CHANGELOG.md;
# 4. runs compiler/build.sh (skipped with --no-build) and commits the new seed;
# 5. prints the tests/run_quick.sh pattern for the new tests and the gh pr create command.
# It never rebases, force-pushes, pushes or stashes.
set -u
build=1; prs=""
while [ $# -gt 0 ]; do
  case $1 in
    --no-build) build=0; shift ;;
    --prs) prs=${2:-}; shift 2 ;;
    --prs=*) prs=${1#--prs=}; shift ;;
    -h|--help) sed -n '2,15p' "$0"; exit 0 ;;
    -*) echo "unknown option: $1" >&2; exit 2 ;;
    *) break ;;
  esac
done
[ $# -ge 2 ] || { echo "usage: tools/combine.sh [--no-build] [--prs 1,2] NEW_BRANCH BRANCH..." >&2; exit 2; }
new=$1; shift
trailer="Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"

repo=$(git -C "$(dirname "$0")" rev-parse --show-toplevel) || exit 1
wt="$(cd "$repo/.." && pwd)/vu-$new"
die() { echo "combine: $*" >&2; exit 1; }

git -C "$repo" fetch -q origin || die "git fetch origin failed"
for b in "$@"; do
  git -C "$repo" rev-parse -q --verify "origin/$b^{commit}" >/dev/null || die "no branch origin/$b"
done
[ -e "$wt" ] && die "$wt already exists"
git -C "$repo" worktree add -q -b "$new" "$wt" origin/main || die "could not make worktree $wt"
cd "$wt" || exit 1
echo "worktree: $wt (branch $new off origin/main)"

# targeted tests added by the batch, in merge order ("FILE<TAB>BRANCH")
added=""
for b in "$@"; do
  echo "== merging origin/$b"
  before=$(git rev-parse HEAD)
  if ! git merge -q --no-edit "origin/$b" >/dev/null 2>&1; then
    u=$(git diff --name-only --diff-filter=U)
    [ -n "$u" ] || die "merge of origin/$b failed without conflicts (see git status in $wt)"
    hand=""
    for f in $u; do
      case $f in
        CHANGELOG.md)
          python3 - <<'P' || hand="$hand $f"
import re
p = 'CHANGELOG.md'; s = open(p).read()
s = re.sub(r'^<<<<<<< [^\n]*\n(.*?)^=======\n(.*?)^>>>>>>> [^\n]*\n',
           lambda m: m.group(1) + m.group(2), s, flags=re.S | re.M)
assert '<<<<<<<' not in s and '>>>>>>>' not in s
open(p, 'w').write(s)
P
          git add CHANGELOG.md ;;
        compiler/vuc_seed.c|compiler/vuc_seed_tail.h|compiler/vuc.vu|compiler/runtime_gen.vu)
          git checkout --ours -- "$f" && git add "$f" ;;
        *) hand="$hand $f" ;;
      esac
    done
    if [ -n "$hand" ] || [ -n "$(git diff --name-only --diff-filter=U)" ]; then
      echo "CONFLICT merging origin/$b needs a hand in:$hand" >&2
      echo "The merge is left in progress in $wt: resolve, 'git commit', then merge the" >&2
      echo "remaining branches (or 'git merge --abort' to give up on $b)." >&2
      exit 1
    fi
    git commit -qm "Merge $b into $new

$trailer" || die "commit of merge $b failed"
  fi
  for f in $(git diff --name-only --diff-filter=A "$before" HEAD -- tests/targeted); do
    added="$added$f	$b
"
  done
done

# renumber clashing new tests: the first test holding a number (main's, else the earliest
# branch's) keeps it; later new ones move above the highest number in tests/targeted.
renames=$(python3 - "$added" <<'P'
import os, re, sys
added = [l.split('\t')[0] for l in sys.argv[1].splitlines() if l.strip()]
added = [f for f in added if os.path.exists(f)]
num = lambda f: re.match(r'(\d+)_', os.path.basename(f))
allf = [os.path.join('tests/targeted', n) for n in sorted(os.listdir('tests/targeted'))]
top = max([int(num(f).group(1)) for f in allf if num(f)] + [0])
owner = {}
for f in allf:                       # main's tests own their numbers first
    if num(f) and f not in added:
        owner.setdefault(int(num(f).group(1)), f)
nxt = top + 1
for f in added:                      # then the new ones, in merge order
    m = num(f)
    if not m: continue
    n = int(m.group(1))
    if n in owner and owner[n] != f:
        base = os.path.basename(f)[m.end():]
        print(f"{f}\ttests/targeted/{nxt}_{base}")
        owner[nxt] = f; nxt += 1
    else:
        owner[n] = f
P
) || die "renumbering failed"
if [ -n "$renames" ]; then
  echo "== renumbering clashing tests"
  while IFS=$'\t' read -r old newf; do
    echo "   $old -> $newf"
    git mv "$old" "$newf" || die "git mv $old failed"
    o=$(basename "$old" .vu); n=$(basename "$newf" .vu)
    python3 - "$o" "$n" <<'P'
import re, sys
o, n = sys.argv[1], sys.argv[2]
s = open('CHANGELOG.md').read()
t = re.sub(r'(?<![0-9A-Za-z_])' + re.escape(o) + r'(?![0-9A-Za-z_])', n, s)
if t != s: open('CHANGELOG.md', 'w').write(t)
P
    added=$(printf '%s' "$added" | sed "s#^$old	#$newf	#")
  done <<< "$renames"
  git add -A tests/targeted CHANGELOG.md
  git commit -qm "Renumber targeted tests that clashed in $new

$trailer" || die "renumber commit failed"
fi

# one rebuild for the whole batch
if [ $build -eq 1 ]; then
  echo "== compiler/build.sh"
  compiler/build.sh || die "compiler/build.sh failed in $wt (nothing committed for the build)"
  git add -u compiler
  if git diff --cached --quiet; then
    echo "   build changed nothing tracked"
  else
    git commit -qm "Rebuild the compiler seed for $new

$trailer" || die "seed commit failed"
  fi
else
  echo "== build skipped (--no-build): run compiler/build.sh and commit the seed before CI"
fi

# what to run next (not run here)
pats=$(printf '%s' "$added" | cut -f1 | grep '\.vu$' | while read -r f; do basename "$f" .vu; done | tr '\n' ' ')
echo
echo "Check the new tests:"
echo "  (cd $wt && tests/run_quick.sh ${pats:-<no new targeted tests>})"
body="Combines: $*"
IFS=',' read -ra nums <<< "$prs"
for p in ${nums[@]+"${nums[@]}"}; do   # (bash 3.2, as on macOS: an empty array is unbound under set -u)
  p=${p//[^0-9]/}; [ -n "$p" ] && body="$body
Closes #$p"
done
body="$body

🤖 Generated with [Claude Code](https://claude.com/claude-code)"
echo
echo "Then push and open the PR:"
echo "  git -C $wt push -u origin $new"
q() { local s=${1//\'/\'\\\'\'}; printf "'%s'" "$s"; }
echo "  gh pr create --head $(q "$new") --base main --title $(q "Combine: $*") --body $(q "$body")"
