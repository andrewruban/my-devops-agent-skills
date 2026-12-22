#!/usr/bin/env python3
"""Provenance and integrity of the skills: security/skills-lock.json against the files on disk.

Usage:
  scripts/skills-trust.py verify  [--json FILE] [--root DIR] [--config DIR]
  scripts/skills-trust.py list
  scripts/skills-trust.py approve SKILL --reviewer NAME [--source URL --commit SHA]
  scripts/skills-trust.py protected BASE HEAD [--reviewed]

verify     every skill has an entry, its files give the recorded checksum, its version is the recorded one,
           the pinned commit holds the same files, and its review status is `approved` or `baseline`.
           Finds new, modified, removed, pending and rejected skills. Never downloads or changes anything.
approve    for the reviewer, in a terminal: scans the skill, shows what changed, asks for the skill's name and
           writes the entry. It refuses to run without a terminal, so an agent does not approve by accident;
           that is a guard rail, not a boundary, since the file can be edited. The merge is the approval that
           counts. For a skill from elsewhere give --source and the full --commit it was copied from.
protected  lists the files of `protected_paths` in security/policy.json that differ between two commits.
           Exit 1 when there are any, unless --reviewed says a maintainer looked at them.

Checksum: SHA-256 over path, executable bit and SHA-256 of every file of the skill, evals/ included, because
the checks there are run too. `baseline` marks a skill that was on main before the lock existed: its content is
pinned, nobody recorded a security review of it. The first `approve` replaces it.
Exit 0 pass, 1 findings, 2 the check could not be completed. Only 0 is a pass.
"""
import argparse
import datetime
import hashlib
import importlib.util
import json
import os
import pathlib
import re
import stat
import subprocess
import sys

REPO = pathlib.Path(__file__).resolve().parent.parent
_spec = importlib.util.spec_from_file_location("scan_skills", pathlib.Path(__file__).resolve().with_name("scan-skills.py"))
scanner = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(scanner)
TrustError, shown = scanner.ScanError, scanner.shown

LOCK = "security/skills-lock.json"
STATUSES = ("approved", "baseline", "pending", "rejected")
RULES = {
    "TRU001": ("new skill without an entry in the lock", "Review it, then run scripts/skills-trust.py approve."),
    "TRU002": ("the files differ from the recorded ones", "Review the difference, then approve it again."),
    "TRU003": ("the lock lists a skill that is gone", "Remove its entry from security/skills-lock.json."),
    "TRU004": ("not approved", "Review the skill; do not install it until it is approved."),
    "TRU005": ("metadata.version differs from the lock", "Approve the new version."),
    "TRU006": ("the pinned commit is missing or holds other files", "Approve the skill again from a full clone."),
    "TRU007": ("the reviewer is not listed in security/policy.json", "Have a listed reviewer approve it."),
    "TRU008": ("a skill from elsewhere needs its source URL and a full commit id", "Approve it with --source and --commit."),
}


def digest(files):
    """The checksum of {relative path: (executable, bytes)}."""
    h = hashlib.sha256()
    for rel in sorted(files, key=os.fsencode):
        executable, data = files[rel]
        h.update(os.fsencode(rel) + b"\0" + (b"x" if executable else b"-") + hashlib.sha256(data).digest())
    return h.hexdigest()


def disk_files(root, name, known):
    """{relative path: (executable, bytes)} of the skill on disk; None when it holds a link or a special file."""
    base, out = root / "skills" / name, {}
    for path, _, st in scanner.entries(root, base, known):
        if not stat.S_ISREG(st.st_mode):
            return None
        try:
            out[path.relative_to(base).as_posix()] = (bool(st.st_mode & 0o100), path.read_bytes())
        except OSError as e:
            raise TrustError(f"cannot read {shown(path)}: {e.strerror}")
    return out


def git(root, *args, stdin=None):
    try:
        p = subprocess.run(["git", "-C", str(root), *args], input=stdin, capture_output=True)
    except OSError as e:
        raise TrustError(f"cannot run git: {e.strerror}")
    return p.returncode, p.stdout


def commit_files(root, commit, name):
    """The same as disk_files, for the skill at a commit; None when the commit or the skill is not there."""
    code, out = git(root, "ls-tree", "-r", "-z", commit, "--", f"skills/{name}/")
    if code != 0 or not out:
        return None
    rows = []
    for rec in out.split(b"\0"):
        if rec:
            meta, path = rec.split(b"\t", 1)
            mode, kind, blob = meta.decode().split()
            if kind != "blob" or mode == "120000":
                return None
            rows.append((os.fsdecode(path)[len(f"skills/{name}/"):], mode == "100755", blob))
    code, out = git(root, "cat-file", "--batch", stdin="".join(b + "\n" for _, _, b in rows).encode())
    if code != 0:
        return None
    files, at = {}, 0
    for rel, executable, _ in rows:
        end = out.index(b"\n", at)
        size = int(out[at:end].split()[2])
        files[rel] = (executable, out[end + 1:end + 1 + size])
        at = end + 1 + size + 1
    return files


