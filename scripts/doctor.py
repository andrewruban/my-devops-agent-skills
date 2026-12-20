#!/usr/bin/env python3
"""Check that this clone and this machine are set up to use the catalog's skills. Changes nothing.

Usage: scripts/doctor.py [--skills-dir DIR ...] [SKILL ...]

  SKILL         check only these skills (default: every skill under skills/)
  --skills-dir  a user-level skills folder to check; repeat it for several
                (default: ~/.claude/skills for Claude Code and ~/.agents/skills for Codex)

Four groups of checks:
  links     each skills folder holds, for every skill, a link that resolves to this clone, as
            scripts/install.sh makes them. A folder with none of the skills is skipped: that client is
            not in use. No folder with the skills at all is a problem.
  commits   core.hooksPath is .githooks and the private denylist of scripts/check-anon.sh has terms.
            Both matter only for commits to this clone, so a missing one is a warning; a hook that is
            on without a denylist is a problem, because it refuses every commit.
  commands  the commands each skill names in the `compatibility` field of its SKILL.md are on PATH.
            The field is read like this:
              - a word in backticks is a command: `python3`;
              - a sentence that starts with "Optional" lists commands whose absence switches off a part
                of the skill (a warning); commands in any other sentence are required (a problem);
              - commands joined by "or" are alternatives: one of them is enough;
              - a number with a plus after a command, as in `codex` 0.172+, is its minimum version,
                compared with the first number that `<command> --version` prints.
            Whatever else the field names (MCP tools, web access, other skills) is not checked.
  codex     when the skills are linked in a folder Codex reads (one that ends in .agents/skills) and
            `codex` is on PATH: whether Codex gives the model each skill's description or only its name.
            Codex CLI from 0.176.0 leaves descriptions out by default (the feature
            `omit_skill_descriptions` in `codex features list`), and then picks a skill by its name
            alone. That is the user's choice, so it is a warning, with the command that changes it.

Every line starts with ok, skip, warn or FAIL; the last line counts the problems and the warnings.
Exit 0 when no line is FAIL, 1 otherwise, 2 on a usage error.
"""
import importlib.util
import os
import pathlib
import re
import shutil
import subprocess
import sys

REPO = pathlib.Path(__file__).resolve().parent.parent
DEFAULT_DIRS = ("~/.claude/skills", "~/.agents/skills")
TOKEN_RE = re.compile(r"`([^`]*)`")
COMMAND_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._+-]*$")
MINIMUM_RE = re.compile(r"(\d+(?:\.\d+)+)\+")
VERSION_RE = re.compile(r"\d+(?:\.\d+)+")
CODEX_DIR_SUFFIX = (".agents", "skills")
OMIT_FEATURE = "omit_skill_descriptions"
OMIT_RE = re.compile(rf"^{OMIT_FEATURE}\s.*\b(true|false)\s*$", re.M)


def needs(text):
    """Commands a `compatibility` text names: (required, optional, malformed).

    required and optional are lists of groups of alternatives; a group is a list of
    (command, minimum version or None). malformed lists backticked words that are not command names.
    """
    required, optional, malformed = [], [], []
    for sentence in re.split(r"\.\s+", text):
        groups = optional if sentence.lstrip().lower().startswith("optional") else required
        tokens = list(TOKEN_RE.finditer(sentence))
        for i, m in enumerate(tokens):
            if not COMMAND_RE.match(m.group(1)):
                malformed.append(m.group(1))
                continue
            after = sentence[m.end():tokens[i + 1].start() if i + 1 < len(tokens) else len(sentence)]
            minimum = MINIMUM_RE.search(after)
            item = (m.group(1), minimum.group(1) if minimum else None)
            before = sentence[tokens[i - 1].end():m.start()] if i else ""
            if i and re.search(r"\bor\b", before) and COMMAND_RE.match(tokens[i - 1].group(1)):
                groups[-1].append(item)
            else:
                groups.append([item])
    return required, optional, malformed


def older(found, minimum):
    a, b = ([int(x) for x in v.split(".")] for v in (found, minimum))
    n = max(len(a), len(b))
    return a + [0] * (n - len(a)) < b + [0] * (n - len(b))


def version_of(path):
    """First version number `<path> --version` prints, or None."""
    try:
        r = subprocess.run([path, "--version"], capture_output=True, text=True, timeout=15,
                           stdin=subprocess.DEVNULL)
    except (OSError, subprocess.SubprocessError):
        return None
    m = VERSION_RE.search(r.stdout + "\n" + r.stderr)
    return m.group(0) if m else None


