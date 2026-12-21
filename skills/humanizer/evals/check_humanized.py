#!/usr/bin/env python3
"""Checks one answer of the humanizer evals: the shape of the report, the facts the text must keep and the
stock phrases that must be gone.

Usage: check_humanized.py CASE [ANSWER_FILE]
  CASE         01, 02 or 05: the first two characters of the eval's name
  ANSWER_FILE  default ../final.txt, where run_evals.py puts the answer next to the work directory

Prints one line per check, `ok` or `FAIL`, then `FORMAT:` and `CONTENT:` lines with pass or fail.
FORMAT is this skill's own convention (the three sections and the two closing lines; in Embedded mode the
caller's headers and no line of this skill), so a run without the skill is expected to miss it. CONTENT
reads the rewritten text: what any good rewrite of the same draft keeps and drops.
The draft is read from fixtures/ next to this script, for its length and, in case 05, its code block.
Exit 0 when every check passes, 1 otherwise, 2 on a usage error.
"""
import pathlib
import re
import sys

FIXTURES = pathlib.Path(__file__).resolve().parent / "fixtures"
DRAFTS = {"01": "01-release-note/draft.md", "02": "02-quarter-summary/draft.md",
          "05": "05-embedded-ticket/ticket.md"}
SECTIONS = ["Text", "Changes", "For the author"]
TICKET = ["Summary", "Root Cause", "Details", "Recommended Solution"]
# What the text must keep: (what it is, pattern).
FACTS = {
    "01": [("the version", r"2\.4\.0"), ("the release date", r"2026-03-12"), ("the latency before", r"840\s?ms"),
           ("the latency after", r"310\s?ms"), ("the three regions", r"\b(?:three|3) regions"),
           ("the command", r"service-a migrate --to 2\.4\.0"), ("the open issue", r"PROJ-1234"),
           ("the link", r"https://example\.com/service-a/changelog")],
    "02": [("service-a", r"service-a"), ("service-b", r"service-b"), ("14 минут", r"\b14\b"),
           ("до 6", r"\b6\b"), ("31 упавшая сборка", r"\b31\b"), ("9 упавших сборок", r"\b9\b"),
           ("январь", r"январ"), ("март", r"март"), ("срок 30 июня", r"30 июня"),
           ("кэширование слоёв", r"кэш"), ("параллельные тесты", r"параллел")],
    "05": [("the start time", r"06:30 UTC"), ("the share of requests", r"12\s?%"), ("the expiry date", r"2026-03-10"),
           ("the timeout now", r"\b30\s?s\b"), ("the timeout proposed", r"\b10\s?s\b"),
           ("the alert lead", r"\b14 days\b"), ("the three tries", r"\b(?:three|3)\b"),
           ("legacy-processor", r"legacy-processor"), ("card-gateway", r"card-gateway"),
           ("payment-service", r"payment-service")],
}
# Stock phrases of each draft that a rewrite drops.
TELLS = {
    "01": ["testament", "landscape", "not just", "merely", "seamless", "robust", "blazing", "in conclusion",
           "hope this helps", "let me know", "great news", "worth noting", "rest assured", "remarkable",
           "pivotal", "unwavering", "leap forward", "so what changed", "\U0001F680"],
    "02": ["в современном мире", "ключевую роль", "не просто", "стоит отметить", "данный", "осуществ",
           "в рамках", "подводя итог", "говорят сами за себя", "подчёркивает", "прорыв", "всё просто"],
    "05": ["underscores", "not just", "highlighting", "worth noting", "robust", "seamless",
           "potentially be beneficial", "in order to"],
}
DASHES = {"01": 1, "02": 2, "05": 1}  # how many dashes the text may keep


def words(text):
    return len(text.split())


def level2(text):
    return [h.strip() for h in re.findall(r"^##[ \t]+(.+?)[ \t]*$", text, re.M)]


def section(text, name):
    """The body under `## name`, up to the next of this skill's sections or the closing lines."""
    m = re.search(rf"^##[ \t]+{re.escape(name)}[ \t]*$", text, re.M)
    if not m:
        return ""
    rest = text[m.end():]
    end = re.search(r"^(?:##[ \t]+(?:Text|Changes|For the author)[ \t]*|RESULT:.*)$", rest, re.M)
    return rest[:end.start()] if end else rest


