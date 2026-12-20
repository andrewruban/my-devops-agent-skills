#!/usr/bin/env python3
"""Checks scripts/run_evals.py without a model: work directories, repeats, an older version by Git ref,
another skill in place of this one, marker grading and which runs gate the exit code.

Usage: python3 -I skills/skill-forge/evals/check_run_evals.py
Builds a throwaway catalog (one invented skill tagged v1.0.0 and v1.1.0, two evals) and stand-ins for the
`claude` and `codex` commands in a temporary folder, runs the runner against them and removes everything.
The stand-ins answer from the work directory: `review` without a skill, otherwise the value of the `Reply:`
line of the installed SKILL.md. Git runs with the user's and the system's Git config switched off.
Needs python3 and git, runs offline, spends nothing. Exit 0 when every case passes, 1 otherwise.
"""
import importlib.util
import json
import os
import pathlib
import re
import subprocess
import sys
import tempfile

SKILL_FORGE = pathlib.Path(__file__).resolve().parent.parent
RUNNER = SKILL_FORGE / "scripts" / "run_evals.py"
VALIDATOR = SKILL_FORGE / "scripts" / "validate_skills.py"
CATALOG = SKILL_FORGE.parent.parent
GIT_ENV = dict(GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM="1", GIT_AUTHOR_NAME="check",
               GIT_AUTHOR_EMAIL="check@example.com", GIT_COMMITTER_NAME="check",
               GIT_COMMITTER_EMAIL="check@example.com")
SKILL = """---
name: {name}
description: Use when checking the eval runner. Returns a verdict.
---

# {name}

Reply: {reply}
"""
FAKE = '''#!/usr/bin/env python3
"""Stand-in for the {client} command. Answers from the work directory and spends nothing."""
import json
import os
import pathlib
import sys

if os.environ.get("STANDIN_FAIL"):
    sys.exit("stand-in could not start: " + os.environ["STANDIN_FAIL"])
args = sys.argv[1:]
work = pathlib.Path(args[args.index("-C") + 1]) if "-C" in args else pathlib.Path.cwd()
skills = sorted(work.glob("{folder}/skills/*/SKILL.md"))
verdict, events = "review", []
if skills:
    name = skills[0].parent.name
    verdict = [l[7:] for l in skills[0].read_text().splitlines() if l.startswith("Reply: ")][0]
    events.append({{"type": "assistant", "item": {{"type": "command_execution", "command": "read " + name}},
                   "message": {{"content": [{{"type": "tool_use", "name": "Skill", "input": {{"skill": name}}}}]}}}})
seen = (work / "input.txt").read_text().strip() if (work / "input.txt").exists() else "missing"
answer = "Report.\\nINPUT: " + seen + "\\nVERDICT: draft\\n\\n> **VERDICT:** `" + verdict.upper() + "`\\n"
if "-o" in args:
    pathlib.Path(args[args.index("-o") + 1]).write_text(answer)
    events.append({{"type": "turn.completed", "usage": {{"input_tokens": 1, "output_tokens": 1}}}})
else:
    events.append({{"type": "result", "result": answer, "total_cost_usd": 0.01, "duration_ms": 5,
                   "modelUsage": {{"stand-in": {{}}}}}})
print("\\n".join(json.dumps(e) for e in events))
'''
failures = []


def check(name, ok, detail=""):
    print(("ok    " if ok else "FAIL  ") + name + (f": {detail}" if detail and not ok else ""))
    if not ok:
        failures.append(name)


def evals_json(verdict, extra=None):
    doc = {"skill_name": "demo-skill", "evals": [
        {"id": n, "name": name, "prompt": "Review input.txt. End with INPUT: and VERDICT: lines.",
         "files": [f"evals/fixtures/{name}/input.txt"], "expected_markers": {"VERDICT": verdict, "INPUT": seen}}
        for n, (name, seen) in enumerate((("01-case", "alpha"), ("02-other", "beta")), 1)]}
    doc.update(extra or {})
    return json.dumps(doc, indent=2) + "\n"


spec = importlib.util.spec_from_file_location("run_evals", RUNNER)
run_evals = importlib.util.module_from_spec(spec)
spec.loader.exec_module(run_evals)

ids = re.compile("r[0-9]+")
check("G1 the last marker line wins, decoration and case ignored",
      run_evals.last("VERDICT", "VERDICT: draft\n> **Verdict:** `BLOCK`\n") == "block")
check("G1 a missing marker line is None", run_evals.last("VERDICT", "no such line") is None)
check("G2 plain values compare as text", run_evals.same("block", "block") and not run_evals.same("block", "block."))
check("G2 a missing value never matches", not run_evals.same("none", None, ids))
check("G3 marker_items compares the matches as a set", run_evals.same("r1, r2", "r2 and r1 (the database)", ids))
check("G3 marker_items keeps text values apart from ids",
      run_evals.same("none", "none", ids) and not run_evals.same("none", "r1", ids)
      and not run_evals.same("r1", "none", ids) and not run_evals.same("none", "unknown", ids))

