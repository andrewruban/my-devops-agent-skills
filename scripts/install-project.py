#!/usr/bin/env python3
"""Install one skill of this catalog into a project, for Claude Code or Codex.

Usage: scripts/install-project.py --client claude|codex --project DIR [--ref REF] SKILL

  claude  copies skills/SKILL to DIR/.claude/skills/SKILL   (Claude Code project skills)
  codex   copies skills/SKILL to DIR/.agents/skills/SKILL   (Codex repository skills)
  --ref   installs the skill as it is at Git ref REF of this catalog (a tag such as SKILL/v1.0.0, a
          branch or a commit) instead of the working tree. Installing an older ref is the rollback.

DIR must be an existing folder. The copy leaves out evals/, *-workspace, __pycache__ and .DS_Store, so
the project gets what the agent loads and no expected answers. It is a copy, not a symlink, so the project
can commit it and teammates and cloud sessions get it too.

Running it again is safe:
  installed   the target did not exist; the skill was copied there (through a temporary folder, then
              renamed, so a failed copy leaves nothing behind)
  unchanged   the target already holds exactly these files
  replaced    the target held another version, unmodified: its files equal the skill at a commit of this
              catalog's Git history. It was swapped for the new copy; the line names both versions and
              the --ref that installs the old one again: the newest commit in the history of the skill's
              folder that has the old files and still passes the validator. When no such commit
              passes, the line says so and gives no --ref. When the new copy itself matches no commit
              that a branch or a tag reaches (uncommitted changes in the working tree, a commit on a
              detached HEAD or one that was amended away), a later run
              would refuse to replace it, and the line says to move the target aside first
  CONFLICT    the target differs and matches no commit (local edits, extra files, a version from another
              catalog, a file or symlink): the differences are printed and nothing is changed. Move the
              target aside to replace it.
  SHADOWED    the client's user skills folder (~/.claude/skills or ~/.agents/skills, where
              scripts/install.sh links skills) holds a skill of the same name, so the project copy would
              not be the one that runs: Claude Code prefers the user's copy, Codex lists both. Nothing is
              changed. Move the user's copy aside to install.
The skill is validated and scanned (scripts/scan-skills.py) before anything is written: a blocking finding, a
scan that cannot run, or a skill marked `rejected` in security/skills-lock.json installs nothing. Files that are
not the approved ones in that lock are installed with a `warn` line; an older --ref always is one.
Exit 0 installed, unchanged or replaced, 1 conflict or shadowed, 2 usage, validation, scan, Git or I/O error.
"""
import argparse
import difflib
import filecmp
import importlib.util
import io
import os
import pathlib
import re
import shutil
import subprocess
import sys
import tarfile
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


def target_files(dst):
    """Relative paths of every file under an installed target, except what Python and Finder make."""
    junk = {"__pycache__", ".DS_Store"}  # made by Python and Finder (with ._* AppleDouble files), not by the user
    return {r for r in (p.relative_to(dst) for p in dst.rglob("*") if p.is_file() or p.is_symlink())
            if not junk & set(r.parts) and r.suffix != ".pyc" and not any(x.startswith("._") for x in r.parts)}


def conflict(src, dst, quiet=False):
    """Prints how dst differs from src, unless quiet. Returns True when they differ."""
    if dst.is_symlink() or not dst.is_dir():
        kind = "a symlink to " + os.readlink(dst) if dst.is_symlink() else "a file, not a folder"
        if not quiet:
            print(f"CONFLICT  {dst} is {kind}")
        return True
    want, have = files(src), files(dst)
    have_all = target_files(dst)
    changed = sorted(r for r in want & have if not filecmp.cmp(src / r, dst / r, shallow=False))
    only_target = sorted(have_all - want)
    only_catalog = sorted(want - have)
    if not (changed or only_target or only_catalog):
        return False
    if quiet:
        return True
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
    """Copies src to dst through a staging folder. An existing dst moves out only once the copy is done."""
    dst.parent.mkdir(parents=True, exist_ok=True)
    # Stage next to the skills folder, not inside it, so a leftover is never loaded as a skill.
    tmp = pathlib.Path(tempfile.mkdtemp(prefix=f".install-{src.name}-", dir=dst.parent.parent))
    old = tmp / ".old"
    try:
        stage = tmp / src.name
        shutil.copytree(src, stage, ignore=lambda d, names: [
            n for n in names if ignored((pathlib.Path(d) / n).relative_to(src))])
        if dst.exists():
            os.rename(dst, old)
        try:
            os.rename(stage, dst)
        except OSError:
            if old.exists():
                os.rename(old, dst)
            raise
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def git(*args, stdin=None):
    """Runs git in the catalog. Returns (exit code, stdout bytes)."""
    try:
        p = subprocess.run(["git", "-C", str(REPO), *args], input=stdin, capture_output=True)
    except OSError:
        return 127, b""
    return p.returncode, p.stdout


