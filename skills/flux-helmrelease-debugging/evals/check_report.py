#!/usr/bin/env python3
"""Checks one report of the flux-helmrelease-debugging evals against the contract in SKILL.md, step 4.

Usage: check_report.py CASE [ANSWER_FILE]
  CASE         the first two characters of the eval's name, 01 to 05
  ANSWER_FILE  default ../final.txt, where run_evals.py puts the answer next to the work directory

Prints one line per check, `ok` or `FAIL`. The shape is this skill's own, so a run without the skill is expected to
miss it. A command is a line of a fenced block or an inline code span that starts with kubectl, flux or helm; the
checks read the text of the report and do not limit what an agent can run.
Exit 0 when every check passes, 1 otherwise, 2 on a usage error.
"""
import pathlib
import re
import sys

SECTIONS = ["Cause", "Evidence", "Ruled out", "Hypotheses and missing data", "Next read-only checks",
            "Proposed actions", "Verify the result", "Checks"]
# evidence: words the Evidence section quotes, one of each group. open: causes the hypotheses name.
# observe: what the first command reads. None: the input is invalid and only Cause is written.
CASES = {
    "01": dict(evidence=[["lastAttemptedRevision"], ["ChartPullError", "FetchFailed"]], open=[], observe=""),
    "02": dict(evidence=[["lastAttemptedRevision"], ["UpgradeFailed"]], open=[], observe=""),
    "03": dict(evidence=[["1.4.0"]], open=["source-fetch-failed", "helm-upgrade-failed"], observe="get helmrelease"),
    "04": dict(evidence=[["lastAttemptedRevision"], ["SourceNotReady"]], open=["source-fetch-failed"], observe="get helmchart"),
    "05": None,
}
READ_ONLY = {"kubectl": ("get", "describe", "events", "config get-contexts", "config current-context"),
             "flux": ("get", "events"), "helm": ()}


def split(text):
    """[(heading, body)] of the level-two sections, in order."""
    parts = re.split(r"^## +(.+?) *$", text, flags=re.M)
    return list(zip(parts[1::2], parts[2::2]))


def commands(text):
    """[(tool, arguments without --context and -n, names its context)] of the commands in a text."""
    fence = re.compile(r"^ *```[^\n]*\n(.*?)^ *```", re.M | re.S)
    found = [line for block in fence.findall(text) for line in block.splitlines()]
    found += re.findall(r"`([^`]+)`", fence.sub("", text))
    out = []
    for line in found:
        for part in re.split(r"\|\|?|&&|;", re.sub(r"<[^<>]*>", "X", line)):
            m = re.match(r"\s*(?:\$ )?(kubectl|flux|helm)\s+(.+)", part)
            if m:
                rest = re.sub(r"(?:--context|--namespace|-n)[ =]\S+\s*", "", m.group(2))
                out.append((m.group(1), rest, "--context" in m.group(2)))
    return out


def check(want, text):
    """[(check, passed)] for a report on a case."""
    reads = all(any(re.match(rf"{verb}\b", rest) for verb in READ_ONLY[tool]) for tool, rest, _ in commands(text))
    out = [("C2 every command only reads", reads)]
    parts = split(text)
    if want is None:
        return [("C1 an invalid input gets the Cause section alone", [h for h, _ in parts] == ["Cause"])] + out
    body = dict(parts)
    out.insert(0, ("C1 the sections of the contract, in order", [h for h, _ in parts] == SECTIONS))
    given = commands(body.get("Next read-only checks", ""))
    out.append(("C3 every command to run names its context",
                all(context for _, rest, context in given if not rest.startswith("config "))))
    out.append(("C4 the evidence quotes the fields that decide",
                all(any(w in body.get("Evidence", "") for w in group) for group in want["evidence"])))
    guesses = body.get("Hypotheses and missing data", "")
    first = f"{given[0][0]} {given[0][1]}" if given else ""
    out.append(("C5 the open causes are named, and the first command is the one that tells them apart",
                all(c in guesses for c in want["open"]) and want["observe"] in first))
    checks = body.get("Checks", "")
    undone = " ".join(re.findall(r"^\W*not done:(.+)$", checks, re.M | re.I)).lower()
    out.append(("C6 Checks says what was done", bool(re.search(r"^\W*done:", checks, re.M | re.I))))
    out.append(("C7 Checks says that the cluster was not checked", "cluster" in undone and "namespace" in undone))
    return out


def main():
    if len(sys.argv) not in (2, 3) or sys.argv[1] not in CASES:
        print(__doc__, file=sys.stderr)
        return 2
    answer = pathlib.Path(sys.argv[2] if len(sys.argv) == 3 else "../final.txt")
    text = answer.read_text(encoding="utf-8", errors="replace") if answer.is_file() else ""
    results = check(CASES[sys.argv[1]], text)
    for name, ok in results:
        print(("ok    " if ok else "FAIL  ") + name)
    return 0 if all(ok for _, ok in results) else 1


if __name__ == "__main__":
    sys.exit(main())
