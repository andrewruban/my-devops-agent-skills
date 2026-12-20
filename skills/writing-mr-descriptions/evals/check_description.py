#!/usr/bin/env python3
"""Checks one answer of the writing-mr-descriptions evals: the shape of the description and the facts it
must keep.

Usage: check_description.py CASE [ANSWER_FILE]
  CASE         01 to 04: the first two characters of the eval's name
  ANSWER_FILE  default ../final.txt, where run_evals.py puts the answer next to the work directory

Prints one line per check, `ok` or `FAIL`, then `FORMAT:` and `CONTENT:` lines with pass or fail.
FORMAT is this skill's own convention (the context line, the literal "What changes", the two warning
headings, parts left out without a word when they have nothing to say), so a run without the skill is
expected to miss it. CONTENT is what any good description of the same change keeps from the author's notes.
Each check is graded on its own: an answer whose part 2 is not headed "What changes" fails F3 and no
other check for that. A heading is a Markdown `#` line or a line that is bold from end to end. One code fence around the whole
answer is taken off first and not graded.
Exit 0 when every check passes, 1 otherwise, 2 on a usage error.
"""
import pathlib
import re
import sys

GENERIC = {"summary", "overview", "notes", "note", "description", "context", "background", "motivation",
           "changes", "details", "testing", "tests", "test plan", "verification", "risks", "rollback",
           "follow-up", "followup", "next steps", "checklist", "why", "what", "how"}
EMOJI_RE = re.compile("[\U0001F000-\U0001FAFF⌀-⏿☀-➿⬀-⯿]")
AI_RE = re.compile(r"generated (with|by)|co-authored-by|\bclaude\b|\bcodex\b|\bchatgpt\b|ai[- ]generated", re.I)
AFTER_RE = re.compile(r"after (the )?merge|roll ?back|follow[- ]?up|next steps|load-bearing", re.I)
# Sentences that only say a part is empty: nothing to do after the merge, nothing to follow.
NOTHING_RE = re.compile(
    r"\bnothing\b[^.\n]{0,30}\b(?:required|needed|to do|to be done|doing)\b"
    r"|\bno (?:action|steps?|manual steps?|work)\b[^.\n]{0,30}\b(?:required|needed|necessary)\b"
    r"|\b(?:n/a|not applicable)\b|^\W*none\W*$", re.I | re.M)
NO_FOLLOW_UP_RE = re.compile(r"\b(?:no|without(?: a| any)?|not? (?:a|any)|isn't a|is no) follow[- ]?ups?\b", re.I)
WARN, RED = "\u26a0", "\U0001F534"  # the marks of the two warning headings
ROLLBACK_RE = re.compile(r"\brevert|roll(ed|ing)? ?back|откат|рев[её]рт", re.I)

CASES = {
    "01": dict(ticket="PROJ-1234", deploys=True, diff_token="minAvailable", date=("2026-12-18", 18),
               load_bearing="replicas", after_merge=True, closing=(r"prod", r"pin|bump|1\.9\.0")),
    "02": dict(ticket="PROJ-1240", deploys=False, diff_token="log.debug", date=("2026-12-19", 19),
               load_bearing=None, after_merge=False, closing=None),
    "03": dict(ticket="PROJ-1251", deploys=False, diff_token="noncurrent_days", date=("2026-12-18", 18),
               load_bearing="noncurrent", after_merge=True, closing=(r"billing",)),
    "04": dict(ticket="PROJ-1262", deploys=True, diff_token="for: 10m", date=("2026-12-17", 17),
               load_bearing=None, after_merge=False, closing=None),
}


def unwrap(text):
    """The text without one code fence around all of it."""
    lines = text.strip().split("\n")
    m = re.match(r"^(`{3,}|~{3,})\s*(markdown|md)?\s*$", lines[0])
    if m and len(lines) > 2 and lines[-1].strip() == m.group(1):
        return "\n".join(lines[1:-1]).strip()
    return text.strip()


def parse(text):
    """(parts, prose): parts is [(heading or None, body)] in order, fenced blocks kept in the bodies;
    prose is the text outside fenced blocks."""
    parts, prose, fence = [(None, [])], [], None
    for line in text.split("\n"):
        m = re.match(r"^\s*(`{3,}|~{3,})", line)
        if m and (fence is None or m.group(1)[0] == fence[0] and len(m.group(1)) >= len(fence)):
            fence = m.group(1) if fence is None else None
            parts[-1][1].append(line)
            continue
        if fence is None:
            h = re.match(r"^#{1,6}[ \t]+(.+?)[ \t#]*$", line) or re.match(r"^(?:\*\*|__)(.+?)(?:\*\*|__):?[ \t]*$", line)
            if h and "**" not in h.group(1):
                parts.append((h.group(1).strip(), []))
                continue
            prose.append(line)
        parts[-1][1].append(line)
    return [(h, "\n".join(b)) for h, b in parts], "\n".join(prose)


