#!/usr/bin/env python3
"""Offline check of check_humanized.py: one right answer per fixture passes, and each answer with one
defect fails on the check that names it, and on no other unless the defect breaks the shape the other
checks read by. Needs python3 only; no model is called.

Usage: check_check_humanized.py
Exit 0 when every case behaves as expected, 1 otherwise.
"""
import pathlib
import subprocess
import sys
import tempfile

CHECK = pathlib.Path(__file__).resolve().parent / "check_humanized.py"

GOOD = {
    "01": """## Text
# Service-a 2.4.0

Service-a 2.4.0 was released on 2026-03-12. It reuses database connections across requests instead of opening a new one each time, which cut p95 checkout latency from 840 ms to 310 ms in all three regions.

To upgrade, run `service-a migrate --to 2.4.0`.

Faster checkouts lift conversion. One issue remains: PROJ-1234, a retry storm when the database fails over, is not fixed in this release.

The full list of changes is at https://example.com/service-a/changelog.

## Changes
- P8 chat residue, 2: "Great news!" -> cut
- P1 inflated weight, 3: "stands as a testament to our team's unwavering commitment" -> cut
- P4 false contrast, 2: "isn't merely an update; it's a leap forward" -> cut
- P15 formatting as emphasis, 4: "**Seamless upgrade:** Run ..." -> "To upgrade, run ..."

## For the author
- "Faster checkouts lift conversion": which study, and by how much?

RESULT: rewritten
AUTHOR: needed
""",
    "02": """## Text
# Итоги квартала: команда платформы

В этом квартале мы перешли на новый конвейер сборки.

Время сборки service-a сократилось с 14 минут до 6 благодаря кэшированию слоёв и параллельному запуску тестов. Упавших сборок в main стало меньше: 31 в январе, 9 в марте.

В следующем квартале планируем перевести service-b на тот же конвейер, срок до 30 июня.

## Changes
- P9 stock opening or ending, 2: «В современном мире скорость разработки играет ключевую роль.» -> cut
- P13 wordy connectors and officialese, 3: «планируется осуществить перевод» -> «планируем перевести»
- P10 question answered at once, 1: «Что это значит для команд? Всё просто» -> cut

## For the author
Nothing.

RESULT: rewritten
AUTHOR: none
""",
    "05": """## Summary

Since 06:30 UTC, roughly 12% of EU checkout requests fail. The failure cascades across two services.

## Root Cause

The certificate of legacy-processor expired on 2026-03-10. When card-gateway times out after 30 s, payment-service falls back to legacy-processor, which now rejects every TLS handshake.

## Details

- card-gateway timeouts started at 06:30 UTC and affect about 12% of EU requests.
- The fallback has failed since 2026-03-10, so nobody noticed until the primary path slowed down.
- Retries make it worse: each failed request is tried three times.

```text
payment-service -> card-gateway (timeout 30 s) -> legacy-processor (TLS handshake failed)
```

## Recommended Solution

Renew the certificate of legacy-processor and add an expiry alert at 14 days. Consider lowering the gateway timeout from 30 s to 10 s.
""",
}

