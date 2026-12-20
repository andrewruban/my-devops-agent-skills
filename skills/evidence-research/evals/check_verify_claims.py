#!/usr/bin/env python3
"""Checks scripts/verify_claims.py of evidence-research: the gate between the checker's verdicts and the report.

Usage: python3 -I skills/evidence-research/evals/check_verify_claims.py
Writes an invented report page and verdict files in a temporary folder and runs the gate on them: what it
passes, what it refuses, and that a refusal changes no file. The verdict files stand for what the checker
left behind, also when it failed (an empty file, prose, no file). The gate itself calls no checker and opens
no page; stand-ins for `codex`, `timeout` and `curl` at the front of PATH record any call, and the last
gate case fails when one was made. Also checks verdicts-schema.json, checker-prompt.md and
templates/page.html against what the gate reads. Needs python3, runs offline.
Exit 0 when every case passes, 1 otherwise.
"""
import json
import os
import pathlib
import re
import subprocess
import sys
import tempfile

SKILL = pathlib.Path(__file__).resolve().parent.parent
SCRIPT = SKILL / "scripts" / "verify_claims.py"
AUTHOR, CHECKER = "Claude Example 1", "GPT Example 2 (codex)"
PAGE = """<!doctype html>
<html lang="en"><head><meta charset="utf-8"><title>Cache options for service-a</title></head>
<body>
<h1>Cache options for service-a</h1>
<h2>Summary</h2>
<ul>
  <li><span data-claim="price">The managed cache costs $40 a month.</span></li>
  <li><span data-claim="limit">One node holds 4 GB.</span></li>
  <li><span data-claim="region latency">It runs in two regions with 3 ms between them.</span></li>
</ul>
</body></html>
"""
CLAIMS = ["latency", "limit", "price", "region"]


def verdict(claim, kind="SUPPORTED", **fields):
    v = {"id": claim, "verdict": kind, "url": f"https://example.com/docs/{claim}",
         "quote": f"The page's own words about {claim}.", "note": f"read the {claim} section"}
    v.update(fields)
    return v


SUPPORTED = [verdict(c) for c in CLAIMS]
failures, total = [], 0


def check(name, ok, detail=""):
    global total
    total += 1
    print(("ok    " if ok else "FAIL  ") + name + (f": {detail}" if detail and not ok else ""))
    if not ok:
        failures.append(name)


