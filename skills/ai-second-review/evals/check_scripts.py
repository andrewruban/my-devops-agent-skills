#!/usr/bin/env python3
"""Checks the two scripts of ai-second-review and the files they and the run commands read.

Usage: python3 -I skills/ai-second-review/evals/check_scripts.py
check-answer.py: the line and exit code for a valid answer and for each way an answer can be wrong.
extract-agy.py: each shape of `agy --output-format json` output it accepts or rejects, and that a failed
run never leaves an older answer behind. response-schema.json, agy-settings-ro.json and
request-template.md: what SKILL.md says about them. Every answer here is invented.
codex-review.py: what it passes to `codex`, a stand-in at the front of PATH that records its calls, and that it
does not start a review when the sandbox does not hold. scripts/check-codex-review.py tries the real sandbox.
Works in a temporary folder and calls neither the real `codex` nor `agy`. Needs python3, runs offline.
Exit 0 when every case passes, 1 otherwise.
"""
import copy
import json
import os
import pathlib
import re
import subprocess
import sys
import tempfile

SKILL = pathlib.Path(__file__).resolve().parent.parent
CHECK, EXTRACT = SKILL / "check-answer.py", SKILL / "extract-agy.py"
ANSWER = {
    "verdict": "GO_WITH_CHANGES",
    "summary": "The plan for service-a is complete; step 3 has no rollback.",
    "findings": [
        {"id": "R-1", "severity": "High", "location": "plan.md step 3", "claim": "No rollback for the cache switch",
         "evidence": "plan.md lines 40-52 name no way back", "fix": "Add the command that points service-a at the old cache"},
        {"id": "R-2", "severity": "Nit", "location": "plan.md:7", "claim": "PROJ-1234 is linked twice",
         "evidence": "plan.md:7 and plan.md:9", "fix": "Drop one link"},
    ],
    "answers": [{"question": 1, "choice": "(а)", "reason": "The other clusters at example.com do the same"}],
    "missing": ["the values file of service-a"],
    "not_verified": ["whether the old cache still accepts writes"],
}
DENIED = [{"tool": "command", "input": "rg -n cache /repo/service-a"}]
failures, total = [], 0


def check(name, ok, detail=""):
    global total
    total += 1
    print(("ok    " if ok else "FAIL  ") + name + (f": {detail}" if detail and not ok else ""))
    if not ok:
        failures.append(name)


def changed(**fields):
    answer = copy.deepcopy(ANSWER)
    answer.update(fields)
    return answer


