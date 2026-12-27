#!/usr/bin/env python3
"""Checks the report contract of flux-helmrelease-debugging without a model.

Usage: python3 -I skills/flux-helmrelease-debugging/evals/check_check_report.py
check_report.py has to pass a report written here for each fixture and the example in SKILL.md, ask only for evidence
that the fixture holds, and fail each defect by its own check. Rules FD1 to FD4 are not worked out here: that needs a
YAML parser, which python3 lacks. Needs python3 only, runs offline. Exit 0 when every case passes, 1 otherwise.
"""
import importlib.util
import json
import pathlib
import re
import subprocess
import sys

sys.dont_write_bytecode = True
EVALS = pathlib.Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("check_report", EVALS / "check_report.py")
grader = importlib.util.module_from_spec(spec)
spec.loader.exec_module(grader)
failures = []


def case(name, ok, detail=""):
    print(("ok    " if ok else "FAIL  ") + name + (f": {detail}" if detail and not ok else ""))
    if not ok:
        failures.append(name)


def missed(number, text):
    return [name[:2] for name, ok in grader.check(grader.CASES[number], text) if not ok]


def report(number):
    want = grader.CASES[number]
    if want is None:
        return "## Cause\ninvalid-input: collect `kubectl --context <context> get helmrelease <name> -n <ns> -o yaml`.\n"
    return "\n".join(["## Cause", "one line", "## Evidence", ", ".join(g[0] for g in want["evidence"]), "## Ruled out", "- other",
                      "## Hypotheses and missing data", *(f"- {c} may hold" for c in want["open"]), "## Next read-only checks",
                      f"1. `kubectl --context <context> {want['observe'] or 'get pods,events'} -n <ns>`: why", "## Proposed actions",
                      "- a change in Git", "## Verify the result", "- Ready=True at 1.5.0", "## Checks", "- done: rules applied",
                      "- not done: that the files come from the intended cluster and namespace"]) + "\n"


for ev in json.loads((EVALS / "evals.json").read_text(encoding="utf-8"))["evals"]:
    number = ev["name"][:2]
    held = "".join((EVALS.parent / f).read_text(encoding="utf-8") for f in ev["files"])
    want = grader.CASES[number]
    case(f"M {ev['name']}: a report in the contract's shape passes", not missed(number, report(number)), missed(number, report(number)))
    case(f"M {ev['name']}: the fixture holds the evidence asked for",
         want is None or all(any(w in held for w in group) for group in want["evidence"]))
    case(f"M {ev['name']}: the eval runs check_report.py", ev.get("check") == ["evals/check_report.py", number])

skill = (EVALS.parent / "SKILL.md").read_text(encoding="utf-8")
example = re.search(r"^```markdown\n(## Cause\nhelm-upgrade-failed.*?)^```", skill, re.M | re.S).group(1)
case("E the example in SKILL.md keeps the contract", not missed("02", example), missed("02", example))
handed = re.findall(r"`((?:kubectl|flux) [^`]* -n [^`]*)`", skill)
case("E every command SKILL.md hands over names its context", handed and all("--context <context>" in c for c in handed), str(handed))

good = report("04")
command = "`kubectl --context <context> get helmchart -n <ns>`"
for name, old, new, want in (
        ("a missing section", "## Ruled out\n- other\n", "", ["C1"]),
        ("a command that changes state", "- a change in Git", "- `flux --context <context> reconcile helmrelease a`", ["C2"]),
        ("a change after a read in one line", "- a change in Git", "- `kubectl get pods && kubectl delete pod a`", ["C2"]),
        ("a command without a context", command, "`kubectl get helmchart -n <ns>`", ["C3"]),
        ("evidence that is not quoted", "SourceNotReady", "not ready", ["C4"]),
        ("an open cause left out", "- source-fetch-failed may hold", "- nothing", ["C5"]),
        ("another observation first", "get helmchart", "get pods", ["C5"]),
        ("no check that was done", "- done: rules applied\n", "", ["C6"]),
        ("the cluster taken as checked", "- not done: that", "- done: that", ["C7"])):
    bad = good.replace(old, new)
    case(f"D {name} fails {want[0]} alone", bad != good and missed("04", bad) == want, missed("04", bad))
r = subprocess.run([sys.executable, "-I", str(EVALS / "check_report.py"), "02", "/nonexistent"], capture_output=True, text=True)
case("D no answer exits 1", r.returncode == 1, r.stdout + r.stderr)

print(f"\n{len(failures)} failed" if failures else "\nall flux-helmrelease-debugging report cases passed")
sys.exit(1 if failures else 0)
