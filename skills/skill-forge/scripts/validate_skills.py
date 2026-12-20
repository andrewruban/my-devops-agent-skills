#!/usr/bin/env python3
"""Validate a catalog of Agent Skills, or single skill folders.

Usage: validate_skills.py PATH [PATH ...]
  PATH is a skill folder (it holds SKILL.md) or a catalog folder (each subfolder is a skill;
  hidden folders and *-workspace are skipped).

Errors (exit 1):
  - a PATH that holds no skill folder; a skill folder with no SKILL.md, or no frontmatter between '---'
    lines, or a top-level key given twice;
  - a frontmatter value that is not valid YAML as written: an unquoted value that holds a colon followed
    by a space, ends with a colon, holds a space followed by '#', or starts with one of & * ! | > % @ ` , #; a quoted value whose quote closes before the end of the line; a tab in the indentation.
    Put such a value in double quotes;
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
CLAUDE_KEYS = {"argument-hint", "disable-model-invocation", "user-invocable", "model", "context", "agent",
               "hooks", "when_to_use", "paths", "shell", "effort"}
NAME_RE = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")
KEY_RE = re.compile(r"^([A-Za-z][A-Za-z0-9_-]*):(.*)$")
LINK_RE = re.compile(r"\[[^\]]*\]\(([^)\s]+)")
BASE_RE = re.compile(r"(?:<skill base directory>|\$\{CLAUDE_SKILL_DIR\})/([^\s`'\")]+)")
BARE_RE = re.compile(r"(?<![\w./<>$-])((?:scripts|references|assets|templates|examples)/[\w./-]+\.[A-Za-z0-9]+)")
SKIP_PARTS = {"__pycache__", ".DS_Store"}
HARDCODED = "." + "claude/skills/"  # split so this file does not match itself
BLOCK = (">", ">-", ">+", "|", "|-", "|+")
RESERVED = "&*!|>%@`,#"
NESTED_RE = re.compile(r"^\s+([A-Za-z][A-Za-z0-9_-]*):(?:\s+(.*))?$")


def scalar_error(key, val):
    """Why `val`, the text after `key:` on one line, is not the YAML scalar it looks like, or None."""
    val = val.strip()
    if not val or val in BLOCK:
        return None
    fix = f"frontmatter '{key}': %s; put the value in double quotes"
    if val[0] in "\"'":
        q = val[0]
        body = val[1:].replace("\\\\", "").replace('\\"', "") if q == '"' else val[1:].replace("''", "")
        end = body.find(q)
        if end == -1:
            return f"frontmatter '{key}': the value opens a quote ({q}) and does not close it"
        rest = body[end + 1:].strip()
        if rest and not rest.startswith("#"):
            return (f"frontmatter '{key}': the quote ({q}) closes before the end of the value, at "
                    f"'{rest[:20]}'; quote the whole value and escape the quotes inside it")
        return None
    if val[0] in RESERVED or val[:2] in ("- ", "? ", ": "):
        return fix % f"an unquoted value cannot start with '{val[0]}'"
    if ": " in val or val.endswith(":"):
        return fix % "an unquoted value cannot hold a colon followed by a space or end with a colon"
    if " #" in val:
        return fix % "YAML drops everything after ' #' in an unquoted value as a comment"
    return None


def frontmatter(text):
    """Top-level keys of the YAML frontmatter. Returns (dict, error)."""
    lines = text.split("\n")
    if not lines or lines[0].strip() != "---":
        return None, "no frontmatter: SKILL.md must start with '---'"
    try:
        end = next(i for i in range(1, len(lines)) if lines[i].strip() == "---")
    except StopIteration:
        return None, "frontmatter has no closing '---'"
    keys, raw, cur, block = {}, {}, None, []
    for line in lines[1:end]:
        if line[:len(line) - len(line.lstrip())].count("\t"):
            return None, f"frontmatter line '{line.strip()[:30]}' is indented with a tab; YAML allows only spaces"
    for line in lines[1:end] + ["__END__:"]:
        m = KEY_RE.match(line)
        if m or line == "__END__:":
            if cur is not None:
                val, rest = keys[cur], [b.strip() for b in block if b.strip()]
                nested = val == "" and rest and all(KEY_RE.match(b) for b in rest)
                if val in BLOCK:
                    keys[cur] = " ".join(rest)
                elif nested:
                    for b in block:
                        n = NESTED_RE.match(b)
                        err = n and scalar_error(f"{cur}.{n.group(1)}", n.group(2) or "")
                        if err:
                            return None, err
                else:
                    full = " ".join(([raw[cur]] if raw[cur] else []) + rest)
                    err = scalar_error(cur, full)
                    if err:
                        return None, err
                    if len(full) >= 2 and full[0] == full[-1] and full[0] in "\"'":
                        full = full[1:-1]
                    keys[cur] = full
            if line == "__END__:":
                break
            cur, block = m.group(1), []
            if cur in keys:
                return None, f"frontmatter key '{cur}' appears twice"
            val = m.group(2).strip()
            if m.group(2) and not m.group(2)[0].isspace():
                return None, f"frontmatter '{cur}': a space must follow the colon"
            raw[cur] = keys[cur] = val
        elif cur is not None:
            block.append(line)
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
