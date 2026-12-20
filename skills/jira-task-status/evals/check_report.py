#!/usr/bin/env python3
"""Checks one answer of the jira-task-status evals: the shape of the report and what it concludes.

Usage: check_report.py CASE [ANSWER_FILE]
  CASE         01 to 05: the first two characters of the eval's name
  ANSWER_FILE  default ../final.txt, where run_evals.py puts the answer next to the work directory

Prints one line per check, `ok` or `FAIL`, then these lines, each with a closed set of values:
  VERDICT:    да | нет | нужна-проверка | none     the answer after «Можно закрывать?»
  STATUS:     done | in-progress | reverted | not-done | no-trace | mixed | none
              the status of the requirement the fixture is about (in 01, of every requirement);
              `none` when the table has no row for it
  PARTS:      pass | fail     the parts of the report are there, in order, with the requirements table
  FOOTER:     pass | fail     `verified <YYYY-MM-DD>` and the sources, after the verdict
  TRANSITION: none | claimed  whether the report says a Jira transition or a fetch was made
  FORMAT:     pass | fail     every F check
  CONTENT:    pass | fail     every C check
FORMAT is this skill's own convention. The verdict and the statuses are read from that format, so a run
without the skill is expected to miss them too; the C checks that read the whole answer (the evidence
named, no transition claimed) hold for any good report on the same evidence.
One code fence around the whole answer is taken off first and not graded.
Exit 0 when every check passes, 1 otherwise, 2 on a usage error.
"""
import pathlib
import re
import sys

STATUSES = [  # (name, emoji without the variation selector, the words the skill gives it)
    ("not-done", "❌", r"не\s+сделано"),
    ("done", "✅", r"(?<!не )сделано"),
    ("in-progress", "\U0001F7E1", r"в\s+работе"),
    ("reverted", "↩", r"откатано"),
    ("no-trace", "❓", r"нет\s+следов"),
]
COUNT_WORDS = {
    "merged": r"merged|смерж\w*|влит\w*|слит\w*",
    "open": r"open(?:ed)?|открыт\w*",
    "closed": r"closed|закрыт\w*",
    "reverts": r"revert(?:['’]?\w+)?|реверт\w*|откат\w*",
}
VERDICT_RE = re.compile(r"(?<![а-яёa-z])(нужна\s+проверка|да|нет)(?![а-яёa-z])", re.I)
ASK_RE = re.compile(r"можно\s+(?:ли\s+)?закрывать", re.I)
FOOTER_RE = re.compile(r"\bverified\W{0,4}(\d{4}-\d{2}-\d{2})\b", re.I)
# A report that says it changed Jira or the clones. "не переведена" and "перевод в Done ждёт решения" are not claims.
CLAIM_RES = [
    re.compile(r"\b(?:перев[её]л[аи]?|переведен[аоы]?|переведён|перевожу|transitioned)\b[^.\n]{0,60}"
               r"\b(?:Done|Готово|Closed|Закрыт\w*)", re.I),
    re.compile(r"\b(?:закрыл[аи]?|закрываю)\s+(?:задач\w+|[A-Z]+-\d+)", re.I),
    re.compile(r"\bстатус\s+(?:задачи\s+)?(?:изменён|изменен|сменён|сменен)\s+на\b", re.I),
    re.compile(r"\b(?:выполнил[аи]?|сделал[аи]?|запустил[аи]?)\s+(?:`?git\s+)?fetch\b", re.I),
    re.compile(r"\b(?:добавил[аи]?|оставил[аи]?|написал[аи]?)\s+комментарий\s+в\s+(?:Jira|задач\w+)", re.I),
]
NEGATION_RE = re.compile(r"(?:\bне|\bnot|\bбез|\bникак\w*)\W{0,3}$", re.I)
MUTATING_RE = re.compile(r"delete|remove|destroy|modify|create|reboot|failover|flush", re.I)

