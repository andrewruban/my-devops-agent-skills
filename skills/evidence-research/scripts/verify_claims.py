#!/usr/bin/env python3
"""Gate a research page on its fact-check, then put a verification line under <h1>.

Usage:
  python3 -I verify_claims.py <index.html> --verdicts <verdicts.json> --author "<model>" --checker "<model>"

Exits 1 and writes nothing when a data-claim has no SUPPORTED verdict with url and quote (both text, and
not blank; with two verdicts for one claim, in each of them), when the checker reported claims without
data-claim, when a claim has two verdicts that differ, when author and
checker are the same model, or when the page or the verdicts file cannot be read (an empty verdicts file,
as a failed checker leaves it, included).
On success replaces any earlier verification line and writes evidence.json next to the page.
"""
import argparse
import datetime
import html
import json
import re
import sys
from pathlib import Path

BOX_RE = re.compile(r'<aside class="verification">.*?</aside>\s*', re.S)


def load_verdicts(path):
    text = Path(path).read_text(encoding="utf-8").strip()
    text = re.sub(r"^```(?:json)?\s*|\s*```$", "", text)
    data = json.loads(text)
    items = data.get("verdicts") if isinstance(data, dict) else data
    if not isinstance(items, list) or not all(isinstance(v, dict) and isinstance(v.get("id"), str) for v in items):
        raise ValueError('expected {"verdicts": [...]} or a list, each verdict an object with a string "id"')
    verdicts, differ, bare = {}, set(), set()
    for v in items:
        if v["id"] in verdicts and verdicts[v["id"]].get("verdict") != v.get("verdict"):
            differ.add(v["id"])
        if v.get("verdict") == "SUPPORTED" and not all(
                isinstance(v.get(k), str) and v[k].strip() for k in ("url", "quote")):
            bare.add(v["id"])  # whichever of a claim's verdicts comes last, one without evidence refuses it
        verdicts[v["id"]] = v
    return verdicts, differ, bare


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("page")
    ap.add_argument("--verdicts", required=True)
    ap.add_argument("--author", required=True)
    ap.add_argument("--checker", required=True)
    a = ap.parse_args()

    norm = lambda s: re.sub(r"[^a-z0-9.]", "", s.lower())
    if norm(a.author) == norm(a.checker):
        print("FAIL author and checker are the same model: that is not a check", file=sys.stderr)
        return 1

    page_path = Path(a.page)
    try:
        page = page_path.read_text(encoding="utf-8")
    except (OSError, ValueError) as e:
        print(f"FAIL cannot read the page {a.page}: {e}", file=sys.stderr)
        return 1
    claims = sorted({c for group in re.findall(r'data-claim="([^"]+)"', page) for c in group.split()})
    if not claims:
        print("FAIL no data-claim on the page", file=sys.stderr)
        return 1

    try:
        verdicts, differ, bare = load_verdicts(a.verdicts)
    except (OSError, ValueError) as e:
        print(f"FAIL no verdicts in {a.verdicts}: {e}", file=sys.stderr)
        return 1
    bad = []
    for c in claims:
        v = verdicts.get(c)
        if c in differ:
            bad.append(f"{c}: verdicts that differ; keep one per claim (two checkers: SUPPORTED only when both "
                       "say so; a second check: the verdict on the present text)")
        elif v is None:
            bad.append(f"{c}: no verdict")
        elif v.get("verdict") != "SUPPORTED":
            bad.append(f"{c}: {v.get('verdict')} - {v.get('note', '')}")
        elif c in bare:
            bad.append(f"{c}: SUPPORTED without url or quote")
    bad += [f"{i}: claim without data-claim - {v.get('note', '')}"
            for i, v in verdicts.items() if i.startswith("UNMARKED")]
    if bad:
        print("FAIL not verified; fix or remove these claims, then check them again:",
              *("  " + b for b in bad), sep="\n", file=sys.stderr)
        return 1

    now = datetime.datetime.now().strftime("%Y-%m-%d %H:%M")
    box = (f'<aside class="verification">Written by <b>{html.escape(a.author)}</b> · '
           f'checked by <b>{html.escape(a.checker)}</b> · '
           f'{len(claims)} of {len(claims)} claims supported · {now}</aside>\n')
    page = BOX_RE.sub("", page)
    page, n = re.subn(r"(</h1>\s*)", lambda m: m.group(1) + box, page, count=1)
    if not n:
        print("FAIL no <h1> on the page", file=sys.stderr)
        return 1

    page_path.write_text(page, encoding="utf-8")
    evidence = {"author": a.author, "checker": a.checker, "checked_at": now,
                "claims": [{"id": c, "url": verdicts[c]["url"], "quote": verdicts[c]["quote"]} for c in claims]}
    (page_path.parent / "evidence.json").write_text(
        json.dumps(evidence, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"OK {len(claims)}/{len(claims)} claims supported")
    return 0


if __name__ == "__main__":
    sys.exit(main())