def version_of(files):
    head = scanner.frontmatter(files.get("SKILL.md", (False, b""))[1].decode("utf-8", "replace"))
    inside = False
    for _, line in head:
        if re.match(r"\S", line):
            inside = line.startswith("metadata:")
        m = re.match(r"\s+version:\s*[\"']?([^\"'\s#]+)", line)
        if inside and m:
            return m.group(1)
    return None


def load_lock(root):
    lock = scanner.load_json(root / LOCK)
    try:
        for name, e in lock["skills"].items():
            if set(e) != {"version", "source", "commit", "sha256", "review"} or \
                    set(e["review"]) != {"status", "reviewer", "date"} or e["review"]["status"] not in STATUSES or \
                    not re.fullmatch(r"[0-9a-f]{64}", e["sha256"]) or \
                    not (e["commit"] is None or re.fullmatch(r"[0-9a-f]{40}", e["commit"])):
                raise TrustError(f"{LOCK}: bad entry for {shown(name)}")
    except (KeyError, TypeError, AttributeError) as e:
        raise TrustError(f"{LOCK} is malformed: {e!r}")
    return lock


def skill_names(root, known):
    base = root / "skills"
    if base.is_symlink() or not base.is_dir():
        raise TrustError(f"{base} is not a folder")
    return [p.name for p in sorted(base.iterdir()) if p.is_dir() and not p.is_symlink() and scanner.entries(root, p, known)]


def verify(root=REPO, config=None):
    root = pathlib.Path(root).resolve()
    policy = scanner.load_config(config or REPO / "security")[0]
    lock, known = load_lock(root)["skills"], scanner.tracked(root)
    if known is None:
        raise TrustError(f"{root} is not a Git repository, so the pinned commits cannot be checked")
    names, findings, notes = skill_names(root, known), [], []
    if not names:
        raise TrustError("no skill found, so nothing was checked")

    def add(name, rule, note=""):
        reason, fix = RULES[rule]
        findings.append({"skill": shown(name), "path": f"skills/{shown(name)}", "line": 0, "rule": rule, "severity": "high",
                         "reason": reason + note, "remediation": fix, "status": "blocking"})

    for name in names:
        entry = lock.get(name)
        if entry is None:
            add(name, "TRU001")
            continue
        review, first = entry["review"], entry["source"] == policy["first_party_source"]
        files = disk_files(root, name, known)
        same = files is not None and digest(files) == entry["sha256"]
        if not same:
            add(name, "TRU002")
        elif version_of(files) != entry["version"]:
            add(name, "TRU005")
        if review["status"] not in ("approved", "baseline"):
            add(name, "TRU004", f": {review['status']}")
        elif review["status"] == "approved" and review["reviewer"] not in policy["reviewers"]:
            add(name, "TRU007")
        if not first:
            if not (entry["commit"] and re.match(r"https://[^\s/]+/\S+$", entry["source"] or "")):
                add(name, "TRU008")
            notes.append(f"{name}: copied from {shown(entry['source'])}; whether that commit holds these files is not checked")
        elif entry["commit"]:
            pinned = commit_files(root, entry["commit"], name)
            if pinned is None or digest(pinned) != entry["sha256"]:
                add(name, "TRU006")
        elif review["status"] == "baseline":
            add(name, "TRU006")  # a baseline is only worth its commit
        else:
            notes.append(f"{name}: approved before it was committed, so the checksum is its only pin")
        if review["status"] == "baseline":
            notes.append(f"{name}: baseline, pinned as it was on main; no security review is recorded")
    for name in sorted(set(lock) - set(names)):
        add(name, "TRU003")
    return {"schema_version": 1, "tool": "skills-trust", "status": "fail" if findings else "pass",
            "skills": [shown(n) for n in names], "counts": {"blocking": len(findings)}, "findings": findings, "notes": notes}


def show(report):
    for f in report["findings"]:
        print(f"FAIL  {f['rule']} {f['skill']}: {f['reason']}\n      fix: {f['remediation']}")
    for n in report["notes"]:
        print(f"note  {n}")
    print(f"skills-trust: {len(report['skills'])} skill(s), {len(report['findings'])} blocking: {report['status']}")


def list_skills():
    policy, lock = scanner.load_config(REPO / "security")[0], load_lock(REPO)["skills"]
    for name in sorted(set(lock) | set(policy["skills"])):
        e, p = lock.get(name), policy["skills"].get(name)
        print(f"{name:<28} {p['level'] if p else '--'}  {'explicit' if p and p['explicit_only'] else 'implicit'}  "
              + (f"{e['review']['status']:<9} {e['version'] or 'unversioned':<12} {(e['commit'] or 'no commit')[:9]}  "
                 f"{e['sha256'][:12]}" if e else "not in the lock"))
    return 0


