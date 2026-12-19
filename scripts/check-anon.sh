#!/usr/bin/env bash
# Fails when a file of this repo contains a term from the private denylist.
#
# Usage: scripts/check-anon.sh
#   SKILLS_DENYLIST   denylist file: one term per line, case-insensitive, '#' starts a comment.
#                     Default ~/.config/skills-denylist. It names the employer, so it lives outside
#                     the repo and is never committed.
#   SKILLS_WORK_ROOT  optional root of work repos. Directory names under it that contain '-' or '_'
#                     and also appear in this repo are listed for review; they do not fail the check.
#
# Scans tracked and untracked files that .gitignore does not exclude (outside git: every file except
# .git, *-workspace/ and *.pyc). Exit 0 clean, 1 denylisted term found, 2 setup error.
set -u
cd "$(dirname "$0")/.." || exit 2

list=${SKILLS_DENYLIST:-$HOME/.config/skills-denylist}
[ -s "$list" ] || { echo "check-anon: no denylist at $list (one term per line)" >&2; exit 2; }

tmp=$(mktemp -d) || exit 2
trap 'command rm -rf "$tmp"' EXIT
grep -v '^[[:space:]]*#' "$list" | sed 's/[[:space:]]*$//' | grep -v '^$' > "$tmp/terms"
[ -s "$tmp/terms" ] || { echo "check-anon: denylist $list has no terms" >&2; exit 2; }

if git rev-parse --is-inside-work-tree >/dev/null 2>&1; then
  git ls-files -co --exclude-standard -z > "$tmp/files"
else
  find . -type f -not -path './.git*' -not -path '*-workspace/*' -not -name '*.pyc' -print0 > "$tmp/files"
fi

for d in skills/*-workspace; do
  [ -d "$d" ] && echo "check-anon: $d exists: skill-creator output with real prompts; never copy it anywhere" >&2
done

if [ -n "${SKILLS_WORK_ROOT:-}" ]; then
  find "$SKILLS_WORK_ROOT" -maxdepth 6 \( -name .git -o -name node_modules -o -name .terraform -o -name '*kubeconfig*' \) \
    -prune -o -type d -print 2>/dev/null | awk -F/ '{print tolower($NF)}' | grep -E '[-_]' | sort -u > "$tmp/work"
  xargs -0 cat -- /dev/null < "$tmp/files" 2>/dev/null | grep -oE '[A-Za-z0-9][A-Za-z0-9_.-]{3,}' \
    | tr 'A-Z' 'a-z' | sort -u > "$tmp/repo"
  common=$(comm -12 "$tmp/work" "$tmp/repo")
  if [ -n "$common" ]; then
    echo "check-anon: review, also names of work directories:"
    printf '  %s\n' $common
  fi
fi

hits=$(xargs -0 grep -HnoiF -f "$tmp/terms" -- /dev/null < "$tmp/files")
if [ -n "$hits" ]; then
  echo "check-anon: denylisted terms found (file:line:term):" >&2
  printf '%s\n' "$hits" | sed 's/^/  /' >&2
  exit 1
fi
echo "check-anon: clean ($(tr -cd '\0' < "$tmp/files" | wc -c | tr -d ' ') files, $(wc -l < "$tmp/terms" | tr -d ' ') terms)"