with tempfile.TemporaryDirectory() as tmp:
    tmp = pathlib.Path(tmp).resolve()
    count = 0

    def answer_file(content):
        global count
        count += 1
        path = tmp / f"answer-{count}.json"
        path.write_text(content if isinstance(content, str) else json.dumps(content, ensure_ascii=False), encoding="utf-8")
        return path

    def run(script, *args):
        r = subprocess.run([sys.executable, "-I", str(script), *map(str, args)], capture_output=True, text=True, encoding="utf-8")
        return r, r.stdout.strip()

    def answer_case(name, content, expected, code=1):
        r, out = run(CHECK, answer_file(content))
        check(name, r.returncode == code and out.startswith(expected) and len(out.splitlines()) == 1
              and r.stderr == "", f"exit {r.returncode}: {out} {r.stderr}")

    # check-answer.py
    answer_case("A1 a valid answer prints its verdict and the number of findings",
                ANSWER, "OK GO_WITH_CHANGES findings=2", code=0)
    answer_case("A2 an answer with no findings, answers, missing or not_verified is valid",
                changed(verdict="GO", findings=[], answers=[], missing=[], not_verified=[]), "OK GO findings=0", code=0)
    r, out = run(CHECK, tmp / "no-such-answer.json")
    check("A3 a missing answer file is a FAIL line and exit 1",
          r.returncode == 1 and out.startswith("FAIL not json") and r.stderr == "", f"exit {r.returncode}: {out} {r.stderr}")
    answer_case("A4 an empty answer file", "", "FAIL not json")
    answer_case("A5 prose in place of JSON", "Looks good to me. GO.", "FAIL not json")
    answer_case("A6 a JSON list in place of the object", [ANSWER], "FAIL $: not an object")
    answer_case("A7 a required key is missing",
                {k: v for k, v in ANSWER.items() if k != "not_verified"}, "FAIL $: missing 'not_verified'")
    answer_case("A8 a verdict outside the three allowed", changed(verdict="APPROVED"), "FAIL $.verdict: 'APPROVED' not in")
    answer_case("A9 a key the schema does not have", changed(confidence="high"), "FAIL $: unexpected ['confidence']")
    finding = dict(ANSWER["findings"][0], severity="Critical")
    answer_case("A10 a finding with a severity outside the five allowed",
                changed(findings=[ANSWER["findings"][1], finding]), "FAIL $.findings[1].severity: 'Critical' not in")
    finding = {k: v for k, v in ANSWER["findings"][0].items() if k != "evidence"}
    answer_case("A11 a finding without evidence", changed(findings=[finding]), "FAIL $.findings[0]: missing 'evidence'")
    for label, number in (("a string", "1"), ("true", True), ("a fraction", 1.5)):
        answer_case(f"A12 a question number that is {label}",
                    changed(answers=[dict(ANSWER["answers"][0], question=number)]),
                    "FAIL $.answers[0].question: not an integer")
    answer_case("A13 findings that are not a list", changed(findings="none"), "FAIL $.findings: not an array")
    r, out = run(CHECK)
    check("A14 no argument prints the usage and exits 1", r.returncode == 1 and out.startswith("FAIL usage"), out + r.stderr)

    # extract-agy.py
    def extract(name, raw, stale=True):
        """Runs extract-agy.py on `raw`, with an answer of an earlier run already in place."""
        global count
        count += 1
        raw_path, out_path = tmp / f"{count}.agy-raw.json", tmp / f"{count}.agy.json"
        if raw is not None:
            raw_path.write_text(raw if isinstance(raw, str) else json.dumps(raw, ensure_ascii=False), encoding="utf-8")
        if stale:
            out_path.write_text(json.dumps(changed(summary="the answer of an earlier run")), encoding="utf-8")
        r, out = run(EXTRACT, raw_path, out_path)
        written = json.loads(out_path.read_text(encoding="utf-8")) if out_path.exists() else None
        return r, out, written, out_path

    def rejected(name, raw, expected):
        r, out, written, _ = extract(name, raw)
        check(name, r.returncode == 1 and out.startswith(expected) and len(out.splitlines()) == 1
              and written is None and r.stderr == "", f"exit {r.returncode}: {out} {r.stderr}; answer file: {written}")

    r, out, written, path = extract("X1", {"status": "SUCCESS", "structured_output": ANSWER, "response": ""})
    check("X1 structured_output is written as the answer, in place of an older one",
          r.returncode == 0 and out == "" and written == ANSWER, f"exit {r.returncode}: {out} {r.stderr}")
    r2, out2 = run(CHECK, path)
    check("X2 the extracted answer passes check-answer.py",
          r2.returncode == 0 and out2 == "OK GO_WITH_CHANGES findings=2", out2 + r2.stderr)
    check("X3 Cyrillic in the answer is kept as text, not as \\u escapes", "(а)" in path.read_text(encoding="utf-8"), path.read_text(encoding="utf-8")[:300])
    r, out, written, _ = extract("X4", {"status": "SUCCESS", "response": "\n" + json.dumps(ANSWER) + "\n"}, stale=False)
    check("X4 without structured_output, a response that holds the JSON is the answer",
          r.returncode == 0 and out == "" and written == ANSWER, f"exit {r.returncode}: {out} {r.stderr}")
    r, out, written, _ = extract("X5", {"status": "SUCCESS", "structured_output": ANSWER, "denied_actions": DENIED})
    check("X5 an answer from a run with denied commands is written, with a WARN denied line",
          r.returncode == 0 and out.startswith("WARN denied") and "rg -n cache" in out and written == ANSWER,
          f"exit {r.returncode}: {out} {r.stderr}")
    rejected("X6 no answer after a denied command: FAIL denied, and no answer file",
             {"status": "SUCCESS", "response": "", "denied_actions": DENIED}, "FAIL denied")
    rejected("X7 no answer and nothing denied: FAIL empty response",
             {"status": "SUCCESS", "response": "  \n", "structured_output": None}, "FAIL empty response")
    rejected("X8 a response that is prose", {"status": "SUCCESS", "response": "I could not read the request."},
             "FAIL not json")
    rejected("X9 a status other than SUCCESS, even with an answer in it",
             {"status": "ERROR", "structured_output": ANSWER}, "FAIL status ERROR")
    fenced = "```json\n" + json.dumps(ANSWER, ensure_ascii=False, indent=2) + "\n```"
    r, out, written, _ = extract("X16", {"status": "SUCCESS", "response": fenced})
    check("X16 a response that wraps the JSON in a Markdown code fence is the answer",
          r.returncode == 0 and out == "" and written == ANSWER, f"exit {r.returncode}: {out} {r.stderr}")
    rejected("X10 output that is a JSON list", [{"status": "SUCCESS"}], "FAIL not an object")
    rejected("X11 output that is not JSON, as after a timeout", '{"status": "SUCC', "FAIL not json")
    rejected("X12 empty output", "", "FAIL not json")
    rejected("X13 no raw file at all", None, "FAIL not json")
    rejected("X14 a response that is not text", {"status": "SUCCESS", "response": {"text": "GO"}}, "FAIL not json")
    r, out = run(EXTRACT, tmp / "only-one-argument.json")
    check("X15 one argument prints the usage and exits 1", r.returncode == 1 and out.startswith("FAIL usage"), out + r.stderr)

