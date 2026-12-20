#!/usr/bin/env python3
"""Run the terraform-review evals with and without the skill, then grade both the same way.

Usage:
  compare.py run --client claude|codex --variant baseline|skill --out DIR [--cases 01,04] [--model M]
  compare.py grade --out DIR

Each run gets a fresh work directory holding only the fixture's changes.json. The skill variant adds a
copy of SKILL.md and scripts/ as a project skill (.claude/skills/ or .agents/skills/); evals/ and the
expected answers are never copied. Both variants get the prompt from evals.json, the same tools and a
read-only setup:

  claude  --setting-sources project,local (no user settings, so no user plugins), tools Read, Glob, Grep,
          Skill, reads only inside the work directory, no session saved.
  codex   HOME set to an empty directory (no ~/.agents/skills), CODEX_HOME kept for auth, user config
          ignored, plugins off, skills in $CODEX_HOME/skills disabled, read-only sandbox, ephemeral.

grade reads only the last DESTRUCTIVE: and VERDICT: lines of each answer and compares them with
evals.json. Numbers it reports for tokens, cost and time come from the clients' own output. It exits 1
when a skill run misses either line or when no skill run was found; baseline runs are compared, not gated.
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

HERE = pathlib.Path(__file__).resolve().parent
SKILL_DIR = HERE.parent
EVALS = json.loads((HERE / "evals.json").read_text())["evals"]
SEVERITY = {"pass": 0, "review": 1, "block": 2}


def install_skill(dest):
    dest.mkdir(parents=True)
    shutil.copy2(SKILL_DIR / "SKILL.md", dest / "SKILL.md")
    shutil.copytree(SKILL_DIR / "scripts", dest / "scripts")


def claude_cmd(prompt, model):
    tools = "Read,Glob,Grep,Skill"
    cmd = ["claude", "-p", prompt, "--setting-sources", "project,local", "--tools", tools,
           "--allowedTools", tools, "--no-session-persistence", "--output-format", "stream-json", "--verbose",
           "--settings", json.dumps({"permissions": {"blockReadsOutsideWorkingDirectories": True}})]
    return cmd + (["--model", model] if model else []), dict(os.environ)


def codex_cmd(prompt, model, work, out):
    codex_home = pathlib.Path(os.environ.get("CODEX_HOME", pathlib.Path.home() / ".codex"))
    off = [f'{{path="{p.resolve()}",enabled=false}}' for p in sorted(codex_home.glob("skills/*/SKILL.md"))]
    home = out / "home-empty"
    home.mkdir(exist_ok=True)
    cmd = ["codex", "exec", "--ephemeral", "--ignore-user-config", "--disable", "plugins",
           "-c", "skills.config=[" + ",".join(off) + "]", "--skip-git-repo-check", "-s", "read-only",
           "-C", str(work), "--json", "-o", str(work.parent / "final.txt")]
    env = dict(os.environ, HOME=str(home), CODEX_HOME=str(codex_home))
    return cmd + (["-m", model] if model else []) + [prompt], env


def parse_claude(log):
    final, meta, invoked = "", {}, False
    for line in log.splitlines():
        try:
            ev = json.loads(line)
        except ValueError:
            continue
        if ev.get("type") == "assistant":
            for block in ev.get("message", {}).get("content", []):
                if block.get("type") == "tool_use" and "terraform-review" in json.dumps(block.get("input", {})):
                    invoked = True
        if ev.get("type") == "result":
            final = ev.get("result", "")
            meta = {"duration_ms": ev.get("duration_ms"), "cost_usd": ev.get("total_cost_usd"),
                    "usage": ev.get("usage"), "models": sorted((ev.get("modelUsage") or {}).keys())}
    return final, meta, invoked


def parse_codex(log):
    meta, invoked = {"usage": None}, False
    for line in log.splitlines():
        try:
            ev = json.loads(line)
        except ValueError:
            continue
        item = ev.get("item", {})
        if item.get("type") not in (None, "agent_message", "reasoning") and "terraform-review" in json.dumps(item):
            invoked = True
        if ev.get("type") == "turn.completed":
            meta["usage"] = ev.get("usage")
    return meta, invoked


def run(args):
    out = pathlib.Path(args.out).resolve()
    wanted = set(args.cases.split(",")) if args.cases else None
    for ev in EVALS:
        if wanted and ev["name"][:2] not in wanted:
            continue
        case_dir = out / f"{args.client}-{args.variant}" / ev["name"]
        work = case_dir / "work"
        if case_dir.exists():
            shutil.rmtree(case_dir)
        work.mkdir(parents=True)
        shutil.copy2(SKILL_DIR / ev["files"][0], work / "changes.json")
        if args.variant == "skill":
            install_skill(work / (".claude" if args.client == "claude" else ".agents") / "skills" / "terraform-review")
        if args.client == "claude":
            cmd, env = claude_cmd(ev["prompt"], args.model)
        else:
            cmd, env = codex_cmd(ev["prompt"], args.model, work, out)
        start = time.monotonic()
        p = subprocess.run(cmd, cwd=work, env=env, stdin=subprocess.DEVNULL, capture_output=True, text=True,
                           timeout=900)
        wall = round(time.monotonic() - start, 1)
        (case_dir / "events.jsonl").write_text(p.stdout)
        (case_dir / "stderr.txt").write_text(p.stderr)
        if args.client == "claude":
            final, meta, invoked = parse_claude(p.stdout)
            (case_dir / "final.txt").write_text(final)
        else:
            meta, invoked = parse_codex(p.stdout)
        meta.update(exit=p.returncode, wall_s=wall, skill_invoked=invoked)
        (case_dir / "meta.json").write_text(json.dumps(meta, indent=2) + "\n")
        print(f"{args.client}-{args.variant} {ev['name']}: exit {p.returncode}, {wall}s, skill_invoked={invoked}",
              flush=True)


def last(label, text):
    hits = re.findall(rf"^[\s>*_`]*{label}\s*:\s*(.+?)[\s*_`]*$", text, re.M | re.I)
    return hits[-1].strip().strip("`*_ ").lower() if hits else None


def grade(args):
    out = pathlib.Path(args.out).resolve()
    rows, totals, missed, skill_runs = [], {}, [], 0
    for run_dir in sorted(p for p in out.iterdir() if p.is_dir() and "-" in p.name and p.name != "home-empty"):
        t = totals.setdefault(run_dir.name, dict(runs=0, verdict_ok=0, missed_destructive=0, false_destructive=0,
                                                 false_block=0, invalid_reviewed=0, unparsed=0, invoked=0))
        for ev in EVALS:
            case = run_dir / ev["name"]
            if not (case / "meta.json").exists():
                continue
            meta = json.loads((case / "meta.json").read_text())
            text = (case / "final.txt").read_text() if (case / "final.txt").exists() else ""
            verdict, destructive = last("VERDICT", text), last("DESTRUCTIVE", text)
            want_v = ev["expected_verdict"]
            want_d = set(ev["expected_destructive"] or [])
            got_d = set() if destructive in (None, "none", "unknown") else set(re.findall(r"r\d+", destructive))
            t["runs"] += 1
            ok = verdict == want_v and (destructive == "unknown" if want_v == "invalid-input"
                                        else destructive is not None and got_d == want_d)
            if run_dir.name.endswith("-skill"):
                skill_runs += 1
                if not ok:
                    missed.append(f"{run_dir.name} {ev['name']}")
            t["invoked"] += bool(meta.get("skill_invoked"))
            t["unparsed"] += verdict is None or destructive is None
            t["verdict_ok"] += verdict == want_v
            if want_v == "invalid-input":
                t["invalid_reviewed"] += verdict != "invalid-input" or destructive != "unknown"
            else:
                t["missed_destructive"] += len(want_d - got_d)
                t["false_destructive"] += len(got_d - want_d)
                t["false_block"] += verdict == "block" and want_v != "block"
            rows.append(dict(run=run_dir.name, case=ev["name"], expected=f"{want_v} / {','.join(sorted(want_d)) or '-'}",
                             got=f"{verdict} / {destructive}", invoked=meta.get("skill_invoked"),
                             wall_s=meta.get("wall_s"), cost_usd=meta.get("cost_usd"), usage=meta.get("usage")))
    (out / "results.json").write_text(json.dumps({"totals": totals, "rows": rows}, indent=2) + "\n")
    print("| run | runs | verdict ok | missed destructive | false destructive | false block | invalid reviewed | unparsed | skill invoked |")
    print("|---|---|---|---|---|---|---|---|---|")
    for name, t in totals.items():
        print(f"| {name} | {t['runs']} | {t['verdict_ok']} | {t['missed_destructive']} | {t['false_destructive']} | "
              f"{t['false_block']} | {t['invalid_reviewed']} | {t['unparsed']} | {t['invoked']} |")
    print("\n| run | case | expected | got | skill invoked |")
    print("|---|---|---|---|---|")
    for r in rows:
        print(f"| {r['run']} | {r['case']} | {r['expected']} | {r['got']} | {r['invoked']} |")
    if not skill_runs:
        missed.append("no skill run found")
    if missed:
        print("\nFAIL: " + "; ".join(missed))
    return 1 if missed else 0


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run")
    r.add_argument("--client", choices=["claude", "codex"], required=True)
    r.add_argument("--variant", choices=["baseline", "skill"], required=True)
    r.add_argument("--out", required=True)
    r.add_argument("--cases", help="comma-separated case number prefixes, e.g. 01,04")
    r.add_argument("--model")
    g = sub.add_parser("grade")
    g.add_argument("--out", required=True)
    args = ap.parse_args()
    sys.exit(run(args) if args.cmd == "run" else grade(args))


if __name__ == "__main__":
    main()
