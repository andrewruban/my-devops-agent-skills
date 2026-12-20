#!/usr/bin/env python3
"""Install one skill of this catalog into a project, for Claude Code or Codex.

Usage: scripts/install-project.py --client claude|codex --project DIR SKILL

  claude  copies skills/SKILL to DIR/.claude/skills/SKILL   (Claude Code project skills)
  codex   copies skills/SKILL to DIR/.agents/skills/SKILL   (Codex repository skills)

DIR must be an existing folder. The copy leaves out evals/, *-workspace, __pycache__ and .DS_Store, so
the project gets what the agent loads and no expected answers. It is a copy, not a symlink, so the project
can commit it and teammates and cloud sessions get it too.

Running it again is safe:
  installed   the target did not exist; the skill was copied there (through a temporary folder, then
              renamed, so a failed copy leaves nothing behind)
  unchanged   the target already holds exactly these files
  CONFLICT    the target exists and differs (another version, edits, extra files, a file or symlink):
              the differences are printed and nothing is changed. Move the target aside to replace it.
The skill is validated before anything is written.
Exit 0 installed or unchanged, 1 conflict, 2 usage, validation or I/O error.
"""
import argparse
import difflib
import filecmp
import os
import pathlib
import shutil
import subprocess
import sys
import tempfile

REPO = pathlib.Path(__file__).resolve().parent.parent
VALIDATOR = REPO / "skills" / "skill-forge" / "scripts" / "validate_skills.py"
IGNORE_NAMES = {"evals", "__pycache__", ".DS_Store"}
CLIENT_DIRS = {"claude": (".claude", "skills"), "codex": (".agents", "skills")}


def ignored(rel):
    return bool(IGNORE_NAMES & set(rel.parts)) or rel.suffix == ".pyc" or any(
        p.endswith("-workspace") for p in rel.parts)


def files(root):
    """Relative paths of the files under root that an install carries."""
    out = set()
    for dirpath, dirnames, filenames in os.walk(root):
        for f in filenames:
            rel = (pathlib.Path(dirpath) / f).relative_to(root)
            if not ignored(rel):
                out.add(rel)
    return out


def show_diff(src, dst, rel, limit=40):
    try:
        a = (src / rel).read_text().splitlines(keepends=True)
        b = (dst / rel).read_text().splitlines(keepends=True)
    except UnicodeDecodeError:
        print(f"    (binary file {rel} differs)")
        return
    lines = list(difflib.unified_diff(b, a, f"target/{rel}", f"catalog/{rel}"))
    for line in lines[:limit]:
        print("    " + line.rstrip("\n"))
    if len(lines) > limit:
        print(f"    ... {len(lines) - limit} more diff lines")


def conflict(src, dst):
    """Prints how dst differs from src. Returns True when they differ."""
    if dst.is_symlink() or not dst.is_dir():
        kind = "a symlink to " + os.readlink(dst) if dst.is_symlink() else "a file, not a folder"
        print(f"CONFLICT  {dst} is {kind}")
        return True
    want, have = files(src), files(dst)
    junk = {"__pycache__", ".DS_Store"}  # made by Python and Finder (with ._* AppleDouble files), not by the user
    have_all = {r for r in (p.relative_to(dst) for p in dst.rglob("*") if p.is_file() or p.is_symlink())
                if not junk & set(r.parts) and r.suffix != ".pyc" and not any(x.startswith("._") for x in r.parts)}
    changed = sorted(r for r in want & have if not filecmp.cmp(src / r, dst / r, shallow=False))
    only_target = sorted(have_all - want)
    only_catalog = sorted(want - have)
    if not (changed or only_target or only_catalog):
        return False
    print(f"CONFLICT  {dst} differs from the catalog version:")
    for r in changed:
        print(f"  changed in target:   {r}")
        show_diff(src, dst, r)
    for r in only_target:
        print(f"  only in target:      {r}")
    for r in only_catalog:
        print(f"  only in catalog:     {r}")
    return True


def install(src, dst):
    dst.parent.mkdir(parents=True, exist_ok=True)
    # Stage next to the skills folder, not inside it, so a leftover is never loaded as a skill.
    tmp = pathlib.Path(tempfile.mkdtemp(prefix=f".install-{src.name}-", dir=dst.parent.parent))
    try:
        stage = tmp / src.name
        shutil.copytree(src, stage, ignore=lambda d, names: [
            n for n in names if ignored((pathlib.Path(d) / n).relative_to(src))])
        os.rename(stage, dst)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--client", choices=sorted(CLIENT_DIRS), required=True)
    ap.add_argument("--project", required=True, help="existing project folder")
    ap.add_argument("skill", help="folder name under skills/")
    args = ap.parse_args()

    src = REPO / "skills" / args.skill
    project = pathlib.Path(args.project).expanduser()
    if "/" in args.skill or not (src / "SKILL.md").is_file():
        print(f"install: no skill '{args.skill}' in {REPO / 'skills'}", file=sys.stderr)
        return 2
    if not project.is_dir():
        print(f"install: project folder {project} does not exist", file=sys.stderr)
        return 2
    v = subprocess.run([sys.executable, "-I", str(VALIDATOR), str(src)], capture_output=True, text=True)
    if v.returncode != 0:
        print(v.stdout + v.stderr, end="", file=sys.stderr)
        print(f"install: {args.skill} does not validate; nothing installed", file=sys.stderr)
        return 2
    dst = project.resolve().joinpath(*CLIENT_DIRS[args.client], args.skill)
    print(f"target    {args.client}: {dst}")
    if dst.exists() or dst.is_symlink():
        if conflict(src, dst):
            print("          nothing changed; move the target aside and run again to replace it")
            return 1
        print(f"unchanged {args.skill}")
        return 0
    try:
        install(src, dst)
    except OSError as e:
        print(f"install: copy failed, nothing installed: {e}", file=sys.stderr)
        return 2
    if conflict(src, dst):
        print(f"install: the copy at {dst} differs from the catalog right after install; check it", file=sys.stderr)
        return 2
    print(f"installed {args.skill}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