def installed_paths(name):
    """Git pathspecs for the files of skills/<name> that an install carries: all of them but evals/."""
    return [f"skills/{name}", f":(exclude)skills/{name}/evals"]


def export(ref, name, dest):
    """Writes skills/<name> as it is at Git ref `ref` under dest. Returns the id of the commit that last
    changed a file the install carries at that ref, so one version has one id and a commit that touches
    only evals/ does not rename it; None when the ref or the skill is missing."""
    code, out = git("rev-parse", "--verify", "--quiet", ref + "^{commit}")
    if code != 0:
        return None
    rev = out.decode().strip()
    code, out = git("log", "-1", "--format=%H", rev, "--", *installed_paths(name))
    commit = out.decode().strip()
    if code != 0 or not commit:
        return None
    # The files come from the ref itself: what an install carries is the same there as at `commit`, and
    # the validator also reads evals/, which a later commit may have changed.
    code, tar = git("archive", "--format=tar", rev, f"skills/{name}")
    if code != 0:
        return None
    top = pathlib.PurePosixPath("skills", name)
    with tarfile.open(fileobj=io.BytesIO(tar)) as t:
        members = t.getmembers()
        for m in members:
            rel = pathlib.PurePosixPath(m.name)
            inside = rel == top or top in rel.parents or (m.isdir() and rel in top.parents)
            if not inside or ".." in rel.parts or not (m.isfile() or m.isdir()):
                raise ValueError(f"unexpected entry '{m.name}' in the archive of {ref}")
        t.extractall(dest, members)
    return commit


def tree_blobs(commit, name):
    """{relative path: blob id} of the files an install carries, for skills/<name> at commit."""
    _, out = git("ls-tree", "-r", "-z", commit, "--", f"skills/{name}/")
    blobs = {}
    for rec in out.split(b"\0"):
        if b"\t" not in rec:
            continue
        meta, path = rec.split(b"\t", 1)
        _, kind, blob = meta.decode().split()
        rel = pathlib.Path(os.fsdecode(path)).relative_to(pathlib.Path("skills", name))
        if kind == "blob" and not ignored(rel):
            blobs[rel] = blob
    return blobs


def validates(src):
    """(whether the validator passes the skill folder `src`, what it printed)."""
    v = subprocess.run([sys.executable, "-I", str(VALIDATOR), str(src)], capture_output=True, text=True)
    return v.returncode == 0, v.stdout + v.stderr


