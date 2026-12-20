#!/usr/bin/env python3
"""Regression cases for terraform-plan-review, one per confirmed papercut in evals/papercuts/.

Usage: python3 evals/check_regressions.py      (from the skill directory or anywhere in the catalog)
Exit 0 when every case passes, 1 otherwise. Needs only python3 and runs offline.
"""
import json
import pathlib
import re
import subprocess
import sys
import tempfile

HERE = pathlib.Path(__file__).resolve().parent
SKILL_DIR = HERE.parent
CONVERTER = SKILL_DIR / "scripts" / "plan_to_changes.py"
SPEC = SKILL_DIR.parent.parent / "specs" / "terraform-plan-review.md"
failures = []


def check(name, ok, detail=""):
    print(("ok    " if ok else "FAIL  ") + name + (f": {detail}" if detail and not ok else ""))
    if not ok:
        failures.append(name)


# R1, papercuts/0001: every error code the converter writes is listed where the agent and the engineer
# look it up, so an invalid-input report can name it.
emitted = sorted(set(re.findall(r'(?:Unsupported|fail)\("([a-z_]+)"\)', CONVERTER.read_text())))
for doc in (SPEC, SKILL_DIR / "SKILL.md"):
    text = doc.read_text()
    missing = [c for c in emitted if f"`{c}`" not in text]
    check(f"R1 every converter error code is listed in {doc.name}", not missing, "missing " + ", ".join(missing))

with tempfile.TemporaryDirectory() as tmp:
    p = subprocess.run([sys.executable, "-I", str(CONVERTER), str(HERE / "fixtures" / "04-delete-rds" / "plan.json"),
                        "--map", str(pathlib.Path(tmp) / "missing" / "ids.json")], capture_output=True, text=True)
check("R1 an unwritable --map fails closed",
      p.returncode == 2 and json.loads(p.stdout or "{}") == {"schema_version": "1", "error": "unwritable_map"},
      f"exit {p.returncode}")

print(f"\n{len(failures)} failed" if failures else "\nall regression cases passed")
sys.exit(1 if failures else 0)
