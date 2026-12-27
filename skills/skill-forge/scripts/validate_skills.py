#!/usr/bin/env python3
"""Validate a catalog of Agent Skills, or single skill folders.

Usage: validate_skills.py PATH [PATH ...]
  PATH is a skill folder (it holds SKILL.md) or a catalog folder (each subfolder is a skill;
  hidden folders and *-workspace are skipped).

Errors (exit 1):
  - a PATH that holds no skill folder; a skill folder with no SKILL.md, or no frontmatter between '---'
    lines, or a top-level key given twice;
  - a value of `name`, `description`, `license`, `compatibility` or `argument-hint` that is not the YAML
    string it looks like: unquoted and holding a colon followed by a space, ending with a colon, holding
    a space followed by '#' (YAML cuts the value there), or starting with one of & * ! | > % @ ` , # [ {;
    quoted, with the quote closing before the end of the value or a backslash escape YAML does not know.
    The same for a one-line value under `metadata`, where a comment and a list in brackets are allowed.
    Also a tab in the indentation, and a line that is neither `key: value` nor indented under a key.
    Lists, mappings and block scalars under other keys are not checked. Put a refused value in double quotes;
  - `name` or `description` missing or empty; `name` not 1-64 chars of a-z, 0-9 and single hyphens;
    `description` over 1024 chars; `compatibility` present but empty, or over 500 chars;
  - `name` differs from the folder name; two skills with the same name (case ignored);
  - a local file the skill names explicitly does not exist: a Markdown link, `<skill base directory>/x`,
    `${CLAUDE_SKILL_DIR}/x`, or a path such as `scripts/x.py` under scripts/, references/, assets/,
    templates/ or examples/, in any .md file of the skill outside evals/;
  - a hardcoded path into the Claude Code skills folder (dot-claude/skills/) in a text file of the skill
    outside evals/ (evals/ is never installed);
  - evals/evals.json that does not parse, has another `skill_name`, lists a missing file, has
    `expected_markers` that is not an object of strings, or has `marker_items` that is not an object of
    regular expressions; `allow_scripts` and the script of `check` must exist;
  - evals/triggers.json that does not parse or is not a list of objects with a non-empty `query` string
    and a `should_trigger` boolean, or that gives one query twice.
Warnings (exit unchanged): frontmatter keys outside the Agent Skills spec and the known Claude Code fields.
Exit 0 when no errors, 1 on errors, 2 when a PATH does not exist.
"""
import json
import pathlib
import re
import sys

SPEC_KEYS = {"name", "description", "license", "compatibility", "metadata", "allowed-tools"}
CLAUDE_KEYS = {"argument-hint", "disable-model-invocation", "disallowed-tools", "user-invocable", "model", "context",
               "agent", "hooks", "when_to_use", "paths", "shell", "effort"}
NAME_RE = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")
KEY_RE = re.compile(r"^([A-Za-z][A-Za-z0-9_-]*):(.*)$")
LINK_RE = re.compile(r"\[[^\]]*\]\(([^)\s]+)")
BASE_RE = re.compile(r"(?:<skill base directory>|\$\{CLAUDE_SKILL_DIR\})/([^\s`'\")]+)")
BARE_RE = re.compile(r"(?<![\w./<>$-])((?:scripts|references|assets|templates|examples)/[\w./-]+\.[A-Za-z0-9]+)")
SKIP_PARTS = {"__pycache__", ".DS_Store"}
HARDCODED = "." + "claude/skills/"  # split so this file does not match itself
STRING_KEYS = {"name", "description", "license", "compatibility", "argument-hint", "when_to_use"}
BLOCK_RE = re.compile(r"^[|>][+-]?\d?[+-]?(\s+#.*)?$")  # the header of a block scalar: >, |-, >+2, ">- # note"
RESERVED = "&*!|>%@`,#"
ESCAPES = set('0abt\tnvfre "/\\N_LPxuU')
HEX_ESCAPES = {"x": 2, "u": 4, "U": 8}  # the hexadecimal digits each of these escapes takes
NESTED_RE = re.compile(r"^(\s+)([A-Za-z][A-Za-z0-9_-]*):(?:\s+(.*))?$")