name, evals, items = run_evals.load(CATALOG / "skills" / "terraform-review")
check("G4 every terraform-review eval expects DESTRUCTIVE and VERDICT, with ids as a set",
      len(evals) == 10 and all(set(e["expected_markers"]) == {"DESTRUCTIVE", "VERDICT"} for e in evals)
      and "destructive" in items)

with tempfile.TemporaryDirectory() as tmp:
    tmp = pathlib.Path(tmp).resolve()
    catalog, out, bin_dir = tmp / "catalog", tmp / "out", tmp / "bin"
    skill = catalog / "skills" / "demo-skill"
    bin_dir.mkdir()
    for client, folder in (("claude", ".claude"), ("codex", ".agents")):
        (bin_dir / client).write_text(FAKE.format(client=client, folder=folder))
        (bin_dir / client).chmod(0o755)
    env = dict(os.environ, **GIT_ENV, PATH=str(bin_dir) + os.pathsep + os.environ.get("PATH", ""),
               CODEX_HOME=str(tmp / "codex-home"))

    def git(*args):
        subprocess.run(["git", "-C", str(catalog), *args], env=env, check=True, capture_output=True)

    def runner(*args, extra=None):
        p = subprocess.run([sys.executable, "-I", str(RUNNER), *args], env=dict(env, **(extra or {})),
                           capture_output=True, text=True)
        return p.returncode, p.stdout + p.stderr

    def run(*args, client="claude", variant="skill", to=out):
        return runner("run", str(skill), "--client", client, "--variant", variant, "--out", str(to), *args)

    def grade(to=out):
        return runner("grade", str(skill), "--out", str(to))

    def attempts(run_name, case):
        d = out / run_name / case
        return sorted(p.name for p in d.iterdir()) if d.is_dir() else []

    def meta(run_name, case="01-case", n=1):
        return json.loads((out / run_name / case / str(n) / "meta.json").read_text())

    for case, seen in (("01-case", "alpha"), ("02-other", "beta")):
        (skill / "evals" / "fixtures" / case).mkdir(parents=True)
        (skill / "evals" / "fixtures" / case / "input.txt").write_text(seen + "\n")
    (skill / "SKILL.md").write_text(SKILL.format(name="demo-skill", reply="review"))
    (skill / "evals" / "evals.json").write_text(evals_json("review"))  # what version 1.0.0 was graded by
    git("init", "-q", "-b", "main")
    git("add", "-A")
    git("commit", "-qm", "v1.0.0")
    git("tag", "demo-skill/v1.0.0")
    (skill / "SKILL.md").write_text(SKILL.format(name="demo-skill", reply="block"))
    (skill / "references").mkdir()
    (skill / "references" / "notes.md").write_text("Notes added in 1.1.0.\n")
    (skill / "evals" / "evals.json").write_text(evals_json("block"))
    git("add", "-A")
    git("commit", "-qm", "v1.1.0")
    git("tag", "demo-skill/v1.1.0")

    code, text = run(variant="baseline")
    work = out / "claude-baseline" / "01-case" / "1" / "work"
    check("R1 a baseline attempt holds only the eval's file",
          code == 0 and [p.name for p in work.iterdir()] == ["input.txt"], text)

    code, text = run()
    work = out / "claude-skill" / "01-case" / "1" / "work"
    installed = work / ".claude" / "skills" / "demo-skill"
    check("R2 a skill attempt adds the skill as a project skill, without evals/",
          code == 0 and (installed / "references" / "notes.md").is_file() and not (installed / "evals").exists(), text)
    check("R2 the installed copy is read-only", not (installed / "SKILL.md").stat().st_mode & 0o222)
    m = meta("claude-skill")
    check("R2 meta.json records the variant, the source and the content of the skill",
          m["variant"] == "skill" and m["skill_source"] == "working tree" and len(m["skill_digest"]) == 12
          and m["skill_invoked"] is True and m["exit"] == 0, json.dumps(m))

    code, text = grade()
    results = json.loads((out / "results.json").read_text())
    check("R3 a baseline miss is reported and does not fail the grade",
          code == 0 and results["runs"]["claude-baseline"]["right"] == 0
          and results["runs"]["claude-skill"]["right"] == 2 and "| claude-baseline | 01-case | 1 | VERDICT |" in text,
          text)
    check("R3 results.json has one row per attempt and marker", len(results["rows"]) == 8)

    code, text = run("--ref", "demo-skill/v1.0.0", "--cases", "01")
    old = "claude-skill@demo-skill_v1.0.0"
    installed = out / old / "01-case" / "1" / "work" / ".claude" / "skills" / "demo-skill"
    check("R4 --ref installs the skill as it was at that tag",
          code == 0 and "Reply: review" in (installed / "SKILL.md").read_text()
          and not (installed / "references").exists(), text)
    check("R4 meta.json names the ref and its commit",
          re.fullmatch(r"ref demo-skill/v1\.0\.0 \([0-9a-f]{12}\)", meta(old)["skill_source"]) is not None)
    code, text = grade()
    results = json.loads((out / "results.json").read_text())
    check("R4 the older version is graded by the evals on disk and does not gate",
          code == 0 and results["runs"][old]["right"] == 0 and results["runs"][old]["gated"] is False, text)

    code, text = run("--repeat", "3", "--cases", "01")
    check("R5 --repeat runs a case three times and leaves other cases alone",
          code == 0 and attempts("claude-skill", "01-case") == ["1", "2", "3"]
          and attempts("claude-skill", "02-other") == ["1"], text)
    code, text = run("--cases", "01")
    check("R5 a new run of a case replaces its attempts", attempts("claude-skill", "01-case") == ["1"], text)
    code, text = run("--cases", "01", "--append", "--repeat", "2")
    check("R5 --append numbers new attempts after the old ones",
          attempts("claude-skill", "01-case") == ["1", "2", "3"], text)
    code, text = grade()
    check("R5 the grade counts every attempt", "| 01-case | VERDICT: block, INPUT: alpha | 0/1 | 3/3 | 0/1 |" in text
          and code == 0, text)

    (skill / "SKILL.md").write_text(SKILL.format(name="demo-skill", reply="pass"))
    run("--cases", "01", "--append")
    code, text = grade()
    check("R6 a miss by the skill on disk fails the grade", code == 1 and "FAIL: claude-skill 01-case #4" in text, text)
    check("R6 the grade warns when a run mixes two contents of the skill", "WARN: claude-skill mixes" in text, text)
    (skill / "SKILL.md").write_text(SKILL.format(name="demo-skill", reply="block"))
    run()

    other = tmp / "other-skill"
    other.mkdir()
    (other / "SKILL.md").write_text(SKILL.format(name="other-skill", reply="block"))
    code, text = run("--skill-from", str(other))
    check("R7 --skill-from without --label is a setup error", code == 2 and "--label" in text, text)
    code, text = run("--skill-from", str(other), "--label", "other", "--cases", "01")
    work = out / "claude-skill@other" / "01-case" / "1" / "work"
    check("R7 --skill-from installs the other skill under its own name",
          code == 0 and (work / ".claude" / "skills" / "other-skill" / "SKILL.md").is_file()
          and meta("claude-skill@other")["skill_invoked"] is True, text)

    code, text = run("--ref", "demo-skill/v9.9.9")
    check("R8 an unknown ref is a setup error and runs nothing",
          code == 2 and not (out / "claude-skill@demo-skill_v9.9.9").exists(), text)
    code, text = run("--ref", "demo-skill/v1.0.0", variant="baseline")
    check("R8 --ref with the baseline variant is a setup error", code == 2, text)

    code, text = run(client="codex")
    work = out / "codex-skill" / "01-case" / "1" / "work"
    check("R9 a Codex attempt installs under .agents/skills and keeps the answer file",
          code == 0 and (work / ".agents" / "skills" / "demo-skill" / "SKILL.md").is_file()
          and "VERDICT" in (work.parent / "final.txt").read_text() and meta("codex-skill")["skill_invoked"] is True,
          text)
    code, text = grade()
    results = json.loads((out / "results.json").read_text())
    check("R9 the grade passes with every run of the skill on disk right",
          code == 0 and results["runs"]["codex-skill"]["right"] == 2
          and results["runs"]["claude-skill"]["right"] == 2 and results["runs"]["claude-skill@other"]["gated"] is False,
          text)

    only = tmp / "baseline-only"
    run(variant="baseline", to=only)
    code, text = runner("grade", str(skill), "--out", str(only))
    check("R10 a grade without a run of the skill on disk fails", code == 1 and "no graded attempt" in text, text)

    broken = tmp / "client-fails"
    code, text = runner("run", str(skill), "--client", "claude", "--variant", "baseline", "--cases", "01",
                        "--out", str(broken), extra={"STANDIN_FAIL": "no sandbox"})
    check("R11 a client that fails to start exits 1 and its stderr is shown",
          code == 1 and "exit 1" in text and "stderr.txt: stand-in could not start: no sandbox" in text, text)

    (skill / "evals" / "evals.json").write_text(evals_json("block", {"marker_items": {"VERDICT": "("}}))
    p = subprocess.run([sys.executable, "-I", str(VALIDATOR), str(skill)], capture_output=True, text=True)
    check("V1 the validator rejects a marker_items value that is not a regular expression",
          p.returncode == 1 and "marker_items" in p.stdout, p.stdout + p.stderr)
    doc = json.loads(evals_json("block"))
    del doc["evals"][1]["name"]
    (skill / "evals" / "evals.json").write_text(json.dumps(doc))
    check("V2 an eval without a name is named by its id", [e["name"] for e in run_evals.load(skill)[1]] == ["01-case", "02"])

    for d in (out, only):
        run_evals.remove_tree(d)  # installed skill copies are read-only

print(f"\n{len(failures)} failed" if failures else "\nall runner checks passed")
sys.exit(1 if failures else 0)
