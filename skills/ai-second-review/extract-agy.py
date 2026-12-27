#!/usr/bin/env python3
"""Extract the answer object from `agy -p ... --json-schema ... --output-format json` output.

Usage: python3 -I extract-agy.py <agy-raw.json> <answer.json>
Writes the answer and exits 0, or prints "FAIL <reason>" and exits 1.
agy exits 0 even when a denied command ended its turn, so an empty answer is a failure.
An answer from a run that also had denied commands is written, with a "WARN denied" line:
coverage was reduced, and the report must say so.
"""
import json
import re
import sys
from pathlib import Path


def main():
    if len(sys.argv) != 3:
        print("FAIL usage: extract-agy.py <agy-raw.json> <answer.json>")
        return 1
    # A stale answer from an earlier run must never survive a failed run.
    Path(sys.argv[2]).unlink(missing_ok=True)
    try:
        raw = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        print(f"FAIL not json: {exc}")
        return 1
    if not isinstance(raw, dict):
        print("FAIL not an object: agy output is not a JSON object")
        return 1
    if raw.get("status") != "SUCCESS":
        print(f"FAIL status {raw.get('status')}")
        return 1
    denied = raw.get("denied_actions")
    answer = raw.get("structured_output")
    if answer is None:
        response = raw.get("response") or ""
        if not isinstance(response, str):
            print("FAIL not json: response is not text")
            return 1
        response = response.strip()
        if not response:
            if denied:
                print(f"FAIL denied: {json.dumps(denied)}")
            else:
                print(f"FAIL empty response (status {raw.get('status')})")
            return 1
        # A model often wraps the JSON it was asked for in a Markdown code fence.
        response = re.sub(r"^```(?:json)?\s*|\s*```$", "", response)
        try:
            answer = json.loads(response)
        except ValueError:
            print("FAIL not json: response is not a JSON object")
            return 1
    Path(sys.argv[2]).write_text(json.dumps(answer, ensure_ascii=False, indent=2), encoding="utf-8")
    if denied:
        print(f"WARN denied during run: {json.dumps(denied)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