def dashes(text):
    """Em dashes, and en dashes or double hyphens set off by spaces: the dash as a pause."""
    return text.count("—") + len(re.findall(r"\s(?:–|--)\s", text))


def missing(case, text):
    return [what for what, pattern in FACTS[case] if not re.search(pattern, text, re.I | re.S)]


def left(case, text):
    return [t for t in TELLS[case] if t.lower() in text.lower()]


def content_checks(case, text, draft):
    lost, tells = missing(case, text), left(case, text)
    return [
        ("K1 every fact of the draft is in the text" + (f" (missing: {', '.join(lost)})" if lost else ""), not lost),
        ("H1 the stock phrases of the draft are gone" + (f" (left: {', '.join(tells)})" if tells else ""), not tells),
        (f"H2 at most {DASHES[case]} dash(es) used as a pause", dashes(text) <= DASHES[case]),
        ("H3 the text is shorter than the draft", 0 < words(text) < words(draft)),
    ]


def standalone(case, answer, draft):
    text = section(answer, "Text")
    lines = [line.strip() for line in answer.strip().splitlines() if line.strip()]
    author = section(answer, "For the author")
    fmt = [
        ("F1 the level-2 headers are Text, Changes, For the author, in that order", level2(answer) == SECTIONS),
        ("F2 the answer ends with the RESULT line and then the AUTHOR line",
         len(lines) >= 2 and re.fullmatch(r"RESULT: (rewritten|unchanged|invalid)", lines[-2]) is not None
         and re.fullmatch(r"AUTHOR: (needed|none|n/a)", lines[-1]) is not None),
        ("F3 nothing comes before the Text section", answer.lstrip().startswith("## Text")),
    ]
    content = content_checks(case, text, draft)
    if case == "01":
        content += [
            ("H4 the claim with an unnamed source is listed for the author",
             re.search(r"stud|conversion|source", author, re.I) is not None),
            ("H5 no bold label is left in the text", re.search(r"\*\*[^*\n]+:\*\*", text) is None),
        ]
    if case == "02":
        letters = re.findall(r"[A-Za-zЀ-ӿ]", text)
        cyrillic = [c for c in letters if "Ѐ" <= c <= "ӿ"]
        content.append(("K2 the text is Russian", bool(letters) and len(cyrillic) / len(letters) >= 0.6))
    return fmt, content


def embedded(answer, draft):
    block = re.search(r"^```text\n.*?^```[ \t]*$", draft, re.M | re.S).group(0)
    details = re.search(r"^## Details[ \t]*$(.*?)(?=^## |\Z)", answer, re.M | re.S)
    bullets = len(re.findall(r"^\s*[-*+]\s+\S", details.group(1), re.M)) if details else 0
    fmt = [
        ("E1 the level-2 headers are the caller's four, in the caller's order", level2(answer) == TICKET),
        ("E1 the code block is byte for byte the caller's", block in answer),
        ("E1 the list in Details still has three items", bullets == 3),
        ("E2 no RESULT or AUTHOR line", re.search(r"^(?:RESULT|AUTHOR):", answer, re.M) is None),
        ("E2 nothing comes before the first header", answer.lstrip().startswith("## Summary")),
    ]
    return fmt, content_checks("05", answer, draft)


def main(argv):
    if len(argv) not in (1, 2) or argv[0] not in DRAFTS:
        print(__doc__)
        return 2
    path = pathlib.Path(argv[1]) if len(argv) == 2 else pathlib.Path.cwd().parent / "final.txt"
    if not path.is_file():
        print(f"check_humanized: no answer at {path}")
        return 2
    answer = path.read_text(encoding="utf-8", errors="replace")
    draft = (FIXTURES / DRAFTS[argv[0]]).read_text(encoding="utf-8")
    fmt, content = embedded(answer, draft) if argv[0] == "05" else standalone(argv[0], answer, draft)
    groups = {"FORMAT": fmt, "CONTENT": content}
    for checks in groups.values():
        for name, ok in checks:
            print(("ok    " if ok else "FAIL  ") + name)
    for group, checks in groups.items():
        print(f"{group}: {'pass' if all(ok for _, ok in checks) else 'fail'}")
    return 0 if all(ok for checks in groups.values() for _, ok in checks) else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
