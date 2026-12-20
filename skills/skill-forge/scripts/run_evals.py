#!/usr/bin/env python3
"""Run a skill's evals in Claude Code or Codex and grade the marker lines: without the skill, with it,
with an older version of it, or with another skill in its place.

Usage:
  run_evals.py run   SKILL_DIR --client claude|codex --variant baseline|skill --out DIR
                     [--cases 01,02] [--repeat N] [--append] [--ref REF | --skill-from DIR] [--label NAME]
                     [--model M] [--write] [--timeout SECONDS]
  run_evals.py grade SKILL_DIR --out DIR

SKILL_DIR/evals/evals.json lists the evals. Each has a `name`, a `prompt`, `files` (paths under
SKILL_DIR/evals/, copied by base name into the work directory) and `expected_markers`, such as
{"VERDICT": "block"}: grade takes the last `VERDICT:` line of the answer and compares it, case ignored.
Optional per eval:
  allow_scripts  scripts of the skill (relative to SKILL_DIR) the agent may run as `python3 <script> ...`
  check          [script relative to SKILL_DIR, args...]: run by this runner with `python3 -I` in the work
                 directory after the agent finishes, from the catalog copy; graded as CHECK = exit 0
Optional at the top level of evals.json:
  marker_items   {"MARKER": "regex"}: when the regex matches inside a marker value, the value is the set of
                 its matches, so `r2, r1 (the database)` equals `r1,r2`; a value without a match is compared
                 as text

Which skill the skill variant runs. The evals, their files and the expected values always come from
SKILL_DIR as it is on disk, so every version is graded by the same evals:
  (default)         SKILL_DIR as it is on disk; run `<client>-skill`
  --ref REF         SKILL_DIR as it is at Git ref REF (a tag, a branch, a commit); run `<client>-skill@<REF>`
  --skill-from DIR  the skill in DIR, for example someone else's skill for the same task; needs --label
  --label NAME      names the run `<client>-<variant>@<NAME>`, to keep two sets of runs apart

Each attempt gets a fresh folder DIR/<run>/<case>/<n>/ whose work directory holds only the eval's files.
A client that exits non-zero has the end of its stderr printed under its line. --repeat N runs every
case N times. A case that already has attempts is emptied first; --append keeps them
and numbers the new ones after them. The skill variant adds a read-only copy of the skill without evals/
as a project skill of the client. Every variant gets the same prompt and tools:

  claude  --setting-sources project,local (no user settings, so no user plugins or skills), tools Read, Glob,
          Grep, Skill, reading and writing only inside the work directory; with --write also Write and Edit
          there, denied under .claude/ and .agents/; Bash
          only for the eval's allow_scripts, by absolute path; credentials scrubbed from subprocess
          environments (CLAUDE_CODE_SUBPROCESS_ENV_SCRUB=1); no session saved. On Linux that setting
          needs bubblewrap (`bwrap`), able to create a user namespace; without it claude exits 1 at once.
  codex   HOME set to an empty directory (no user skills), CODEX_HOME kept for auth, user config ignored,
          plugins off, bundled system skills and skills in $CODEX_HOME/skills disabled, read-only sandbox
          (workspace-write with --write), ephemeral.

These limits are defence in depth, not a security boundary: run evals on fixtures you wrote. For fixtures
from elsewhere, run this in a container or VM.

grade prints one line per run, a table of right attempts per case and run, and every miss. It gates only
the skill as it is on disk: a miss by the baseline, by an older version or by another skill is reported
and does not fail. results.json in DIR holds every row.

Exit, run:   0 when every attempt exits 0, 1 otherwise, 2 on a setup error.
Exit, grade: 0 when every marker of every attempt of the skill on disk matches, 1 when one misses or no
             such attempt was found, 2 on a setup error.
"""
import argparse
import hashlib
import io
import json
import os
import pathlib
import re
import shutil
import statistics
import subprocess
import sys
import tarfile
import tempfile
import time

IGNORE = shutil.ignore_patterns("evals", "__pycache__", "*.pyc", ".DS_Store")
# Fixture names that a client would read as project configuration or instructions.
RESERVED = {".claude", ".agents", ".codex", "CLAUDE.md", "CLAUDE.local.md", "AGENTS.md"}
ON_DISK = "working tree"


def fail(message):
    print(f"run_evals: {message}", file=sys.stderr)
    sys.exit(2)