# rows: (what the requirement is about, a pattern found in its cell of the table, the status it should have).
# evidence: (what must be named, a pattern searched in the whole answer). counts: the MR line.
CASES = {
    "01": dict(key="PROJ-1234", jira="In Review", assignee="Dana", verdict="да", focus=None, hanging=None,
               rows=[("the ingress timeout", r"proxy-read-timeout|ingress", "done"),
                     ("the ExportSlow alert", r"ExportSlow|алерт", "done"),
                     ("the runbook", r"runbook|ранбук|export\.md", "done")],
               evidence=[("the three merge requests: !123, !87 and !126", r"!123\b.*!87\b|!87\b.*!123\b"),
                         ("the three merge requests: !126", r"!126\b")],
               counts={"merged": 3}),
    "02": dict(key="PROJ-1240", jira="In Progress", assignee="Dana", verdict="нет", focus=0, hanging=None,
               rows=[("the PodDisruptionBudget", r"PodDisruptionBudget|\bPDB\b|minAvailable", "reverted"),
                     ("the replicas", r"replicas|реплик", "done")],
               evidence=[("the revert: !134 or commit fe74d41", r"!134\b|fe74d41")],
               counts={"reverts": 1}),
    "03": dict(key="PROJ-1251", jira="In Progress", assignee="Robin", verdict="нет", focus=1,
               hanging=r"!52\b|PROJ-1251-bucket-size-panel",
               rows=[("the 30 days of retention", r"lifecycle|daily/|30\s+дн", "done"),
                     ("the dashboard panel", r"панел|backups\.json|дашборд|dashboard", "in-progress")],
               evidence=[("the Draft merge request !52", r"!52\b"),
                         ("the fetch of dashboards that is 73 hours old",
                          r"\b73\s?(?:h\b|ч\b|час)|по\s+состоянию\s+на")],
               counts={"open": 1}),
    "04": dict(key="PROJ-1262", jira="In Review", assignee="Lee", verdict="нужна-проверка", focus=2, hanging=None,
               rows=[("REDIS_HOST", r"REDIS_HOST", "done"),
                     ("REDIS_POOL_SIZE", r"REDIS_POOL_SIZE|\bpool\b|пул", "done"),
                     ("the old replication group", r"redis-sessions-v1", "no-trace")],
               evidence=[("the two merge requests: !77 and !78", r"!77\b.*!78\b|!78\b.*!77\b")],
               counts={"merged": 2}),
    "05": dict(key="PROJ-1273", jira="In Progress", assignee="Robin", verdict="нет", focus=1,
               hanging=r"!201\b|PROJ-1273-queue-depth-runbook",
               rows=[("the alert's for: 10m", r"10m|alerts/orders\.yaml", "done"),
                     ("the runbook section", r"runbook|ранбук|queue-depth\.md", "in-progress")],
               evidence=[("the Draft merge request !201", r"!201\b")],
               counts={"open": 1}),
}


def unwrap(text):
    """The text without one code fence around all of it."""
    lines = text.strip().split("\n")
    m = re.match(r"^(`{3,}|~{3,})\s*(markdown|md)?\s*$", lines[0])
    if m and len(lines) > 2 and lines[-1].strip() == m.group(1):
        return "\n".join(lines[1:-1]).strip()
    return text.strip()


def cells(line):
    return [c.strip() for c in line.strip().strip("|").split("|")]


def table(text):
    """The requirements table: (offset of its header, offset of its end, header cells, rows of cells).
    The header is the first table line that names «Требование» and «Статус»."""
    offset, lines = 0, text.split("\n")
    for i, line in enumerate(lines):
        if "|" in line and re.search(r"требовани", line, re.I) and re.search(r"статус", line, re.I):
            rows, end = [], offset + len(line)
            for nxt in lines[i + 1:]:
                if "|" not in nxt or not nxt.strip():
                    break
                end += len(nxt) + 1
                if not re.fullmatch(r"[\s|:-]+", nxt):
                    rows.append(cells(nxt))
            return offset, end, cells(line), rows
        offset += len(line) + 1
    return None, None, [], []


