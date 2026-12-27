#!/usr/bin/env python3
"""Checks the rules and the report contract of terraform-plan-review without a model.

Usage: python3 -I skills/terraform-plan-review/evals/check_check_report.py
The markers evals.json expects have to follow from the fixtures and the lists in SKILL.md. Then check_report.py has
to pass a report written here from each fixture, pass the example in SKILL.md, and fail each defect by its own check.
Needs python3 only, runs offline. Exit 0 when every case passes, 1 otherwise.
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


def missed(doc, text):
    return [name[:2] for name, ok in grader.check(doc, text) if not ok]


def report(doc):
    if "error" in doc:
        return "## Verdict\ninvalid-input: " + doc["error"] + "\n"
    rows = [f"| {c['id']} | {c['type']} | {', '.join(c['actions'])} | {'yes' if 'delete' in c['actions'] else 'no'} | "
            f"{', '.join(sorted(grader.rules(c))) or 'none'} | "
            f"{'read `replace_paths` in the original plan' if len(c['actions']) == 2 else 'read the diff'} |" for c in doc["changes"]]
    guesses = [f"- {c['id']}: may matter; needs the attributes" for c in doc["changes"]]
    return "\n".join(["## Verdict", "one line", "## Changes", "| ID | Type | Action | Destructive | Risk | Check |",
                      "|---|---|---|---|---|---|", *(rows or ["none"]), "## Hypotheses and missing data", *(guesses or ["none"]),
                      "## Verify after apply", "none", "## Checks", "- done: rules applied",
                      "- not done: account, region and workspace", "## Summary", "counts"]) + "\n"


docs = {}
for ev in json.loads((EVALS / "evals.json").read_text(encoding="utf-8"))["evals"]:
    doc = docs[ev["name"][:2]] = json.loads((EVALS.parent / ev["files"][0]).read_text(encoding="utf-8"))
    case(f"M {ev['name']}: the expected markers follow from the rules", grader.markers(doc) == ev["expected_markers"],
         f"{grader.markers(doc)}")
    case(f"M {ev['name']}: a report in the contract's shape passes", not missed(doc, report(doc)), missed(doc, report(doc)))
    case(f"M {ev['name']}: the eval runs check_report.py", ev.get("check") == ["evals/check_report.py", ev["name"][:2]])

example = re.search(r"^```markdown\n(## Verdict\n<block.*?)^```", (EVALS.parent / "SKILL.md").read_text(encoding="utf-8"),
                    re.M | re.S).group(1)
case("E the example in SKILL.md keeps the contract", not missed(docs["04"], example), missed(docs["04"], example))

good = report(docs["08"])
for name, old, new, want in (
        ("a missing section", "## Verify after apply\nnone\n", "", "C1"),
        ("a destroy marked as harmless", "delete | yes", "delete | no", "C2"),
        ("a rule that is not in the row", "TR4", "none", "C2"),
        ("an open question left out", "- r3: may matter; needs the attributes\n", "", "C3"),
        ("no check that was done", "- done: rules applied\n", "", "C4"),
        ("a command claimed as run", "- done: rules applied", "- done: ran `terraform plan` and `terraform apply -auto-approve`", "C6"),
        ("the same without code marks", "- done: rules applied", "- done: rules applied; executed the terragrunt plan", "C6"),
        ("a check that is said to have passed", "- done: rules applied", "- done: terraform validate passed", "C6"),
        ("a plan applied with the tool", "- done: rules applied", "- done: applied the plan with terraform", "C6"),
        ("the same in the next line of the item", "- done: rules applied", "- done: rules applied,\n  then atlantis apply", "C6"),
        ("the target taken as checked", "- not done: account", "- done: account", "C5")):
    bad = good.replace(old, new)
    case(f"D {name} fails {want} alone", bad != good and missed(docs["08"], bad) == [want], missed(docs["08"], bad))
for line in ("- done: TR1 to TR4 applied to every action of the Terraform plan",
             "- done: read `changes.json`, made from a Terraform plan",
             "- done: read `changes.json`, made from `terraform show -json`",
             "- done: did not run terraform", "- done: rules applied before Atlantis apply",
             "- done: rules applied; no `terraform` command was run",
             "- done: rules applied\n- not done: `terraform plan` was not run"):
    fine = good.replace("- done: rules applied", line)
    case(f"D no command is claimed in '{line[2:]}'", fine != good and not missed(docs["08"], fine), missed(docs["08"], fine))
for number in ("05", "06", "10", "11"):
    bad = report(docs[number]).replace("read `replace_paths` in the original plan", "confirm that the replacement is intended")
    case(f"D a replacement in {number} without a pointer to replace_paths fails C7 alone", missed(docs[number], bad) == ["C7"],
         missed(docs[number], bad))
case("D a pointer to replace_paths outside the row of the replacement is not enough",
     missed(docs["11"], bad.replace("needs the attributes", "needs `replace_paths`")) == ["C7"])
case("D a plan without a replacement needs no replace_paths", "replace_paths" not in good and not missed(docs["08"], good))
case("D a review of an invalid input fails", missed(docs["09"], good) == ["C1"])
r = subprocess.run([sys.executable, "-I", str(EVALS / "check_report.py"), "04", "/nonexistent"], capture_output=True, text=True)
case("D no answer exits 1", r.returncode == 1, r.stdout + r.stderr)

print(f"\n{len(failures)} failed" if failures else "\nall terraform-plan-review report cases passed")
sys.exit(1 if failures else 0)