def set_writable(root, writable):
    for p in [root] + sorted(root.rglob("*")):
        if p.is_symlink():
            continue
        mode = p.stat().st_mode
        p.chmod(mode | 0o200 if writable else mode & ~0o222)


def remove_tree(path):
    set_writable(path, True)  # skill copies are read-only
    shutil.rmtree(path)


def eval_files(skill_dir, ev):
    """Source paths of the eval's files; each must lie under SKILL_DIR/evals/ and have a free base name."""
    root, seen, out = (skill_dir / "evals").resolve(), set(), []
    for f in ev.get("files") or []:
        src = (skill_dir / f).resolve()
        if root not in src.parents:
            fail(f"eval {ev['name']}: file '{f}' is not under evals/")
        if src.name in RESERVED or src.name in seen:
            fail(f"eval {ev['name']}: file name '{src.name}' is reserved or repeated")
        seen.add(src.name)
        out.append(src)
    return out


def load(skill_dir):
    """(skill name, evals, marker_items as compiled patterns). An eval without a name is named by its id."""
    path = skill_dir / "evals" / "evals.json"
    try:
        data = json.loads(path.read_text())
        evals = data["evals"]
        for i, ev in enumerate(evals):
            if not ev.get("name"):
                ev["name"] = str(ev.get("id", i + 1)).zfill(2)
        items = {m.lower(): re.compile(rx, re.I) for m, rx in (data.get("marker_items") or {}).items()}
    except (OSError, ValueError, KeyError, TypeError, AttributeError, re.error) as e:
        fail(f"cannot read {path}: {e}")
    return data.get("skill_name") or skill_dir.name, evals, items


def project_skills_dir(work, client):
    # .claude/skills for Claude Code, .agents/skills for Codex (project scope of each client)
    return work / (".claude" if client == "claude" else ".agents") / "skills"


def git(cwd, *args):
    """Runs git in cwd. Returns (exit code, stdout bytes)."""
    try:
        p = subprocess.run(["git", "-C", str(cwd), *args], capture_output=True)
    except OSError:
        return 127, b""
    return p.returncode, p.stdout


def export_ref(skill_dir, ref, dest):
    """Writes SKILL_DIR as it is at Git ref `ref` to dest, without evals/. Returns the commit id."""
    code, out = git(skill_dir, "rev-parse", "--show-toplevel")
    if code != 0:
        fail(f"--ref needs {skill_dir} to be inside a Git repository")
    top = pathlib.Path(os.fsdecode(out).strip()).resolve()
    rel = pathlib.PurePosixPath(skill_dir.relative_to(top).as_posix())
    if not rel.parts:
        fail("--ref needs SKILL_DIR to be a folder inside the repository, not its root")
    code, out = git(top, "rev-parse", "--verify", "--quiet", ref + "^{commit}")
    if code != 0:
        fail(f"'{ref}' is not a commit of {top}")
    commit = out.decode().strip()
    code, tar = git(top, "archive", "--format=tar", commit, str(rel))
    if code != 0:
        fail(f"{rel} does not exist at '{ref}'")
    with tempfile.TemporaryDirectory() as tmp:
        with tarfile.open(fileobj=io.BytesIO(tar)) as t:
            members = t.getmembers()
            for m in members:
                p = pathlib.PurePosixPath(m.name)
                inside = p == rel or rel in p.parents or (m.isdir() and p in rel.parents)
                if not inside or ".." in p.parts or not (m.isfile() or m.isdir()):
                    fail(f"unexpected entry '{m.name}' in the archive of '{ref}'")
            t.extractall(tmp, members)
        shutil.copytree(pathlib.Path(tmp) / rel, dest, ignore=IGNORE)
    return commit


def skill_source(args, skill_dir, tmp):
    """(folder of the skill to install, what it is) for the skill variant."""
    if args.ref:
        commit = export_ref(skill_dir, args.ref, tmp / "skill")
        return tmp / "skill", f"ref {args.ref} ({commit[:12]})"
    if args.skill_from:
        src = pathlib.Path(args.skill_from).resolve()
        if not (src / "SKILL.md").is_file():
            fail(f"--skill-from {src} has no SKILL.md")
        return src, f"dir {src}"
    return skill_dir, ON_DISK


