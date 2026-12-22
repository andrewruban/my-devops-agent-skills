#!/usr/bin/env bash
# Links every skill of this repo into an agent's skills folder, so `git pull` updates them in place.
#
# Usage: scripts/install.sh [skills-dir]      default: ~/.claude/skills
#
# A symlink that already points here is left alone. Anything else with the same name (an old copy,
# a symlink elsewhere) moves to <skills-dir>.trash/<name>-<YYYY-MM-DD> first: a sibling of the skills
# folder, so no client scanning that folder loads the backup. Nothing is deleted.
# A link that points into this clone's skills/ at a skill that is gone (removed from the catalog) is
# removed; links to anywhere else are left alone.
# The catalog is scanned first (scripts/scan-skills.py): with a blocking finding, or when the scan cannot run,
# nothing is linked. A link follows the clone, so later edits and pulls are live without another scan.
# Exit 0 when every link resolves to a SKILL.md, 1 otherwise, 2 on a setup error or a refused catalog.
set -u
repo=$(cd "$(dirname "$0")/.." && pwd -P) || exit 2
dest=${1:-$HOME/.claude/skills}
day=$(date +%F)

if ! scan=$(python3 -I "$repo/scripts/scan-skills.py" 2>&1); then
  printf '%s\n' "$scan" | grep -v '^warn\|^skip' >&2
  echo "install: the security scan did not pass; nothing linked" >&2
  exit 2
fi
mkdir -p "$dest" || exit 2
trash="$(cd "$dest" && pwd).trash" || exit 2
fail=0

for src in "$repo"/skills/*/; do
  src=${src%/}
  name=$(basename "$src")
  link="$dest/$name"
  case $name in *-workspace) continue ;; esac
  [ -f "$src/SKILL.md" ] || continue

  if [ -L "$link" ] && [ "$(readlink "$link")" = "$src" ]; then
    echo "ok      $name"
    continue
  fi
  if [ -e "$link" ] || [ -L "$link" ]; then
    mkdir -p "$trash" || exit 2
    bak="$trash/$name-$day"
    n=2
    while [ -e "$bak" ] || [ -L "$bak" ]; do bak="$trash/$name-$day-$n"; n=$((n + 1)); done
    if ! mv "$link" "$bak"; then
      echo "FAIL    $name: cannot move the existing one to $bak" >&2
      fail=1
      continue
    fi
    echo "moved   $name -> $bak"
  fi
  ln -s "$src" "$link" && echo "linked  $name"
  [ -f "$link/SKILL.md" ] || { echo "FAIL    $name: $link does not resolve" >&2; fail=1; }
done

for link in "$dest"/*; do
  [ -L "$link" ] && [ ! -e "$link" ] || continue
  case $(readlink "$link") in
    "$repo"/skills/*) command rm -- "$link" && echo "removed $(basename "$link") (no longer in the catalog)" ;;
  esac
done
exit $fail