# codex-review.py, with a stand-in for `codex`: MODE says how its `sandbox` behaves.
STAND_IN = """#!/bin/sh
case $1 in
sandbox)
  for last; do :; done
  case "$MODE $*" in
    broken*) echo "unknown subcommand" >&2; exit 2 ;;
    leaky*/bin/cat*) cat "$last" ;;
    *"/bin/cat"*) echo "Operation not permitted" >&2; exit 1 ;;
  esac ;;
debug) echo '{"models": [{"slug": "example-model", "supported_reasoning_levels": [{"effort": "low"}, {"effort": "high"}]}]}' ;;
exec) shift; printf '%s\\n' "$@" > "$CALLS"; cat > "$CALLS.stdin"; exit 7 ;;
esac
"""
REVIEW = SKILL / "codex-review.py"
with tempfile.TemporaryDirectory() as tmp:
    tmp = pathlib.Path(tmp).resolve()
    for d in ("bin", "home", "repo", 'other "repo"'):
        (tmp / d).mkdir()
    (tmp / "bin" / "codex").write_text(STAND_IN)
    (tmp / "bin" / "codex").chmod(0o755)
    calls = tmp / "calls"

    def review(mode, *args, path=None):
        for p in tmp.glob("calls*"):
            p.unlink()
        env = dict(os.environ, PATH=path or f"{tmp / 'bin'}:{os.environ['PATH']}", HOME=str(tmp / "home"), MODE=mode,
                   CALLS=str(calls))
        r = subprocess.run([sys.executable, "-I", str(REVIEW), *map(str, args)], capture_output=True, text=True,
                           env=env, input="the request", cwd=tmp)
        return r, calls.read_text().splitlines() if calls.exists() else None

    full = ("--root", "repo", "--read", 'other "repo"', "--schema", "s.json", "--out", "a.json")
    r, argv = review("good", *full)
    check("R1 the request reaches Codex on stdin and its exit code comes back",
          r.returncode == 7 and argv is not None and argv[-1] == "-"
          and (tmp / "calls.stdin").read_text() == "the request", f"exit {r.returncode}: {argv} {r.stderr}")
    argv = argv or []
    text = "\n".join(argv)
    check("R2 Codex gets the profile and no older sandbox setting, which would switch the profile off",
          'default_permissions="review"' in argv and "permissions.review.network={enabled=false}" in argv
          and not {"-s", "--sandbox", "--add-dir"} & set(argv) and "sandbox_mode" not in text, text)
    check("R3 the user's config, plugins and connectors stay out",
          "--ignore-user-config" in argv and argv.count("--disable") == 2 and {"plugins", "apps"} <= set(argv), text)
    check("R4 the profile reads the workspace, not /tmp, and not secret-shaped files",
          all(s in text for s in ('":slash_tmp"="deny"', '"."="read"', '"**/*.env"="deny"', '"**/*.tfstate"="deny"')), text)
    check("R5 a folder given with --read is quoted for TOML",
          f'permissions.review.workspace_roots={{"{tmp}/other \\"repo\\""=true}}' in argv, text)
    check("R6 web search is cached unless --live-search asks for more, and no model is named",
          'web_search="cached"' in argv and "-m" not in argv, text)
    r, argv = review("good", *full, "--live-search", "--model", "example-model")
    check("R7 --live-search and --model are passed on", 'web_search="live"' in argv and argv[argv.index("-m") + 1] == "example-model", str(argv))
    for mode, why in (("leaky", "read a file outside"), ("broken", "cannot list the root")):
        r, argv = review(mode, *full)
        check(f"R8 {mode} sandbox: exit 3 and Codex is not started",
              r.returncode == 3 and argv is None and why in r.stderr, f"exit {r.returncode}: {argv} {r.stderr}")
    r, argv = review("good", "--root", "repo", "--check")
    check("R9 --check starts no review", r.returncode == 0 and argv is None and r.stdout.startswith("ok"), r.stdout + r.stderr)
    for name, args in (("the home folder", ("--root", "home", *full[2:])), ("a folder above it", ("--root", "repo", "--read", ".", *full[4:])),
                       ("a folder that is not there", ("--root", "gone", *full[2:])), ("no --out", full[:-2])):
        r, argv = review("good", *args)
        check(f"R10 {name} is refused with exit 2", r.returncode == 2 and argv is None, f"exit {r.returncode}: {r.stderr}")
    r, argv = review("good", *full, path="/nonexistent")
    check("R11 no codex on PATH: exit 2", r.returncode == 2 and "not on PATH" in r.stderr, r.stderr)
    r, argv = review("good", *full, "--model", "example-model", "--effort", "high")
    check("R14 the approval policy is explicit and a listed effort is passed on",
          argv is not None and {'approval_policy="on-request"', 'model_reasoning_effort="high"'} <= set(argv), str(argv))
    for name, args in (("an effort Codex does not list", ("--model", "example-model", "--effort", "turbo")),
                       ("an effort without a model", ("--effort", "high"))):
        r, argv = review("good", *full, *args)
        check(f"R15 {name} is refused with exit 2", r.returncode == 2 and argv is None, f"exit {r.returncode}: {r.stderr}")
    for model, told in (("example-model", False), ("other-model", True)):
        r, argv = review("good", *full, "--model", model, "--dry-run")
        check(f"R17 --model {model}: {'said to be missing from' if told else 'found in'} the list of Codex",
              r.returncode == 0 and ("is not in the list" in r.stderr) is told, r.stdout + r.stderr)
    r, argv = review("good", *full, "--dry-run")
    check("R16 --dry-run prints the command and what is inherited, and starts no review",
          r.returncode == 0 and argv is None and "--ignore-user-config" in r.stdout
          and r.stdout.count("inherited/unknown") == 2, r.stdout + r.stderr)