def approve(a):
    if not re.fullmatch(r"[a-z0-9]+(-[a-z0-9]+)*", a.skill):
        raise TrustError("not a skill name")
    policy = scanner.load_config(REPO / "security")[0]
    if a.reviewer not in policy["reviewers"]:
        raise TrustError(f"{shown(a.reviewer)} is not in `reviewers` of security/policy.json")
    source = a.source or policy["first_party_source"]
    if source != policy["first_party_source"] and not (a.commit and re.fullmatch(r"[0-9a-f]{40}", a.commit)):
        raise TrustError("--source needs --commit with the full 40-digit id")
    if source == policy["first_party_source"] and a.commit:
        raise TrustError("--commit is for a skill from elsewhere; give --source with it")
    if not sys.stdin.isatty():
        raise TrustError("approve asks the reviewer for a confirmation and needs a terminal; run it yourself")
    report = scanner.scan(REPO, None, [a.skill])
    scanner.show(report)
    if report["status"] != "pass":
        raise TrustError("the scan has blocking findings")
    known = scanner.tracked(REPO)
    files = disk_files(REPO, a.skill, known)
    lock = load_lock(REPO)
    old = lock["skills"].get(a.skill)
    before = commit_files(REPO, old["commit"], a.skill) if old and old["commit"] and not a.source else None
    for rel in sorted(set(files) | set(before or {})):
        word = "new" if rel not in (before or {}) else "gone" if rel not in files else \
            "changed" if files[rel] != before[rel] else None
        if word:
            print(f"  {word:<8} {shown(rel)}")
    print(f"Approve {a.skill} as {a.reviewer}? You have read the files above. Type the skill's name: ", end="", flush=True)
    if sys.stdin.readline().strip() != a.skill:
        raise TrustError("not confirmed; nothing changed")
    commit = a.commit
    if source == policy["first_party_source"]:
        code, out = git(REPO, "log", "-1", "--format=%H", "--", f"skills/{a.skill}")
        last = out.decode().strip() if code == 0 else ""
        commit = last if last and commit_files(REPO, last, a.skill) == files else None
    lock["skills"][a.skill] = {
        "version": version_of(files), "source": source, "commit": commit, "sha256": digest(files),
        "review": {"status": "approved", "reviewer": a.reviewer, "date": datetime.date.today().isoformat()}}
    lock["skills"] = dict(sorted(lock["skills"].items()))
    (REPO / LOCK).write_text(json.dumps(lock, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"approved {a.skill}; commit {LOCK} with the skill")
    return 0


def protected(a):
    """The rules come from this script's own repo, so a pull request cannot shorten the list that judges it."""
    try:
        paths = json.loads((REPO / "security" / "policy.json").read_text(encoding="utf-8"))["protected_paths"]
    except (OSError, ValueError, KeyError) as e:
        raise TrustError(f"cannot read protected_paths: {e!r}")
    for rev in (a.base, a.head):
        if not re.fullmatch(r"[0-9a-f]{40}", rev):
            raise TrustError("BASE and HEAD must be full commit ids")
    code, out = git(REPO, "diff", "--name-only", "--no-renames", "-z", f"{a.base}...{a.head}", "--")
    if code != 0:
        raise TrustError("cannot compare the two commits")
    changed = [os.fsdecode(p) for p in out.split(b"\0") if p]
    hits = [p for p in changed if any(p == q or q.endswith("/") and p.startswith(q) for q in paths)]
    for p in hits:
        print(f"{'ok  ' if a.reviewed else 'FAIL'}  protected file changed: {shown(p)}")
    print(f"skills-trust: {len(changed)} changed file(s), {len(hits)} protected"
          + ("; a maintainer's review is recorded" if hits and a.reviewed else ""))
    return 1 if hits and not a.reviewed else 0


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = ap.add_subparsers(dest="command", required=True)
    v = sub.add_parser("verify")
    v.add_argument("--json", metavar="FILE")
    v.add_argument("--root", default=str(REPO))
    v.add_argument("--config", default=str(REPO / "security"))
    sub.add_parser("list")
    p = sub.add_parser("approve")
    p.add_argument("skill")
    p.add_argument("--reviewer", required=True)
    p.add_argument("--source")
    p.add_argument("--commit")
    c = sub.add_parser("protected")
    c.add_argument("base")
    c.add_argument("head")
    c.add_argument("--reviewed", action="store_true")
    a = ap.parse_args()
    if a.command == "verify":
        return scanner.guarded("skills-trust", a.json, lambda: verify(a.root, a.config), show)
    try:
        return list_skills() if a.command == "list" else approve(a) if a.command == "approve" else protected(a)
    except (TrustError, OSError) as e:
        print(f"skills-trust: {e}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