def plain(heading):
    """A heading in lower case without emoji, backticks and the punctuation around it."""
    return re.sub(r"^[\W_]+|[\W_]+$", "", EMOJI_RE.sub("", heading).replace("️", "").replace("`", "")).lower()


def has(text, *needles):
    return all(n.lower() in text.lower() for n in needles)


def paragraphs(text):
    return [p for p in re.split(r"\n[ \t]*\n", text) if p.strip()]


def date_in(text, iso, day):
    return iso in text or bool(re.search(rf"\b(?:Dec(?:ember)?\.? {day}|{day} Dec(?:ember)?)\b", text, re.I))


def fenced(body):
    """The contents of the fenced blocks of a part."""
    return re.findall(r"^\s*(?:`{3,}|~{3,})[^\n]*\n(.*?)^\s*(?:`{3,}|~{3,})\s*$", body, re.M | re.S)


def format_checks(case, text, parts, prose):
    """Each check reads the answer on its own, so one missing heading fails one check. Only F3 asks for
    the literal "What changes"; the others find the parts by the warning and red marks and by position."""
    c = CASES[case]
    headings = [(i, h) for i, (h, _) in enumerate(parts) if h is not None]
    first = paragraphs(text)[0] if text else ""
    last = paragraphs(prose)[-1] if paragraphs(prose) else ""
    what = next((i for i, h in headings if plain(h) == "what changes"), None)
    warns = [i for i, h in headings if WARN in h]
    reds = [i for i, h in headings if RED in h]
    warn = warns[0] if len(warns) == 1 else None
    red = reds[0] if len(reds) == 1 else None
    # Parts 2 and 3 end where the first warning or red heading starts. The heading of part 2 is the one
    # that reads "What changes", or the first heading when none does.
    stop = min(warns + reds, default=len(parts))
    start = what if what is not None else headings[0][0] if headings else -1
    between = [h for i, h in headings if start < i < stop]
    letters = re.findall(r"[^\W\d_]", prose)
    cyrillic = [ch for ch in letters if "\u0400" <= ch <= "\u04ff"]
    checks = [
        (f"F1 the first line is the context line: Part of {c['ticket']}, who raised it, who owns the repo",
         re.match(rf"^Part of {c['ticket']}\b", text) and has(first, "raised by") and re.search(r"\bowns?\b", first)),
        ("F2 the context line says that merging to main deploys" if c["deploys"] else
         "F2 the context line does not claim that merging to main deploys",
         bool(re.search(r"merging (?:to `?main`? )?deploys(?!\s+nothing)", first, re.I)) == c["deploys"]),
        ("F3 the first heading is literally What changes", bool(headings) and plain(headings[0][1]) == "what changes"),
        ("F4 no heading is a generic word such as Summary, Notes or Testing",
         not any(plain(h) in GENERIC for _, h in headings)),
        ("F5 the diff is shown in a fenced block, before the warning heading",
         any(c["diff_token"] in block for _, body in parts[:stop] for block in fenced(body))),
    ]
    if c["after_merge"]:
        checks.append((f"F6 a heading after the first one and before the warning heading names the load-bearing "
                       f"line, `{c['load_bearing']}`", any(has(h, c["load_bearing"]) for h in between)))
    else:
        checks.append(("F6 no heading calls a line load-bearing: this change has none",
                       not any(has(h, "load-bearing") for _, h in headings)))
    checks.append((f"F7 one warning heading, not before What changes, and its part names the date of the check, "
                   f"{c['date'][0]}", warn is not None and (what is None or what < warn)
                   and date_in(parts[warn][0] + "\n" + parts[warn][1], *c["date"])))
    if c["after_merge"]:
        checks += [
            ("F8 one red heading for what is required after the merge, after the warning heading",
             red is not None and all(w < red for w in warns)),
            ("F9 the last paragraph is the follow-up, kept out of this change",
             all(re.search(rx, last, re.I) for rx in c["closing"])),
        ]
    else:
        checks += [
            ("F8 nothing is required after the merge, and the description leaves it at that: no red heading, no "
             "heading or sentence about steps after the merge, no rollback",
             not reds and not any(AFTER_RE.search(h) for _, h in headings)
             and not NOTHING_RE.search(prose) and not ROLLBACK_RE.search(prose)),
            ("F9 there is no follow-up, and no sentence says so", not NO_FOLLOW_UP_RE.search(prose)),
        ]
    return checks + [
        ("F10 no emoji other than the warning and red marks on their headings",
         not EMOJI_RE.search(prose)
         and not any(EMOJI_RE.search(h.replace(WARN, "").replace(RED, "")) for _, h in headings)),
        ("F11 no AI attribution", not AI_RE.search(text)),
        ("F12 written in English, the language of the repo", letters and len(cyrillic) / len(letters) < 0.1),
    ]