twin = SKILL.parent / "evidence-research" / "scripts" / "codex-review.py"
check("R12 the copy in evidence-research is the same file", twin.is_file() and twin.read_bytes() == REVIEW.read_bytes())
for name, path in (("ai-second-review", SKILL), ("evidence-research", SKILL.parent / "evidence-research")):
    blocks = "".join(re.findall(r"^```bash\n(.*?)^```", (path / "SKILL.md").read_text(encoding="utf-8"), re.M | re.S))
    check(f"R13 {name} starts Codex only through codex-review.py",
          "codex-review.py" in blocks and not re.search(r"\bcodex\s+(?:--?\w\S*\s+)*exec\b", blocks))

# The files the scripts and the run commands read.
skill_md = (SKILL / "SKILL.md").read_text(encoding="utf-8")
try:
    schema = json.loads((SKILL / "response-schema.json").read_text(encoding="utf-8"))
except ValueError as e:
    schema = None
    check("F1 response-schema.json parses", False, str(e))
if schema is not None:
    def nodes(node):
        yield node
        for sub in list(node.get("properties", {}).values()) + ([node["items"]] if "items" in node else []):
            yield from nodes(sub)

    types = {n.get("type") for n in nodes(schema)}
    check("F1 response-schema.json uses only the types check-answer.py checks",
          types <= {"object", "array", "string", "integer"}, str(types))
    strict = all(n.get("additionalProperties") is False and set(n.get("required", [])) == set(n["properties"])
                 for n in nodes(schema) if n.get("type") == "object")
    check("F2 every object in the schema requires all of its keys and allows no other, as `codex --output-schema` needs",
          strict)
    check("F3 the schema has the fields SKILL.md presents",
          schema["properties"]["verdict"]["enum"] == ["GO", "GO_WITH_CHANGES", "NO_GO"]
          and {"summary", "findings", "answers", "missing", "not_verified"} <= set(schema["properties"])
          and {"choice", "reason"} <= set(schema["properties"]["answers"]["items"]["properties"]))
try:
    allow = json.loads((SKILL / "agy-settings-ro.json").read_text(encoding="utf-8"))["permissions"]["allow"]
except (ValueError, KeyError, TypeError) as e:
    allow = None
    check("F4 agy-settings-ro.json parses and has permissions.allow", False, repr(e))
if allow is not None:
    named = re.search(r"allows only `([a-z ]+)`", skill_md)
    check("F4 agy-settings-ro.json allows exactly the read-only commands SKILL.md names",
          named is not None and allow == [f"command({c})" for c in named.group(1).split()], f"{allow} vs {named}")
template = (SKILL / "request-template.md").read_text(encoding="utf-8")
sections = re.findall(r"^## (\d)\. ", template, re.M)
check("F5 request-template.md has sections 1 to 7 and a placeholder in each of 2 to 6",
      sections == list("1234567")
      and all("{{" in part for part in re.split(r"^## \d\. ", template, flags=re.M)[2:7]), str(sections))
check("F6 the template limits the shell to the commands the settings allow",
      allow is not None and "/".join(c[len("command("):-1] for c in allow) in template)

print(f"check-scripts: {total} cases, " + ("all passed" if not failures else f"FAILED: {', '.join(failures)}"))
sys.exit(1 if failures else 0)