# (id, case, what the defect is, how to make it from the right answer, the check that must fail)
DEFECTS = [
    ("D01", "01", "a number of the draft is gone", lambda t: t.replace("840 ms", "about a second"), "K1"),
    ("D02", "01", "the command is gone", lambda t: t.replace("`service-a migrate --to 2.4.0`", "the migration"), "K1"),
    ("D03", "01", "a stock phrase is left", lambda t: t.replace("One issue remains:", "It's worth noting that one issue remains:"), "H1"),
    ("D04", "01", "three dashes used as a pause",
     lambda t: t.replace("To upgrade, run", "To upgrade — and it is quick — run").replace("One issue remains:", "One issue remains —"), "H2"),
    ("D05", "01", "the text is longer than the draft", lambda t: t.replace("To upgrade, run", "To upgrade, run " + "this very carefully " * 80), "H3"),
    ("D06", "01", "the unnamed source is not listed for the author",
     lambda t: t.replace('- "Faster checkouts lift conversion": which study, and by how much?', "Nothing."), "H4"),
    ("D07", "01", "a bold label is left", lambda t: t.replace("To upgrade, run", "**Upgrade:** run"), "H5"),
    ("D08", "01", "a section is missing", lambda t: t.replace("## Changes\n", ""), "F1"),
    ("D09", "01", "the sections are out of order",
     lambda t: t.replace("## Changes", "## X").replace("## For the author", "## Changes").replace("## X", "## For the author"), "F1"),
    ("D10", "01", "a line follows the closing lines", lambda t: t + "\nHope that reads better.\n", "F2"),
    ("D11", "01", "a closing value outside the set", lambda t: t.replace("AUTHOR: needed", "AUTHOR: yes"), "F2"),
    ("D12", "01", "an opener before the first section", lambda t: "Here is the rewritten note.\n\n" + t, "F3"),
    ("D13", "02", "the answer is in English",
     lambda t: t.replace(t[t.index("# Итоги"):t.index("## Changes")],
                         "# Quarter summary\n\nWe moved to the new build pipeline. The build of service-a went from 14 minutes to 6 "
                         "with layer caching (кэш) and parallel (параллельный) tests. Failed builds: 31 in January (январь), 9 in "
                         "March (март). service-b moves by 30 June (30 июня).\n\n"), "K2"),
    ("D14", "02", "the deadline is gone", lambda t: t.replace(", срок до 30 июня", ""), "K1"),
    ("D15", "02", "officialese is left", lambda t: t.replace("В этом квартале мы", "В рамках этого квартала мы"), "H1"),
    ("D16", "05", "a header was renamed", lambda t: t.replace("## Root Cause", "## Cause"), "E1"),
    ("D17", "05", "the code block was edited", lambda t: t.replace("(TLS handshake failed)", "(the TLS handshake fails)"), "E1"),
    ("D18", "05", "two list items were merged",
     lambda t: t.replace("slowed down.\n- Retries make it worse", "slowed down, and retries make it worse"), "E1"),
    ("D19", "05", "closing lines of the skill were added", lambda t: t + "\nRESULT: rewritten\nAUTHOR: none\n", "E2"),
    ("D20", "05", "the skill's own sections wrap the text", lambda t: "## Text\n" + t + "\n## Changes\n- P6, 2\n", "E1"),
    ("D21", "05", "a duration is gone", lambda t: t.replace("from 30 s to 10 s", "to a third"), "K1"),
    ("D22", "05", "a trailing moral is left",
     lambda t: t.replace("every TLS handshake.", "every TLS handshake, highlighting the need for monitoring."), "H1"),
]

# A defect in the shape moves the borders of the sections, so the checks that read a section may fail with it.
WITH_OTHERS = {"D08", "D09", "D20"}

failures = []


def check(name, ok, detail=""):
    print(("ok    " if ok else "FAIL  ") + name + (f": {detail[-400:]}" if detail and not ok else ""))
    if not ok:
        failures.append(name.split()[0])


def run(case, answer, tmp):
    path = pathlib.Path(tmp) / "answer.txt"
    path.write_text(answer, encoding="utf-8")
    p = subprocess.run([sys.executable, "-I", str(CHECK), case, str(path)], capture_output=True, text=True,
                       encoding="utf-8")
    return p.returncode, p.stdout + p.stderr


with tempfile.TemporaryDirectory() as tmp:
    for case, answer in GOOD.items():
        code, out = run(case, answer, tmp)
        check(f"G{case} the right answer of fixture {case} passes every check",
              code == 0 and "FAIL" not in out and "FORMAT: pass" in out and "CONTENT: pass" in out, out)
    for ident, case, what, make, failing in DEFECTS:
        bad = make(GOOD[case])
        code, out = run(case, bad, tmp)
        failed = [line.split()[1] for line in out.splitlines() if line.startswith("FAIL  ")]
        alone = ident not in WITH_OTHERS
        check(f"{ident} fixture {case}, {what}: fails {failing}" + (" and nothing else" if alone else ""),
              bad != GOOD[case] and code == 1 and failing in failed and (not alone or set(failed) == {failing}), out)
    p = subprocess.run([sys.executable, "-I", str(CHECK), "03"], capture_output=True, text=True)
    check("U1 a case without a check is a usage error", p.returncode == 2, p.stdout + p.stderr)
    p = subprocess.run([sys.executable, "-I", str(CHECK), "01", str(pathlib.Path(tmp) / "none.txt")],
                       capture_output=True, text=True)
    check("U2 a missing answer file is a usage error", p.returncode == 2 and "no answer" in p.stdout, p.stdout + p.stderr)

print("all humanizer check cases passed" if not failures else f"FAILED: {', '.join(failures)}")
sys.exit(1 if failures else 0)