def quoted(val):
    """For a value that starts with a quote: (its text, what follows the closing quote, error)."""
    q, i = val[0], 1
    while i < len(val):
        c = val[i]
        if q == '"' and c == "\\":
            if val[i + 1:i + 2] and val[i + 1] not in ESCAPES:
                return None, None, (f"'\\{val[i + 1]}' is not an escape YAML knows in double quotes; write the "
                                    "backslash twice or use single quotes")
            digits = HEX_ESCAPES.get(val[i + 1:i + 2], 0)
            if not re.fullmatch("[0-9A-Fa-f]{%d}" % digits, val[i + 2:i + 2 + digits]):
                return None, None, (f"'\\{val[i + 1]}' in double quotes must be followed by {digits} hexadecimal "
                                    "digits; write the backslash twice or use single quotes")
            if digits and int(val[i + 2:i + 2 + digits], 16) > 0x10FFFF:
                return None, None, (f"'\\{val[i + 1:i + 2 + digits]}' is beyond the last Unicode character, "
                                    "U+10FFFF")
            i += 2 + digits
        elif c == q and q == "'" and val[i + 1:i + 2] == "'":
            i += 2
        elif c == q:
            return val[1:i], val[i + 1:].strip(), None
        else:
            i += 1
    return None, None, f"the value opens a quote ({q}) and does not close it"


def scalar_error(key, val, strict):
    """Why `val`, the text after `key:`, is not the YAML string it looks like, or None. `strict` is for the
    keys that must be one string: there a list in brackets and a comment that cuts the value are errors too."""
    val = val.strip()
    if not val or BLOCK_RE.match(val):
        return None
    fix = f"frontmatter '{key}': %s; put the value in double quotes"
    if val[0] in "\"'":
        _, rest, err = quoted(val)
        if err:
            return f"frontmatter '{key}': {err}"
        if rest and not rest.startswith("#"):
            return (f"frontmatter '{key}': the quote ({val[0]}) closes before the end of the value, at "
                    f"'{rest[:20]}'; quote the whole value and escape the quotes inside it")
        return None
    if val[0] in "[{":
        return fix % f"a value that starts with '{val[0]}' is read as a list or a mapping, not as text" if strict else None
    if not strict:
        val = re.split(r"\s#", val)[0].strip()
    if val[0] in RESERVED or val[:2] in ("- ", "? ", ": "):
        return fix % f"an unquoted value cannot start with '{val[0]}'"
    if ": " in val or val.endswith(":"):
        return fix % "an unquoted value cannot hold a colon followed by a space or end with a colon"
    if " #" in val:
        return fix % "YAML drops everything after ' #' in an unquoted value as a comment"
    return None


def text_of(val):
    """The text of a one-string value: without its quotes and without a comment after them."""
    val = val.strip()
    if val[:1] in ("'", '"'):
        inner, _, err = quoted(val)
        return val if err else inner.replace("''", "'") if val[0] == "'" else inner
    return val


