#!/usr/bin/env python3
"""Turn `terraform show -json <planfile>` output into the changes.json that terraform-plan-review reads.

Usage: plan_to_changes.py PLAN_JSON [--map MAP_JSON] > changes.json
       PLAN_JSON may be '-' to read stdin.

Run it on the trusted side, where the plan lives; only changes.json goes to the agent. For each resource
change it keeps an opaque id (r1, r2, ...), the resource type and the actions. Everything else is dropped:
addresses, module paths, count and for_each keys, before/after values, output changes, drift, provider
names. --map writes the id -> address table for the engineer; it stays on the trusted side.

Exit 0: changes.json on stdout.
Exit 2: the input is not a plan this script supports. stdout gets {"schema_version": "1", "error": CODE}
        and stderr gets "plan_to_changes: CODE", so a failed conversion never reads as "no changes".
        Neither message contains any part of the input.
"""
import argparse
import json
import re
import sys

SCHEMA_VERSION = "1"

# Terraform's change.actions values this version understands, and the summary bucket each one counts in.
# Anything else (for example "forget" from a `removed` block) fails closed.
KINDS = {
    ("no-op",): "no_op",
    ("create",): "create",
    ("read",): "read",
    ("update",): "update",
    ("delete",): "delete",
    ("delete", "create"): "replace",
    ("create", "delete"): "replace",
}
TYPE_RE = re.compile(r"[a-z][a-z0-9_]{0,127}")


class Unsupported(Exception):
    """Input this script refuses. The message is a fixed code, never input data."""


def convert(plan):
    if not isinstance(plan, dict):
        raise Unsupported("not_an_object")
    version = plan.get("format_version")
    if not isinstance(version, str) or version.split(".")[0] != "1":
        raise Unsupported("unsupported_format_version")
    if "planned_values" not in plan and "resource_changes" not in plan:
        raise Unsupported("not_a_plan")
    if plan.get("errored") is True:
        raise Unsupported("plan_errored")
    resource_changes = plan.get("resource_changes", [])
    if not isinstance(resource_changes, list):
        raise Unsupported("bad_resource_changes")

    summary = dict.fromkeys(("create", "update", "delete", "replace", "read", "no_op"), 0)
    changes, id_map = [], {}
    for rc in resource_changes:
        if not isinstance(rc, dict):
            raise Unsupported("bad_resource_change")
        mode, rtype, change = rc.get("mode"), rc.get("type"), rc.get("change")
        if mode not in ("managed", "data"):
            raise Unsupported("unsupported_mode")
        if not isinstance(rtype, str) or not TYPE_RE.fullmatch(rtype):
            raise Unsupported("bad_type")
        actions = change.get("actions") if isinstance(change, dict) else None
        if not isinstance(actions, list) or not all(isinstance(a, str) for a in actions):
            raise Unsupported("bad_actions")
        kind = KINDS.get(tuple(actions))
        if kind is None:
            raise Unsupported("unsupported_actions")
        if mode == "data":  # a data source can only be read or left alone
            if kind not in ("read", "no_op"):
                raise Unsupported("unsupported_actions")
            summary["read"] += kind == "read"
            continue
        if kind == "read":
            raise Unsupported("unsupported_actions")
        summary[kind] += 1
        if kind == "no_op":
            continue
        rid = f"r{len(changes) + 1}"
        changes.append({"id": rid, "type": rtype, "actions": list(actions)})
        address = rc.get("address") if isinstance(rc.get("address"), str) else None
        id_map[rid] = address + " (deposed)" if address and rc.get("deposed") else address
    return {"schema_version": SCHEMA_VERSION, "summary": summary, "changes": changes}, id_map


def fail(code):
    print(json.dumps({"schema_version": SCHEMA_VERSION, "error": code}))
    print(f"plan_to_changes: {code}", file=sys.stderr)
    sys.exit(2)


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("plan", help="output of `terraform show -json <planfile>`, or - for stdin")
    parser.add_argument("--map", help="write the id -> address table here (trusted side only)")
    args = parser.parse_args()
    try:
        if args.plan == "-":
            raw = sys.stdin.buffer.read()
        else:
            with open(args.plan, "rb") as f:
                raw = f.read()
    except OSError:
        fail("unreadable_input")
    try:
        plan = json.loads(raw)
    except (ValueError, RecursionError):
        fail("malformed_json")
    try:
        out, id_map = convert(plan)
    except Unsupported as e:
        fail(str(e))
    except Exception:  # anything unexpected still fails closed, without a traceback that could echo input
        fail("internal_error")
    if args.map:
        try:
            with open(args.map, "w") as f:
                json.dump(id_map, f, indent=2)
                f.write("\n")
        except OSError:
            fail("unwritable_map")
    json.dump(out, sys.stdout, indent=2)
    sys.stdout.write("\n")


if __name__ == "__main__":
    main()