def look(group):
    """(satisfied, good, bad): what was found of one group of alternatives, as text."""
    good, bad = [], []
    for command, minimum in group:
        path = shutil.which(command)
        if not path:
            bad.append(f"{command} not found")
        elif not minimum:
            good.append(command)
        else:
            found = version_of(path)
            if found is None:
                good.append(f"{command} (version not read, needs {minimum}+)")
            elif older(found, minimum):
                bad.append(f"{command} {found} is older than {minimum}")
            else:
                good.append(f"{command} {found}")
    return bool(good), good, bad


def tilde(path):
    home = os.path.expanduser("~")
    path = str(path)
    return "~" + path[len(home):] if home != "/" and (path == home or path.startswith(home + os.sep)) else path


class Report:
    def __init__(self):
        self.fails = self.warns = 0

    def line(self, level, text):
        self.fails += level == "FAIL"
        self.warns += level == "warn"
        print(f"{level:<5} {text}")


def check_links(report, dirs, skills):
    """One line per folder, plus one per skill that is not linked to this clone. Returns the folders in use."""
    used = []
    for d in dirs:
        shown = tilde(d)
        state = {}
        for skill in skills:
            link = d / skill.name
            if not (link.exists() or link.is_symlink()):
                state[skill.name] = "missing"
            elif link.is_symlink() and os.path.realpath(link) == os.path.realpath(skill):
                state[skill.name] = "linked"
            elif link.is_symlink():
                state[skill.name] = f"links to {tilde(os.readlink(link))}, not to this clone"
            else:
                state[skill.name] = "is a copy, not a link to this clone"
        if d.is_dir():
            for link in sorted(d.iterdir()):
                if link.is_symlink() and not link.exists() and \
                        os.readlink(link).startswith(str(REPO / "skills") + os.sep) and link.name not in state:
                    report.line("warn", f"{shown}/{link.name} is a dead link into this clone; "
                                        f"scripts/install.sh {shown} removes it")
        if all(s == "missing" for s in state.values()):
            report.line("skip", f"{shown}: none of these skills here; to install: scripts/install.sh {shown}")
            continue
        used.append(d)
        wrong = {n: s for n, s in state.items() if s != "linked"}
        for name, s in wrong.items():
            report.line("FAIL", f"{shown}/{name} " + ("is missing" if s == "missing" else s)
                        + f"; fix: scripts/install.sh {shown}")
        if not wrong:
            report.line("ok", f"{shown}: {len(state)} skill(s) linked to this clone")
    if not used:
        report.line("FAIL", "the skills are linked in no skills folder; run scripts/install.sh "
                            "(README.md, \"Set up from scratch\")")
    return used


def check_codex(report, used):
    """One line: does Codex list skills to the model with their descriptions?"""
    folders = [d for d in used if d.parts[-2:] == CODEX_DIR_SUFFIX]
    if not folders:
        report.line("skip", "the skills are linked in no .agents/skills folder: nothing to check for Codex")
        return
    codex = shutil.which("codex")
    if not codex:
        report.line("skip", f"codex not found: {tilde(folders[0])} is not read by a Codex on this machine")
        return
    try:
        r = subprocess.run([codex, "features", "list"], capture_output=True, text=True, timeout=30,
                           stdin=subprocess.DEVNULL)
        out, failed = r.stdout, r.returncode != 0
    except (OSError, subprocess.SubprocessError):
        out, failed = "", True
    m = OMIT_RE.search(out)
    if failed and not m:
        report.line("warn", "`codex features list` did not run, so whether Codex lists skills with their "
                            "descriptions was not read")
    elif not m:
        report.line("skip", f"this Codex has no feature {OMIT_FEATURE}: nothing to check")
    elif m.group(1) == "false":
        report.line("ok", "Codex lists skills with their descriptions")
    else:
        report.line("warn", "Codex lists skills by name, without their descriptions, so it picks a skill by "
                            f"its name alone; to change: codex features disable {OMIT_FEATURE} "
                            "(README.md, \"Codex: list skills with their descriptions\")")