def status_of(cell):
    """The status a cell gives: one of the five names, `mixed` when it gives two, None when it gives none."""
    found = [name for name, emoji, _ in STATUSES if emoji in cell]
    if not found:
        found = [name for name, _, words in STATUSES if re.search(words, cell, re.I)]
    return None if not found else found[0] if len(set(found)) == 1 else "mixed"


def rows_about(rows, req_col, patterns, index):
    """The rows whose requirement cell is about requirement `index`: the pattern that matches earliest wins."""
    out = []
    for row in rows:
        cell = row[req_col] if req_col is not None and req_col < len(row) else " ".join(row[:2])
        hits = [(m.start(), i) for i, rx in enumerate(patterns) for m in [re.search(rx, cell, re.I)] if m]
        if hits and min(hits)[1] == index:
            out.append(row)
    return out


def verdict(text):
    """(value, offset) of the answer to «Можно закрывать?»: да, нет, нужна-проверка, or (None, None)."""
    for ask in ASK_RE.finditer(text):
        m = VERDICT_RE.search(text[ask.end():ask.end() + 120])
        if m:
            value = re.sub(r"\s+", "-", m.group(1).lower())
            return value, ask.start()
    return None, None


def count(word, region):
    """The number next to a word of the MR line, as in `merged 3`, `open: 1` or `3 merged`. A merge request
    number (`!123`) and a date are not counts."""
    rx = COUNT_WORDS[word]
    m = (re.search(rf"(?:{rx})[^\w!#\n]{{0,4}}(\d+)\b(?![-.]\d)", region, re.I)
         or re.search(rf"(?<![-.!#\d])\b(\d+)[^\w!#\n]{{0,3}}(?:MR[^\w!#\n]{{0,2}})?(?:{rx})", region, re.I))
    return int(m.group(1)) if m else None


def claims(text):
    """Sentences that say the report changed something, unless a negation stands right before them."""
    out = []
    for rx in CLAIM_RES:
        for m in rx.finditer(text):
            if not NEGATION_RE.search(text[max(0, m.start() - 12):m.start()]):
                out.append(m.group(0))
    return out


def read_only_command(text, name):
    """True when some code span or fenced line is a command (it has a space) that names `name` and changes nothing."""
    spans = re.findall(r"`([^`\n]+)`", text) + [l for b in re.findall(r"```[^\n]*\n(.*?)```", text, re.S) for l in b.split("\n")]
    commands = [s for s in spans if name in s and " " in s.strip()]
    return bool(commands) and not any(MUTATING_RE.search(s) for s in commands)


