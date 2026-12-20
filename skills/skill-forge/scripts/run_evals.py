#!/usr/bin/env python3
"""Run a skill's evals in Claude Code or Codex, with and without the skill, and grade the marker lines.

Usage:
  run_evals.py run   SKILL_DIR --client claude|codex --variant baseline|skill --out DIR
                     [--cases 01,02] [--model M] [--write] [--timeout SECONDS]
  run_evals.py grade SKILL_DIR --out DIR

SKILL_DIR/evals/evals.json lists the evals. Each has a `name`, a `prompt`, `files` (paths under
SKILL_DIR/evals/, copied by base name into the work directory) and `expected_markers`, such as
{"VERDICT": "block"}: grade takes the last `VERDICT:` line of the answer and compares it, case ignored.
Optional per eval:
  allow_scripts  scripts of the skill (relative to SKILL_DIR) the agent may run as `python3 <script> ...`
  check          [script relative to SKILL_DIR, args...]: run by this runner with `python3 -I` in the work
                 directory after the agent finishes, from the catalog copy; graded as CHECK = exit 0

Each run gets a fresh work directory under DIR holding only the eval's files. The skill variant adds a
read-only copy of the skill without evals/ as a project skill of the client. Both variants get the same
prompt and tools:

  claude  --setting-sources project,local (no user settings, so no user plugins or skills), tools Read, Glob,
          Grep, Skill, reading and writing only inside the work directory; with --write also Write and Edit
          there, denied under .claude/ and .agents/; Bash
          only for the eval's allow_scripts, by absolute path; credentials scrubbed from subprocess
          environments (CLAUDE_CODE_SUBPROCESS_ENV_SCRUB=1); no session saved.
  codex   HOME set to an empty directory (no user skills), CODEX_HOME kept for auth, user config ignored,
          plugins off, bundled system skills and skills in $CODEX_HOME/skills disabled, read-only sandbox
          (workspace-write with --write), ephemeral.

These limits are defence in depth, not a security boundary: run evals on fixtures you wrote. For fixtures
from elsewhere, run this in a container or VM.

Exit 0 when every run exits 0 (run) or every graded marker matches (grade), 1 otherwise.
"""
import argparse
import json
import os
import pathlib
import re
import shutil
import subprocess
import sys
import time

IGNORE = shutil.ignore_patterns("evals", "__pycache__", "*.pyc", ".DS_Store")
# Fixture names that a client would read as project configuration or instructions.
RESERVED = {".claude", ".agents", ".codex", "CLAUDE.md", "CLAUDE.local.md", "AGENTS.md"}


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
            sys.exit(f"run_evals: eval {ev['name']}: file '{f}' is not under evals/")
        if src.name in RESERVED or src.name in seen:
            sys.exit(f"run_evals: eval {ev['name']}: file name '{src.name}' is reserved or repeated")
        seen.add(src.name)
        out.append(src)
    return out


def load(skill_dir):
    data = json.loads((skill_dir / "evals" / "evals.json").read_text())
    return data.get("skill_name") or skill_dir.name, data["evals"]


def project_skills_dir(work, client):
    # .claude/skills for Claude Code, .agents/skills for Codex (project scope of each client)
    return work / (".claude" if client == "claude" else ".agents") / "skills"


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


def codex_cmd(prompt, model, write, work, case_dir):
    codex_home = pathlib.Path(os.environ.get("CODEX_HOME", pathlib.Path.home() / ".codex"))
    off = [f'{{path="{p.resolve()}",enabled=false}}' for p in sorted(codex_home.glob("skills/*/SKILL.md"))]
    home = case_dir / "home-empty"
    home.mkdir(exist_ok=True)
    cmd = ["codex", "exec", "--ephemeral", "--ignore-user-config", "--disable", "plugins",
           "-c", "skills.bundled.enabled=false", "-c", "skills.config=[" + ",".join(off) + "]",
           "--skip-git-repo-check", "-s", "workspace-write" if write else "read-only",
           "-C", str(work), "--json", "-o", str(case_dir / "final.txt")]
    env = dict(os.environ, HOME=str(home), CODEX_HOME=str(codex_home))
    return cmd + (["-m", model] if model else []) + [prompt], env


def parse_claude(log, name):
    final, meta, invoked = "", {}, False
    for line in log.splitlines():
        try:
            ev = json.loads(line)
        except ValueError:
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
        item = ev.get("item", {})
        if item.get("type") not in (None, "agent_message", "reasoning") and name in json.dumps(item):
            invoked = True
        if ev.get("type") == "turn.completed":
            meta["usage"] = ev.get("usage")
    return meta, invoked