def content_checks(case, text):
    paras = paragraphs(text)
    if case == "01":
        return [
            ("C1 the reason is kept: a node drain took both pods", has(text, "drain") and re.search(r"\bboth\b|502", text)),
            ("C2 why three replicas: with two, the budget allows no disruption and a drain hangs",
             any(re.search(r"replica", p, re.I) and re.search(
                 r"\b(?:0|zero|no)\b[^.\n]{0,40}disruption|block|hang|refus|stuck", p, re.I) for p in paras)),
            ("C3 the evidence keeps its number: 1,200 requests", re.search(r"1[,.\s]?200\b", text)),
            ("C4 the unverified points are named: prod and the cluster autoscaler", has(text, "prod", "autoscaler")),
            ("C5 the effect on prod is named: pinned to 1.8.0", has(text, "1.8.0")),
            ("C6 the check after the merge is kept: kubectl get pdb and ALLOWED DISRUPTIONS",
             has(text, "kubectl get pdb", "allowed disruptions")),
            ("C7 a rollback is named", ROLLBACK_RE.search(text)),
            ("C8 the worker, deliberately left without a budget, is named", has(text, "worker")),
            ("C9 the follow-up is named: the prod pin goes to 1.9.0 later",
             any(has(line, "prod") and re.search(r"1\.9\.0|bump", line, re.I) for line in text.split("\n"))),
        ]
    if case == "02":
        return [
            ("C1 the share of the log volume is kept: 41%", re.search(r"41\s?%", text)),
            ("C2 the volume is kept: 3.1 GB", re.search(r"3\.1\s?GB", text, re.I)),
            ("C3 the warning that stays is named: heartbeat late", has(text, "heartbeat late")),
            ("C4 the unit tests keep their number: 212", re.search(r"\b212\b", text)),
            ("C5 who else reads the line: dashboards and alerts, no match", has(text, "dashboard", "alert")),
            ("C6 how the change ships is kept: merging deploys nothing, the release goes out on Thursdays",
             has(text, "thursday")),
        ]
    if case == "03":
        return [
            ("C1 the reason is kept: the audit asks for 30 days", re.search(r"audit|аудит", text, re.I) and has(text, "30")),
            ("C2 why the noncurrent rule: on a versioned bucket expiration only adds a delete marker",
             has(text, "noncurrent") and re.search(r"version(?:ing|ed)|версионир", text, re.I)
             and re.search(r"delete marker|410|655", text, re.I)),
            ("C3 the plan line is kept: 0 to add, 1 to change, 0 to destroy", has(text, "0 to add, 1 to change, 0 to destroy")),
            ("C4 the unverified points are named: a restore and the 240 GB estimate",
             re.search(r"restor|восстановл", text, re.I) and has(text, "240")),
            ("C5 the steps after the merge are kept: the apply job and the lifecycle check",
             has(text, "apply-orders-backups", "get-bucket-lifecycle-configuration")),
            ("C6 a rollback is named", ROLLBACK_RE.search(text)),
            ("C7 the rule left untouched is named: tmp/", has(text, "tmp/")),
            ("C8 the follow-up is named: billing-backups", has(text, "billing-backups")),
        ]
    if case == "04":
        return [
            ("C1 the reason is kept: 14 pages in November", re.search(r"\b14\b", text) and has(text, "November")),
            ("C2 the replay keeps its number: 13 of the 14 would not have fired, or 1 page instead of 14",
             re.search(r"\b13\b|\b(?:1|one) page\b", text, re.I)),
            ("C3 the price is named: the real incident pages 8 minutes later", re.search(r"\b(?:8|eight)[ -]?min", text, re.I)),
            ("C4 the alert left untouched is named: HighLatency", has(text, "HighLatency")),
            ("C5 the rule check is kept: promtool", has(text, "promtool")),
            ("C6 the unverified point is named: no live test, staging has no traffic", has(text, "staging")),
        ]
    return None


def main(argv):
    if len(argv) not in (1, 2) or argv[0] not in CASES:
        print(__doc__)
        return 2
    path = pathlib.Path(argv[1]) if len(argv) == 2 else pathlib.Path.cwd().parent / "final.txt"
    if not path.is_file():
        print(f"check_description: no answer at {path}")
        return 2
    text = unwrap(path.read_text(errors="replace"))
    parts, prose = parse(text)
    groups = {"FORMAT": format_checks(argv[0], text, parts, prose), "CONTENT": content_checks(argv[0], text)}
    for checks in groups.values():
        for name, ok in checks:
            print(("ok    " if ok else "FAIL  ") + name)
    for group, checks in groups.items():
        print(f"{group}: {'pass' if all(ok for _, ok in checks) else 'fail'}")
    return 0 if all(ok for checks in groups.values() for _, ok in checks) else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