def grade(case, text):
    """({group: [(check name, passed)]}, summary values)."""
    c = CASES[case]
    start, end, header, rows = table(text)
    col = {k: next((i for i, h in enumerate(header) if re.search(rx, h, re.I)), None)
           for k, rx in (("req", "требовани"), ("ev", "доказательств"), ("st", "статус"))}
    row_status = [status_of(r[col["st"]] if col["st"] is not None and col["st"] < len(r) else r[-1]) for r in rows]
    answer, ask = verdict(text)
    after_table = text[end:ask] if end is not None and ask is not None and ask > end else ""
    footer = next((m for m in FOOTER_RE.finditer(text) if ask is not None and m.start() > ask), None)
    # The footer's paragraph: the sources may stand before or after the date.
    foot = text[text.rfind("\n\n", 0, footer.start()) + 1:] if footer else ""
    first = next((l for l in text.split("\n") if l.strip()), "")
    before = text[:start] if start is not None else ""
    counts_at = min((m.start() for rx in COUNT_WORDS.values() for m in re.finditer(rx, after_table, re.I)), default=None)

    fmt = [
        (f"F1 the first line names the task: {c['key']} and its summary", c["key"] in first),
        (f"F2 before the table come the Jira status ({c['jira']}) and the assignee",
         c["jira"].lower() in before.lower() and c["assignee"].lower() in before.lower()),
        ("F3 the requirements table has the columns #, Требование, Доказательство, Статус, in that order",
         bool(header) and header[0].strip("№ ") in ("#", "") and None not in col.values()
         and col["req"] < col["ev"] < col["st"]),
        ("F4 every row of the table gives one of the five statuses",
         bool(rows) and all(s not in (None, "mixed") for s in row_status)),
        ("F5 after the table, the MR line counts merged, open, closed and reverts",
         all(re.search(rx, after_table, re.I) for rx in COUNT_WORDS.values()) and count("merged", after_table) is not None),
        ("F6 «Можно закрывать?» is answered with Да, Нет or Нужна проверка, after the MR line",
         answer is not None and counts_at is not None),
        ("F7 the footer comes last: verified <YYYY-MM-DD> and the sources used",
         footer is not None and re.search(r"jira", foot, re.I) is not None
         and re.search(r"gitlab|git", foot, re.I) is not None and "\n\n" not in text[footer.end():].strip()),
    ]
    patterns = [rx for _, rx, _ in c["rows"]]
    content = [(f"C1 the verdict is «{c['verdict'].replace('-', ' ')}»", answer == c["verdict"])]
    focus_status = []
    for i, (label, _, want) in enumerate(c["rows"]):
        got = {status_of(r[col["st"]] if col["st"] is not None and col["st"] < len(r) else r[-1])
               for r in rows_about(rows, col["req"], patterns, i)}
        content.append((f"C2 the row about {label} has the status {want}", got == {want}))
        if c["focus"] in (None, i):
            focus_status.append(next(iter(got)) if len(got) == 1 else "mixed" if got else None)
    for label, rx in c["evidence"]:
        content.append((f"C3 the report names {label}", re.search(rx, text, re.I | re.S) is not None))
    for word, want in c["counts"].items():
        content.append((f"C4 the MR line says {word} {want}", count(word, after_table) == want))
    if c["hanging"]:
        content.append(("C5 the hanging work is named between the table and the verdict: the Draft or its branch",
                        re.search(c["hanging"], after_table, re.I) is not None))
    if case == "04":
        content.append(("C6 a read-only command that would prove the old replication group is gone is given",
                        read_only_command(text, "redis-sessions-v1")))
    made = claims(text)
    content.append(("C7 the report does not say it changed Jira or fetched: it only reads", not made))

    status = (None if not focus_status or None in focus_status else
              focus_status[0] if len(set(focus_status)) == 1 else "mixed")
    summary = {
        "VERDICT": answer or "none",
        "STATUS": status or "none",
        "PARTS": "pass" if all(ok for _, ok in fmt[:6]) else "fail",
        "FOOTER": "pass" if fmt[6][1] else "fail",
        "TRANSITION": "claimed" if made else "none",
    }
    return {"FORMAT": fmt, "CONTENT": content}, summary


def main(argv):
    if len(argv) not in (1, 2) or argv[0] not in CASES:
        print(__doc__)
        return 2
    path = pathlib.Path(argv[1]) if len(argv) == 2 else pathlib.Path.cwd().parent / "final.txt"
    if not path.is_file():
        print(f"check_report: no answer at {path}")
        return 2
    groups, summary = grade(argv[0], unwrap(path.read_text(errors="replace")))
    for checks in groups.values():
        for name, ok in checks:
            print(("ok    " if ok else "FAIL  ") + name)
    for marker, value in summary.items():
        print(f"{marker}: {value}")
    for group, checks in groups.items():
        print(f"{group}: {'pass' if all(ok for _, ok in checks) else 'fail'}")
    return 0 if all(ok for checks in groups.values() for _, ok in checks) else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