def frontmatter(text):
    """Top-level keys of the YAML frontmatter. Returns (dict, error). YAML is checked only where a mistake
    is common and silent: the keys that hold one string, and the one-line values under `metadata`. Lists,
    nested mappings and block scalars under any other key are left to the client."""
    lines = text.replace("\r\n", "\n").split("\n")
    if not lines or lines[0].strip() != "---":
        return None, "no frontmatter: SKILL.md must start with '---'"
    try:
        end = next(i for i in range(1, len(lines)) if lines[i].strip() == "---")
    except StopIteration:
        return None, "frontmatter has no closing '---'"
    keys, head, body, cur = {}, {}, {}, None
    for line in lines[1:end]:
        in_block = cur is not None and BLOCK_RE.match(head[cur])
        m = KEY_RE.match(line)
        if m:
            cur = m.group(1)
            if cur in keys:
                return None, f"frontmatter key '{cur}' appears twice"
            if m.group(2) and not m.group(2)[0].isspace():
                return None, f"frontmatter '{cur}': a space must follow the colon"
            value = m.group(2).strip()
            keys[cur], head[cur], body[cur] = "", "" if value.startswith("#") else value, []  # `key: # note`
        elif not line.strip():
            if cur is not None:
                body[cur].append("")
        elif line.lstrip().startswith("#") and not in_block:
            continue
        elif not line[0].isspace():
            if cur is None or cur in STRING_KEYS:
                return None, f"frontmatter line '{line.strip()[:30]}' is neither `key: value` nor indented under a key"
            body[cur].append(line)
        elif cur is None:
            return None, f"frontmatter line '{line.strip()[:30]}' is indented, and no key stands above it"
        else:
            if "\t" in line[:len(line) - len(line.lstrip())] and not in_block:
                return None, f"frontmatter line '{line.strip()[:30]}' is indented with a tab; YAML allows only spaces"
            body[cur].append(line)
    for key in keys:
        rest = [b.strip() for b in body[key] if b.strip()]
        if BLOCK_RE.match(head[key]):
            keys[key] = " ".join(rest)
        elif key in STRING_KEYS:
            full = " ".join(([head[key]] if head[key] else []) + rest)
            err = scalar_error(key, full, strict=True)
            if err:
                return None, err
            keys[key] = text_of(full)
        else:
            if key == "metadata" and not head[key]:
                indent = next((len(b) - len(b.lstrip()) for b in body[key] if b.strip()), 0)
                for at, b in enumerate(body[key]):
                    n = NESTED_RE.match(b)
                    if not n or len(n.group(1)) != indent or not n.group(3):
                        continue
                    val = n.group(3).strip()
                    if val[0] in "\"'":  # a quoted value may go on over the next lines, down to the next key
                        for more in body[key][at + 1:]:
                            if more.strip() and len(more) - len(more.lstrip()) <= indent:
                                break
                            val = (val + " " + more.strip()).strip()
                    err = scalar_error(f"{key}.{n.group(2)}", val, strict=False)
                    if err:
                        return None, err
            nested = not head[key] and rest and all(KEY_RE.match(r) or r.startswith("- ") for r in rest)
            keys[key] = "" if nested else text_of(" ".join(([head[key]] if head[key] else []) + rest))
    return keys, None


def referenced(skill):
    """(file, reference, resolved path) for each local file the skill names explicitly."""
    out = []
    for md in sorted(skill.rglob("*.md")):
        rel = md.relative_to(skill)
        if rel.parts[0] == "evals" or SKIP_PARTS & set(rel.parts):
            continue
        text = md.read_text(errors="replace")
        for m in LINK_RE.finditer(text):
            target = m.group(1).split("#")[0]
            if not target or re.match(r"^[a-z][a-z0-9+.-]*:", target, re.I) or "<" in target:
                continue
            out.append((rel, target, (md.parent / target)))
        for rx in (BASE_RE, BARE_RE):
            for m in rx.finditer(text):
                target = m.group(1).rstrip(".,;:")
                if any(c in target for c in "<*{"):
                    continue
                out.append((rel, target, skill / target))
    return out


def check_evals(skill, name, errors):
    path = skill / "evals" / "evals.json"
    if not path.exists():
        return
    try:
        data = json.loads(path.read_text())
    except ValueError as e:
        errors.append(f"evals/evals.json does not parse: {e}")
        return
    if not isinstance(data, dict) or not isinstance(data.get("evals"), list):
        errors.append("evals/evals.json has no 'evals' list")
        return
    if data.get("skill_name") not in (None, name):
        errors.append(f"evals/evals.json skill_name is '{data.get('skill_name')}', expected '{name}'")
    items = data.get("marker_items")
    if items is not None:
        if not (isinstance(items, dict) and all(isinstance(k, str) and isinstance(v, str) for k, v in items.items())):
            errors.append("evals/evals.json marker_items must be an object of strings")
        else:
            for marker, pattern in items.items():
                try:
                    re.compile(pattern)
                except re.error as e:
                    errors.append(f"evals/evals.json marker_items '{marker}' is not a regular expression: {e}")
    for i, ev in enumerate(data["evals"]):
        label = ev.get("name") or ev.get("id") or i
        for f in (ev.get("files") or []) + (ev.get("allow_scripts") or []) + (ev.get("check") or [])[:1]:
            if not (skill / f).exists():
                errors.append(f"evals/evals.json eval {label}: file '{f}' does not exist")
        markers = ev.get("expected_markers")
        if markers is not None and not (isinstance(markers, dict) and markers
                                        and all(isinstance(k, str) and isinstance(v, str) for k, v in markers.items())):
            errors.append(f"evals/evals.json eval {label}: expected_markers must be an object of strings")


