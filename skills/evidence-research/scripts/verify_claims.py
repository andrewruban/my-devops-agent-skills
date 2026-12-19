#!/usr/bin/env python3
"""Gate a research page on its fact-check, then put a verification line under <h1>.

Usage:
  python3 -I verify_claims.py <index.html> --verdicts <verdicts.json> --author "<model>" --checker "<model>"

Exits 1 and writes nothing when a data-claim has no SUPPORTED verdict with url and quote, when the
checker reported claims without data-claim, or when author and checker are the same model.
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
    items = data["verdicts"] if isinstance(data, dict) else data
    return {v["id"]: v for v in items}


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
    page = page_path.read_text(encoding="utf-8")
    claims = sorted({c for group in re.findall(r'data-claim="([^"]+)"', page) for c in group.split()})
    if not claims:
        print("FAIL no data-claim on the page", file=sys.stderr)
        return 1

    verdicts = load_verdicts(a.verdicts)
    bad = []
    for c in claims:
        v = verdicts.get(c)
        if v is None:
            bad.append(f"{c}: no verdict")
        elif v.get("verdict") != "SUPPORTED":
            bad.append(f"{c}: {v.get('verdict')} - {v.get('note', '')}")
        elif not (v.get("url") and v.get("quote")):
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
