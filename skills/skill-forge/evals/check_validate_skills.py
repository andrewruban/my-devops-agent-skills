#!/usr/bin/env python3
"""Checks validate_skills.py of skill-forge: what it accepts, and each error it promises.

Usage: python3 -I skills/skill-forge/evals/check_validate_skills.py
Builds throwaway catalogs in a temporary folder, runs the validator on them and removes them. One skill
per case, so a case fails for one reason. Needs python3, runs offline.
Exit 0 when every case passes, 1 otherwise.
"""
import json
import pathlib
import subprocess
import sys
import tempfile

SCRIPT = pathlib.Path(__file__).resolve().parent.parent / "scripts" / "validate_skills.py"
DESC = "Use when a cert-manager Certificate is close to expiry and the user has its status to read."
failures, cases = [], []


def check(name, ok, detail=""):
    print(("ok    " if ok else "FAIL  ") + name + (f": {detail}" if detail and not ok else ""))
    cases.append(name)
    if not ok:
        failures.append(name)


def skill(root, name="cert-expiry", front=None, body="# Cert expiry\n", files=None, folder=None):
    """Writes one skill and returns its folder. `front` is the frontmatter text between the '---' lines."""
    d = root / (folder or name)
    d.mkdir(parents=True)
    if front is None:
        front = f"name: {name}\ndescription: {DESC}\n"
    (d / "SKILL.md").write_text(f"---\n{front}---\n\n{body}")
    for rel, text in (files or {}).items():
        (d / rel).parent.mkdir(parents=True, exist_ok=True)
        (d / rel).write_text(text)
    return d


def validate(*paths):
    r = subprocess.run([sys.executable, "-I", str(SCRIPT), *map(str, paths)], capture_output=True, text=True)
    return r.returncode, r.stdout + r.stderr


def rejects(case, front, needle, tmp):
    """The frontmatter `front` must fail with a line that holds `needle`."""
    root = tmp / case.split()[0]
    code, out = validate(skill(root, front=front))
    check(case, code == 1 and needle in out and "FAIL  cert-expiry" in out, out)


def accepts(case, front, tmp):
    root = tmp / case.split()[0]
    code, out = validate(skill(root, front=front))
    check(case, code == 0 and "ok    cert-expiry" in out and "no errors" in out, out)


