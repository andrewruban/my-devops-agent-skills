#!/usr/bin/env python3
"""Check one consilium answer against response-schema.json (stdlib only).

Usage: python3 -I check-answer.py <answer.json>
Prints "OK <verdict> findings=<n>" and exits 0, or "FAIL <reason>" and exits 1.
"""
import json
import sys
from pathlib import Path

SCHEMA = json.loads((Path(__file__).parent / "response-schema.json").read_text(encoding="utf-8"))


def check(value, schema, where):
    kind = schema.get("type")
    if kind == "object":
        if not isinstance(value, dict):
            return f"{where}: not an object"
        props = schema.get("properties", {})
        for key in schema.get("required", []):
            if key not in value:
                return f"{where}: missing '{key}'"
        if schema.get("additionalProperties") is False:
            extra = sorted(set(value) - set(props))
            if extra:
                return f"{where}: unexpected {extra}"
        for key, sub in props.items():
            if key in value:
                err = check(value[key], sub, f"{where}.{key}")
                if err:
                    return err
    elif kind == "array":
        if not isinstance(value, list):
            return f"{where}: not an array"
        for i, item in enumerate(value):
            err = check(item, schema.get("items", {}), f"{where}[{i}]")
            if err:
                return err
    elif kind == "string":
        if not isinstance(value, str):
            return f"{where}: not a string"
    elif kind == "integer":
        if not isinstance(value, int) or isinstance(value, bool):
            return f"{where}: not an integer"
    if "enum" in schema and value not in schema["enum"]:
        return f"{where}: {value!r} not in {schema['enum']}"
    return None


def main():
    if len(sys.argv) != 2:
        print("FAIL usage: check-answer.py <answer.json>")
        return 1
    try:
        answer = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        print(f"FAIL not json: {exc}")
        return 1
    err = check(answer, SCHEMA, "$")
    if err:
        print(f"FAIL {err}")
        return 1
    print(f"OK {answer['verdict']} findings={len(answer['findings'])}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
