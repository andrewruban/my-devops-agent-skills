#!/usr/bin/env bash
# Read-only: local git evidence for one Jira key in every repo under a root.
# Usage: bash git-evidence.sh <KEY> [root, default $TASK_STATUS_ROOT, else ~/work] [since, default 180.days]
# Prints, per repo that mentions the key: origin, hours since the last fetch, commits on the
# default branch (merge commits excluded), reverts on the default branch, and each matching branch as
# merged, merged then reverted, or not merged.
# A branch counts as merged when a merge commit on the default branch has the subject "Merge branch '<name>' into",
# which also covers squashed and rebased MRs. Never fetches: results are as fresh as the last fetch.
set -u
key=${1:?usage: git-evidence.sh <KEY> [root] [since]}
root=${2:-${TASK_STATUS_ROOT:-$HOME/work}}
since=${3:-180.days}
now=$(date +%s)

# Seconds since the epoch when a file last changed. GNU stat first: on BSD and macOS it prints nothing and
# fails, so the BSD form runs. The other order would not work: GNU stat reads -f as "file system", prints
# that report to stdout and only then fails.
mtime() { stat -c %Y "$1" 2>/dev/null || stat -f %m "$1" 2>/dev/null; }

# -type d skips worktrees and submodules, whose .git is a file.
find "$root" -maxdepth 6 -type d -name .git -prune 2>/dev/null | sed 's|/\.git$||' | sort | while read -r r; do
  all=$(git -C "$r" log --all --since="$since" -i --grep="$key" --format='%h' 2>/dev/null)
  br=$(git -C "$r" branch -a --format='%(refname:short)' 2>/dev/null | grep -i -- "$key")
  [ -z "$all$br" ] && continue

  def=$(git -C "$r" symbolic-ref --short refs/remotes/origin/HEAD 2>/dev/null || echo HEAD)
  if [ ! -f "$r/.git/FETCH_HEAD" ]; then
    age=never
  elif fetched=$(mtime "$r/.git/FETCH_HEAD") && [ -n "$fetched" ]; then
    age="$(( (now - fetched) / 3600 ))h ago"
  else
    age=unknown
  fi

  echo "== $r"
  echo "   origin: $(git -C "$r" remote get-url origin 2>/dev/null) | default: $def | last fetch: $age"
  on=$(git -C "$r" log "$def" --no-merges --since="$since" -i --grep="$key" --format='%h %ad %s' --date=short 2>/dev/null)
  echo "   on $def: $(printf '%s' "$on" | grep -c .) commit(s)"; printf '%s\n' "$on" | grep . | head -15 | sed 's/^/     /'
  rv=$(git -C "$r" log "$def" --no-merges --since="$since" -i --grep='^Revert' --grep="$key" --all-match --format='%h %ad %s' --date=short 2>/dev/null)
  [ -n "$rv" ] && { echo "   REVERTS on $def:"; printf '%s\n' "$rv" | sed 's/^/     /'; }

  merges=$(git -C "$r" log "$def" --merges --since="$since" --format='%h %ad %s' --date=short 2>/dev/null)
  merged=()
  if [ -n "$br" ]; then
    echo "   branches:"
    while read -r b; do
      name=${b#origin/}
      m=$(printf '%s\n' "$merges" | grep -F -m1 " Merge branch '$name' into" | cut -d' ' -f1,2)
      rb=$(printf '%s\n' "$rv" | grep -F -m1 "Revert \"Merge branch '$name' into" | cut -d' ' -f1,2)
      ahead=$(git -C "$r" rev-list --count "$def..$b" 2>/dev/null)
      if [ -n "$m" ]; then echo "     $b: merged ($m)${rb:+, REVERTED ($rb)}"; merged+=("$b")
      elif [ "$ahead" = 0 ]; then echo "     $b: nothing beyond $def"
      else echo "     $b: NOT merged, $ahead commit(s) ahead of $def"; fi
    done <<< "$(printf '%s\n' "$br" | head -10)"
  fi
  # Commits with the key on no merged branch and not on the default branch, minus rebased copies
  # (same subject as a commit on the default branch). Subjects go in via a file: BSD awk -v rejects newlines.
  off=$(git -C "$r" log --all --since="$since" -i --grep="$key" --format='%h %ad %s' --date=short --not "$def" ${merged[@]+"${merged[@]}"} 2>/dev/null |
    awk 'NR==FNR{seen[$0]=1; next} {s=$0; sub(/^[^ ]+ [^ ]+ /,"",s); if(!(s in seen)) print}' <(printf '%s\n' "$on" | cut -d' ' -f3-) -)
  if [ -n "$off" ]; then
    echo "   unmerged commits: $(printf '%s\n' "$off" | grep -c .)"; printf '%s\n' "$off" | head -10 | sed 's/^/     /'
  fi
done