def check_commits(report):
    if not (REPO / ".git").exists():
        report.line("skip", "not a Git clone: nothing to check for commits")
        return
    git = shutil.which("git")
    if not git:
        report.line("warn", "git not found, so core.hooksPath was not read")
        return
    r = subprocess.run([git, "-C", str(REPO), "config", "--get", "core.hooksPath"],
                       capture_output=True, text=True)
    value = r.stdout.strip()
    hooks = REPO / ".githooks"
    on = bool(value) and os.path.realpath(REPO / os.path.expanduser(value)) == os.path.realpath(hooks)
    hook = hooks / "pre-commit"
    if on and not os.access(hook, os.X_OK):
        report.line("FAIL", ".githooks/pre-commit is not executable, so Git skips it; fix: chmod +x .githooks/pre-commit")
    elif on:
        report.line("ok", "core.hooksPath is .githooks: every commit runs scripts/check-anon.sh")
    else:
        report.line("warn", f"core.hooksPath is {value or 'not set'}, so commits here skip scripts/check-anon.sh; "
                            "before you commit: git config core.hooksPath .githooks")
    path = pathlib.Path(os.environ.get("SKILLS_DENYLIST") or os.path.expanduser("~/.config/skills-denylist"))
    try:
        terms = [t for t in path.read_text(errors="replace").splitlines() if t.strip() and not t.lstrip().startswith("#")]
    except OSError:
        terms = None
    if terms:
        report.line("ok", f"denylist {tilde(path)} has terms")
        return
    what = f"no denylist at {tilde(path)}" if terms is None else f"denylist {tilde(path)} has no terms"
    if on:
        report.line("FAIL", f"{what}: the pre-commit hook refuses every commit; write one term per line "
                            "(README.md, \"check-anon.sh\")")
    else:
        report.line("warn", f"{what}; you need one only to commit here (README.md, \"check-anon.sh\")")


def check_commands(report, skills, frontmatter):
    for skill in skills:
        keys, err = frontmatter((skill / "SKILL.md").read_text(errors="replace"))
        if err:
            report.line("FAIL", f"{skill.name}: {err}; see scripts/validate.sh")
            continue
        if "compatibility" not in keys:
            report.line("ok", f"{skill.name}: no compatibility field, nothing to check")
            continue
        required, optional, malformed = needs(keys["compatibility"])
        for word in malformed:
            report.line("FAIL", f"{skill.name}: compatibility has `{word}` in backticks, which is not a command name")
        def label(kind, group):
            names = [c for c, _ in group]
            return kind + (f", one of {' or '.join(names)}" if len(names) > 1 else "")

        found, warnings, failed = [], [], False
        for group in required:
            ok, good, bad = look(group)
            if ok:
                found.append(good[0] + (f" ({', '.join(bad)})" if bad else ""))
            else:
                failed = True
                report.line("FAIL", f"{skill.name}: {label('required', group)}: {', '.join(bad)}")
        for group in optional:
            ok, good, bad = look(group)
            if ok:
                found.append(good[0])
            else:
                warnings.append(f"{skill.name}: {label('optional', group)}: {', '.join(bad)}")
        if not failed and not malformed:
            report.line("ok", f"{skill.name}: " + (", ".join(found) if found else "no commands to find"))
        for w in warnings:
            report.line("warn", w)


def main(argv):
    if argv and argv[0] in ("-h", "--help"):
        print(__doc__)
        return 0
    dirs, names = [], []
    args = iter(argv)
    for a in args:
        if a == "--skills-dir" or a.startswith("--skills-dir="):
            value = a.split("=", 1)[1] if "=" in a else next(args, None)
            if not value:
                print("doctor: --skills-dir needs a folder", file=sys.stderr)
                return 2
            dirs.append(value)
        elif a.startswith("-"):
            print(f"doctor: unknown option {a}; see --help", file=sys.stderr)
            return 2
        else:
            names.append(a.rstrip("/").split("/")[-1])
    validator = REPO / "skills" / "skill-forge" / "scripts" / "validate_skills.py"
    spec = importlib.util.spec_from_file_location("validate_skills", validator)
    try:
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
    except OSError as e:
        print(f"doctor: cannot read {validator}: {e}", file=sys.stderr)
        return 2
    skills = [s for s in module.skill_dirs(REPO / "skills") if (s / "SKILL.md").is_file()]
    unknown = sorted(set(names) - {s.name for s in skills})
    if unknown:
        print(f"doctor: no such skill under skills/: {', '.join(unknown)}", file=sys.stderr)
        return 2
    if names:
        skills = [s for s in skills if s.name in names]
    dirs = [pathlib.Path(os.path.expanduser(d)) for d in (dirs or DEFAULT_DIRS)]

    report = Report()
    print("Links in the skills folders")
    used = check_links(report, dirs, skills)
    print("Commits to this clone")
    check_commits(report)
    print("Commands the skills name in `compatibility` (MCP tools, web access and other skills are not checked)")
    check_commands(report, skills, module.frontmatter)
    print("Codex's list of skills")
    check_codex(report, used)

    def count(n, word):
        return f"{n or 'no'} {word}{'' if n == 1 else 's'}"
    print(f"doctor: {count(report.fails, 'problem')}, {count(report.warns, 'warning')}")
    return 1 if report.fails else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