def run(args, skill_dir):
    name, evals = load(skill_dir)
    out = pathlib.Path(args.out).resolve()
    wanted = set(args.cases.split(",")) if args.cases else None
    ok = True
    for ev in evals:
        if wanted and ev["name"][:2] not in wanted:
            continue
        case_dir = out / f"{args.client}-{args.variant}" / ev["name"]
        work = case_dir / "work"
        if case_dir.exists():
            remove_tree(case_dir)
        work.mkdir(parents=True)
        for src in eval_files(skill_dir, ev):
            (shutil.copytree if src.is_dir() else shutil.copy2)(src, work / src.name)
        installed = project_skills_dir(work, args.client) / name
        if args.variant == "skill":
            shutil.copytree(skill_dir, installed, ignore=IGNORE)
            set_writable(installed, False)
        scripts = [installed / s for s in ev.get("allow_scripts") or []] if args.variant == "skill" else []
        if args.client == "claude":
            cmd, env = claude_cmd(ev["prompt"], args.model, args.write, work, scripts)
        else:
            cmd, env = codex_cmd(ev["prompt"], args.model, args.write, work, case_dir)
        start = time.monotonic()
        try:
            p = subprocess.run(cmd, cwd=work, env=env, stdin=subprocess.DEVNULL, capture_output=True, text=True,
                               timeout=args.timeout)
            code, stdout, stderr = p.returncode, p.stdout, p.stderr
        except subprocess.TimeoutExpired as e:
            code, stdout, stderr = "timeout", e.stdout or "", e.stderr or ""
            stdout = stdout.decode() if isinstance(stdout, bytes) else stdout
            stderr = stderr.decode() if isinstance(stderr, bytes) else stderr
        wall = round(time.monotonic() - start, 1)
        (case_dir / "events.jsonl").write_text(stdout)
        (case_dir / "stderr.txt").write_text(stderr)
        if args.client == "claude":
            final, meta, invoked = parse_claude(stdout, name)
            (case_dir / "final.txt").write_text(final)
        else:
            meta, invoked = parse_codex(stdout, name)
        meta.update(exit=code, wall_s=wall, skill_invoked=invoked)
        if ev.get("check"):
            script, *rest = ev["check"]
            c = subprocess.run([sys.executable, "-I", str(skill_dir / script)] + rest, cwd=work,
                               capture_output=True, text=True, timeout=300)
            (case_dir / "check.txt").write_text(c.stdout + c.stderr)
            meta["check_exit"] = c.returncode
        (case_dir / "meta.json").write_text(json.dumps(meta, indent=2) + "\n")
        ok &= code == 0
        print(f"{args.client}-{args.variant} {ev['name']}: exit {code}, {wall}s, skill_invoked={invoked}", flush=True)
    return 0 if ok else 1


def last(marker, text):
    hits = re.findall(rf"^[\s>*_`]*{re.escape(marker)}\s*:\s*(.+?)[\s*_`]*$", text, re.M | re.I)
    return hits[-1].strip().strip("`*_ ").lower() if hits else None


def grade(args, skill_dir):
    _, evals = load(skill_dir)
    out = pathlib.Path(args.out).resolve()
    rows, all_ok = [], True
    for run_dir in sorted(p for p in out.iterdir() if p.is_dir()):
        for ev in evals:
            case = run_dir / ev["name"]
            if not (case / "meta.json").exists():
                continue
            meta = json.loads((case / "meta.json").read_text())
            text = (case / "final.txt").read_text() if (case / "final.txt").exists() else ""
            pairs = [(m, w.lower(), last(m, text)) for m, w in (ev.get("expected_markers") or {}).items()]
            if ev.get("check"):
                got = meta.get("check_exit")
                pairs.append(("CHECK", "0", None if got is None else str(got)))
            for marker, want, got in pairs:
                status = "unparsed" if got is None else ("ok" if got == want else "FAIL")
                all_ok &= status == "ok"
                rows.append(dict(run=run_dir.name, case=ev["name"], marker=marker, expected=want, got=got,
                                 status=status, invoked=meta.get("skill_invoked"), exit=meta.get("exit"),
                                 wall_s=meta.get("wall_s"), cost_usd=meta.get("cost_usd")))
    (out / "results.json").write_text(json.dumps(rows, indent=2) + "\n")
    print("| run | case | marker | expected | got | status | skill invoked |")
    print("|---|---|---|---|---|---|---|")
    for r in rows:
        print(f"| {r['run']} | {r['case']} | {r['marker']} | {r['expected']} | {r['got']} | {r['status']} | {r['invoked']} |")
    return 0 if rows and all_ok else 1


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run")
    r.add_argument("skill_dir")
    r.add_argument("--client", choices=["claude", "codex"], required=True)
    r.add_argument("--variant", choices=["baseline", "skill"], required=True)
    r.add_argument("--out", required=True)
    r.add_argument("--cases", help="comma-separated two-character name prefixes, e.g. 01,02")
    r.add_argument("--model")
    r.add_argument("--write", action="store_true", help="let the agent write files in its work directory")
    r.add_argument("--timeout", type=int, default=900)
    g = sub.add_parser("grade")
    g.add_argument("skill_dir")
    g.add_argument("--out", required=True)
    args = ap.parse_args()
    skill_dir = pathlib.Path(args.skill_dir).resolve()
    sys.exit(run(args, skill_dir) if args.cmd == "run" else grade(args, skill_dir))


if __name__ == "__main__":
    main()
