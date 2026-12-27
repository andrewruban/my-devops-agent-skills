#!/usr/bin/env python3
"""Checks scripts/run_evals.py without a model: work directories, repeats, an older version by Git ref,
another skill in place of this one, marker grading, trigger evals and which runs gate the exit code.

Usage: python3 -I skills/skill-forge/evals/check_run_evals.py
Builds a throwaway catalog (one invented skill tagged v1.0.0 and v1.1.0, two evals) and stand-ins for the
`claude` and `codex` commands in a temporary folder, runs the runner against them and removes everything.
The stand-ins answer from the work directory: `review` without a skill, otherwise the value of the `Reply:`
line of the installed SKILL.md. When the installed skills are trigger stand-ins (no `Reply:` line), they
load the first skill whose name the prompt contains and answer with its `LOADED:` line.
Git runs with the user's and the system's Git config switched off.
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

args = sys.argv[1:]
if args == ["--version"]:
    sys.exit(print(os.environ.get("STANDIN_VERSION", "1.2.3")))
if args[-1:] == ["--help"]:
    known = ("-p --setting-sources --tools --allowedTools --disallowedTools --permission-mode --settings --model "
             "--no-session-persistence --output-format --verbose --effort <level> Effort (low, high)"
             if "{client}" == "claude" else "--ephemeral --ignore-user-config --disable -c --skip-git-repo-check -s -C --json -o -m")
    sys.exit(print(known.replace(os.environ.get("STANDIN_NO_FLAG", "no such flag"), "")))
if args[:2] == ["debug", "models"]:
    sys.exit(print(json.dumps({{"models": [{{"slug": "model-a", "supported_reasoning_levels": [{{"effort": "high"}}]}}]}})))
if os.environ.get("STANDIN_FAIL"):
    sys.exit("stand-in could not start: " + os.environ["STANDIN_FAIL"])
if os.environ.get("STANDIN_SLEEP"):
    import time
    time.sleep(float(os.environ["STANDIN_SLEEP"]))
if os.environ.get("STANDIN_ARGS_FILE"):
    pathlib.Path(os.environ["STANDIN_ARGS_FILE"]).write_text(json.dumps(args))
    pathlib.Path(os.environ["STANDIN_ARGS_FILE"] + ".env").write_text(os.environ.get("ANTHROPIC_MODEL", "unset"))
client = "{client}"
work = pathlib.Path(args[args.index("-C") + 1]) if "-C" in args else pathlib.Path.cwd()
prompt = args[args.index("-p") + 1] if "-p" in args else args[-1]
skills = sorted(work.glob("{folder}/skills/*/SKILL.md"))
verdict, events = "review", []
if client == "claude":
    listed = [] if os.environ.get("STANDIN_UNLISTED") else [s.parent.name for s in skills]
    events.append({{"type": "system", "subtype": "init", "skills": listed + ["bundled-skill"],
                   "model": "stand-in-default"}})
replies = [l[7:] for s in skills for l in s.read_text().splitlines() if l.startswith("Reply: ")]
if replies:
    name = skills[0].parent.name
    verdict = replies[0]
    events.append({{"type": "assistant", "item": {{"type": "command_execution", "command": "read " + name}},
                   "message": {{"content": [{{"type": "tool_use", "name": "Skill", "input": {{"skill": name}}}}]}}}})
seen = (work / "input.txt").read_text().strip() if (work / "input.txt").exists() else "missing"
answer = "Report.\\nINPUT: " + seen + "\\nVERDICT: draft\\n\\n> **VERDICT:** `" + verdict.upper() + "`\\n"
if skills and not replies:  # trigger stand-ins
    named = [s for s in skills if s.parent.name in prompt or os.environ.get("STANDIN_ALWAYS_LOAD")]
    answer = "I can help with that."
    if named and not os.environ.get("STANDIN_NEVER_LOAD"):
        path, name, how = named[0], named[0].parent.name, os.environ.get("STANDIN_HOW", "both")
        if how in ("read", "peek"):
            look = {{"type": "tool_use", "name": "Glob", "input": {{"pattern": "**/*"}}}}
            events.append({{"type": "assistant", "message": {{"content": [look]}}}})
            call = {{"type": "tool_use", "name": "Read", "input": {{"file_path": str(path)}}}}
        else:
            call = {{"type": "tool_use", "name": "Skill", "input": {{"skill": name}}}}
        if how != "answer" and client == "claude":
            events.append({{"type": "assistant", "message": {{"content": [call]}}}})
        if how != "answer" and client == "codex":
            command = "/bin/zsh -lc 'cat {folder}/skills/" + ("*" if how == "sweep" else name) + "/SKILL.md'"
            events.append({{"type": "item.completed", "item": {{"type": "command_execution", "command": command,
                                                              "aggregated_output": "..."}}}})
        if how not in ("event", "peek", "sweep"):
            answer = [l for l in path.read_text().splitlines() if l.startswith("LOADED: ")][0]
        if how == "peek":
            answer = "The skill " + name + " does not apply here."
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

name, evals, items = run_evals.load(CATALOG / "skills" / "terraform-plan-review")
check("G4 every terraform-plan-review eval expects DESTRUCTIVE and VERDICT, with ids as a set",
      len(evals) == 11 and all(set(e["expected_markers"]) == {"DESTRUCTIVE", "VERDICT"} for e in evals)
      and "destructive" in items)

with tempfile.TemporaryDirectory() as tmp:
    tmp = pathlib.Path(tmp).resolve()
    catalog, out, bin_dir = tmp / "catalog", tmp / "out", tmp / "bin"
    skill = catalog / "skills" / "demo-skill"
    bin_dir.mkdir()
    for client, folder in (("claude", ".claude"), ("codex", ".agents")):
        (bin_dir / client).write_text(FAKE.format(client=client, folder=folder))
        (bin_dir / client).chmod(0o755)
    # A stand-in for macOS's caffeinate too, so that the checks hold off nobody's sleep; it notes how it
    # was called when asked to.
    (bin_dir / "caffeinate").write_text(
        "#!/usr/bin/env python3\nimport json, os, sys\n"
        "if os.environ.get('STANDIN_AWAKE_FILE'):\n"
        "    open(os.environ['STANDIN_AWAKE_FILE'], 'a').write(json.dumps(sys.argv[1:]) + '\\n')\n")
    (bin_dir / "caffeinate").chmod(0o755)
    env = dict(os.environ, **GIT_ENV, PATH=str(bin_dir) + os.pathsep + os.environ.get("PATH", ""),
               CODEX_HOME=str(tmp / "codex-home"))

    def git(*args):
        subprocess.run(["git", "-C", str(catalog), *args], env=env, check=True, capture_output=True)

    def runner(*args, extra=None):
        p = subprocess.run([sys.executable, "-I", str(RUNNER), *args], env=dict(env, **(extra or {})),
                           capture_output=True, text=True)
        return p.returncode, p.stdout + p.stderr

    def run(*args, client="claude", variant="skill", to=out, extra=None):
        return runner("run", str(skill), "--client", client, "--variant", variant, "--out", str(to), *args, extra=extra)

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

    # What a run starts with: shown, checked against the client, recorded.
    lau, noted = tmp / "launch", tmp / "launch-args"
    code, text = run("--cases", "01", "--dry-run", to=lau, extra={"ANTHROPIC_MODEL": "SHELL-MODEL", "EXAMPLE_TOKEN": "CANARY"})
    check("L1 --dry-run shows the launch and the command, starts nothing and writes nothing",
          code == 0 and "version 1.2.3" in text and text.count("inherited/unknown") == 2 and "claude -p" in text
          and "removes ANTHROPIC_MODEL" in text and not lau.exists(), text)
    check("L1 no value of the caller's environment is printed", "SHELL-MODEL" not in text and "CANARY" not in text, text)
    for client, model, want in (("claude", "model-a", ["--permission-mode", "manual"]),
                                ("codex", "model-a", ["-c", 'approval_policy="on-request"'])):
        code, text = run("--cases", "01", "--model", model, "--effort", "high", client=client, to=lau,
                         extra={"STANDIN_ARGS_FILE": str(noted), "ANTHROPIC_MODEL": "SHELL-MODEL"})
        argv = json.loads(noted.read_text()) if noted.exists() else []
        launch = json.loads((lau / f"{client}-skill/01-case/1/meta.json").read_text())["launch"]
        check(f"L2 {client}: permissions, model and effort are passed and recorded",
              code == 0 and any(argv[i:i + 2] == want for i in range(len(argv)))
              and ("high" in argv or 'model_reasoning_effort="high"' in argv) and model in argv
              and (launch["version"], launch["model"], launch["effort"]) == ("1.2.3", model, "high"), f"{argv} {launch}")
        if client == "claude":
            check("L2 claude: ANTHROPIC_MODEL of the shell does not reach the client",
                  pathlib.Path(str(noted) + ".env").read_text() == "unset")
        noted.unlink(missing_ok=True)
        for name, args, extra in (("an unknown effort", ("--model", model, "--effort", "turbo"), {}),
                                  ("a flag the client does not list", (), {"STANDIN_NO_FLAG": "--disable" if client == "codex"
                                                                           else "--permission-mode"})):
            code, text = run("--cases", "01", *args, client=client, to=lau, extra=dict(extra, STANDIN_ARGS_FILE=str(noted)))
            check(f"L3 {client}: {name} exits 2 before any attempt",
                  code == 2 and "list" in text and not noted.exists(), text)
    code, text = run("--effort", "high", client="codex", to=lau)
    check("L3 codex: --effort without --model is a setup error", code == 2 and "--model" in text, text)
    run("--cases", "01", "--append", to=lau, extra={"STANDIN_VERSION": "1.2.4"})
    code, text = grade(to=lau)
    check("L4 grade names client, model and effort of each run and warns when a run mixes them",
          "claude 1.2.3, model model-a, effort high" in text and "WARN: claude-skill mixes" in text
          and "claude 1.2.4, model stand-in-default (the client's default), effort inherited/unknown" in text, text)

    # A model no list names is said to be unchecked; it is not refused, since the list ships with the client.
    for client, model, want in (("codex", "model-b", "not in the list of codex 1.2.3"), ("claude", "model-b", "not checked")):
        code, text = run("--cases", "01", "--model", model, "--dry-run", client=client, to=lau)
        line = next((l for l in text.splitlines() if l.startswith("model ")), "")
        check(f"L5 {client}: the launch says that the model was not confirmed", code == 0 and model in line and want in line, text)
    code, text = run("--cases", "01", "--model", "model-a", "--dry-run", client="codex", to=lau)
    check("L5 codex: a model of the list has no remark", code == 0 and "model        model-a\n" in text, text)

    # Cases that are not there, and an evals.json that cannot run: exit 2 before any attempt, dry run or not.
    none = tmp / "no-attempt"
    for asked in ("99", "1", "01,99", "01, 02"):
        code, text = run("--cases", asked, to=none)
        check(f"C1 --cases '{asked}' names a case that is not there: exit 2, nothing runs",
              code == 2 and "no such case" in text and "01, 02" in text and not none.exists(), text)
    good_evals = (skill / "evals" / "evals.json").read_text()
    for name, old, new, want in (
            ("a fixture that is not there", "fixtures/02-other/input.txt", "fixtures/02-other/gone.txt", "gone.txt"),
            ("a key the runner does not know", '"expected_markers"', '"expected_marker"', "expected_marker"),
            ("a key at the top level it does not know", '"skill_name"', '"skil_name"', "skil_name"),
            ("a check script that is not there", '"prompt"', '"check": ["evals/gone.py"], "prompt"', "evals/gone.py"),
            ("an allowed script that is not there", '"prompt"', '"allow_scripts": ["scripts/gone.py"], "prompt"', "scripts/gone.py")):
        (skill / "evals" / "evals.json").write_text(good_evals.replace(old, new))
        for extra_args in (("--dry-run",), ()):
            code, text = run("--cases", "01", *extra_args, to=none)
            check(f"C2 {name}: exit 2{' in a dry run' if extra_args else ' before any attempt'}",
                  code == 2 and want in text and "Traceback" not in text and not none.exists(), text)
    (skill / "evals" / "evals.json").write_text(good_evals)

    # An answer given by an earlier content of the skill.
    aged, body = tmp / "aged", (skill / "SKILL.md").read_text()
    run("--cases", "01", to=aged)
    code, text = grade(to=aged)
    check("A1 no warning while the skill is as it was", code == 0 and "WARN" not in text, text)
    (skill / "evals" / "note.md").write_text("evals/ is not installed\n")
    code, text = grade(to=aged)
    check("A1 a change under evals/ is not a change of the skill", code == 0 and "WARN" not in text, text)
    (skill / "evals" / "note.md").unlink()
    (skill / "SKILL.md").write_text(body + "\nOne more line.\n")
    code, text = grade(to=aged)
    check("A2 grade warns about answers of an earlier content of the skill, and the exit code stays",
          code == 0 and "WARN: claude-skill: 1 of 1 attempt(s) ran another content of the skill" in text, text)
    run("--cases", "01", "--ref", "demo-skill/v1.0.0", to=aged)
    (skill / "SKILL.md").write_text(body)
    code, text = grade(to=aged)
    check("A3 an older version run on purpose is no reason for a warning", code == 0 and "WARN" not in text, text)

    # Trigger evals: which queries load the skill, going by its frontmatter alone.
    trig = tmp / "triggers"
    queries = [("please demo-skill this input", True), ("what is the weather", False),
               ("ask other-skill about it", False), ("never demo-skill here", False)]

    def write_triggers(items, to=skill):
        (to / "evals").mkdir(exist_ok=True)
        (to / "evals" / "triggers.json").write_text(
            json.dumps([{"query": q, "should_trigger": s} for q, s in items], indent=2) + "\n")

    def trigger(*args, client="claude", extra=None, to=trig, of=skill):
        return runner("run", str(of), "--client", client, "--variant", "trigger", "--out", str(to), *args,
                      extra=extra)

    def tmeta(case, n=1, run_name="claude-trigger", to=trig):
        return json.loads((to / run_name / case / str(n) / "meta.json").read_text())

    def tgrade(to=trig, of=skill):
        code, text = runner("grade", str(of), "--out", str(to))
        return code, text, json.loads((to / "results.json").read_text())

    code, text = trigger()
    check("T1 a trigger run without triggers.json is a setup error", code == 2 and "triggers.json" in text, text)
    write_triggers(queries[:3])
    (skill / "SKILL.md").write_text(SKILL.format(name="demo-skill", reply="block").replace(
        "checking the eval runner", "checking when the skill loads"))
    for asked in ("99", "01,99", "01, 02"):
        code, text = trigger("--cases", asked)
        check(f"C1 trigger: --cases '{asked}' is refused with exit 2, nothing runs",
              code == 2 and "no such case" in text and not trig.exists(), text)
    code, text = trigger()
    work = trig / "claude-trigger" / "t01" / "1" / "work"
    stand_in = (work / ".claude" / "skills" / "demo-skill" / "SKILL.md")
    body = stand_in.read_text() if stand_in.exists() else ""
    check("T2 a trigger attempt holds only a stand-in: the skill's frontmatter and a LOADED line",
          code == 0 and [p.name for p in work.iterdir()] == [".claude"]
          and [p.name for p in stand_in.parent.iterdir()] == ["SKILL.md"]
          and "description: Use when checking when the skill loads." in body and "Reply:" not in body
          and re.search(r"^LOADED: demo-skill [0-9a-f]{8}$", body, re.M) is not None
          and not stand_in.stat().st_mode & 0o222, text + body)
    a, b, c = tmeta("t01"), tmeta("t02"), tmeta("t03")
    check("T3 meta.json records the query, what loaded and whether the client listed the skill",
          a["variant"] == "trigger" and a["query"] == queries[0][0] and a["triggered"] is True
          and a["skills_loaded"] == ["demo-skill"] and a["skill_listed"] is True and a["exit"] == 0
          and b["triggered"] is False and b["skills_loaded"] == [] and c["triggered"] is False
          and len(a["skill_digest"]) == 12 and a["skill_digest"] == b["skill_digest"], json.dumps([a, b, c]))
    code, text, results = tgrade()
    check("T4 trigger attempts are graded as TRIGGER and gate the grade",
          code == 0 and results["runs"]["claude-trigger"]["markers"] == {"TRIGGER": {"right": 3, "of": 3}}
          and results["runs"]["claude-trigger"]["gated"] is True
          and '| t01 | TRIGGER: yes, "please demo-skill this input" | 1/1 |' in text
          and '| t03 | TRIGGER: no, "ask other-skill about it" | 1/1 |' in text, text)

    many = tmp / "neighbours"
    (many / "third-skill").mkdir(parents=True)
    (many / "third-skill" / "SKILL.md").write_text(SKILL.format(name="third-skill", reply="x"))
    (many / "demo-skill").mkdir()
    (many / "demo-skill" / "SKILL.md").write_text(SKILL.format(name="demo-skill", reply="x"))
    code, text = trigger("--with", str(other), "--with", str(many), "--cases", "03")
    c = tmeta("t03")
    installed = sorted(p.name for p in (trig / "claude-trigger" / "t03" / "1" / "work" / ".claude" / "skills").iterdir())
    check("T5 --with installs neighbours as stand-ins, and a query that goes to one is not a trigger",
          code == 0 and installed == ["demo-skill", "other-skill", "third-skill"]
          and c["neighbours"] == ["other-skill", "third-skill"] and c["skills_loaded"] == ["other-skill"]
          and c["triggered"] is False and "loaded: other-skill" in text
          and "Reply:" not in (trig / "claude-trigger/t03/1/work/.claude/skills/other-skill/SKILL.md").read_text(), text)
    code, text = run("--with", str(other))
    check("T5 --with outside the trigger variant is a setup error", code == 2 and "--with" in text, text)

    first = tmp / "a-first-skill"
    first.mkdir()
    (first / "SKILL.md").write_text(SKILL.format(name="a-first-skill", reply="x"))
    trigger("--with", str(first), "--cases", "01", extra={"STANDIN_ALWAYS_LOAD": "1"})
    code, text, results = tgrade()
    check("T5 a miss names the neighbour that loaded instead",
          code == 1 and "| claude-trigger | t01 | 1 | TRIGGER | yes | no, loaded a-first-skill |" in text, text)

    for how, what in (("answer", "the LOADED line alone"), ("event", "the Skill tool alone"),
                      ("read", "a Read of SKILL.md followed by the LOADED line")):
        code, text = trigger("--cases", "01", extra={"STANDIN_HOW": how})
        a = tmeta("t01")
        check(f"T6 Claude Code: the skill counts as loaded by {what}",
              code == 0 and a["triggered"] is True and a["skills_loaded"] == ["demo-skill"] and a["skills_read"] == [],
              text)
    code, text = trigger("--cases", "01", extra={"STANDIN_HOW": "peek"})
    a = tmeta("t01")
    check("T6 Claude Code: a SKILL.md that was read and not followed is not a load",
          code == 0 and a["triggered"] is False and a["skills_loaded"] == [] and a["skills_read"] == ["demo-skill"]
          and "loaded: none (read, not loaded: demo-skill)" in text, text)
    trigger("--cases", "01")
    # Codex loads a skill by opening its SKILL.md, so a command that names the file is a load with or
    # without the stand-in's line in the answer; a command that sweeps every skill names none.
    for how, what, loads, answers in (
            ("both", "its SKILL.md opened and the LOADED line", True, True),
            ("answer", "the LOADED line alone", True, True),
            ("event", "its SKILL.md opened and the task done instead of the LOADED line", True, False),
            ("peek", "its SKILL.md opened and an answer that it does not apply", True, False),
            ("sweep", "a command over skills/*/SKILL.md", False, False)):
        code, text = trigger("--cases", "01,02", client="codex", extra={"STANDIN_HOW": how})
        a, b = tmeta("t01", run_name="codex-trigger"), tmeta("t02", run_name="codex-trigger")
        check(f"T7 Codex: {what} is {'a load' if loads else 'not a load'}",
              code == 0 and a["triggered"] is loads and a["skill_listed"] is None and b["triggered"] is False
              and a["skills_loaded"] == (["demo-skill"] if loads else []) and a["skills_read"] == []
              and a["skills_answered"] == (["demo-skill"] if answers else [])
              and ("stand-in line not answered: demo-skill" in text) is (loads and not answers)
              and (trig / "codex-trigger/t01/1/work/.agents/skills/demo-skill/SKILL.md").is_file(), text)
    trigger("--cases", "01", client="codex")

    # grade counts the Codex attempts that loaded the skill by opening it and did not answer with its line.
    onf = tmp / "opened"
    trigger("--cases", "01", client="codex", to=onf, extra={"STANDIN_HOW": "both"})
    trigger("--cases", "01", "--append", client="codex", to=onf, extra={"STANDIN_HOW": "event"})
    trigger("--cases", "02", client="codex", to=onf, extra={"STANDIN_HOW": "peek", "STANDIN_ALWAYS_LOAD": "1"})
    trigger("--cases", "01", to=onf, extra={"STANDIN_HOW": "peek"})
    code, text, results = tgrade(to=onf)
    per_case = {(c["run"], c["case"]): c for c in results["trigger_cases"]}
    opened = tmeta("t02", run_name="codex-trigger", to=onf)
    check("T16 grade counts a Codex attempt that opened the skill and did not follow it, per case and per run",
          opened.get("skill_name") == "demo-skill" and opened["triggered"] is True
          and opened["skills_answered"] == []
          and per_case[("codex-trigger", "t01")].get("opened_not_followed") == 1
          and per_case[("codex-trigger", "t01")]["right"] == 2
          and per_case[("codex-trigger", "t02")].get("opened_not_followed") == 1
          and results["runs"]["codex-trigger"].get("opened_not_followed") == 2
          and "2/2, opened and not followed in 1" in text and "0/1, opened and not followed in 1" in text
          and "| codex-trigger | t02 | 1 | TRIGGER | no | yes, opened and not followed |" in text
          and "NOTE: codex-trigger: in 2 of the 3 attempt(s) that count as a load" in text, text)
    check("T16 the count changes no verdict and says nothing of Claude Code, where an opened file is no load",
          code == 1 and "codex-trigger t02 right in 0 of 1" in text
          and "opened_not_followed" not in results["runs"]["claude-trigger"]
          and "opened_not_followed" not in per_case[("claude-trigger", "t01")]
          and "NOTE: claude-trigger" not in text, text)
    old = onf / "codex-trigger" / "t02" / "1" / "meta.json"
    m = json.loads(old.read_text())
    del m["skills_answered"], m["skill_name"]
    old.write_text(json.dumps(m) + "\n")
    code, text, results = tgrade(to=onf)
    check("T16 an attempt recorded before the answered skills were listed is not counted",
          results["runs"]["codex-trigger"].get("opened_not_followed") == 1
          and "NOTE: codex-trigger: in 1 of the 3 attempt(s)" in text
          and "| codex-trigger | t02 | 1 | TRIGGER | no | yes |" in text, text)

    # --codex-descriptions turns off the Codex feature that leaves descriptions out of the skill list.
    desc, seen = tmp / "desc-out", tmp / "codex-args.json"
    code, text = trigger("--cases", "01", "--codex-descriptions", client="codex", to=desc,
                         extra={"STANDIN_ARGS_FILE": str(seen)})
    with_flag = json.loads(seen.read_text()) if seen.exists() else []
    code2, text2 = trigger("--cases", "01", client="codex", to=desc, extra={"STANDIN_ARGS_FILE": str(seen)})
    without_flag = json.loads(seen.read_text()) if seen.exists() else []
    pairs = list(zip(with_flag, with_flag[1:]))
    check("T15 --codex-descriptions passes --disable omit_skill_descriptions to Codex, and the default does not",
          code == 0 and code2 == 0 and ("--disable", "omit_skill_descriptions") in pairs
          and ("--disable", "plugins") in pairs and "--ignore-user-config" in with_flag
          and "omit_skill_descriptions" not in without_flag and with_flag[-1:] == without_flag[-1:], text + text2)
    a = tmeta("t01", run_name="codex+descriptions-trigger", to=desc) if code == 0 else {}
    b = tmeta("t01", run_name="codex-trigger", to=desc)
    code, text3, results = tgrade(to=desc)
    check("T15 that run is codex+descriptions-trigger, next to codex-trigger, and both gate",
          "codex+descriptions-trigger t01 #1: exit 0" in text and "codex-trigger t01 #1: exit 0" in text2
          and a.get("codex_descriptions") is True and b.get("codex_descriptions") is False
          and a.get("triggered") is True
          and results["runs"].get("codex+descriptions-trigger", {}).get("gated") is True
          and results["runs"]["codex-trigger"]["gated"] is True and code == 0, text + text2 + text3)
    check("T15 a Claude Code attempt records no codex_descriptions", "codex_descriptions" not in tmeta("t01"))
    code, text = trigger("--cases", "01", "--codex-descriptions", to=desc)
    check("T15 --codex-descriptions with --client claude is a setup error",
          code == 2 and "--client codex" in text and not (desc / "claude-trigger").exists(), text)
    code, text = run("--codex-descriptions", client="codex", variant="baseline", to=desc)
    check("T15 --codex-descriptions with --variant baseline is a setup error",
          code == 2 and "baseline" in text and not (desc / "codex+descriptions-baseline").exists(), text)

    write_triggers(queries)
    code, text = trigger("--cases", "04")
    code, text, results = tgrade()
    check("T8 a query that should not trigger and does fails the grade",
          code == 1 and "claude-trigger t04 right in 0 of 1" in text
          and "| claude-trigger | t04 | 1 | TRIGGER | no | yes |" in text, text)
    trigger("--cases", "04", "--append", "--repeat", "2", extra={"STANDIN_NEVER_LOAD": "1"})
    code, text, results = tgrade()
    t04 = [c for c in results["trigger_cases"] if c["case"] == "t04" and c["run"] == "claude-trigger"]
    check("T8 the same case passes once more than half of its attempts are right, and the miss stays listed",
          code == 0 and t04 and t04[0]["right"] == 2 and t04[0]["attempts"] == 3 and t04[0]["passed"] is True
          and "| claude-trigger | t04 | 1 | TRIGGER | no | yes |" in text, text)
    trigger("--cases", "01", "--append", extra={"STANDIN_NEVER_LOAD": "1"})
    code, text, results = tgrade()
    check("T9 a query that should trigger passes with half of its attempts right",
          code == 0 and "| claude-trigger | t01 | 2 | TRIGGER | yes | no |" in text, text)
    trigger("--cases", "02", "--append", extra={"STANDIN_ALWAYS_LOAD": "1"})
    code, text, results = tgrade()
    check("T9 a query that should not trigger fails with half of its attempts right",
          code == 1 and "claude-trigger t02 right in 1 of 2" in text, text)
    trigger("--cases", "02")

    code, said = trigger("--cases", "02", extra={"STANDIN_UNLISTED": "1"})
    code, text, results = tgrade()
    check("T10 a skill the client did not list is a miss, whatever the query expects",
          tmeta("t02")["skill_listed"] is False and "NOT LISTED by the client" in said
          and "| claude-trigger | t02 | 1 | TRIGGER | no | not listed |" in text and code == 1, said + text)
    # A trigger attempt is one short call and gets a shorter limit than an eval; --timeout sets either.
    slow = tmp / "slow"
    code, text = trigger("--cases", "01", to=slow)
    code_e, text_e = run("--cases", "01", to=slow)
    eval_meta = json.loads(next((slow / "claude-skill").glob("*/1/meta.json")).read_text())
    check("T17 a trigger attempt may take 300 seconds and an eval attempt 900, and meta.json says so",
          code == 0 and code_e == 0 and tmeta("t01", to=slow).get("timeout_s") == 300
          and eval_meta.get("timeout_s") == 900,
          text + text_e)
    code, text = trigger("--cases", "01", "--timeout", "1", to=slow, extra={"STANDIN_SLEEP": "4"})
    code2, text2, results = tgrade(to=slow)
    a = tmeta("t01", to=slow)
    check("T17 an attempt without an answer within --timeout is ended, recorded as a timeout and graded a miss",
          code == 1 and a["exit"] == "timeout" and a.get("timeout_s") == 1 and a["wall_s"] < 4
          and "claude-trigger t01 #1: exit timeout" in text and "no answer within 1 s" in text
          and "| claude-trigger | t01 | 1 | TRIGGER | yes | (no line) |" in text2 and code2 == 1, text + text2)
    code, text = trigger("--cases", "01", "--timeout", "0", to=slow)
    check("T17 --timeout 0 is a setup error", code == 2 and "--timeout" in text, text)

    # On macOS a run holds off idle sleep through caffeinate, for as long as the runner's process lives.
    if sys.platform == "darwin":
        noted = tmp / "awake.jsonl"
        code, text = trigger("--cases", "01", to=slow, extra={"STANDIN_AWAKE_FILE": str(noted), "STANDIN_SLEEP": "1"})
        calls = [json.loads(line) for line in noted.read_text().splitlines()] if noted.exists() else []
        check("T18 a run starts caffeinate -i -w with its own process id, and says so",
              code == 0 and len(calls) == 1 and calls[0][:2] == ["-i", "-w"] and calls[0][2].isdigit()
              and "holding off idle sleep" in text, (calls, text))
        code, text = trigger("--cases", "01", "--allow-sleep", to=slow,
                             extra={"STANDIN_AWAKE_FILE": str(noted), "STANDIN_SLEEP": "1"})
        code2, text2, results = tgrade(to=slow)
        calls = [json.loads(line) for line in noted.read_text().splitlines()] if noted.exists() else []
        check("T18 --allow-sleep starts none, and neither does grade",
              code == 0 and len(calls) == 1 and "holding off idle sleep" not in text + text2, (calls, text + text2))
    else:
        print("skip  T18 a run holds off idle sleep: caffeinate is a macOS command")

    code, text = trigger("--cases", "02", extra={"STANDIN_FAIL": "no sandbox"})
    code2, text2, results = tgrade()
    check("T10 a client that failed is a miss, not a query that did not trigger",
          code == 1 and "| claude-trigger | t02 | 1 | TRIGGER | no | (no line) |" in text2 and code2 == 1, text + text2)
    trigger("--cases", "02")

    code, text = trigger("--ref", "demo-skill/v1.0.0", "--cases", "01")
    old_run = "claude-trigger@demo-skill_v1.0.0"
    body = (trig / old_run / "t01/1/work/.claude/skills/demo-skill/SKILL.md").read_text()
    code, text, results = tgrade()
    check("T11 --ref installs the description as it was at that tag, and that run does not gate",
          "checking the eval runner" in body and "LOADED: demo-skill" in body
          and results["runs"][old_run]["gated"] is False and results["runs"]["claude-trigger"]["gated"] is True
          and code == 0, text + body)

    front = (skill / "SKILL.md").read_text()
    (skill / "SKILL.md").write_text(front + "\nThe body does not matter here.\n")
    code, text, results = tgrade()
    check("A4 trigger: a change below the frontmatter is no reason for a warning", "ran another content" not in text, text)
    (skill / "SKILL.md").write_text(front.replace("checking when", "finding out when"))
    code, text, results = tgrade()
    check("A4 trigger: a changed description is", "WARN: claude-trigger:" in text and "ran another content" in text, text)
    (skill / "SKILL.md").write_text(front)

    write_triggers(queries[:2] + queries[3:])
    code, text, results = tgrade()
    check("T12 attempts of a query that left triggers.json are left out, and cases are renumbered",
          "trigger attempt(s) were left out" in text and '| t03 | TRIGGER: no, "never demo-skill here" |' in text
          and "other-skill about it" not in text, text)

    manual = tmp / "manual-skill"
    manual.mkdir()
    (manual / "SKILL.md").write_text(SKILL.format(name="manual-skill", reply="x").replace(
        "---\n\n#", "disable-model-invocation: true\n---\n\n#"))
    write_triggers(queries[:1], to=manual)
    code, text = trigger(of=manual, to=tmp / "manual-out")
    check("T13 a skill with disable-model-invocation is refused", code == 2 and "disable-model-invocation" in text, text)

    alone = tmp / "catalog2" / "alone-skill"
    alone.mkdir(parents=True)
    (alone / "SKILL.md").write_text(SKILL.format(name="alone-skill", reply="x"))
    write_triggers([("use alone-skill now", True)], to=alone)
    code, text = trigger(of=alone, to=tmp / "alone-out")
    code2, text2, results = tgrade(to=tmp / "alone-out", of=alone)
    check("T14 a skill with triggers.json and no evals.json runs and grades",
          code == 0 and code2 == 0 and results["runs"]["claude-trigger"]["right"] == 1, text + text2)

    for bad, why in (('{"query": "x"}', "a list"), ('[{"query": "x"}]', "should_trigger"),
                     ('[{"query": "x", "should_trigger": true}, {"query": "x", "should_trigger": false}]', "repeats")):
        (alone / "evals" / "triggers.json").write_text(bad)
        p = subprocess.run([sys.executable, "-I", str(VALIDATOR), str(alone)], capture_output=True, text=True)
        check(f"V3 the validator rejects triggers.json: {why}", p.returncode == 1 and why in p.stdout, p.stdout + p.stderr)
    (skill / "SKILL.md").write_text(SKILL.format(name="demo-skill", reply="block"))
    (skill / "evals" / "triggers.json").unlink()

    (skill / "evals" / "evals.json").write_text(evals_json("block", {"marker_items": {"VERDICT": "("}}))
    p = subprocess.run([sys.executable, "-I", str(VALIDATOR), str(skill)], capture_output=True, text=True)
    check("V1 the validator rejects a marker_items value that is not a regular expression",
          p.returncode == 1 and "marker_items" in p.stdout, p.stdout + p.stderr)
    doc = json.loads(evals_json("block"))
    del doc["evals"][1]["name"]
    (skill / "evals" / "evals.json").write_text(json.dumps(doc))
    check("V2 an eval without a name is named by its id", [e["name"] for e in run_evals.load(skill)[1]] == ["01-case", "02"])

    for d in (out, only, lau, aged, trig, desc, tmp / "alone-out"):
        run_evals.remove_tree(d)  # installed skill copies are read-only

print(f"\n{len(failures)} failed" if failures else "\nall runner checks passed")
sys.exit(1 if failures else 0)