with tempfile.TemporaryDirectory() as tmp:
    tmp = pathlib.Path(tmp).resolve()

    # A skill that is right, in the forms the catalog uses.
    accepts("V1 a plain name and description", None, tmp)
    accepts("V2 a quoted compatibility, metadata.version and a Claude Code field",
            f'name: cert-expiry\ndescription: {DESC}\ncompatibility: "Requires `python3`. Optional: `openssl`."\n'
            'metadata:\n  version: "0.1.0"\nargument-hint: "<namespace/name>"\n', tmp)
    accepts("V3 a description in double quotes may hold a colon and a space",
            'name: cert-expiry\ndescription: "Use when a Certificate expires soon: reads its status."\n', tmp)
    accepts("V4 a folded description (>-) may hold a colon and a space",
            "name: cert-expiry\ndescription: >-\n  Use when a Certificate expires soon: reads\n  its status.\n", tmp)
    accepts("V5 a plain description over two lines",
            "name: cert-expiry\ndescription: Use when a Certificate expires soon\n  and the user has its status.\n", tmp)
    accepts("V6 a colon with no space after it, as in a URL or a time",
            "name: cert-expiry\ndescription: Use at 10:30 with https://example.com/status to read a Certificate.\n",
            tmp)
    accepts("V7 a double-quoted value with an escaped quote and a single-quoted one with a doubled quote",
            'name: cert-expiry\ndescription: "Use when the user says \\"cert expiry\\"."\n'
            "compatibility: 'Requires `python3`; it''s the only need.'\n", tmp)

    # Valid YAML that a check of the one-string keys must leave alone: lists, mappings, comments and block
    # scalars. PyYAML reads every one of these, with `name` and `description` as strings.
    head = f"name: cert-expiry\ndescription: {DESC}\n"
    for n, (label, front) in enumerate((
        ("a list under allowed-tools", head + "allowed-tools:\n  - Read\n  - Bash\n"),
        ("a mapping with a list under hooks",
         head + "hooks:\n  PreToolUse:\n    - matcher: Bash\n      hooks:\n        - type: command\n"),
        ("a list, a comment line and a block scalar under metadata",
         head + "metadata:\n  # note: about it\n  tags:\n    - a\n  note: >\n    some: prose\n  version: 1.0 # bump\n"),
        ("a quoted value over two lines under metadata", head + 'metadata:\n  note: "first: part\n    second"\n'),
        ("a comment line between keys", head + "# note: here\nlicense: MIT\n"),
        ("a quoted name with a comment after it", f'name: "cert-expiry" # note\ndescription: {DESC}\n'),
        ("block headers with a comment, an indent and a chomping sign",
         "name: cert-expiry\ndescription: >- # folded\n  Use when: x\nlicense: |+2\n    MIT: yes\n"),
        ("a tab inside a block scalar", "name: cert-expiry\ndescription: |\n  Use when\n  \tx: y\n"),
        ("flow values under metadata and allowed-tools",
         head + 'metadata: {author: me}\nallowed-tools: [Read, "Bash(git log: x)"]\n'),
        ("Windows line endings", (head + 'metadata:\n  version: "1.0"\n').replace("\n", "\r\n")),
        ("a description that starts on the next line", "name: cert-expiry\ndescription:\n  Use when it expires soon.\n"),
        ("escapes that carry their hexadecimal digits",
         'name: cert-expiry\ndescription: "Use when a name holds \\x41, \\u00e9 or \\U0001F600."\n'),
        ("a comment after the colon of metadata and of description, with the value on the next lines",
         'name: cert-expiry\ndescription: # what it is for\n  Use when it expires soon.\nmetadata: # release\n  version: "1.0"\n'),
        ("a quoted value under metadata that closes three lines down",
         head + 'metadata:\n  note: "first\n\n    second\n    third" # done\n  version: "1.0"\n'),
    ), 8):
        accepts(f"V{n} {label}", front, tmp)

    # A known Claude Code field gives no warning; an unknown key does, or the first half would prove nothing.
    for key, warned in (("disallowed-tools", False), ("disallowed-tool", True)):
        code, out = validate(skill(tmp / key, front=head + f"{key}: Bash, WebFetch, WebSearch\n"))
        check(f"W1 {key} {'gives a' if warned else 'gives no'} warning", code == 0 and ("warn " in out) == warned, out)

    # Frontmatter that is not the YAML it looks like. The reference validator (skills-ref) rejects each of
    # these but Y3, which is valid YAML that loses the rest of the description without a word.
    quote = "put the value in double quotes"
    rejects("Y1 an unquoted description with a colon followed by a space",
            "name: cert-expiry\ndescription: Use when a Certificate expires soon: reads its status.\n", quote, tmp)
    rejects("Y2 an unquoted description that ends with a colon",
            "name: cert-expiry\ndescription: Use when a Certificate expires soon. Reads:\n", quote, tmp)
    rejects("Y3 an unquoted description with a space and a hash, which YAML cuts as a comment",
            "name: cert-expiry\ndescription: Use when a Certificate expires soon #cert-manager reads its status.\n",
            "comment", tmp)
    rejects("Y4 an unquoted description that starts with a backtick",
            "name: cert-expiry\ndescription: `kubectl get certificate` output is read to tell when it expires.\n",
            "cannot start with '`'", tmp)
    rejects("Y5 a quote that closes before the end of the value",
            'name: cert-expiry\ndescription: "cert expiry" is what the user asks about when this loads.\n',
            "closes before the end", tmp)
    rejects("Y6 a quote that never closes",
            'name: cert-expiry\ndescription: "Use when a Certificate expires soon.\n', "does not close it", tmp)
    rejects("Y7 a colon and a space on the second line of a plain description",
            "name: cert-expiry\ndescription: Use when a Certificate expires soon\n  and note: it reads status.\n",
            quote, tmp)
    rejects("Y8 an unquoted value under metadata with a colon followed by a space",
            f"name: cert-expiry\ndescription: {DESC}\nmetadata:\n  note: first: second\n", "metadata.note", tmp)
    rejects("Y9 a tab in the indentation",
            f"name: cert-expiry\ndescription: {DESC}\nmetadata:\n\tversion: \"0.1.0\"\n", "tab", tmp)
    rejects("Y10 no space after the colon of a key",
            f"name:cert-expiry\ndescription: {DESC}\n", "a space must follow the colon", tmp)

    rejects("Y11 a backslash escape YAML does not know, in double quotes",
            'name: cert-expiry\ndescription: "Use for names that match \\d+ patterns."\n', "not an escape YAML knows", tmp)
    rejects("Y12 a description that starts with a bracket", "name: cert-expiry\ndescription: [WIP] Use when it expires\n",
            "read as a list or a mapping", tmp)
    rejects("Y13 an argument-hint in brackets without quotes",
            f"name: cert-expiry\ndescription: {DESC}\nargument-hint: [slug] [title]\n", "argument-hint", tmp)
    rejects("Y14 a second line of the description that is not indented",
            "name: cert-expiry\ndescription: Use when\nit expires soon\n", "neither `key: value` nor indented", tmp)
    rejects("Y15 an escape that takes hexadecimal digits and has none after it",
            'name: cert-expiry\ndescription: "Use for paths such as C:\\Users on Windows."\n',
            "must be followed by 8 hexadecimal digits", tmp)
    rejects("Y16 a quote under metadata that never closes",
            f'name: cert-expiry\ndescription: {DESC}\nmetadata:\n  version: "0.1.0\n', "metadata.version", tmp)
    rejects("Y17 a quote under metadata that is still open where the next key starts",
            f'name: cert-expiry\ndescription: {DESC}\nmetadata:\n  note: "first\n  version: "0.1.0"\n',
            "metadata.note", tmp)
    rejects("Y19 an escape for a character beyond the end of Unicode",
            'name: cert-expiry\ndescription: "Use when a name holds \\U00110000."\n', "beyond the last Unicode", tmp)
    rejects("Y20 a quote that never closes under a metadata line that carries a comment",
            f'name: cert-expiry\ndescription: {DESC}\nmetadata: # release information\n  version: "0.1.0\n',
            "metadata.version", tmp)
    root = tmp / "Y18"
    skill(root, front=f"  name: cert-expiry\ndescription: {DESC}\n")
    skill(root, name="other-skill", front="name: other-skill\ndescription: Use when\n")
    code, out = validate(root)
    check("Y18 an indented first line is an error of that skill, and the next skill is still checked",
          code == 1 and "no key stands above it" in out and "Traceback" not in out and "validate: 2 skill(s)" in out, out)

    # The errors the validator had before, one case each.
    root = tmp / "E1"
    (root / "cert-expiry").mkdir(parents=True)
    code, out = validate(root)
    check("E1 a skill folder without SKILL.md", code == 1 and "FAIL  cert-expiry: no SKILL.md" in out, out)
    root = tmp / "E2"
    d = root / "cert-expiry"
    d.mkdir(parents=True)
    (d / "SKILL.md").write_text("# Cert expiry\n")
    code, out = validate(d)
    check("E2 no frontmatter", code == 1 and "no frontmatter" in out, out)
    rejects("E3 a key given twice", f"name: cert-expiry\ndescription: {DESC}\nname: cert-expiry\n",
            "appears twice", tmp)
    rejects("E4 no description", "name: cert-expiry\n", "'description' is missing or empty", tmp)
    rejects("E5 a description over 1024 characters", f"name: cert-expiry\ndescription: {'word ' * 210}\n",
            "the limit is 1024", tmp)
    rejects("E6 an empty compatibility", f'name: cert-expiry\ndescription: {DESC}\ncompatibility: ""\n',
            "the spec allows 1 to 500", tmp)
    code, out = validate(skill(tmp / "E7", name="Cert_Expiry", folder="cert-expiry"))
    check("E7 a name with capitals and an underscore", code == 1 and "must be 1-64 chars" in out, out)
    code, out = validate(skill(tmp / "E8", name="cert-expiry", folder="certs"))
    check("E8 a name that differs from the folder", code == 1 and "differs from the folder name" in out, out)
    a, b = skill(tmp / "E9a"), skill(tmp / "E9b")
    code, out = validate(a, b)
    check("E9 two skills with one name", code == 1 and "is also used by" in out, out)
    code, out = validate(skill(tmp / "E10", body="Run `scripts/expiry.py` and read [the rules](references/rules.md).\n"))
    check("E10 a script and a link the skill names and does not have",
          code == 1 and "names 'scripts/expiry.py'" in out and "names 'references/rules.md'" in out, out)
    code, out = validate(skill(tmp / "E11", body="Run `scripts/expiry.py` and read [the rules](references/rules.md).\n",
                               files={"scripts/expiry.py": "print('ok')\n", "references/rules.md": "# Rules\n"}))
    check("E11 the same skill with both files", code == 0, out)
    code, out = validate(skill(tmp / "E12", body="Run `~/" + ".claude/skills/cert-expiry/scripts/expiry.py`.\n"))
    check("E12 a hardcoded path into the user's skills folder", code == 1 and "hardcodes" in out, out)
    code, out = validate(skill(tmp / "E13", front=f"name: cert-expiry\ndescription: {DESC}\nowner: someone\n"))
    check("E13 a key outside the spec is a warning, not an error",
          code == 0 and "warn  cert-expiry: frontmatter key 'owner'" in out, out)

    # evals.json and triggers.json.
    evals = {"skill_name": "cert-expiry", "evals": [{"name": "01", "prompt": "Read certificate.yaml.",
                                                      "files": ["evals/fixtures/01/certificate.yaml"],
                                                      "expected_markers": {"EXPIRES": "soon"}}]}
    code, out = validate(skill(tmp / "J1", files={"evals/evals.json": json.dumps(evals),
                                                  "evals/fixtures/01/certificate.yaml": "kind: Certificate\n"}))
    check("J1 an evals.json whose fixture exists", code == 0, out)
    code, out = validate(skill(tmp / "J2", files={"evals/evals.json": json.dumps(evals)}))
    check("J2 an evals.json that lists a missing fixture", code == 1 and "does not exist" in out, out)
    code, out = validate(skill(tmp / "J3", files={"evals/evals.json": "{not json"}))
    check("J3 an evals.json that does not parse", code == 1 and "does not parse" in out, out)
    other = dict(evals, skill_name="another-skill", evals=[])
    code, out = validate(skill(tmp / "J4", files={"evals/evals.json": json.dumps(other)}))
    check("J4 an evals.json of another skill", code == 1 and "skill_name is 'another-skill'" in out, out)
    bad = {"evals": [{"name": "01", "prompt": "x", "expected_markers": {"EXPIRES": 3}}]}
    code, out = validate(skill(tmp / "J5", files={"evals/evals.json": json.dumps(bad)}))
    check("J5 expected_markers that is not an object of strings",
          code == 1 and "expected_markers must be an object of strings" in out, out)
    bad = {"marker_items": {"EXPIRES": "(soon"}, "evals": []}
    code, out = validate(skill(tmp / "J6", files={"evals/evals.json": json.dumps(bad)}))
    check("J6 marker_items that is not a regular expression", code == 1 and "not a regular expression" in out, out)
    triggers = [{"query": "when does the certificate of service-a expire?", "should_trigger": True},
                {"query": "renew the certificate of service-a now", "should_trigger": False}]
    code, out = validate(skill(tmp / "T1", files={"evals/triggers.json": json.dumps(triggers)}))
    check("T1 a triggers.json of two requests", code == 0, out)
    code, out = validate(skill(tmp / "T2", files={"evals/triggers.json": json.dumps(triggers + triggers[:1])}))
    check("T2 a triggers.json that gives one request twice", code == 1 and "repeats an earlier query" in out, out)
    bad = [{"query": "when does it expire?", "should_trigger": "yes"}]
    code, out = validate(skill(tmp / "T3", files={"evals/triggers.json": json.dumps(bad)}))
    check("T3 should_trigger that is not a boolean", code == 1 and "needs a `query` string" in out, out)
    code, out = validate(skill(tmp / "T4", files={"evals/triggers.json": "[]"}))
    check("T4 an empty triggers.json", code == 1 and "must be a list" in out, out)

    # Catalog folder and exit codes.
    cat = tmp / "catalog"
    skill(cat, name="cert-expiry")
    skill(cat, name="cert-renewal")
    skill(cat, name="draft", folder="draft-workspace")
    (cat / ".hidden").mkdir()
    code, out = validate(cat)
    check("C1 a catalog: every skill folder, and no hidden or -workspace folder",
          code == 0 and "validate: 2 skill(s), no errors" in out, out)
    code, out = validate(tmp / "missing")
    check("C2 a path that is not a folder exits 2", code == 2 and "not a folder" in out, out)
    (tmp / "empty").mkdir()
    code, out = validate(tmp / "empty")
    check("C3 a folder with no skill in it is an error, not `0 skill(s), no errors`",
          code == 1 and "no skill folder here" in out and "errors found" in out, out)

print(f"all {len(cases)} validator checks passed" if not failures else f"FAILED: {', '.join(failures)}")
sys.exit(1 if failures else 0)
