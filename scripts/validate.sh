#!/usr/bin/env bash
# Validates the skills catalog: frontmatter, name = folder, unique names, files a skill names exist.
#
# Usage: scripts/validate.sh [path ...]     default: skills/
#   A path is the catalog folder or one skill folder. The checks live in
#   skills/skill-forge/scripts/validate_skills.py, which the skill-forge skill also runs.
# Exit 0 no errors, 1 errors, 2 a path is not a folder.
set -u
repo=$(cd "$(dirname "$0")/.." && pwd -P) || exit 2
[ $# -gt 0 ] || set -- "$repo/skills"
exec python3 -I "$repo/skills/skill-forge/scripts/validate_skills.py" "$@"
