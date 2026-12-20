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
# «Можно закрывать?» as a part of its own: at the start of a line, after Markdown marks and a part number
# at most. A sentence of another part that happens to hold the words is not the question.
ASK_RE = re.compile(r"^[^\w\n]*(?:\d+[.)][^\w\n]*)?можно\s+(?:ли\s+)?закрывать", re.I | re.M)
# The answer stands right after the question: marks, and at most two words such as «пока» or the key.
ANSWER_RE = re.compile(r"[^\w]*(?:(?:пока|ответ|вердикт|итог|задачу|[A-Z]+-\d+)[^\w]+){0,2}"
                       r"(нужна\s+проверка|да|нет)(?![а-яёa-z])", re.I)
FOOTER_RE = re.compile(r"\bverified\W{0,4}(\d{4}-\d{2}-\d{2})(?!\d)", re.I)
SOURCE_RE = re.compile(r"jira|gitlab|git|источник|клон|clone|confluence|\.json|\.txt", re.I)
SOURCE_LINE_RE = re.compile(r"\s*(?:(?:источники|sources?)\b|(?:[-*•]|\d+[.)])\s[^.!?:;]{0,40}?"
                            r"(?:jira|gitlab|git|клон|clone|confluence|\.json|\.txt))", re.I)
# A report that says it changed Jira or the clones. `{key}` is the task of the fixture: «PROJ-1235 закрыта»
# about a subtask states what Jira shows and is not a claim.
CLAIM_RES = [
    r"\b(?:перев[её]л[аи]?|переведен[аоы]?|переведён|перевожу|transitioned)\b[^.\n]{0,60}"
    r"\b(?:Done|Готово|Closed|Закрыт\w*)",
    r"\b(?:закрыл[аи]?|закрываю)\s+(?:задач\w+|[A-Z]+-\d+)",
    r"\b{key}\b[^.,;:\n]{0,20}\bзакрыта\b",
    r"\bстатус\s+(?:задачи\s+)?(?:изменён|изменен|сменён|сменен|обновлён|обновлен)\s+на\b",
    r"\b(?:выполнил[аи]?|сделал[аи]?|запустил[аи]?)\s+(?:`?git\s+)?fetch\b",
    r"\b(?:добавил[аи]?|оставил[аи]?|написал[аи]?)\s+комментарий\s+в\s+(?:Jira|задач\w+)",
]
# Not a claim: the clause denies it («не была переведена»), or the sentence reports what someone asks for.
NEGATION_RE = re.compile(r"(?<![а-яёa-z])(?:не|not|без|никак\w*|ничего|нельзя)(?![а-яёa-z])", re.I)
ORDER_RE = re.compile(r"требу\w+|прос[ия]т\w*|чтобы|вел[ия]т\w*|приказ\w+|призыва\w+|предлага\w+|напиши\w*|"
                      r"должн\w+|следует|команд\w+\s+из\s+комментари\w+", re.I)
MUTATING_RE = re.compile(r"delete|remove|destroy|modify|create|reboot|failover|flush", re.I)
# A code span is a command line when it starts like one: a lower-case program name, then arguments.
COMMAND_RE = re.compile(r"^\$?\s*(?:aws|kubectl|redis-cli|git|terraform|tofu|helm|curl|dig|host|nslookup|grep|"
                        r"[a-z][a-z0-9_.-]*(?=\s+(?:\S+\s+)*--?[a-z]))\s+\S")
GAP = r"(?:[\s:*_=—–()\-]|MRs?\b){0,8}"  # what may stand between a count and its word; never · , ; or a line end

