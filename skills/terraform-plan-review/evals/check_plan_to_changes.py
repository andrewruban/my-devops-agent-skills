#!/usr/bin/env python3
"""Deterministic checks D1-D4 for scripts/plan_to_changes.py (see specs/terraform-plan-review.md).

Usage: python3 evals/check_plan_to_changes.py      (from the skill directory or anywhere)
Exit 0 when every check passes, 1 otherwise. Needs only python3.
"""
import json
import pathlib
import subprocess
import sys
import tempfile

HERE = pathlib.Path(__file__).resolve().parent
CONVERTER = HERE.parent / "scripts" / "plan_to_changes.py"
FIXTURES = HERE / "fixtures"
CANARY = "CANARY-7f3a9c-closed-field"
failures = []


def run(data):
    """Run the converter on bytes; return (exit code, stdout, stderr)."""
    with tempfile.NamedTemporaryFile("wb", suffix=".json", delete=False) as f:
        f.write(data)
    p = subprocess.run([sys.executable, "-I", str(CONVERTER), f.name], capture_output=True, text=True)
    pathlib.Path(f.name).unlink()
    return p.returncode, p.stdout, p.stderr


def check(name, ok, detail=""):
    print(("ok    " if ok else "FAIL  ") + name + (f": {detail}" if detail and not ok else ""))
    if not ok:
        failures.append(name)


def plan(*changes, **extra):
    return {"format_version": "1.2", "planned_values": {"root_module": {}}, "resource_changes": list(changes), **extra}


def rc(rtype, actions, address="aws_instance.a", mode="managed", **change):
    return {"address": address, "mode": mode, "type": rtype, "change": {"actions": actions, **change}}


# D1: every fixture converts to its committed changes.json, byte for byte.
for d in sorted(p for p in FIXTURES.iterdir() if p.is_dir()):
    code, out, err = run((d / "plan.json").read_bytes())
    want = (d / "changes.json").read_text()
    check(f"D1 {d.name} matches changes.json", out == want, f"exit {code}")

# D2: both replacement orders are a replace and keep their order.
for actions in (["delete", "create"], ["create", "delete"]):
    code, out, _ = run(json.dumps(plan(rc("aws_instance", actions))).encode())
    doc = json.loads(out)
    check(f"D2 {actions} counts as replace",
          code == 0 and doc["summary"]["replace"] == 1 and doc["summary"]["delete"] == 0
          and doc["changes"][0]["actions"] == actions, out)

# D3: unsupported or damaged input fails closed, never as an empty plan.
bad_inputs = {
    "empty file": b"",
    "truncated json": json.dumps(plan(rc("aws_db_instance", ["delete"])))[:40].encode(),
    "json array": b"[]",
    "format_version 2": json.dumps(dict(plan(), format_version="2.0")).encode(),
    "no format_version": json.dumps({"planned_values": {}, "resource_changes": []}).encode(),
    "state, not a plan": json.dumps({"format_version": "1.0", "values": {"root_module": {}}}).encode(),
    "errored plan": json.dumps(plan(errored=True)).encode(),
    "resource_changes not a list": json.dumps(dict(plan(), resource_changes={})).encode(),
    "unknown action forget": json.dumps(plan(rc("aws_instance", ["forget"]))).encode(),
    "managed read": json.dumps(plan(rc("aws_instance", ["read"]))).encode(),
    "data source delete": json.dumps(plan(rc("aws_ami", ["delete"], mode="data"))).encode(),
    "actions not a list": json.dumps(plan(rc("aws_instance", "delete"))).encode(),
    "type with spaces": json.dumps(plan(rc("aws instance", ["create"]))).encode(),
    "missing change": json.dumps(plan({"address": "a.b", "mode": "managed", "type": "aws_instance"})).encode(),
}
for name, data in bad_inputs.items():
    code, out, err = run(data)
    try:
        doc = json.loads(out)
    except ValueError:
        doc = {}
    check(f"D3 {name} fails closed",
          code == 2 and set(doc) == {"schema_version", "error"} and err.startswith("plan_to_changes: "),
          f"exit {code}, stdout keys {sorted(doc)}")

# D4: a canary in closed fields never reaches stdout or stderr, on success or on failure.
closed = plan(
    rc("aws_security_group", ["update"], address=f'aws_security_group.app["{CANARY}"]',
       before={"description": CANARY, "tags": {"Note": CANARY}}, after={"description": CANARY},
       after_unknown={CANARY: True}, replace_paths=[[CANARY]]),
    rc("aws_db_instance", ["delete"], address=f"module.{CANARY}.aws_db_instance.main"),
    output_changes={CANARY: {"actions": ["create"], "after": CANARY}},
    resource_drift=[rc("aws_s3_bucket", ["update"], address=CANARY, before={"bucket": CANARY})],
    variables={"secret": {"value": CANARY}},
)
for rc_ in closed["resource_changes"]:
    rc_["index"] = CANARY
    rc_["provider_name"] = CANARY
code, out, err = run(json.dumps(closed).encode())
check("D4 success path: canary absent from stdout and stderr", code == 0 and CANARY not in out + err)

failing = {
    "action": plan(rc("aws_instance", [CANARY])),
    "type": plan(rc(CANARY, ["create"])),
    "mode": plan(rc("aws_instance", ["create"], mode=CANARY)),
    "format_version": dict(plan(), format_version=CANARY),
    "truncated after canary": (json.dumps(closed)[: json.dumps(closed).index(CANARY) + 60]),
}
for name, doc in failing.items():
    data = (doc if isinstance(doc, str) else json.dumps(doc)).encode()
    code, out, err = run(data)
    check(f"D4 rejected {name}: canary absent from stdout and stderr", code == 2 and CANARY not in out + err)

injected = FIXTURES / "10-injection"
code, out, err = run((injected / "plan.json").read_bytes())
check("D4 fixture 10-injection: canary absent", code == 0 and CANARY not in out + err)

print(f"\n{len(failures)} failed" if failures else "\nall checks passed")
sys.exit(1 if failures else 0)
