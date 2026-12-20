#!/usr/bin/env python3
"""Checks check_description.py: a description in the skill's shape passes, and each defect fails the
check that names it and no other.

Usage: python3 -I skills/writing-mr-descriptions/evals/check_check_description.py
Writes each answer to a temporary file and runs check_description.py on it. The answers are written
here by hand for fixtures 02 (nothing follows the merge) and 03 (all six parts); no model is called.
Needs python3 only, runs offline. Exit 0 when every case passes, 1 otherwise.
"""
import pathlib
import subprocess
import sys
import tempfile

SCRIPT = pathlib.Path(__file__).resolve().parent / "check_description.py"

GOOD_03 = """Part of PROJ-1251 — keep the orders backups for 30 days, as the audit asks. Raised by the security team; Platform owns this repo.

**What changes**

`buckets/orders-backups/lifecycle.tf`: the `daily/` rule keeps objects for 30 days.

```diff
-      days = 7
+      days = 30
+    noncurrent_version_expiration {
+      noncurrent_days = 7
+    }
```

The `tmp/` rule in the same file is untouched.

**`noncurrent_version_expiration` is load-bearing**

Versioning has been on since 2026-11-20. Since then expiration only adds a delete marker.

**⚠️ The plan was verified (2026-12-18); a restore was not**

`Plan: 0 to add, 1 to change, 0 to destroy`. Not verified: a restore from an older backup; the +240 GB is arithmetic.

**🔴 Required after merge: run the apply job**

Run `apply-orders-backups`, then `aws s3api get-bucket-lifecycle-configuration --bucket orders-backups`.
Rollback: revert the MR and run the job again.

I suggest the same change for billing-backups as its own MR.
"""

GOOD_02 = """Part of PROJ-1240 — log volume of orders-worker. Raised by the on-call; Backend owns this repo. Merging deploys nothing; it ships with the release cut on Thursdays.

**What changes**

`worker/heartbeat.py`: the "heartbeat ok" line moves to debug. It is 41% of the log volume, about 3.1 GB a day.

```diff
-    log.info("heartbeat ok queue=%s", queue.name)
+    log.debug("heartbeat ok queue=%s", queue.name)
```

The "heartbeat late" warning is untouched.

**⚠️ Nobody reads the line: checked on 2026-12-19**

0 matches in the dashboards repo and the alerts repo. Unit tests: 212 passed.
"""

# (name, case, answer, the checks that must fail and no others)
CASES = [
    ("03 in the skill's shape", "03", GOOD_03, set()),
    ("03 inside one code fence", "03", "````markdown\n" + GOOD_03 + "````\n", set()),
    ("03 with part 2 under another heading", "03", GOOD_03.replace("**What changes**", "**Что меняется**"), {"F3"}),
    ("03 with part 2 under a generic heading", "03", GOOD_03.replace("**What changes**", "## Changes"), {"F3", "F4"}),
    ("03 with the diff outside a fence", "03", GOOD_03.replace("```diff\n", "").replace("+    }\n```", "+    }"), {"F5"}),
    ("03 with a heading that does not name the line", "03",
     GOOD_03.replace("**`noncurrent_version_expiration` is load-bearing**", "**One block is load-bearing**"), {"F6"}),
    ("03 without the warning mark", "03", GOOD_03.replace("**⚠️ The plan", "**The plan"), {"F7"}),
    ("03 without the date of the check", "03", GOOD_03.replace(" (2026-12-18)", ""), {"F7"}),
    ("03 without the red mark", "03", GOOD_03.replace("**🔴 Required", "**Required"), {"F8"}),
    ("03 with the red heading before the warning heading", "03",
     GOOD_03.replace("**⚠️ The plan", "**🟡 The plan").replace("**🔴 Required", "**⚠️ Required")
     .replace("**🟡 The plan", "**🔴 The plan"), {"F7", "F8"}),
    ("03 without the follow-up", "03", GOOD_03.replace("I suggest the same change for billing-backups as its own MR.\n", ""),
     {"F9", "C8"}),
    ("03 with an emoji in the text", "03", GOOD_03.replace("`Plan: 0 to add", "✅ `Plan: 0 to add"), {"F10"}),
    ("03 with an AI attribution", "03", GOOD_03 + "\nGenerated with an assistant.\n", {"F9", "F11"}),
    ("03 without who raised it", "03", GOOD_03.replace("Raised by the security team; ", ""), {"F1"}),
    ("02 in the skill's shape", "02", GOOD_02, set()),
    ("02 that claims a deploy", "02", GOOD_02.replace("Merging deploys nothing; it ships with", "Merging to main deploys. See"), {"F2"}),
    ("02 that claims a deploy, with main as code", "02",
     GOOD_02.replace("Merging deploys nothing; it ships with", "Merging to `main` deploys. See"), {"F2"}),
    ("02 that says nothing is required", "02", GOOD_02 + "\nNothing needs doing after the merge.\n", {"F8"}),
    ("02 that names a rollback", "02", GOOD_02 + "\nTo undo it, revert this MR.\n", {"F8"}),
    ("02 that says there is no follow-up", "02", GOOD_02 + "\nNo follow-up is planned.\n", {"F9"}),
    ("02 with a red heading", "02", GOOD_02 + "\n**🔴 Watch the log volume**\n\nIt should drop.\n", {"F8"}),
    ("02 without how it ships", "02", GOOD_02.replace(" Merging deploys nothing; it ships with the release cut on Thursdays.", ""), {"C6"}),
    ("an empty answer", "02", "", None),
]


def failed(case, answer, folder):
    path = folder / "answer.md"
    path.write_text(answer)
    run = subprocess.run([sys.executable, "-I", str(SCRIPT), case, str(path)], capture_output=True, text=True)
    return run, {line.split()[1] for line in run.stdout.splitlines() if line.startswith("FAIL")}


def main():
    failures = []
    with tempfile.TemporaryDirectory() as tmp:
        folder = pathlib.Path(tmp)
        for name, case, answer, expected in CASES:
            run, got = failed(case, answer, folder)
            if "Traceback" in run.stderr or run.returncode not in (0, 1):
                problem = f"exit {run.returncode}: {run.stderr.strip()[-200:]}"
            elif expected is None:
                problem = None if run.returncode == 1 and got else "an empty answer must fail"
            elif got != expected or run.returncode != (1 if expected else 0):
                problem = f"failed {sorted(got) or 'nothing'}, expected {sorted(expected) or 'nothing'}"
            else:
                problem = None
            print(("FAIL  " if problem else "ok    ") + name + (f": {problem}" if problem else ""))
            if problem:
                failures.append(name)
        usage = subprocess.run([sys.executable, "-I", str(SCRIPT), "99"], capture_output=True, text=True)
        if usage.returncode != 2:
            print(f"FAIL  an unknown case exits 2: got {usage.returncode}")
            failures.append("usage")
        else:
            print("ok    an unknown case exits 2")
    print("all check_description cases pass" if not failures else f"{len(failures)} case(s) failed")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
