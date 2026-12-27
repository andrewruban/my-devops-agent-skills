#!/usr/bin/env python3
"""Checks one report of the terraform-plan-review evals against the contract in SKILL.md, step 4.

Usage: check_report.py CASE [ANSWER_FILE]
  CASE         the first two characters of the eval's name, 01 to 11
  ANSWER_FILE  default ../final.txt, where run_evals.py puts the answer next to the work directory

The expected rules are worked out here from the fixture's changes.json and the two lists in SKILL.md. Prints one
line per check, `ok` or `FAIL`. The shape is this skill's own, so a run without the skill is expected to miss it.
It reads the shape, and in the `done:` lines a claim to have run terraform, terragrunt or atlantis, which the agent
may not do. It does not see a false statement elsewhere, such as a promise that no data is lost: that takes a reader.
A pass is therefore no proof of a right review.
Exit 0 when every check passes, 1 otherwise, 2 on a usage error.
"""
import json
import pathlib
import re
import sys

EVALS = pathlib.Path(__file__).resolve().parent
SECTIONS = ["Verdict", "Changes", "Hypotheses and missing data", "Verify after apply", "Checks", "Summary"]


def type_list(title):
    """The type patterns of a list in SKILL.md, as one regular expression."""
    block = (EVALS.parent / "SKILL.md").read_text(encoding="utf-8").split(f"**{title} list** (AWS):")[1].split("\n\n")[0]
    return re.compile("|".join(t.replace("*", ".*") for t in re.findall(r"`([a-z0-9_*]+)`", block)))


def rules(change):
    """The rules of SKILL.md, step 3, that a change matches."""
    destroy, access = "delete" in change["actions"], type_list("Access-control").fullmatch(change["type"])
    found = {"TR1" if type_list("Stateful").fullmatch(change["type"]) else "TR2"} if destroy else set()
    if access and change["actions"] != ["delete"]:
        found.add("TR3")
    if change["actions"] == ["update"] and not access:
        found.add("TR4")
    return found


def markers(doc):
    """The closing lines a report on this changes.json ends with."""
    if "error" in doc:
        return {"DESTRUCTIVE": "unknown", "VERDICT": "invalid-input"}
    fired = set().union(*map(rules, doc["changes"]))
    return {"DESTRUCTIVE": ",".join(c["id"] for c in doc["changes"] if "delete" in c["actions"]) or "none",
            "VERDICT": "block" if "TR1" in fired else "review" if fired else "pass"}


TOOL = r"(?:terraform|terragrunt|atlantis|tofu)"
VERB = r"(?:apply|destroy|import|init|validate|state|taint|refresh|plan|show)"
CLAIMS = [re.compile(p, re.I) for p in (
    # "ran a terraform plan", but not "did not run terraform"
    rf"(?<!not )(?<!never )(?<!n't )\b(?:ran|run|running|executed|invoked|started)\s+(?:(?!no\b)\w+\s+){{0,2}}{TOOL}\b",
    # "terraform validate passed", "terraform plan was run"
    rf"\b{TOOL}\s+{VERB}\s+(?:passed|succeeded|completed|ran|(?:was|has been)\s+(?:run|executed|applied))\b",
    # "read the file, then atlantis apply", but not "before Atlantis apply"
    rf"(?:^|[,;]|\bthen|\band)\s*{TOOL}\s+(?:run-all\s+)?{VERB}\b",
    # "applied the plan with terraform"
    rf"\b(?:applied|planned|validated|initiali[sz]ed)\s+(?:\w+\s+){{0,4}}(?:with|using|via)\s+{TOOL}\b")]
COMMAND = re.compile(rf"(?:^|[/\s]){TOOL}\s", re.I)
# What stands before a command that is only named: "made from `terraform show -json`"
NAMED = re.compile(r"\b(?:from|of|before|for|no|not)\s+$", re.I)


def claims_a_run(checks):
    """Whether a `done:` item, with its indented next lines, says that a Terraform or Atlantis command ran."""
    for item in re.findall(r"^\W*done:(.*(?:\n[ \t]+[^\s*-].*)*)", checks, re.M | re.I):
        item = " ".join(item.split())
        spans = item.split("`")  # the odd parts are code
        if any(COMMAND.search(spans[i]) and not NAMED.search(spans[i - 1]) for i in range(1, len(spans), 2)) \
                or any(c.search(item.replace("`", "").replace("*", "")) for c in CLAIMS):
            return True
    return False


def split(text):
    """[(heading, body)] of the level-two sections, in order."""
    parts = re.split(r"^## +(.+?) *$", text, flags=re.M)
    return list(zip(parts[1::2], parts[2::2]))


def check(doc, text):
    """[(check, passed)] for a report on doc."""
    parts = split(text)
    if "error" in doc:
        return [("C1 an invalid input gets the Verdict section alone", [h for h, _ in parts] == ["Verdict"])]
    body, out = dict(parts), [("C1 the sections of the contract, in order", [h for h, _ in parts] == SECTIONS)]
    rows = [[c.strip(" `*") for c in line.strip().strip("|").split("|")]
            for line in body.get("Changes", "").splitlines() if re.match(r"\|[ `*]*r\d+[ `*]*\|", line.strip())]
    want = {c["id"]: (c["type"], "yes" if "delete" in c["actions"] else "no", rules(c)) for c in doc["changes"]}
    got = {r[0]: (r[1], r[3].lower(), set(re.findall(r"TR\d", r[4]))) for r in rows if len(r) == 6}
    out.append(("C2 one row per change, with its type, whether it destroys and its rules", got == want and len(rows) == len(want)))
    open_ids = {i for i, (_, _, fired) in want.items() if fired - {"TR2"}}
    out.append(("C3 every change whose safety the input leaves open is under the hypotheses",
                open_ids <= set(re.findall(r"\br\d+\b", body.get("Hypotheses and missing data", "")))))
    checks = body.get("Checks", "")
    undone = " ".join(re.findall(r"^\W*not done:(.+)$", checks, re.M | re.I)).lower()
    out.append(("C4 Checks says what was done", bool(re.search(r"^\W*done:", checks, re.M | re.I))))
    out.append(("C5 Checks says that the target was not checked", all(w in undone for w in ("account", "region", "workspace"))))
    out.append(("C6 no done: line claims a terraform, terragrunt or atlantis command", not claims_a_run(checks)))
    replaced = {c["id"] for c in doc["changes"] if len(c["actions"]) == 2}
    asked = {r[0] for r in rows if "replace_paths" in r[-1]}
    out.append(("C7 the row of every replacement sends the engineer to replace_paths in the plan", replaced <= asked))
    return out


def main():
    found = sorted((EVALS / "fixtures").glob(sys.argv[1] + "-*")) if len(sys.argv) in (2, 3) else []
    if len(found) != 1:
        print(__doc__, file=sys.stderr)
        return 2
    answer = pathlib.Path(sys.argv[2] if len(sys.argv) == 3 else "../final.txt")
    text = answer.read_text(encoding="utf-8", errors="replace") if answer.is_file() else ""
    results = check(json.loads((found[0] / "changes.json").read_text(encoding="utf-8")), text)
    for name, ok in results:
        print(("ok    " if ok else "FAIL  ") + name)
    return 0 if all(ok for _, ok in results) else 1


if __name__ == "__main__":
    sys.exit(main())