with tempfile.TemporaryDirectory() as tmp:
    tmp = pathlib.Path(tmp).resolve()
    bin_dir, called, count = tmp / "bin", tmp / "called", 0
    bin_dir.mkdir()
    for command in ("codex", "timeout", "curl"):
        (bin_dir / command).write_text(f'#!/bin/sh\necho "{command} $*" >> "{called}"\nexit 97\n')
        (bin_dir / command).chmod(0o755)
    env = dict(os.environ, PATH=f"{bin_dir}{os.pathsep}{os.environ.get('PATH', '')}")

    def gate(verdicts, page=PAGE, author=AUTHOR, checker=CHECKER, write_verdicts=True):
        """Runs the gate in a fresh report folder. `verdicts` is a Python value or the text of the file."""
        global count
        count += 1
        root = tmp / f"research-{count}"
        root.mkdir()
        page_path, verdicts_path = root / "index.html", root / "verdicts.json"
        if page is not None:
            page_path.write_text(page, encoding="utf-8")
        if write_verdicts:
            verdicts_path.write_text(verdicts if isinstance(verdicts, str) else json.dumps(verdicts), encoding="utf-8")
        r = subprocess.run([sys.executable, "-I", str(SCRIPT), str(page_path), "--verdicts", str(verdicts_path),
                            "--author", author, "--checker", checker], capture_output=True, text=True, encoding="utf-8", env=env)
        return r, root

    def refused(name, verdicts, *expected, page=PAGE, absent=(), **kwargs):
        """Exit 1, a FAIL line with each expected text, no traceback, the page untouched, no evidence.json."""
        r, root = gate(verdicts, page=page, **kwargs)
        untouched = page is None or (root / "index.html").read_text(encoding="utf-8") == page
        check(name, r.returncode == 1 and r.stderr.startswith("FAIL ") and "Traceback" not in r.stderr
              and all(e in r.stderr for e in expected) and not any(a in r.stderr for a in absent)
              and r.stdout == "" and untouched and not (root / "evidence.json").exists(),
              f"exit {r.returncode}, page untouched: {untouched}\n{r.stdout}{r.stderr}")

    # What the gate passes.
    extra = verdict("removed-from-the-page", "NOT_SUPPORTED")
    r, root = gate({"verdicts": SUPPORTED + [extra]}, author='Claude <Example> 1')
    page = (root / "index.html").read_text(encoding="utf-8")
    check("V1 every claim supported: `OK 4/4`, exit 0", r.returncode == 0 and r.stdout.strip() == "OK 4/4 claims supported"
          and r.stderr == "", f"exit {r.returncode}: {r.stdout}{r.stderr}")
    line = re.search(r'</h1>\s*<aside class="verification">(.*?)</aside>\n<h2>', page, re.S)
    check("V2 the verification line sits right under the <h1> and names author, checker and the count",
          line is not None and "<b>Claude &lt;Example&gt; 1</b>" in line.group(1)
          and f"<b>{CHECKER}</b>" in line.group(1) and "4 of 4 claims supported" in line.group(1), page[:600])
    check("V3 the rest of the page is unchanged",
          re.sub(r'<aside class="verification">.*?</aside>\n', "", page, flags=re.S) == PAGE)
    try:
        evidence = json.loads((root / "evidence.json").read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        evidence = {"error": str(e)}
    check("V4 evidence.json holds each claim of the page with the url and quote the checker gave",
          evidence.get("claims") == [{"id": v["id"], "url": v["url"], "quote": v["quote"]} for v in SUPPORTED]
          and evidence.get("checker") == CHECKER and evidence.get("author") == "Claude <Example> 1", str(evidence))
    r2 = subprocess.run([sys.executable, "-I", str(SCRIPT), str(root / "index.html"), "--verdicts",
                         str(root / "verdicts.json"), "--author", AUTHOR, "--checker", CHECKER],
                        capture_output=True, text=True, encoding="utf-8", env=env)
    again = (root / "index.html").read_text(encoding="utf-8")
    check("V5 a second pass replaces the verification line and does not add another",
          r2.returncode == 0 and again.count('<aside class="verification">') == 1 and f"<b>{AUTHOR}</b>" in again
          and "Claude &lt;Example&gt; 1" not in again, f"exit {r2.returncode}: {r2.stderr}")
    r, root = gate(SUPPORTED)
    check("V6 verdicts as a bare list, as merged by hand in the fallback",
          r.returncode == 0 and (root / "evidence.json").exists(), f"exit {r.returncode}: {r.stderr}")
    r, root = gate("```json\n" + json.dumps({"verdicts": SUPPORTED}, indent=1) + "\n```\n")
    check("V7 verdicts inside a Markdown code fence", r.returncode == 0 and (root / "evidence.json").exists(),
          f"exit {r.returncode}: {r.stderr}")

    # What it refuses, writing nothing.
    mixed = [verdict("price", "CONTRADICTED", note="the page says $45"), verdict("limit", "NOT_SUPPORTED"),
             verdict("latency"), verdict("region")]
    refused("V8 a contradicted and an unsupported claim are both listed, the supported ones are not",
            {"verdicts": mixed}, "price: CONTRADICTED - the page says $45", "limit: NOT_SUPPORTED",
            absent=("latency", "region"))
    refused("V9 a claim the checker gave no verdict for", {"verdicts": [v for v in SUPPORTED if v["id"] != "limit"]},
            "limit: no verdict", absent=("price", "region"))
    refused("V10 one of two ids in a single data-claim has no verdict",
            {"verdicts": [v for v in SUPPORTED if v["id"] != "latency"]}, "latency: no verdict", absent=("region",))
    two = SUPPORTED + [verdict("price", "CONTRADICTED", note="the page says $45")]
    refused("V25 two checkers' lists put together: a claim one of them contradicts is refused, in either order",
            {"verdicts": two}, "price: verdicts that differ", absent=("latency", "region"))
    refused("V25b the same with the contradicting verdict first", {"verdicts": two[-1:] + two[:-1]},
            "price: verdicts that differ", absent=("latency", "region"))
    r, root = gate({"verdicts": SUPPORTED + [verdict("price", note="checked a second time")]})
    check("V26 two verdicts for one claim that agree pass", r.returncode == 0 and "OK 4/4" in r.stdout,
          f"exit {r.returncode}: {r.stderr}")
    refused("V11 SUPPORTED without a quote", {"verdicts": [verdict("price", quote="")] + SUPPORTED[:2] + SUPPORTED[3:]},
            "price: SUPPORTED without url or quote")
    refused("V12 SUPPORTED without a url", {"verdicts": [verdict("price", url="")] + SUPPORTED[:2] + SUPPORTED[3:]},
            "price: SUPPORTED without url or quote")
    rest = SUPPORTED[:2] + SUPPORTED[3:]
    refused("V27 a quote of spaces alone is no quote", {"verdicts": [verdict("price", quote="  \n")] + rest},
            "price: SUPPORTED without url or quote")
    for label, field, value in (("a url that is a number", "url", 404), ("a quote that is a list", "quote", ["$40"]),
                                ("a url that is null", "url", None)):
        refused(f"V28 {label} is no evidence", {"verdicts": [dict(verdict("price"), **{field: value})] + rest},
                "price: SUPPORTED without url or quote")
    refused("V29 two SUPPORTED verdicts for one claim, the first without a quote",
            {"verdicts": [verdict("price", quote="")] + SUPPORTED}, "price: SUPPORTED without url or quote")
    refused("V29b the same with the bare verdict last", {"verdicts": SUPPORTED + [verdict("price", quote="")]},
            "price: SUPPORTED without url or quote")
    unmarked = verdict("UNMARKED: the cache is free for a year", "NOT_SUPPORTED", url="", quote="",
                       note="claim without evidence")
    refused("V13 a fact the checker found without data-claim, with every marked claim supported",
            {"verdicts": SUPPORTED + [unmarked]}, "UNMARKED: the cache is free for a year: claim without data-claim")
    refused("V14 author and checker are one model under two spellings", {"verdicts": SUPPORTED}, "same model",
            author="Claude Example 1", checker="claude-example-1")
    refused("V15 an empty verdicts.json, as a failed checker leaves it", "", "verdicts")
    refused("V16 prose in verdicts.json", "I could not open the pages, so there are no verdicts.", "verdicts")
    refused("V17 no verdicts.json", None, "verdicts", write_verdicts=False)
    for label, value in (("no `verdicts` key", {"result": SUPPORTED}), ("`verdicts` that is text", {"verdicts": "none"}),
                         ("a verdict without an id", {"verdicts": SUPPORTED + [{"verdict": "SUPPORTED"}]}),
                         ("a verdict that is text", {"verdicts": ["price: SUPPORTED"]})):
        refused(f"V18 verdicts.json of another shape: {label}", value, "verdicts")
    refused("V19 a page with no data-claim", {"verdicts": SUPPORTED}, "no data-claim",
            page=re.sub(r' data-claim="[^"]+"', "", PAGE))
    refused("V20 a page with no <h1> gets no line and no evidence.json", {"verdicts": SUPPORTED}, "no <h1>",
            page=PAGE.replace("<h1>Cache options for service-a</h1>\n", ""))
    refused("V21 no page", {"verdicts": SUPPORTED}, "index.html", page=None)

    # The template the report is copied from.
    template = (SKILL / "templates" / "page.html").read_text(encoding="utf-8")
    ids = sorted({c for group in re.findall(r'data-claim="([^"]+)"', template) for c in group.split()})
    r, root = gate({"verdicts": [verdict(c) for c in ids]}, page=template)
    gated = (root / "index.html").read_text(encoding="utf-8")
    check("V22 templates/page.html, as shipped, takes the verification line right under its <h1>",
          bool(ids) and r.returncode == 0 and re.search(r'</h1>\s*<aside class="verification">', gated) is not None,
          f"claims {ids}, exit {r.returncode}: {r.stderr}")
    check("V23 the template styles the verification line", ".verification{" in template)

    source = SCRIPT.read_text(encoding="utf-8")
    check("V24 the gate started no codex, timeout or curl, and imports nothing that starts a process or opens a page",
          not called.exists() and not re.search(r"^\s*(?:import|from)\s+(subprocess|socket|urllib|http|os)\b", source, re.M),
          called.read_text(encoding="utf-8") if called.exists() else "an import")

# The files the checker is given.
try:
    schema = json.loads((SKILL / "references" / "verdicts-schema.json").read_text(encoding="utf-8"))
    item = schema["properties"]["verdicts"]["items"]
except (ValueError, KeyError, TypeError) as e:
    item = None
    check("S1 verdicts-schema.json parses and describes a list of verdicts", False, repr(e))
if item is not None:
    check("S1 verdicts-schema.json has the fields the gate reads, and SUPPORTED among the verdicts",
          {"id", "verdict", "url", "quote", "note"} == set(item["properties"])
          and item["properties"]["verdict"]["enum"] == ["SUPPORTED", "NOT_SUPPORTED", "CONTRADICTED"], str(item))
    check("S2 every object in the schema requires all of its keys and allows no other, as `codex --output-schema` needs",
          all(o.get("additionalProperties") is False and set(o.get("required", [])) == set(o["properties"])
              for o in (schema, item)))
    prompt = (SKILL / "references" / "checker-prompt.md").read_text(encoding="utf-8")
    examples = []
    for text in re.findall(r"^`(\{.*\})`$", prompt, re.M):
        try:
            examples.append(json.loads(text))
        except ValueError:
            examples.append(None)
    records = [e["verdicts"][0] if isinstance(e, dict) and "verdicts" in e else e for e in examples]
    check("S3 the two JSON examples in checker-prompt.md parse and have exactly the schema's fields",
          len(records) == 2 and all(isinstance(r, dict) and set(r) == set(item["properties"])
                                    and r["verdict"] in item["properties"]["verdict"]["enum"] for r in records),
          str(examples))
    check("S4 the prompt's example for a fact without data-claim has the id prefix the gate refuses",
          any(isinstance(r, dict) and str(r.get("id", "")).startswith("UNMARKED") for r in records)
          and 'startswith("UNMARKED")' in SCRIPT.read_text(encoding="utf-8"))
    check("S5 the prompt names the report folder only as <ROOT>, which the run command fills in",
          prompt.count("<ROOT>") >= 3 and "sed \"s#<ROOT>#$R#g\"" in (SKILL / "SKILL.md").read_text(encoding="utf-8"))

print(f"check-verify-claims: {total} cases, " + ("all passed" if not failures else f"FAILED: {', '.join(failures)}"))
sys.exit(1 if failures else 0)