def secure(src, name):
    """(whether the skill may be installed, lines to print). Scans exactly the files an install carries, with the
    rules of this catalog's working tree, also for an older --ref."""
    try:
        spec = importlib.util.spec_from_file_location("skills_trust", REPO / "scripts" / "skills-trust.py")
        trust = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(trust)
        with tempfile.TemporaryDirectory() as tmp:
            shutil.copytree(src, pathlib.Path(tmp) / "skills" / name, symlinks=True, ignore=lambda d, names: [
                n for n in names if ignored((pathlib.Path(d) / n).relative_to(src))])
            report = trust.scanner.scan(tmp, REPO / "security", [name])
        bad = [f"  {f['rule']} {f['path']}:{f['line']}: {f['reason']}" for f in report["findings"]
               if f["status"] == "blocking"]
        if bad:
            return False, ["the security scan has blocking findings (scripts/scan-skills.py):"] + bad
        entry = trust.load_lock(REPO)["skills"].get(name)
        status = entry["review"]["status"] if entry else "not in the lock"
        if status == "rejected":
            return False, ["it is marked `rejected` in security/skills-lock.json"]
        files = trust.disk_files(src.parent.parent, name, None if src.parent.parent != REPO else trust.scanner.tracked(REPO))
        if status != "approved" or files is None or trust.digest(files) != entry["sha256"]:
            return True, [f"warn      these files are not an approved version (lock: {status}); see SECURITY.md"]
        return True, []
    except Exception as e:  # noqa: BLE001 - a scan that did not finish must not let an install through
        return False, [f"the security scan did not finish: {type(e).__name__}: {e}"]


def matching(dst, name):
    """The commits in the history of skills/<name> at which the folder holds exactly the files of dst,
    newest first: commits that changed the folder, not every commit that has it unchanged. Only commits
    that a branch, a remote branch or a tag reaches: HEAD alone does not count, since a commit made on a
    detached HEAD is out of reach after the next checkout."""
    if dst.is_symlink() or not dst.is_dir():
        return
    rels = sorted(target_files(dst))
    if not rels or any((dst / r).is_symlink() for r in rels):
        return
    code, out = git("hash-object", "--no-filters", "--stdin-paths",
                    stdin=b"".join(os.fsencode(dst / r) + b"\n" for r in rels))  # a name may be no UTF-8
    if code != 0:
        return
    have = dict(zip(rels, out.decode().split()))
    # --full-history: without it Git follows one parent of a merge that took the skill from that side, and
    # a commit on the other side, which a project may have installed, is left out.
    code, out = git("log", "--branches", "--remotes", "--tags", "--full-history", "--format=%H", "--",
                    f"skills/{name}")
    for commit in out.decode().split() if code == 0 else []:
        if tree_blobs(commit, name) == have:
            yield commit


def known_commit(dst, name):
    """(ref, id) for the files of dst, or None when no commit of the catalog holds exactly them. `id` is
    the commit that last changed a file an install carries, the one a version is named by. `ref` is a
    commit to go back to: the newest one in the folder's history that has these files and still passes the
    validator as a whole
    skill, evals/ included, since any branch may have changed evals/ for better or worse. It is None when
    no commit with these files passes."""
    named = None
    for commit in matching(dst, name):
        if named is None:
            code, out = git("log", "-1", "--format=%H", commit, "--", *installed_paths(name))
            named = (out.decode().strip() if code == 0 else "") or commit
        with tempfile.TemporaryDirectory() as tmp:
            try:
                ok = export(commit, name, tmp) is not None and validates(pathlib.Path(tmp) / "skills" / name)[0]
            except (ValueError, OSError, tarfile.TarError):
                ok = False
        if ok:
            return commit, named
    return (None, named) if named else None


def shadowing(client, name, dst):
    """The user-level copy of skill `name` for this client, or None. Claude Code runs a personal skill over
    a project skill of the same name, and Codex lists both, so with one the project copy is not pinned."""
    user = pathlib.Path.home().joinpath(*CLIENT_DIRS[client], name)
    if (user / "SKILL.md").is_file() and user.parent.resolve() != dst.parent.resolve():
        return user
    return None


