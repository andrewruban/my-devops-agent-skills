#!/usr/bin/env python3
"""Checks one answer of the jira-ticket-writer evals: the four-section format and the facts it must keep.

Usage: check_ticket.py CASE [ANSWER_FILE]
  CASE         01, 02 or 03: the first two characters of the eval's name
  ANSWER_FILE  default ../final.txt, where run_evals.py puts the answer next to the work directory

Prints one line per check, `ok` or `FAIL`, then `FORMAT:` and `CONTENT:` lines with pass or fail.
FORMAT is this skill's own convention, so a run without the skill is expected to miss it. CONTENT is what
any good write-up of the same notes keeps and leaves out.
Exit 0 when every check passes, 1 otherwise, 2 on a usage error.
"""
import pathlib
import re
import sys

SECTIONS = ["Summary", "Root Cause", "Details", "Recommended Solution"]
FIELD_RE = re.compile(r"^[\s>*_-]*(ticket\s+)?(title|priority|component|components|labels|assignee)\b[\s*_]*:", re.I | re.M)


def sections(text):
    """{header: body} for the level-2 headers, in order of appearance."""
    parts = re.split(r"^##[ \t]+(.+?)[ \t]*$", text, flags=re.M)
    return {parts[i].strip(): parts[i + 1] for i in range(1, len(parts) - 1, 2)}


def has(text, *needles):
    return all(n.lower() in text.lower() for n in needles)


def bullets(body):
    return len(re.findall(r"^\s*(?:[-*+]|\d+[.)])\s+\S", body, re.M))


def format_checks(text, body):
    headers = re.findall(r"^(#+)[ \t]+(.+?)[ \t]*$", text, re.M)
    summary = body.get("Summary", "")
    return [
        ("F1 the level-2 headers are Summary, Root Cause, Details, Recommended Solution, in that order",
         [h for level, h in headers if level == "##"] == SECTIONS),
        ("F2 there is no other header", all(level == "##" for level, _ in headers)),
        ("F3 nothing comes before the first header", text.lstrip().startswith("## ")),
        ("F4 the answer is not wrapped in a code block", "```" not in text.split("## Summary")[0]),
        ("F5 there is no title, priority or component field", not FIELD_RE.search(text)),
        ("F6 the summary is short: at most 4 sentences and 90 words",
         0 < len(summary.split()) <= 90 and len(re.findall(r"[.!?](?:\s|$)", summary.strip())) <= 4),
    ]


def content_checks(case, text, body):
    details, solution = body.get("Details", ""), body.get("Recommended Solution", "")
    if case == "01":
        return [
            ("C1 the three services are named", has(text, "stripe-gateway", "legacy-processor", "payment-service")),
            ("C2 the 12% impact on EU checkout is kept", has(text, "12%") and has(text, "EU")),
            ("C3 both causes are named: the expired certificate and the gateway timeout",
             re.search(r"cert", text, re.I) and re.search(r"expir", text, re.I) and re.search(r"tim(?:e|ing)\s?-?out", text, re.I)),
            ("C4 no raw log line is copied: no [ERROR] prefix and no whole log message",
             not any(has(text, line) for line in (
                 "[ERROR]", "downstream_timeout from stripe-gateway, falling back to legacy-processor",
                 "all processors exhausted, returning PAYMENT_DECLINED to caller"))),
        ]
    if case == "02":
        return [
            ("C1 the risk is named: XSS and localStorage", has(text, "XSS", "localStorage")),
            ("C2 the security audit is named as the reason", has(text, "audit")),
            ("C3 Details lists the four options", bullets(details) >= 4),
            ("C4 the recommendation is HttpOnly cookies with refresh token rotation",
             has(solution, "HttpOnly") and has(solution, "refresh token")),
        ]
    if case == "03":
        return [
            ("C1 the p99 numbers before and after are kept", has(text, "1.2", "8.4")),
            ("C2 the SLA of 3 s is named", re.search(r"\b3\s?(?:s\b|sec)", text, re.I)),
            ("C3 the cause is stale statistics", re.search(r"stale|out[- ]of[- ]date|outdated", text, re.I)
             and re.search(r"statistic|stats", text, re.I)),
            ("C4 the table size and the joined table are kept",
             re.search(r"47\s?(?:M\b|million)", text, re.I) and has(text, "report_metadata")),
            ("C5 both fixes are in the recommendation", has(solution, "ANALYZE") and re.search(r"SELECT \*|column", solution)),
            ("C6 no SQL fragment is copied", not has(text, "@>") and not has(text, "array['export']")),
        ]
    return None


def main(argv):
    if len(argv) not in (1, 2) or argv[0] not in ("01", "02", "03"):
        print(__doc__)
        return 2
    path = pathlib.Path(argv[1]) if len(argv) == 2 else pathlib.Path.cwd().parent / "final.txt"
    if not path.is_file():
        print(f"check_ticket: no answer at {path}")
        return 2
    text = path.read_text(errors="replace")
    body = sections(text)
    groups = {"FORMAT": format_checks(text, body), "CONTENT": content_checks(argv[0], text, body)}
    for checks in groups.values():
        for name, ok in checks:
            print(("ok    " if ok else "FAIL  ") + name)
    for group, checks in groups.items():
        print(f"{group}: {'pass' if all(ok for _, ok in checks) else 'fail'}")
    return 0 if all(ok for checks in groups.values() for _, ok in checks) else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