def frontmatter_name(skill):
    m = re.search(r"^name:[ \t]*[\"']?([A-Za-z0-9-]+)", (skill / "SKILL.md").read_text(errors="replace"), re.M)
    return m.group(1) if m else None


def digest(root):
    """Twelve hex digits that change with any file name or byte under root."""
    h = hashlib.sha256()
    for p in sorted(q for q in root.rglob("*") if q.is_file()):
        h.update(p.relative_to(root).as_posix().encode() + b"\0" + p.read_bytes() + b"\0")
    return h.hexdigest()[:12]


def claude_cmd(prompt, model, write, work, scripts):
    tools = ["Read", "Glob", "Grep", "Skill"]
    allowed, denied = list(tools), []
    if write:
        tools += ["Write", "Edit"]
        # "//" starts an absolute path in a permission rule; Edit rules also cover Write.
        allowed.append(f"Edit(/{work}/**)")
        denied += [f"Edit(/{work}/.claude/**)", f"Edit(/{work}/.agents/**)"]
    if scripts:
        tools.append("Bash")
        for s in scripts:
            allowed += [f"Bash(python3 {s})", f"Bash(python3 {s} *)"]
    cmd = ["claude", "-p", prompt, "--setting-sources", "project,local", "--tools", ",".join(tools),
           "--allowedTools", ",".join(allowed), "--no-session-persistence", "--output-format", "stream-json",
           "--verbose"]
    if denied:
        cmd += ["--disallowedTools", ",".join(denied)]
    # File tools refuse paths outside the work directory in every permission mode.
    cmd += ["--settings", json.dumps({"permissions": {"blockWritesOutsideWorkingDirectories": True,
                                                      "blockReadsOutsideWorkingDirectories": True}})]
    env = dict(os.environ, CLAUDE_CODE_SUBPROCESS_ENV_SCRUB="1")
    return cmd + (["--model", model] if model else []), env


def codex_cmd(prompt, model, write, work, attempt_dir):
    codex_home = pathlib.Path(os.environ.get("CODEX_HOME", pathlib.Path.home() / ".codex"))
    off = [f'{{path="{p.resolve()}",enabled=false}}' for p in sorted(codex_home.glob("skills/*/SKILL.md"))]
    home = attempt_dir / "home-empty"
    home.mkdir(exist_ok=True)
    cmd = ["codex", "exec", "--ephemeral", "--ignore-user-config", "--disable", "plugins",
           "-c", "skills.bundled.enabled=false", "-c", "skills.config=[" + ",".join(off) + "]",
           "--skip-git-repo-check", "-s", "workspace-write" if write else "read-only",
           "-C", str(work), "--json", "-o", str(attempt_dir / "final.txt")]
    env = dict(os.environ, HOME=str(home), CODEX_HOME=str(codex_home))
    return cmd + (["-m", model] if model else []) + [prompt], env


def parse_claude(log, name):
    final, meta, invoked = "", {}, False
    for line in log.splitlines():
        try:
            ev = json.loads(line)
        except ValueError:
            continue
        if not isinstance(ev, dict):
            continue
        if ev.get("type") == "assistant":
            for block in ev.get("message", {}).get("content", []):
                if block.get("type") == "tool_use" and name in json.dumps(block.get("input", {})):
                    invoked = True
        if ev.get("type") == "result":
            final = ev.get("result", "")
            meta = {"duration_ms": ev.get("duration_ms"), "cost_usd": ev.get("total_cost_usd"),
                    "usage": ev.get("usage"), "models": sorted((ev.get("modelUsage") or {}).keys()),
                    "permission_denials": ev.get("permission_denials")}
    return final, meta, invoked


def parse_codex(log, name):
    meta, invoked = {"usage": None}, False
    for line in log.splitlines():
        try:
            ev = json.loads(line)
        except ValueError:
            continue
        if not isinstance(ev, dict):
            continue
        item = ev.get("item", {})
        if item.get("type") not in (None, "agent_message", "reasoning") and name in json.dumps(item):
            invoked = True
        if ev.get("type") == "turn.completed":
            meta["usage"] = ev.get("usage")
    return meta, invoked