def label(skill_dir, commit):
    """'<metadata.version> (<commit>)' for messages; the version is 'unversioned' when SKILL.md has none."""
    m = re.match(r"---\n(.*?)\n---", (skill_dir / "SKILL.md").read_text(errors="replace"), re.S)
    v = m and re.search(r"^metadata:[ \t]*\n(?:[ \t]+.*\n)*?[ \t]+version:[ \t]*[\"']?([^\"'\s]+)",
                        m.group(1) + "\n", re.M)
    return f"{v.group(1) if v else 'unversioned'} ({commit[:7] if commit else 'working tree'})"


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--client", choices=sorted(CLIENT_DIRS), required=True)
    ap.add_argument("--project", required=True, help="existing project folder")
    ap.add_argument("--ref", help="Git ref of this catalog to install from (tag, branch or commit); "
                                  "default: the working tree")
    ap.add_argument("skill", help="folder name under skills/")
    args = ap.parse_args()
    if hasattr(sys.stdout, "reconfigure"):  # a file name that is no UTF-8 is printed as the bytes it is
        sys.stdout.reconfigure(errors="surrogateescape")
    if "/" in args.skill:
        print(f"install: '{args.skill}' is not a skill folder name", file=sys.stderr)
        return 2
    with tempfile.TemporaryDirectory() as tmp:
        commit = None
        src = REPO / "skills" / args.skill
        if args.ref:
            try:
                commit = export(args.ref, args.skill, pathlib.Path(tmp))
            except (ValueError, tarfile.TarError, OSError) as e:
                print(f"install: cannot read {args.skill} at {args.ref}: {e}", file=sys.stderr)
                return 2
            src = pathlib.Path(tmp) / "skills" / args.skill
        return deploy(args, src, commit)


def deploy(args, src, commit):
    project = pathlib.Path(args.project).expanduser()
    where = f"at ref '{args.ref}' of {REPO}" if args.ref else f"in {REPO / 'skills'}"
    if not (src / "SKILL.md").is_file():
        print(f"install: no skill '{args.skill}' {where}", file=sys.stderr)
        return 2
    if not project.is_dir():
        print(f"install: project folder {project} does not exist", file=sys.stderr)
        return 2
    ok, said = validates(src)
    if not ok:
        print(said, end="", file=sys.stderr)
        print(f"install: {args.skill} does not validate; nothing installed", file=sys.stderr)
        return 2
    ok, said = secure(src, args.skill)
    if not ok:
        print(*said, sep="\n", file=sys.stderr)
        print(f"install: {args.skill} is refused; nothing installed", file=sys.stderr)
        return 2
    dst = project.resolve().joinpath(*CLIENT_DIRS[args.client], args.skill)
    new = label(src, commit)
    print(f"target    {args.client}: {dst}", *said, sep="\n")
    user = shadowing(args.client, args.skill, dst)
    if user:
        kind = "a link to " + os.readlink(user) if user.is_symlink() else "a folder"
        print(f"SHADOWED  {user} is {kind} with the same skill name")
        print("          Claude Code runs the user's copy instead of the project one" if args.client == "claude"
              else "          Codex lists both copies under one name, so either may run")
        print(f"          nothing changed; move it aside (for example to {user.parent}.trash/) and run again")
        return 1
    old = None
    if dst.exists() or dst.is_symlink():
        if not conflict(src, dst, quiet=True):
            print(f"unchanged {args.skill} {new}")
            return 0
        old = known_commit(dst, args.skill)
        if old is None:
            conflict(src, dst)
            print("          it matches no commit of the catalog's Git history, so it may hold local edits")
            print("          nothing changed; move the target aside and run again to replace it")
            return 1
        back, old = old
        was = label(dst, old)
    try:
        install(src, dst)
    except OSError as e:
        print(f"install: copy failed, nothing changed: {e}", file=sys.stderr)
        return 2
    if conflict(src, dst):
        print(f"install: the copy at {dst} differs from the catalog right after install; check it", file=sys.stderr)
        return 2
    if old:
        # Uncommitted changes, or a commit no branch or tag reaches: a later run will not know the new copy.
        known = next(matching(dst, args.skill), None)
        if not back:
            way = "no commit with the earlier files passes the validator now"
            if not known:
                way += f"; the new files are in no commit, so a later run replaces them only after {dst} is moved aside"
        elif known:
            way = f"to go back: --ref {back}"
        else:
            way = f"the new files are in no commit, so to go back move {dst} aside, then: --ref {back}"
        print(f"replaced  {args.skill} {was} -> {new}; {way}")
    else:
        print(f"installed {args.skill} {new}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