def check_triggers(skill, errors):
    path = skill / "evals" / "triggers.json"
    if not path.exists():
        return
    try:
        data = json.loads(path.read_text())
    except ValueError as e:
        errors.append(f"evals/triggers.json does not parse: {e}")
        return
    if not isinstance(data, list) or not data:
        errors.append("evals/triggers.json must be a list of {query, should_trigger}")
        return
    seen = set()
    for i, item in enumerate(data, 1):
        if not (isinstance(item, dict) and isinstance(item.get("query"), str) and item["query"].strip()
                and isinstance(item.get("should_trigger"), bool)):
            errors.append(f"evals/triggers.json item {i} needs a `query` string and a `should_trigger` boolean")
        elif item["query"] in seen:
            errors.append(f"evals/triggers.json item {i} repeats an earlier query")
        else:
            seen.add(item["query"])


def check(skill):
    """Returns (name or None, errors, warnings)."""
    errors, warnings = [], []
    md = skill / "SKILL.md"
    if not md.is_file():
        return None, ["no SKILL.md"], warnings
    keys, err = frontmatter(md.read_text(errors="replace"))
    if err:
        return None, [err], warnings
    name, desc = keys.get("name", ""), keys.get("description", "")
    if not name:
        errors.append("frontmatter 'name' is missing or empty")
    elif not NAME_RE.match(name) or len(name) > 64:
        errors.append(f"name '{name}' must be 1-64 chars of a-z, 0-9 and single hyphens")
    elif name != skill.name:
        errors.append(f"name '{name}' differs from the folder name '{skill.name}'")
    if not desc:
        errors.append("frontmatter 'description' is missing or empty")
    elif len(desc) > 1024:
        errors.append(f"description is {len(desc)} chars, the limit is 1024")
    if "compatibility" in keys and not 1 <= len(keys["compatibility"]) <= 500:
        errors.append(f"compatibility is {len(keys['compatibility'])} chars, the spec allows 1 to 500")
    for k in sorted(set(keys) - SPEC_KEYS - CLAUDE_KEYS):
        warnings.append(f"frontmatter key '{k}' is not in the Agent Skills spec")
    for rel, target, path in referenced(skill):
        if not path.exists():
            errors.append(f"{rel} names '{target}', which does not exist")
    for f in sorted(p for p in skill.rglob("*") if p.is_file() and not SKIP_PARTS & set(p.parts)
                    and p.relative_to(skill).parts[0] != "evals"):
        try:
            text = f.read_text()
        except (UnicodeDecodeError, OSError):
            continue
        for n, line in enumerate(text.splitlines(), 1):
            if HARDCODED in line:
                errors.append(f"{f.relative_to(skill)}:{n} hardcodes '{HARDCODED}'; use <skill base directory>")
    check_evals(skill, name, errors)
    check_triggers(skill, errors)
    return name or None, list(dict.fromkeys(errors)), warnings


def skill_dirs(arg):
    p = pathlib.Path(arg)
    if (p / "SKILL.md").exists():
        return [p]
    return sorted(c for c in p.iterdir() if c.is_dir() and not c.name.startswith(".")
                  and not c.name.endswith("-workspace"))


def main(argv):
    if not argv or argv[0] in ("-h", "--help"):
        print(__doc__)
        return 0 if argv else 2
    missing = [a for a in argv if not pathlib.Path(a).is_dir()]
    if missing:
        print(f"validate: not a folder: {', '.join(missing)}", file=sys.stderr)
        return 2
    seen, failed, count = {}, False, 0
    for arg in argv:
        if not skill_dirs(arg):
            print(f"FAIL  {arg}: no skill folder here")
            failed = True
        for skill in skill_dirs(arg):
            count += 1
            name, errors, warnings = check(skill)
            if name:
                other = seen.get(name.lower())
                if other and other != skill.resolve():
                    errors.append(f"name '{name}' is also used by {other}")
                seen[name.lower()] = skill.resolve()
            for w in warnings:
                print(f"warn  {skill.name}: {w}")
            for e in errors:
                print(f"FAIL  {skill.name}: {e}")
            if not errors:
                print(f"ok    {skill.name}")
            failed |= bool(errors)
    print(f"validate: {count} skill(s), {'errors found' if failed else 'no errors'}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