def attempt(args, skill_dir, ev, files, attempt_dir, src, installed_name, about):
    """Runs one eval once in attempt_dir. Returns the client's exit code, or "timeout"."""
    work = attempt_dir / "work"
    work.mkdir(parents=True)
    for f in files:
        (shutil.copytree if f.is_dir() else shutil.copy2)(f, work / f.name)
    installed = project_skills_dir(work, args.client) / installed_name
    about = dict(about)
    if src:
        shutil.copytree(src, installed, ignore=IGNORE)
        about["skill_digest"] = digest(installed)
        set_writable(installed, False)
    scripts = [installed / s for s in ev.get("allow_scripts") or []] if src else []
    if args.client == "claude":
        cmd, env = claude_cmd(ev["prompt"], args.model, args.write, work, scripts)
    else:
        cmd, env = codex_cmd(ev["prompt"], args.model, args.write, work, attempt_dir)
    start = time.monotonic()
    try:
        p = subprocess.run(cmd, cwd=work, env=env, stdin=subprocess.DEVNULL, capture_output=True, text=True,
                           timeout=args.timeout)
        code, stdout, stderr = p.returncode, p.stdout, p.stderr
    except subprocess.TimeoutExpired as e:
        code, stdout, stderr = "timeout", e.stdout or "", e.stderr or ""
        stdout = stdout.decode() if isinstance(stdout, bytes) else stdout
        stderr = stderr.decode() if isinstance(stderr, bytes) else stderr
    except OSError as e:
        fail(f"cannot start {args.client}: {e}")
    wall = round(time.monotonic() - start, 1)
    (attempt_dir / "events.jsonl").write_text(stdout)
    (attempt_dir / "stderr.txt").write_text(stderr)
    if args.client == "claude":
        final, meta, invoked = parse_claude(stdout, installed_name)
        (attempt_dir / "final.txt").write_text(final)
    else:
        meta, invoked = parse_codex(stdout, installed_name)
    meta.update(about, exit=code, wall_s=wall, skill_invoked=invoked)
    if ev.get("check"):
        script, *rest = ev["check"]
        c = subprocess.run([sys.executable, "-I", str(skill_dir / script)] + rest, cwd=work,
                           capture_output=True, text=True, timeout=300)
        (attempt_dir / "check.txt").write_text(c.stdout + c.stderr)
        meta["check_exit"] = c.returncode
    (attempt_dir / "meta.json").write_text(json.dumps(meta, indent=2) + "\n")
    return code


def attempts_of(case_dir):
    """Attempt folders of a case, oldest first."""
    if not case_dir.is_dir():
        return []
    return sorted((p for p in case_dir.iterdir() if p.is_dir() and p.name.isdigit()), key=lambda p: int(p.name))


def why_failed(attempt_dir):
    """What a failed client said: the end of its stderr, or else the start of its answer."""
    for name, pick in (("stderr.txt", lambda lines: lines[-5:]), ("final.txt", lambda lines: lines[:2])):
        path = attempt_dir / name
        lines = path.read_text(errors="replace").strip().splitlines() if path.exists() else []
        if lines:
            return [f"{name}: {line[:300]}" for line in pick(lines)]
    return []


def run(args, skill_dir):
    name, evals, _ = load(skill_dir)
    out = pathlib.Path(args.out).resolve()
    wanted = set(args.cases.split(",")) if args.cases else None
    label = re.sub(r"[^A-Za-z0-9._-]+", "_", args.label or args.ref or "")
    run_name = f"{args.client}-{args.variant}" + (f"@{label}" if label else "")
    ok = True
    with tempfile.TemporaryDirectory() as tmp:
        src, source = skill_source(args, skill_dir, pathlib.Path(tmp)) if args.variant == "skill" else (None, None)
        installed_name = (frontmatter_name(src) or name) if src else name
        about = dict(client=args.client, variant=args.variant, label=label, skill_source=source)
        for ev in evals:
            if wanted and ev["name"][:2] not in wanted:
                continue
            files = eval_files(skill_dir, ev)
            case_dir = out / run_name / ev["name"]
            if case_dir.exists() and not args.append:
                remove_tree(case_dir)
            first = max([int(p.name) for p in attempts_of(case_dir)], default=0) + 1
            for n in range(first, first + args.repeat):
                code = attempt(args, skill_dir, ev, files, case_dir / str(n), src, installed_name, about)
                meta = json.loads((case_dir / str(n) / "meta.json").read_text())
                ok &= code == 0
                print(f"{run_name} {ev['name']} #{n}: exit {code}, {meta['wall_s']}s, "
                      f"skill_invoked={meta['skill_invoked']}", flush=True)
                if code != 0:
                    for line in why_failed(case_dir / str(n)):
                        print(f"    {line}", flush=True)
    return 0 if ok else 1