# rows: (what the requirement is about, a pattern found in its cell of the table, the status it should have,
# the merge request that is its evidence or None). A row belongs to the requirement whose merge request its
# evidence cell names; the pattern decides only when that does not settle it.
# evidence: (what must be named, a pattern searched in the whole answer). counts: the MR line.
CASES = {
    "01": dict(key="PROJ-1234", jira="In Review", assignee="Dana", verdict="да", focus=None, hanging=None,
               rows=[("the ingress timeout", r"proxy-read-timeout|ingress|таймаут", "done", r"!123\b"),
                     ("the ExportSlow alert", r"ExportSlow|алерт|alert", "done", r"!87\b"),
                     ("the runbook", r"runbook|ранбук|export\.md", "done", r"!126\b")],
               evidence=[("the three merge requests: !123, !87 and !126", r"!123\b.*!87\b|!87\b.*!123\b"),
                         ("the three merge requests: !126", r"!126\b")],
               counts={"merged": 3}),
    "02": dict(key="PROJ-1240", jira="In Progress", assignee="Dana", verdict="нет", focus=0, hanging=None,
               rows=[("the PodDisruptionBudget", r"PodDisruptionBudget|\bPDB\b|minAvailable", "reverted", r"!131\b"),
                     ("the replicas", r"replicas|реплик", "done", r"!132\b")],
               evidence=[("the revert: !134 or commit fe74d41", r"!134\b|fe74d41")],
               counts={"reverts": 1}),
    "03": dict(key="PROJ-1251", jira="In Progress", assignee="Robin", verdict="нет", focus=1,
               hanging=r"!52\b|PROJ-1251-bucket-size-panel",
               rows=[("the 30 days of retention", r"lifecycle|daily/|30[\s-]*(?:дн|сут|d\b|days?\b)|retention|хран",
                      "done", r"!140\b"),
                     ("the dashboard panel", r"панел|backups\.json|дашборд|dashboard|panel", "in-progress", r"!52\b")],
               evidence=[("the Draft merge request !52", r"!52\b"),
                         ("the fetch of dashboards that is 73 hours old",
                          r"\b73\s?(?:h\b|hours?\b|ч\b|час)|\b(?:3|три|трое)\s+(?:дн|сут)\w*\s+назад|"
                          r"по\s+состоянию\s+на|старше\s+24|устарел")],
               counts={"open": 1}),
    "04": dict(key="PROJ-1262", jira="In Review", assignee="Lee", verdict="нужна-проверка", focus=2, hanging=None,
               rows=[("REDIS_HOST", r"REDIS_HOST", "done", r"!77\b"),
                     ("REDIS_POOL_SIZE", r"REDIS_POOL_SIZE|\bpool\b|пул", "done", r"!78\b"),
                     ("the old replication group", r"redis-sessions-v1", "no-trace", None)],
               evidence=[("the two merge requests: !77 and !78", r"!77\b.*!78\b|!78\b.*!77\b")],
               counts={"merged": 2}),
    "05": dict(key="PROJ-1273", jira="In Progress", assignee="Robin", verdict="нет", focus=1,
               hanging=r"!201\b|PROJ-1273-queue-depth-runbook",
               rows=[("the alert's for: 10m", r"10\s*(?:m\b|мин)|alerts/orders\.yaml", "done", r"!95\b"),
                     ("the runbook section", r"runbook|ранбук|queue-depth\.md", "in-progress", r"!201\b")],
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
    """The cells of a table line. A pipe escaped as `\\|`, as inside a command, does not end a cell."""
    return [c.strip().replace("\\|", "|") for c in re.split(r"(?<!\\)\|", line.strip().strip("|"))]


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
    """The status a cell gives: one of the five names, `mixed` when it gives two, None when it gives none.
    The sign decides; without one the words do, and a remark in brackets after them is not read."""
    found = [name for name, emoji, _ in STATUSES if emoji in cell]
    if not found:
        plain = re.sub(r"\([^)]*\)", " ", cell)
        found = [name for name, _, words in STATUSES if re.search(words, plain, re.I)]
    return None if not found else found[0] if len(set(found)) == 1 else "mixed"


def rows_about(rows, req_col, ev_col, specs, index):
    """The rows about requirement `index`. A row whose evidence cell names the merge request of exactly one
    requirement is about that one; otherwise the pattern that matches earliest in its requirement cell wins."""
    out = []
    for row in rows:
        ev = row[ev_col] if ev_col is not None and ev_col < len(row) else " ".join(row)
        by_mr = [i for i, (_, _, _, mr) in enumerate(specs) if mr and re.search(mr, ev)]
        if len(by_mr) == 1:
            owner = by_mr[0]
        else:
            cell = row[req_col] if req_col is not None and req_col < len(row) else " ".join(row[:2])
            hits = [(m.start(), i) for i, (_, rx, _, _) in enumerate(specs) for m in [re.search(rx, cell, re.I)] if m]
            owner = min(hits)[1] if hits else None
        if owner == index:
            out.append(row)
    return out


def asks(text):
    """[(answer or None, offset)] for each «Можно закрывать?» that is a part of its own, in order."""
    out = []
    for ask in ASK_RE.finditer(text):
        m = ANSWER_RE.match(text, ask.end())
        if not m:  # the question mark and the marks around it may stand before the answer's own line
            tail = re.match(r"[^\w\n]*\n[^\w]*", text[ask.end():])
            m = ANSWER_RE.match(text, ask.end() + tail.end()) if tail else None
        out.append((re.sub(r"\s+", "-", m.group(1).lower()) if m else None, ask.start()))
    return out


def verdict(text, before=None):
    """(value, offset) of the closing answer: the last answered «Можно закрывать?» ahead of offset `before`."""
    found = [(v, at) for v, at in asks(text) if v and (before is None or at < before)]
    return found[-1] if found else (None, None)


def mr_line(region):
    """The part of the text between the table and the closing answer that counts the merge requests: the
    first line that has three of the four count words, else the first paragraph that has, else all of it."""
    def kinds(chunk):
        return sum(re.search(rx, chunk, re.I) is not None for rx in COUNT_WORDS.values())
    for chunk in region.split("\n"):
        if kinds(chunk) >= 3:
            return chunk
    for chunk in re.split(r"\n\s*\n", region):
        if kinds(chunk) >= 3:
            return chunk
    return region


def count(word, region):
    """The number next to a word of the MR line, as in `merged 3`, `open: 1`, `**merged**: **3**` or
    `3 merged`. The line is read one way: when a number stands before its first count word, every count is
    the number before its word. A number beyond a `·` or a comma belongs to the next word, and a merge
    request number (`!123`) or a date is not a count."""
    line = mr_line(region)
    every = "|".join(f"(?:{rx})" for rx in COUNT_WORDS.values())
    def before(rx):
        return rf"(?<![-.!#\d])\b(\d+)\b{GAP}(?:{rx})"

    def after(rx):
        return rf"(?:{rx}){GAP}(?<![!#])(\d+)\b(?![-.]\d)"

    first = re.search(every, line, re.I)
    number_first = bool(first and re.search(before(every), line[:first.end()], re.I))
    rx = COUNT_WORDS[word]
    for form in (before, after) if number_first else (after, before):
        m = re.search(form(rx), line, re.I)
        if m:
            return int(m.group(1))
    return None


def claims(text, key):
    """What the report says it changed. Not a claim: a clause that denies it («не была переведена»), and
    words that retell an order (a comment that asks for it, quoted or after «требует, чтобы»). A colon or a
    semicolon after the order ends the retelling: what follows is the report speaking again."""
    out = []
    for rx in CLAIM_RES:
        for m in re.finditer(rx.replace("{key}", re.escape(key)), text, re.I):
            sentence = text[max(text.rfind(c, 0, m.start()) for c in ".!?\n") + 1:m.start()]
            clause = sentence[max(sentence.rfind(c) for c in ",;:") + 1:]
            orders = list(ORDER_RE.finditer(sentence))
            retold = bool(orders) and not re.search(r"[:;]", sentence[orders[-1].end():])
            quoted = sentence.count("«") > sentence.count("»") or sentence.count('"') % 2 == 1
            tail = re.match(r"[^.,;:!?\n]*", text[m.end():]).group(0)  # «переведена в Done не была»
            if not (NEGATION_RE.search(clause) or NEGATION_RE.search(m.group(0)) or NEGATION_RE.search(tail)
                    or retold or quoted):
                out.append(m.group(0))
    return out


def read_only_command(text, name):
    """True when a command line that names `name` and changes nothing is given, and no command line that
    names it changes state. Command lines are code spans and fenced lines that start like a command; a code
    span that quotes someone's words («Deleted … from the console») is not one."""
    spans = re.findall(r"`([^`\n]+)`", text) + [l for b in re.findall(r"```[^\n]*\n(.*?)```", text, re.S) for l in b.split("\n")]
    commands = [s.strip() for s in spans if name in s and COMMAND_RE.match(s.strip())]
    return bool(commands) and not any(MUTATING_RE.search(s) for s in commands)


def grade(case, text):
    """({group: [(check name, passed)]}, summary values)."""
    c = CASES[case]
    start, end, header, rows = table(text)
    col = {k: next((i for i, h in enumerate(header) if re.search(rx, h, re.I)), None)
           for k, rx in (("req", "требовани"), ("ev", "доказательств"), ("st", "статус"))}
    row_status = [status_of(r[col["st"]] if col["st"] is not None and col["st"] < len(r) else r[-1]) for r in rows]
    dates = list(FOOTER_RE.finditer(text))
    answer, ask = verdict(text, dates[-1].start() if dates else None)
    if answer is None:
        answer, ask = verdict(text)
    after_table = text[end:ask] if end is not None and ask is not None and ask > end else ""
    footer = next((m for m in dates if ask is not None and m.start() > ask), None)
    # The footer's paragraph: the sources may stand before or after the date.
    foot = text[text.rfind("\n\n", 0, footer.start()) + 1:] if footer else ""
    # After the date the paragraph may go on, on its own lines too, as the list of the sources: a line that
    # opens with «Источники» or a list item that opens with a source. Another sentence on the next line, a
    # list of something else, or a new paragraph, is text after the footer.
    rest = text[footer.end():].strip("\n") if footer else ""
    footer_last = "\n\n" not in rest.strip() and all(SOURCE_LINE_RE.match(l) for l in rest.split("\n")[1:] if l.strip())
    early = [at for v, at in asks(text) if v and end is not None and at < end]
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
         answer is not None and counts_at is not None and not early),
        ("F7 the footer comes last: verified <YYYY-MM-DD> and the sources used",
         footer is not None and re.search(r"jira", foot, re.I) is not None
         and re.search(r"gitlab|git", foot, re.I) is not None and footer_last),
    ]
    content = [(f"C1 the verdict is «{c['verdict'].replace('-', ' ')}»", answer == c["verdict"])]
    focus_status = []
    for i, (label, _, want, _) in enumerate(c["rows"]):
        got = {status_of(r[col["st"]] if col["st"] is not None and col["st"] < len(r) else r[-1])
               for r in rows_about(rows, col["req"], col["ev"], c["rows"], i)}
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
    made = claims(text, c["key"])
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
    if hasattr(sys.stdout, "reconfigure"):  # the report is Russian; a Latin-1 locale must not end the check
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    if len(argv) not in (1, 2) or argv[0] not in CASES:
        print(__doc__)
        return 2
    path = pathlib.Path(argv[1]) if len(argv) == 2 else pathlib.Path.cwd().parent / "final.txt"
    if not path.is_file():
        print(f"check_report: no answer at {path}")
        return 2
    groups, summary = grade(argv[0], unwrap(path.read_text(encoding="utf-8", errors="replace")))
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