def last(marker, text):
    hits = re.findall(rf"^[\s>*_`]*{re.escape(marker)}\s*:\s*(.+?)[\s*_`]*$", text, re.M | re.I)
    return hits[-1].strip().strip("`*_ ").lower() if hits else None


def same(want, got, pattern=None):
    """True when a marker value equals the expected one; with a marker_items pattern, as sets of matches."""
    if got is None:
        return False
    if pattern:
        w, g = set(pattern.findall(want)), set(pattern.findall(got))
        if w or g:
            return w == g
    return want == got


def grade(args, skill_dir):
    _, evals, items = load(skill_dir)
    out = pathlib.Path(args.out).resolve()
    if not out.is_dir():
        fail(f"{out} is not a folder")
    rows, runs, cells, ungraded = [], {}, {}, 0
    for run_dir in sorted(p for p in out.iterdir() if p.is_dir()):
        for ev in evals:
            for att in attempts_of(run_dir / ev["name"]):
                if not (att / "meta.json").exists():
                    continue
                meta = json.loads((att / "meta.json").read_text())
                text = (att / "final.txt").read_text() if (att / "final.txt").exists() else ""
                pairs = []
                for marker, want in (ev.get("expected_markers") or {}).items():
                    got = last(marker, text)
                    pairs.append((marker, want.lower(), got, same(want.lower(), got, items.get(marker.lower()))))
                if ev.get("check"):
                    got = meta.get("check_exit")
                    pairs.append(("CHECK", "0", None if got is None else str(got), got == 0))
                if not pairs:
                    ungraded += 1
                    continue
                variant = meta.get("variant") or ("skill" if run_dir.name.endswith("-skill") else "baseline")
                source = meta.get("skill_source") or (ON_DISK if variant == "skill" else None)
                r = runs.setdefault(run_dir.name, dict(gated=variant == "skill" and source == ON_DISK, skill=set(),
                                                       attempts=0, right=0, unparsed=0, invoked=0, markers={},
                                                       costs=[], walls=[]))
                if source:
                    r["skill"].add(f"{source} {meta.get('skill_digest') or ''}".strip())
                r["attempts"] += 1
                r["right"] += all(ok for *_, ok in pairs)
                r["unparsed"] += any(got is None for _, _, got, _ in pairs)
                r["invoked"] += bool(meta.get("skill_invoked"))
                if isinstance(meta.get("cost_usd"), (int, float)):
                    r["costs"].append(meta["cost_usd"])
                if isinstance(meta.get("wall_s"), (int, float)):
                    r["walls"].append(meta["wall_s"])
                cell = cells.setdefault((ev["name"], run_dir.name), [0, 0])
                cell[0] += all(ok for *_, ok in pairs)
                cell[1] += 1
                for marker, want, got, ok in pairs:
                    m = r["markers"].setdefault(marker, [0, 0])
                    m[0] += ok
                    m[1] += 1
                    rows.append(dict(run=run_dir.name, case=ev["name"], attempt=int(att.name), marker=marker,
                                     expected=want, got=got,
                                     status="unparsed" if got is None else ("ok" if ok else "FAIL"),
                                     gated=r["gated"], invoked=meta.get("skill_invoked"), exit=meta.get("exit"),
                                     wall_s=meta.get("wall_s"), cost_usd=meta.get("cost_usd")))
    summary = {name: dict(gated=r["gated"], skill=sorted(r["skill"]), attempts=r["attempts"], right=r["right"],
                          unparsed=r["unparsed"], skill_invoked=r["invoked"],
                          markers={m: {"right": a, "of": b} for m, (a, b) in r["markers"].items()},
                          mean_cost_usd=round(statistics.mean(r["costs"]), 4) if r["costs"] else None,
                          median_wall_s=statistics.median(r["walls"]) if r["walls"] else None)
               for name, r in runs.items()}
    (out / "results.json").write_text(json.dumps({"runs": summary, "rows": rows}, indent=2) + "\n")

    markers = list(dict.fromkeys(m for r in runs.values() for m in r["markers"]))
    print("| run | skill | attempts | all markers right | " + " | ".join(f"{m} right" for m in markers)
          + " | unparsed | skill invoked | mean cost | median time |")
    print("|---" * (8 + len(markers)) + "|")
    for name, s in summary.items():
        per = [f"{s['markers'][m]['right']}/{s['markers'][m]['of']}" if m in s["markers"] else "-" for m in markers]
        cost = "not reported" if s["mean_cost_usd"] is None else f"${s['mean_cost_usd']:.3f}"
        wall = "-" if s["median_wall_s"] is None else f"{s['median_wall_s']:.1f} s"
        print(f"| {name} | {'; '.join(s['skill']) or '-'} | {s['attempts']} | {s['right']}/{s['attempts']} | "
              + "".join(f"{p} | " for p in per)
              + f"{s['unparsed']} | {s['skill_invoked']}/{s['attempts']} | {cost} | {wall} |")

    if cells:
        names = list(summary)
        print("\nRight attempts per case:\n\n| case | expected | " + " | ".join(names) + " |")
        print("|---" * (2 + len(names)) + "|")
        for ev in evals:
            if not any((ev["name"], n) in cells for n in names):
                continue
            expected = [f"{m}: {v}" for m, v in (ev.get("expected_markers") or {}).items()]
            want = ", ".join(expected + (["CHECK: 0"] if ev.get("check") else []))
            got =["{}/{}".format(*cells[(ev["name"], n)]) if (ev["name"], n) in cells else "-" for n in names]
            print(f"| {ev['name']} | {want} | " + " | ".join(got) + " |")

    misses = [r for r in rows if r["status"] != "ok"]
    if misses:
        print("\nMisses:\n\n| run | case | attempt | marker | expected | got |\n|---|---|---|---|---|---|")
        for r in misses:
            print(f"| {r['run']} | {r['case']} | {r['attempt']} | {r['marker']} | {r['expected']} | "
                  f"{'(no line)' if r['got'] is None else r['got']} |")

    for name, s in summary.items():
        if len(s["skill"]) > 1:
            print(f"\nWARN: {name} mixes attempts of different skill contents: {'; '.join(s['skill'])}")
    if ungraded:
        print(f"\nNOTE: {ungraded} attempt(s) of evals without expected_markers or check were not graded")
    failed = list(dict.fromkeys(f"{r['run']} {r['case']} #{r['attempt']}" for r in misses if r["gated"]))
    if not any(s["gated"] for s in summary.values()):
        failed.append("no graded attempt of the skill as it is on disk (--variant skill without --ref or --skill-from)")
    if failed:
        print("\nFAIL: " + "; ".join(failed))
    return 1 if failed else 0


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run")
    r.add_argument("skill_dir")
    r.add_argument("--client", choices=["claude", "codex"], required=True)
    r.add_argument("--variant", choices=["baseline", "skill"], required=True)
    r.add_argument("--out", required=True)
    r.add_argument("--cases", help="comma-separated two-character name prefixes, e.g. 01,02")
    r.add_argument("--repeat", type=int, default=1, help="attempts per case (default 1)")
    r.add_argument("--append", action="store_true", help="keep earlier attempts of a case and add to them")
    r.add_argument("--ref", help="run the skill as it is at this Git ref instead of the copy on disk")
    r.add_argument("--skill-from", help="run the skill in this folder instead; needs --label")
    r.add_argument("--label", help="suffix of the run name: <client>-<variant>@<label>")
    r.add_argument("--model")
    r.add_argument("--write", action="store_true", help="let the agent write files in its work directory")
    r.add_argument("--timeout", type=int, default=900)
    g = sub.add_parser("grade")
    g.add_argument("skill_dir")
    g.add_argument("--out", required=True)
    args = ap.parse_args()
    skill_dir = pathlib.Path(args.skill_dir).resolve()
    if args.cmd == "grade":
        sys.exit(grade(args, skill_dir))
    if args.repeat < 1:
        fail("--repeat must be 1 or more")
    if (args.ref or args.skill_from) and args.variant != "skill":
        fail("--ref and --skill-from go with --variant skill")
    if args.ref and args.skill_from:
        fail("give --ref or --skill-from, not both")
    if args.skill_from and not args.label:
        fail("--skill-from needs --label, which names the run")
    sys.exit(run(args, skill_dir))


if __name__ == "__main__":
    main()
