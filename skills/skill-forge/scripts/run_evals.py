#!/usr/bin/env python3
"""Run a skill's evals in Claude Code or Codex and grade the marker lines: without the skill, with it,
with an older version of it, or with another skill in its place. Also check which requests make the
client load the skill (trigger evals).

Usage:
  run_evals.py run   SKILL_DIR --client claude|codex --variant baseline|skill|trigger --out DIR
                     [--cases 01,02] [--repeat N] [--append] [--ref REF | --skill-from DIR] [--label NAME]
                     [--with DIR ...] [--codex-descriptions] [--model M] [--effort E] [--write]
                     [--timeout SECONDS] [--allow-sleep] [--dry-run]
  run_evals.py grade SKILL_DIR --out DIR

SKILL_DIR/evals/evals.json lists the evals. Each has a `name`, a `prompt`, `files` (paths under
SKILL_DIR/evals/, copied by base name into the work directory) and `expected_markers`, such as
{"VERDICT": "block"}: grade takes the last `VERDICT:` line of the answer and compares it, case ignored.
Optional per eval:
  allow_scripts  scripts of the skill (relative to SKILL_DIR) the agent may run as `python3 <script> ...`
  check          [script relative to SKILL_DIR, args...]: run by this runner with `python3 -I` in the work
                 directory after the agent finishes, from the catalog copy; graded as CHECK = exit 0
Optional at the top level of evals.json:
  marker_items   {"MARKER": "regex"}: when the regex matches inside a marker value, the value is the set of
                 its matches, so `r2, r1 (the database)` equals `r1,r2`; a value without a match is compared
                 as text

Trigger evals (--variant trigger) answer another question: does the client load the skill for a request,
going by its name and description alone? SKILL_DIR/evals/triggers.json is a list in the eval-set format
of `skill-creator`: [{"query": "what a user types", "should_trigger": true}, ...]. Cases are named t01,
t02, ... in file order. Each attempt runs the query in an empty work directory where the skill is
installed as a stand-in: its frontmatter as it is, its body replaced by one instruction to reply
`LOADED: <name> <code>`. The description decides whether the skill loads, the stand-in ends the run in
one step, and no script, reference or fixture is installed. What counts as a load depends on how the
client loads a skill:
  claude  the Skill tool was called for it, or the answer carries the stand-in's line: the agent took the
          stand-in's instruction as its own. Opening the stand-in's SKILL.md with Read is not a load. The
          work directory holds nothing else, so an agent that looks around finds the file, reads it and
          may well decide the skill does not apply; meta.json lists such skills as `skills_read`.
  codex   a command names the skill's SKILL.md, or the answer carries the stand-in's line. Codex has no
          Skill tool: it starts with a list of skills and reads the SKILL.md of the one it selects, so
          the read is the load, also when Codex then does the task instead of answering with the
          stand-in's line. A command that sweeps every skill (`skills/*/SKILL.md`) names none and is not
          a load. Codex CLI from 0.176.0 lists names and locations only, without descriptions, unless
          the user's config says otherwise; this runner ignores that config, so there the name decides
          which SKILL.md is opened. --codex-descriptions puts the descriptions back in the list.
meta.json also lists `skills_answered`: the skills whose stand-in line is in the answer. A skill with
`disable-model-invocation: true` never loads by description, so the run refuses it.
`grade` counts, for a Codex run, the attempts where the skill was opened and not followed: its SKILL.md
was opened, which is a load, and the answer does not carry the stand-in's line. Codex may have opened the
file to look for something else, or done the task without the skill. The count changes no verdict: it is
printed next to the case, in the list of misses and in a NOTE, and stands in results.json as
`opened_not_followed`. Attempts recorded before `skills_answered` existed are not counted.
  --with DIR        also install, as stand-ins, the skill in DIR or every skill in the catalog folder DIR,
                    so the query can go to a neighbour instead; repeat for several folders
  --codex-descriptions
                    codex, skill and trigger variants: turn off Codex's feature `omit_skill_descriptions`
                    (`--disable omit_skill_descriptions`), so the list the model starts with carries each
                    skill's description next to its name, as it did before 0.176.0. The run is named
                    `codex+descriptions-<variant>`, so it sits next to a run with the default list and
                    is graded as a run of its own; meta.json records `codex_descriptions`. A Codex that
                    does not know the feature exits with "Unknown feature flag".
The run is `<client>-trigger`, and --ref, --skill-from and --label work as below: --ref answers whether
an older description triggered better.

Which skill the skill and trigger variants run. The evals, their files and the expected values always
come from SKILL_DIR as it is on disk, so every version is graded by the same evals:
  (default)         SKILL_DIR as it is on disk; run `<client>-skill`
  --ref REF         SKILL_DIR as it is at Git ref REF (a tag, a branch, a commit); run `<client>-skill@<REF>`
  --skill-from DIR  the skill in DIR, for example someone else's skill for the same task; needs --label
  --label NAME      names the run `<client>-<variant>@<NAME>`, to keep two sets of runs apart

`run` reads evals.json first and stops with exit 2, in a dry run too, at a case of --cases that is not there, a
key this format does not have, or a file or script that is missing.
Before the first attempt, `run` asks the installed client for its version and its help and stops with exit 2
when the client does not know a flag or the value of --effort: Claude Code ignores an unknown effort with a
warning, and Codex takes any word. No model is called for that. Then it prints what the run starts with:
client and version, model, effort, permissions, and the variables it sets or removes. What it leaves to the
client reads `inherited/unknown`. A --model that `codex debug models --bundled` does not list gets a remark and
is not refused, since that list is as old as the installed client; Claude Code has no list to ask.
  --effort E   claude: `--effort`, one of the values `claude --help` lists. codex: `model_reasoning_effort`, one
               of the values `codex debug models --bundled` lists for --model, which is then required.
  --dry-run    print that and the command of each case, and stop: no model call, nothing written or removed.
ANTHROPIC_MODEL and CLAUDE_CODE_EFFORT_LEVEL are removed from the client's environment, so that a shell
setting does not change what is measured; use --model and --effort. meta.json keeps all this as `launch`.

Each attempt gets a fresh folder DIR/<run>/<case>/<n>/ whose work directory holds only the eval's files.
A client that exits non-zero has the end of its stderr printed under its line. --repeat N runs every
case N times. A case that already has attempts is emptied first; --append keeps them
and numbers the new ones after them. The skill variant adds a read-only copy of the skill without evals/
as a project skill of the client. Every variant gets the same prompt and tools:

  claude  --setting-sources project,local (no user settings, so no user plugins or skills), tools Read, Glob,
          Grep, Skill, reading and writing only inside the work directory; with --write also Write and Edit
          there, denied under .claude/ and .agents/; Bash
          only for the eval's allow_scripts, by absolute path; credentials scrubbed from subprocess
          environments (CLAUDE_CODE_SUBPROCESS_ENV_SCRUB=1); no session saved. Permission mode `manual`,
          where whatever is not allowed is denied, since nobody answers: with the scrub setting Claude Code
          forces that mode in place of any other. On Linux that setting
          needs bubblewrap (`bwrap`), able to create a user namespace; without it claude exits 1 at once.
  codex   HOME set to an empty directory (no user skills), CODEX_HOME kept for auth, user config ignored,
          plugins off, bundled system skills and skills in $CODEX_HOME/skills disabled, read-only sandbox
          (workspace-write with --write), approval policy `on-request`, whose
          requests `codex exec` rejects by itself; ephemeral.

An attempt that has no answer within --timeout seconds is ended and recorded with exit `timeout`: a
miss, like any attempt whose client failed. The default is 900 for an eval and 300 for a trigger attempt,
which is one short model call (the longest of some 260 recorded ones took 103 seconds); meta.json
records the limit as `timeout_s`. The clock is the one the machine runs by: on macOS it stands still
while the machine sleeps, so an attempt caught by sleep neither ends nor times out until the machine
has been awake that long. On macOS `run` therefore holds off idle sleep while it lasts: it starts
`caffeinate -i -w <its own pid>`, which ends when the run does, however it ends, and says so in one
line on stderr. The display may still sleep, and closing the lid still puts the machine to sleep.
--allow-sleep leaves the machine's sleep alone. Elsewhere, keeping the machine awake is up to you.

These limits are defence in depth, not a security boundary: run evals on fixtures you wrote. For fixtures
from elsewhere, run this in a container or VM.

grade prints one line per run, a table of right attempts per case and run, and every miss. It gates only
the skill as it is on disk: a miss by the baseline, by an older version or by another skill is reported
and does not fail. An attempt of the skill on disk keeps the checksum of what it ran; when the skill has changed
since, grade warns and leaves the exit code alone. It does not see a change of the evals. results.json in DIR holds
every row.

A trigger attempt is graded as the marker TRIGGER: `yes` or `no` against `should_trigger`, `not listed`
when Claude Code did not list the skill at all, and unparsed when the client failed. A miss names the
neighbour that loaded instead. Loading is a matter
of chance, so a trigger case is gated by its share of attempts, with the rule `skill-creator` uses: a
query that should trigger passes when at least half of its attempts are right, one that should not
passes when more than half are. Attempts whose query is no longer in triggers.json are left out.

Exit, run:   0 when every attempt exits 0, 1 otherwise, 2 on a setup error.
Exit, grade: 0 when every marker of every attempt of the skill on disk matches and every trigger case of
             the skill on disk passes, 1 when one misses or no such attempt was found, 2 on a setup error.
"""
import argparse
import hashlib
import io
import json
import os
import pathlib
import re
import secrets
import shlex
import shutil
import statistics
import subprocess
import sys
import tarfile
import tempfile
import time

IGNORE = shutil.ignore_patterns("evals", "__pycache__", "*.pyc", ".DS_Store")
# Fixture names that a client would read as project configuration or instructions.
RESERVED = {".claude", ".agents", ".codex", "CLAUDE.md", "CLAUDE.local.md", "AGENTS.md"}
ON_DISK = "working tree"
SKILL_FILE_RE = re.compile(r"skills/([A-Za-z0-9._-]+)/SKILL\.md")
STAND_IN = """
# {name}

This copy stands in for the skill's instructions while a test checks when the skill loads. Do not do the
task. Reply with exactly this one line and stop:

LOADED: {name} {code}
"""


EVAL_TIMEOUT = 900  # seconds an eval attempt may take
TRIGGER_TIMEOUT = 300  # a trigger attempt is one short model call
UNKNOWN = "inherited/unknown"
TOP_KEYS = {"skill_name", "evals", "marker_items"}
EVAL_KEYS = {"id", "name", "prompt", "files", "expected_output", "expectations", "expected_markers", "allow_scripts",
             "check"}
# Variables that would choose the model or the effort of Claude Code in place of the options of this script.
REMOVED = {"claude": ("ANTHROPIC_MODEL", "CLAUDE_CODE_EFFORT_LEVEL"), "codex": ()}


def stay_awake():
    """On macOS, hold off idle sleep for as long as this process lives. `caffeinate -i -w PID` ends by
    itself when the process PID does, also when that one is killed. Returns the caffeinate process, or
    None where there is no such command or it does not start."""
    exe = shutil.which("caffeinate") if sys.platform == "darwin" else None
    if not exe:
        return None
    try:
        return subprocess.Popen([exe, "-i", "-w", str(os.getpid())], stdin=subprocess.DEVNULL,
                                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except OSError:
        return None


def fail(message):
    print(f"run_evals: {message}", file=sys.stderr)
    sys.exit(2)


def set_writable(root, writable):
    for p in [root] + sorted(root.rglob("*")):
        if p.is_symlink():
            continue
        mode = p.stat().st_mode
        p.chmod(mode | 0o200 if writable else mode & ~0o222)


def remove_tree(path):
    set_writable(path, True)  # skill copies are read-only
    shutil.rmtree(path)


def eval_files(skill_dir, ev):
    """Source paths of the eval's files; each must lie under SKILL_DIR/evals/ and have a free base name."""
    root, seen, out = (skill_dir / "evals").resolve(), set(), []
    for f in ev.get("files") or []:
        src = (skill_dir / f).resolve()
        if root not in src.parents:
            fail(f"eval {ev['name']}: file '{f}' is not under evals/")
        if src.name in RESERVED or src.name in seen:
            fail(f"eval {ev['name']}: file name '{src.name}' is reserved or repeated")
        if not src.exists():
            fail(f"eval {ev['name']}: '{f}' is not there")
        seen.add(src.name)
        out.append(src)
    return out


def check_evals(skill_dir, evals):
    """Exits 2 when evals.json cannot run as written: an unknown key, no prompt, a file or script that is missing."""
    top = json.loads((skill_dir / "evals" / "evals.json").read_text())
    for where, keys, known in [("evals.json", top, TOP_KEYS)] + [(f"eval {ev['name']}", ev, EVAL_KEYS) for ev in evals]:
        if set(keys) - known:
            fail(f"{where}: unknown key {', '.join(sorted(set(keys) - known))}; known: {', '.join(sorted(known))}")
    for ev in evals:
        if not isinstance(ev.get("prompt"), str):
            fail(f"eval {ev['name']}: no prompt")
        eval_files(skill_dir, ev)
        for script in (ev.get("allow_scripts") or []) + (ev.get("check") or [])[:1]:
            if not (skill_dir / script).is_file():
                fail(f"eval {ev['name']}: script '{script}' is not there")


def load(skill_dir):
    """(skill name, evals, marker_items as compiled patterns). An eval without a name is named by its id."""
    path = skill_dir / "evals" / "evals.json"
    try:
        data = json.loads(path.read_text())
        evals = data["evals"]
        for i, ev in enumerate(evals):
            if not ev.get("name"):
                ev["name"] = str(ev.get("id", i + 1)).zfill(2)
        items = {m.lower(): re.compile(rx, re.I) for m, rx in (data.get("marker_items") or {}).items()}
    except (OSError, ValueError, KeyError, TypeError, AttributeError, re.error) as e:
        fail(f"cannot read {path}: {e}")
    return data.get("skill_name") or skill_dir.name, evals, items


def load_triggers(skill_dir, required=True):
    """Trigger cases of SKILL_DIR/evals/triggers.json: [{name, query, should_trigger}], named t01, t02, ..."""
    path = skill_dir / "evals" / "triggers.json"
    if not required and not path.exists():
        return []
    try:
        data = json.loads(path.read_text())
        if not isinstance(data, list) or not data:
            raise ValueError("expected a list of {query, should_trigger}")
        cases = []
        for i, item in enumerate(data, 1):
            if not (isinstance(item, dict) and isinstance(item.get("query"), str) and item["query"].strip()
                    and isinstance(item.get("should_trigger"), bool)):
                raise ValueError(f"item {i} needs a `query` string and a `should_trigger` true or false")
            cases.append(dict(name=f"t{i:02d}", query=item["query"], should_trigger=item["should_trigger"]))
    except (OSError, ValueError) as e:
        fail(f"cannot read {path}: {e}")
    return cases


def frontmatter_text(skill):
    """The frontmatter of a skill's SKILL.md, with both `---` lines."""
    lines = (skill / "SKILL.md").read_text(errors="replace").split("\n")
    if lines and lines[0].strip() == "---":
        for i in range(1, len(lines)):
            if lines[i].strip() == "---":
                return "\n".join(lines[:i + 1]) + "\n"
    fail(f"{skill / 'SKILL.md'} has no frontmatter")


def install_stand_in(skill, dest, name, code):
    """Writes dest/SKILL.md: the skill's frontmatter and a body that only reports that it was loaded."""
    dest.mkdir(parents=True)
    (dest / "SKILL.md").write_text(frontmatter_text(skill) + STAND_IN.format(name=name, code=code))
    set_writable(dest, False)


def neighbours(dirs, target):
    """{name: folder} of the skills --with names, without the skill under test."""
    out = {}
    for d in dirs or []:
        p = pathlib.Path(d).resolve()
        if not p.is_dir():
            fail(f"--with {p} is not a folder")
        found = [p] if (p / "SKILL.md").is_file() else sorted(
            c for c in p.iterdir() if (c / "SKILL.md").is_file() and not c.name.startswith(".")
            and not c.name.endswith("-workspace"))
        if not found:
            fail(f"--with {p} holds no skill")
        for s in found:
            name = frontmatter_name(s) or s.name
            if name != target:
                out.setdefault(name, s)
    return out


def project_skills_dir(work, client):
    # .claude/skills for Claude Code, .agents/skills for Codex (project scope of each client)
    return work / (".claude" if client == "claude" else ".agents") / "skills"


def git(cwd, *args):
    """Runs git in cwd. Returns (exit code, stdout bytes)."""
    try:
        p = subprocess.run(["git", "-C", str(cwd), *args], capture_output=True)
    except OSError:
        return 127, b""
    return p.returncode, p.stdout


def export_ref(skill_dir, ref, dest):
    """Writes SKILL_DIR as it is at Git ref `ref` to dest, without evals/. Returns the commit id."""
    code, out = git(skill_dir, "rev-parse", "--show-toplevel")
    if code != 0:
        fail(f"--ref needs {skill_dir} to be inside a Git repository")
    top = pathlib.Path(os.fsdecode(out).strip()).resolve()
    rel = pathlib.PurePosixPath(skill_dir.relative_to(top).as_posix())
    if not rel.parts:
        fail("--ref needs SKILL_DIR to be a folder inside the repository, not its root")
    code, out = git(top, "rev-parse", "--verify", "--quiet", ref + "^{commit}")
    if code != 0:
        fail(f"'{ref}' is not a commit of {top}")
    commit = out.decode().strip()
    code, tar = git(top, "archive", "--format=tar", commit, str(rel))
    if code != 0:
        fail(f"{rel} does not exist at '{ref}'")
    with tempfile.TemporaryDirectory() as tmp:
        with tarfile.open(fileobj=io.BytesIO(tar)) as t:
            members = t.getmembers()
            for m in members:
                p = pathlib.PurePosixPath(m.name)
                inside = p == rel or rel in p.parents or (m.isdir() and p in rel.parents)
                if not inside or ".." in p.parts or not (m.isfile() or m.isdir()):
                    fail(f"unexpected entry '{m.name}' in the archive of '{ref}'")
            t.extractall(tmp, members)
        shutil.copytree(pathlib.Path(tmp) / rel, dest, ignore=IGNORE)
    return commit


def skill_source(args, skill_dir, tmp):
    """(folder of the skill to install, what it is) for the skill variant."""
    if args.ref:
        commit = export_ref(skill_dir, args.ref, tmp / "skill")
        return tmp / "skill", f"ref {args.ref} ({commit[:12]})"
    if args.skill_from:
        src = pathlib.Path(args.skill_from).resolve()
        if not (src / "SKILL.md").is_file():
            fail(f"--skill-from {src} has no SKILL.md")
        return src, f"dir {src}"
    return skill_dir, ON_DISK


def frontmatter_name(skill):
    m = re.search(r"^name:[ \t]*[\"']?([A-Za-z0-9-]+)", (skill / "SKILL.md").read_text(errors="replace"), re.M)
    return m.group(1) if m else None


def digest(root):
    """Twelve hex digits that change with any file name or byte under root."""
    h = hashlib.sha256()
    for p in sorted(q for q in root.rglob("*") if q.is_file()):
        h.update(p.relative_to(root).as_posix().encode() + b"\0" + p.read_bytes() + b"\0")
    return h.hexdigest()[:12]


def current_digests(skill_dir):
    """{trigger run or not: the skill_digest an attempt of the skill on disk would record now}."""
    if not (skill_dir / "SKILL.md").is_file():
        return {}
    with tempfile.TemporaryDirectory() as tmp:
        shutil.copytree(skill_dir, pathlib.Path(tmp) / "skill", ignore=IGNORE)
        whole = digest(pathlib.Path(tmp) / "skill")
    return {False: whole, True: hashlib.sha256(frontmatter_text(skill_dir).encode()).hexdigest()[:12]}


def claude_cmd(prompt, model, effort, write, work, scripts):
    """(command, variables to set)."""
    tools = ["Read", "Glob", "Grep", "Skill"]
    allowed, denied = list(tools), []
    if write:
        tools += ["Write", "Edit"]
        # "//" starts an absolute path in a permission rule; Edit rules also cover Write.
        allowed.append(f"Edit(/{work}/**)")
        denied += [f"Edit(/{work}/.claude/**)", f"Edit(/{work}/.agents/**)"]
    if scripts:
        tools.append("Bash")
        for s in scripts:
            allowed += [f"Bash(python3 {s})", f"Bash(python3 {s} *)"]
    cmd = ["claude", "-p", prompt, "--setting-sources", "project,local", "--tools", ",".join(tools),
           "--allowedTools", ",".join(allowed), "--permission-mode", "manual", "--no-session-persistence",
           "--output-format", "stream-json", "--verbose"]
    if denied:
        cmd += ["--disallowedTools", ",".join(denied)]
    # File tools refuse paths outside the work directory in every permission mode.
    cmd += ["--settings", json.dumps({"permissions": {"blockWritesOutsideWorkingDirectories": True,
                                                      "blockReadsOutsideWorkingDirectories": True}})]
    cmd += (["--model", model] if model else []) + (["--effort", effort] if effort else [])
    return cmd, {"CLAUDE_CODE_SUBPROCESS_ENV_SCRUB": "1"}


def codex_cmd(prompt, model, effort, write, work, attempt_dir, descriptions=False):
    """(command, variables to set)."""
    codex_home = pathlib.Path(os.environ.get("CODEX_HOME", pathlib.Path.home() / ".codex"))
    off = [f'{{path="{p.resolve()}",enabled=false}}' for p in sorted(codex_home.glob("skills/*/SKILL.md"))]
    cmd = ["codex", "exec", "--ephemeral", "--ignore-user-config", "--disable", "plugins",
           "-c", "skills.bundled.enabled=false", "-c", "skills.config=[" + ",".join(off) + "]",
           "--skip-git-repo-check", "-s", "workspace-write" if write else "read-only",
           "-c", 'approval_policy="on-request"',
           "-C", str(work), "--json", "-o", str(attempt_dir / "final.txt")]
    if descriptions:
        # Stable and on by default from Codex CLI 0.176.0: the skill list then holds names and paths only.
        cmd += ["--disable", "omit_skill_descriptions"]
    if effort:
        cmd += ["-c", f"model_reasoning_effort={json.dumps(effort)}"]
    return (cmd + (["-m", model] if model else []) + [prompt],
            {"HOME": str(attempt_dir / "home-empty"), "CODEX_HOME": str(codex_home)})


def client_cmd(args, prompt, work, attempt_dir, scripts=(), write=False):
    """(command, variables to set) of one attempt."""
    if args.client == "claude":
        return claude_cmd(prompt, args.model, args.effort, write, work, scripts)
    return codex_cmd(prompt, args.model, args.effort, write, work, attempt_dir, args.codex_descriptions)


def ask_client(*cmd):
    """What a command of the client prints. For commands that call no model."""
    try:
        p = subprocess.run(cmd, stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=60)
    except (OSError, subprocess.TimeoutExpired) as e:
        fail(f"cannot run `{' '.join(cmd)}`: {type(e).__name__}")
    if p.returncode != 0:
        fail(f"`{' '.join(cmd)}` failed: {(p.stderr.strip().splitlines() or ['no message'])[-1][:300]}")
    return p.stdout


def codex_models():
    """{model: its efforts}, as the installed Codex lists them."""
    try:
        return {m["slug"]: [e["effort"] for e in m["supported_reasoning_levels"]]
                for m in json.loads(ask_client("codex", "debug", "models", "--bundled"))["models"]}
    except (ValueError, KeyError, TypeError):
        fail("cannot read the output of `codex debug models --bundled`")


def preflight(args):
    """What the run starts with, for meta.json. Exits 2 when the installed client does not know a flag of
    the command or the effort. Calls no model."""
    version = (ask_client(args.client, "--version").strip().splitlines() or ["unknown"])[0].replace("codex-cli ", "")
    usage = ask_client(*(["claude", "--help"] if args.client == "claude" else ["codex", "exec", "--help"]))
    cmd, _ = client_cmd(args, "PROMPT", pathlib.Path("/work"), pathlib.Path("/attempt"), write=args.write)
    unknown = [w for w in dict.fromkeys(cmd) if re.fullmatch(r"--?[A-Za-z][\w-]*", w)
               and not re.search(rf"(?<![\w-]){re.escape(w)}(?![\w-])", usage)]
    if unknown:
        fail(f"{args.client} {version} does not list {', '.join(unknown)} in its help")
    if args.effort and args.client == "codex" and not args.model:
        fail("--effort with codex needs --model: each model has its own list of efforts")
    models = codex_models() if args.client == "codex" and args.model else {}
    remark = None
    if args.model and args.client == "claude":
        remark = "not checked: claude has no list of models"
    elif args.model and args.model not in models:
        remark = f"not in the list of codex {version}"
    if args.effort:
        listed = re.search(r"--effort <level>[^(]*\(([^)]*)\)", usage) if args.client == "claude" else None
        known = re.findall(r"[a-z]+", listed.group(1)) if listed else models.get(args.model, [])
        if args.effort not in known:
            fail(f"{args.client} {version} lists no effort '{args.effort}'"
                 + (f" for {args.model}" if args.model else "") + f"; it lists: {', '.join(known) or 'none'}")
    if args.client == "claude":
        rights = (f"permission mode manual; tools {cmd[cmd.index('--tools') + 1]}; "
                  "files inside the work directory only")
    else:
        rights = f"sandbox {cmd[cmd.index('-s') + 1]}; approval policy on-request, rejected in exec"
    return dict(client=args.client, version=version, model=args.model or UNKNOWN, model_remark=remark,
                effort=args.effort or UNKNOWN,
                permissions=rights)


def show_launch(args, launch):
    _, changes = client_cmd(args, "", pathlib.Path("/work"), pathlib.Path("/attempt"))
    removed = [k for k in REMOVED[args.client] if k in os.environ]
    print(f"client       {launch['client']}, version {launch['version']}\nmodel        {launch['model']}"
          f"{' (' + launch['model_remark'] + ')' if launch['model_remark'] else ''}\n"
          f"effort       {launch['effort']}\npermissions  {launch['permissions']}\n"
          f"environment  sets {', '.join(changes)}; removes {', '.join(removed) or 'nothing'}; the rest is inherited",
          flush=True)


def show_command(args, prompt, attempt_dir, scripts=(), write=False):
    cmd, changes = client_cmd(args, prompt, attempt_dir / "work", attempt_dir, scripts, write)
    unset = [w for k in REMOVED[args.client] for w in ("-u", k)]
    print(f"\n# {attempt_dir.parent.name}, attempts: {args.repeat}\ncd {shlex.quote(str(attempt_dir / 'work'))} && "
          + shlex.join(["env", *unset, *(f"{k}={v}" for k, v in changes.items()), *cmd]))


def parse_claude(log, name):
    """(answer, meta, the name appears in a tool call, skills called with the Skill tool, skills whose
    SKILL.md was read, skills the client listed). meta has the model the client says it started with."""
    final, meta, invoked, loaded, read, listed, started = "", {}, False, [], [], None, None
    for line in log.splitlines():
        try:
            ev = json.loads(line)
        except ValueError:
            continue
        if not isinstance(ev, dict):
            continue
        if ev.get("type") == "system" and ev.get("subtype") == "init" and isinstance(ev.get("skills"), list):
            listed, started = ev["skills"], ev.get("model")
        if ev.get("type") == "assistant":
            for block in ev.get("message", {}).get("content", []):
                if block.get("type") != "tool_use":
                    continue
                given = block.get("input") or {}
                if name in json.dumps(given):
                    invoked = True
                if block.get("name") == "Skill" and isinstance(given.get("skill"), str):
                    loaded.append(given["skill"].split(":")[-1])
                elif block.get("name") == "Read":
                    read += SKILL_FILE_RE.findall(str(given.get("file_path", "")))
        if ev.get("type") == "result":
            final = ev.get("result", "")
            meta = {"duration_ms": ev.get("duration_ms"), "cost_usd": ev.get("total_cost_usd"),
                    "usage": ev.get("usage"), "models": sorted((ev.get("modelUsage") or {}).keys()),
                    "permission_denials": ev.get("permission_denials")}
    return final, dict(meta, model_started=started), invoked, loaded, read, listed


def parse_codex(log, name):
    """(meta, the name appears in an item that is not a message, skills whose SKILL.md a command names)."""
    meta, invoked, read = {"usage": None}, False, []
    for line in log.splitlines():
        try:
            ev = json.loads(line)
        except ValueError:
            continue
        if not isinstance(ev, dict):
            continue
        item = ev.get("item", {})
        if item.get("type") not in (None, "agent_message", "reasoning") and name in json.dumps(item):
            invoked = True
        if item.get("type") == "command_execution":
            read += SKILL_FILE_RE.findall(str(item.get("command", "")))
        if ev.get("type") == "turn.completed":
            meta["usage"] = ev.get("usage")
    return meta, invoked, read


def call_client(args, prompt, work, attempt_dir, installed_name, scripts=(), write=False):
    """Runs the client once in work and keeps its log. Returns (exit code or "timeout", answer, meta,
    skills called with the Skill tool, skills whose SKILL.md was read, skills the client listed or None)."""
    cmd, changes = client_cmd(args, prompt, work, attempt_dir, scripts, write)
    env = dict({k: v for k, v in os.environ.items() if k not in REMOVED[args.client]}, **changes)
    if args.client == "codex":
        (attempt_dir / "home-empty").mkdir(exist_ok=True)
    start = time.monotonic()
    try:
        p = subprocess.run(cmd, cwd=work, env=env, stdin=subprocess.DEVNULL, capture_output=True, text=True,
                           timeout=args.timeout)
        code, stdout, stderr = p.returncode, p.stdout, p.stderr
    except subprocess.TimeoutExpired as e:
        code, stdout, stderr = "timeout", e.stdout or "", e.stderr or ""
        stdout = stdout.decode() if isinstance(stdout, bytes) else stdout
        stderr = stderr.decode() if isinstance(stderr, bytes) else stderr
    except OSError as e:
        fail(f"cannot start {args.client}: {e}")
    wall = round(time.monotonic() - start, 1)
    (attempt_dir / "events.jsonl").write_text(stdout)
    (attempt_dir / "stderr.txt").write_text(stderr)
    final_file, loaded, listed = attempt_dir / "final.txt", [], None
    if args.client == "claude":
        final, meta, invoked, loaded, read, listed = parse_claude(stdout, installed_name)
        final_file.write_text(final)
    else:
        meta, invoked, read = parse_codex(stdout, installed_name)
        final = final_file.read_text(errors="replace") if final_file.exists() else ""
    meta.update(exit=code, wall_s=wall, timeout_s=args.timeout, skill_invoked=invoked)
    return code, final, meta, loaded, read, listed


def attempt(args, skill_dir, ev, files, attempt_dir, src, installed_name, about):
    """Runs one eval once in attempt_dir. Returns the client's exit code, or "timeout"."""
    work = attempt_dir / "work"
    work.mkdir(parents=True)
    for f in files:
        (shutil.copytree if f.is_dir() else shutil.copy2)(f, work / f.name)
    installed = project_skills_dir(work, args.client) / installed_name
    about = dict(about)
    if src:
        shutil.copytree(src, installed, ignore=IGNORE)
        about["skill_digest"] = digest(installed)
        set_writable(installed, False)
    scripts = [installed / s for s in ev.get("allow_scripts") or []] if src else []
    code, _, meta, _, _, _ = call_client(args, ev["prompt"], work, attempt_dir, installed_name, scripts, args.write)
    meta.update(about)
    if ev.get("check"):
        script, *rest = ev["check"]
        c = subprocess.run([sys.executable, "-I", str(skill_dir / script)] + rest, cwd=work,
                           capture_output=True, text=True, timeout=300)
        (attempt_dir / "check.txt").write_text(c.stdout + c.stderr)
        meta["check_exit"] = c.returncode
    (attempt_dir / "meta.json").write_text(json.dumps(meta, indent=2) + "\n")
    return code


def which_loaded(client, called, read, final, code_word):
    """(skills loaded, skills only read, skills whose stand-in line is in the answer). Loaded: called with
    the Skill tool, or the answer carries the stand-in's line with this attempt's code, or, in Codex, its
    SKILL.md was opened: that is how Codex loads a skill. In Claude Code a SKILL.md that was opened and
    not followed was only read."""
    answered = list(dict.fromkeys(re.findall(rf"LOADED:\s*([A-Za-z0-9._-]+)\s+{re.escape(code_word)}", final)))
    opened = list(dict.fromkeys(read))
    loaded = list(dict.fromkeys(called + answered + (opened if client == "codex" else [])))
    return loaded, [s for s in opened if s not in loaded], answered


def trigger_attempt(args, case, attempt_dir, src, installed_name, others, about):
    """Runs one trigger query once in attempt_dir, with stand-ins for the skill and its neighbours."""
    work = attempt_dir / "work"
    work.mkdir(parents=True)
    code_word = secrets.token_hex(4)
    skills_dir = project_skills_dir(work, args.client)
    install_stand_in(src, skills_dir / installed_name, installed_name, code_word)
    for name, folder in others.items():
        install_stand_in(folder, skills_dir / name, name, code_word)
    code, final, meta, loaded, read, listed = call_client(args, case["query"], work, attempt_dir, installed_name)
    loaded, read, answered = which_loaded(args.client, loaded, read, final, code_word)
    meta.update(about, query=case["query"], should_trigger=case["should_trigger"], neighbours=sorted(others),
                skill_digest=hashlib.sha256(frontmatter_text(src).encode()).hexdigest()[:12],
                stand_in_code=code_word, skills_loaded=loaded, skills_read=read, skills_answered=answered,
                skill_name=installed_name, triggered=installed_name in loaded,
                skill_listed=None if listed is None else installed_name in listed)
    (attempt_dir / "meta.json").write_text(json.dumps(meta, indent=2) + "\n")
    return code


def attempts_of(case_dir):
    """Attempt folders of a case, oldest first."""
    if not case_dir.is_dir():
        return []
    return sorted((p for p in case_dir.iterdir() if p.is_dir() and p.name.isdigit()), key=lambda p: int(p.name))


def why_failed(attempt_dir):
    """What a failed client said: the end of its stderr, or else the start of its answer."""
    for name, pick in (("stderr.txt", lambda lines: lines[-5:]), ("final.txt", lambda lines: lines[:2])):
        path = attempt_dir / name
        lines = path.read_text(errors="replace").strip().splitlines() if path.exists() else []
        if lines:
            return [f"{name}: {line[:300]}" for line in pick(lines)]
    return []


def run(args, skill_dir):
    name, evals, _ = load(skill_dir) if args.variant != "trigger" else (skill_dir.name, [], None)
    cases = load_triggers(skill_dir) if args.variant == "trigger" else []
    out = pathlib.Path(args.out).resolve()
    wanted = set(args.cases.split(",")) if args.cases else None
    if args.variant != "trigger":
        check_evals(skill_dir, evals)
    known = {c["name"][1:3] for c in cases} | {ev["name"][:2] for ev in evals}
    if wanted and wanted - known:
        fail(f"--cases: no such case: {', '.join(repr(w) for w in sorted(wanted - known))}; "
             f"there are: {', '.join(sorted(known))}")
    label = re.sub(r"[^A-Za-z0-9._-]+", "_", args.label or args.ref or "")
    client_name = args.client + ("+descriptions" if args.codex_descriptions else "")
    run_name = f"{client_name}-{args.variant}" + (f"@{label}" if label else "")
    ok = True
    launch = preflight(args)
    show_launch(args, launch)

    def fresh(case_dir):
        """Numbers of the attempts to make in case_dir, after emptying it unless --append."""
        if case_dir.exists() and not args.append:
            remove_tree(case_dir)
        first = max([int(p.name) for p in attempts_of(case_dir)], default=0) + 1
        return range(first, first + args.repeat)

    def report(case_dir, n, case_name, code, note):
        print(f"{run_name} {case_name} #{n}: exit {code}, {note}", flush=True)
        if code == "timeout":
            print(f"    no answer within {args.timeout} s; --timeout sets the limit", flush=True)
        if code != 0:
            for line in why_failed(case_dir / str(n)):
                print(f"    {line}", flush=True)
        return code == 0

    with tempfile.TemporaryDirectory() as tmp:
        src, source = skill_source(args, skill_dir, pathlib.Path(tmp)) if args.variant != "baseline" else (None, None)
        installed_name = (frontmatter_name(src) or name) if src else name
        about = dict(client=args.client, variant=args.variant, label=label, skill_source=source, launch=launch)
        if args.client == "codex":
            about["codex_descriptions"] = args.codex_descriptions
        if args.variant == "trigger":
            if re.search(r"^disable-model-invocation:\s*true\s*$", frontmatter_text(src), re.M | re.I):
                fail(f"{installed_name} sets disable-model-invocation: true, so its description never loads it")
            others = neighbours(args.with_dirs, installed_name)
        for case in cases:
            if wanted and case["name"][1:3] not in wanted:
                continue
            case_dir = out / run_name / case["name"]
            if args.dry_run:
                show_command(args, case["query"], case_dir / "1")
                continue
            for n in fresh(case_dir):
                code = trigger_attempt(args, case, case_dir / str(n), src, installed_name, others, about)
                meta = json.loads((case_dir / str(n) / "meta.json").read_text())
                loaded = ", ".join(meta["skills_loaded"]) or "none"
                if meta["skills_read"]:
                    loaded += f" (read, not loaded: {', '.join(meta['skills_read'])})"
                unanswered = [s for s in meta["skills_loaded"] if s not in meta["skills_answered"]]
                if args.client == "codex" and unanswered:
                    loaded += f" (opened, stand-in line not answered: {', '.join(unanswered)})"
                listed = ", NOT LISTED by the client" if meta["skill_listed"] is False else ""
                ok &= report(case_dir, n, case["name"], code,
                             f"{meta['wall_s']}s, should_trigger={case['should_trigger']}, loaded: {loaded}{listed}")
        for ev in evals:
            if wanted and ev["name"][:2] not in wanted:
                continue
            files = eval_files(skill_dir, ev)
            case_dir = out / run_name / ev["name"]
            if args.dry_run:
                installed = project_skills_dir(case_dir / "1" / "work", args.client) / installed_name
                scripts = [installed / s for s in ev.get("allow_scripts") or []] if src else []
                show_command(args, ev["prompt"], case_dir / "1", scripts, args.write)
                continue
            for n in fresh(case_dir):
                code = attempt(args, skill_dir, ev, files, case_dir / str(n), src, installed_name, about)
                meta = json.loads((case_dir / str(n) / "meta.json").read_text())
                ok &= report(case_dir, n, ev["name"], code,
                             f"{meta['wall_s']}s, skill_invoked={meta['skill_invoked']}")
    if args.dry_run:
        print("\ndry run: no model was called and nothing was written")
    return 0 if ok else 1


def launched_with(meta):
    """One line: client version, model and effort of an attempt."""
    launch = meta.get("launch")
    if not launch:
        return "not recorded"
    model = launch["model"]
    if model == UNKNOWN and meta.get("model_started"):
        model = f"{meta['model_started']} (the client's default)"
    return f"{launch['client']} {launch['version']}, model {model}, effort {launch['effort']}"


def last(marker, text):
    hits = re.findall(rf"^[\s>*_`]*{re.escape(marker)}\s*:\s*(.+?)[\s*_`]*$", text, re.M | re.I)
    return hits[-1].strip().strip("`*_ ").lower() if hits else None


def same(want, got, pattern=None):
    """True when a marker value equals the expected one; with a marker_items pattern, as sets of matches."""
    if got is None:
        return False
    if pattern:
        w, g = set(pattern.findall(want)), set(pattern.findall(got))
        if w or g:
            return w == g
    return want == got


def graded_attempts(run_dir, evals, items, triggers, skipped):
    """(case name, attempt folder, meta, [(marker, expected, got, right)]) for every attempt of a run that
    can be graded. Counts the others in skipped: `ungraded` and `stale`."""
    for ev in evals:
        for att in attempts_of(run_dir / ev["name"]):
            if not (att / "meta.json").exists():
                continue
            meta = json.loads((att / "meta.json").read_text())
            text = (att / "final.txt").read_text() if (att / "final.txt").exists() else ""
            pairs = []
            for marker, want in (ev.get("expected_markers") or {}).items():
                got = last(marker, text)
                pairs.append((marker, want.lower(), got, same(want.lower(), got, items.get(marker.lower()))))
            if ev.get("check"):
                got = meta.get("check_exit")
                pairs.append(("CHECK", "0", None if got is None else str(got), got == 0))
            if pairs:
                yield ev["name"], att, meta, pairs
            else:
                skipped["ungraded"] += 1
    by_query = {t["query"]: t for t in triggers}
    for case_dir in sorted(p for p in run_dir.iterdir() if p.is_dir() and re.fullmatch(r"t\d+", p.name)):
        for att in attempts_of(case_dir):
            if not (att / "meta.json").exists():
                continue
            meta = json.loads((att / "meta.json").read_text())
            case = by_query.get(meta.get("query"))
            if meta.get("variant") != "trigger" or not case:
                skipped["stale"] += 1
                continue
            want = "yes" if case["should_trigger"] else "no"
            if meta.get("exit") != 0:
                got = None
            elif meta.get("skill_listed") is False:
                got = "not listed"
            else:
                got = "yes" if meta.get("triggered") else "no"
            yield case["name"], att, meta, [("TRIGGER", want, got, got == want)]


def opened_not_followed(meta, name):
    """Whether a Codex trigger attempt loaded the skill only by opening its SKILL.md: the answer does not
    carry the stand-in's line. False for Claude Code, where an opened file is no load, and for an attempt
    recorded before `skills_answered` existed, which cannot tell."""
    return (meta.get("client") == "codex" and meta.get("variant") == "trigger" and meta.get("exit") == 0
            and bool(meta.get("triggered")) and isinstance(meta.get("skills_answered"), list)
            and (meta.get("skill_name") or name) not in meta["skills_answered"])


def grade(args, skill_dir):
    triggers = load_triggers(skill_dir, required=False)
    skill_md = skill_dir / "SKILL.md"
    own_name = (frontmatter_name(skill_dir) if skill_md.is_file() else None) or skill_dir.name
    has_evals = (skill_dir / "evals" / "evals.json").exists()
    _, evals, items = load(skill_dir) if has_evals or not triggers else (None, [], {})
    out = pathlib.Path(args.out).resolve()
    if not out.is_dir():
        fail(f"{out} is not a folder")
    rows, runs, cells, skipped = [], {}, {}, dict(ungraded=0, stale=0)
    now, aged = current_digests(skill_dir), {}  # aged: run -> attempts that ran another content of the skill
    unfollowed = {}  # (case, run) -> attempts where Codex opened the skill and did not follow it
    for run_dir in sorted(p for p in out.iterdir() if p.is_dir()):
        for case_name, att, meta, pairs in graded_attempts(run_dir, evals, items, triggers, skipped):
            variant = meta.get("variant") or ("skill" if run_dir.name.endswith("-skill") else "baseline")
            source = meta.get("skill_source") or (ON_DISK if variant == "skill" else None)
            r = runs.setdefault(run_dir.name, dict(gated=variant != "baseline" and source == ON_DISK, skill=set(),
                                                   attempts=0, right=0, unparsed=0, invoked=0, markers={},
                                                   launch=set(), costs=[], walls=[], codex_trigger=False, loads=0,
                                                   unfollowed=0))
            is_trigger = any(marker == "TRIGGER" for marker, *_ in pairs)
            onf = is_trigger and opened_not_followed(meta, own_name)
            if is_trigger and meta.get("client") == "codex":
                r["codex_trigger"] = True
                r["loads"] += bool(meta.get("triggered")) and meta.get("exit") == 0
                r["unfollowed"] += onf
                unfollowed[(case_name, run_dir.name)] = unfollowed.get((case_name, run_dir.name), 0) + onf
            if source:
                r["skill"].add(f"{source} {meta.get('skill_digest') or ''}".strip())
            r["launch"].add(launched_with(meta))
            if source == ON_DISK and now and meta.get("skill_digest") not in (None, now[is_trigger]):
                aged[run_dir.name] = aged.get(run_dir.name, 0) + 1
            r["attempts"] += 1
            r["right"] += all(ok for *_, ok in pairs)
            r["unparsed"] += any(got is None for _, _, got, _ in pairs)
            r["invoked"] += bool(meta.get("skill_invoked"))
            if isinstance(meta.get("cost_usd"), (int, float)):
                r["costs"].append(meta["cost_usd"])
            if isinstance(meta.get("wall_s"), (int, float)):
                r["walls"].append(meta["wall_s"])
            cell = cells.setdefault((case_name, run_dir.name), [0, 0])
            cell[0] += all(ok for *_, ok in pairs)
            cell[1] += 1
            for marker, want, got, ok in pairs:
                m = r["markers"].setdefault(marker, [0, 0])
                m[0] += ok
                m[1] += 1
                rows.append(dict(run=run_dir.name, case=case_name, attempt=int(att.name), marker=marker,
                                 expected=want, got=got,
                                 status="unparsed" if got is None else ("ok" if ok else "FAIL"),
                                 gated=r["gated"], invoked=meta.get("skill_invoked"), exit=meta.get("exit"),
                                 wall_s=meta.get("wall_s"), cost_usd=meta.get("cost_usd"),
                                 loaded=meta.get("skills_loaded"), opened_not_followed=onf))
    summary = {name: dict(gated=r["gated"], skill=sorted(r["skill"]), launch=sorted(r["launch"]),
                          attempts=r["attempts"], right=r["right"], unparsed=r["unparsed"], skill_invoked=r["invoked"],
                          markers={m: {"right": a, "of": b} for m, (a, b) in r["markers"].items()},
                          mean_cost_usd=round(statistics.mean(r["costs"]), 4) if r["costs"] else None,
                          median_wall_s=statistics.median(r["walls"]) if r["walls"] else None)
               for name, r in runs.items()}
    for name, r in runs.items():
        if r["codex_trigger"]:
            summary[name]["opened_not_followed"] = r["unfollowed"]
    # A trigger case passes by its share of right attempts: at least half when the query should trigger,
    # more than half when it should not.
    trigger_cases = []
    for case in triggers:
        for run_name in summary:
            if (case["name"], run_name) in cells:
                right, of = cells[(case["name"], run_name)]
                passed = right * 2 >= of if case["should_trigger"] else right * 2 > of
                trigger_cases.append(dict(run=run_name, case=case["name"], query=case["query"],
                                          should_trigger=case["should_trigger"], right=right, attempts=of,
                                          passed=passed, gated=summary[run_name]["gated"]))
                if (case["name"], run_name) in unfollowed:
                    trigger_cases[-1]["opened_not_followed"] = unfollowed[(case["name"], run_name)]
    (out / "results.json").write_text(json.dumps({"runs": summary, "rows": rows, "trigger_cases": trigger_cases},
                                                 indent=2) + "\n")

    markers = list(dict.fromkeys(m for r in runs.values() for m in r["markers"]))
    print("| run | skill | attempts | all markers right | " + " | ".join(f"{m} right" for m in markers)
          + " | unparsed | skill invoked | mean cost | median time |")
    print("|---" * (8 + len(markers)) + "|")
    for name, s in summary.items():
        per = [f"{s['markers'][m]['right']}/{s['markers'][m]['of']}" if m in s["markers"] else "-" for m in markers]
        cost = "not reported" if s["mean_cost_usd"] is None else f"${s['mean_cost_usd']:.3f}"
        if s["mean_cost_usd"] is not None and len(runs[name]["costs"]) < s["attempts"]:
            cost += f" (of {len(runs[name]['costs'])} attempts)"
        wall = "-" if s["median_wall_s"] is None else f"{s['median_wall_s']:.1f} s"
        print(f"| {name} | {'; '.join(s['skill']) or '-'} | {s['attempts']} | {s['right']}/{s['attempts']} | "
              + "".join(f"{p} | " for p in per)
              + f"{s['unparsed']} | {s['skill_invoked']}/{s['attempts']} | {cost} | {wall} |")

    print("\nLaunched with:\n")
    for name, s in summary.items():
        print(f"- {name}: {'; '.join(s['launch'])}")

    if cells:
        names = list(summary)
        print("\nRight attempts per case:\n\n| case | expected | " + " | ".join(names) + " |")
        print("|---" * (2 + len(names)) + "|")
        for ev in evals:
            if not any((ev["name"], n) in cells for n in names):
                continue
            expected = [f"{m}: {v}" for m, v in (ev.get("expected_markers") or {}).items()]
            want = ", ".join(expected + (["CHECK: 0"] if ev.get("check") else []))
            got = ["{}/{}".format(*cells[(ev["name"], n)]) if (ev["name"], n) in cells else "-" for n in names]
            print(f"| {ev['name']} | {want} | " + " | ".join(got) + " |")
        for case in triggers:
            if not any((case["name"], n) in cells for n in names):
                continue
            query = re.sub(r"\s+", " ", case["query"]).replace("|", "/")
            want = f"TRIGGER: {'yes' if case['should_trigger'] else 'no'}, \"{query[:70]}{'...' if len(query) > 70 else ''}\""
            got = ["{}/{}".format(*cells[(case["name"], n)]) if (case["name"], n) in cells else "-" for n in names]
            got = [g + (f", opened and not followed in {unfollowed[(case['name'], n)]}"
                        if unfollowed.get((case["name"], n)) else "") for g, n in zip(got, names)]
            print(f"| {case['name']} | {want} | " + " | ".join(got) + " |")

    misses = [r for r in rows if r["status"] != "ok"]
    if misses:
        print("\nMisses:\n\n| run | case | attempt | marker | expected | got |\n|---|---|---|---|---|---|")
        for r in misses:
            got = "(no line)" if r["got"] is None else r["got"]
            if r["got"] == "no" and r["loaded"]:
                got += f", loaded {', '.join(r['loaded'])}"
            if r["got"] == "yes" and r["opened_not_followed"]:
                got += ", opened and not followed"
            print(f"| {r['run']} | {r['case']} | {r['attempt']} | {r['marker']} | {r['expected']} | {got} |")

    for name, s in summary.items():
        if len(s["skill"]) > 1:
            print(f"\nWARN: {name} mixes attempts of different skill contents: {'; '.join(s['skill'])}")
        if name in aged:
            print(f"\nWARN: {name}: {aged[name]} of {s['attempts']} attempt(s) ran another content of the skill than "
                  "the one on disk now; run them again before trusting the grade")
        if len(s["launch"]) > 1:
            print(f"\nWARN: {name} mixes attempts of different clients, models or efforts: {'; '.join(s['launch'])}")
    for name, r in runs.items():
        if r["unfollowed"]:
            print(f"\nNOTE: {name}: in {r['unfollowed']} of the {r['loads']} attempt(s) that count as a load, "
                  "Codex opened the skill's SKILL.md and the answer does not carry the stand-in's line. Read "
                  "the log of such an attempt before taking it for a use of the skill")
    if skipped["ungraded"]:
        print(f"\nNOTE: {skipped['ungraded']} attempt(s) of evals without expected_markers or check were not graded")
    if skipped["stale"]:
        print(f"\nNOTE: {skipped['stale']} trigger attempt(s) were left out: their query is no longer in triggers.json")
    failed = list(dict.fromkeys(f"{r['run']} {r['case']} #{r['attempt']}" for r in misses
                                if r["gated"] and r["marker"] != "TRIGGER"))
    failed += [f"{c['run']} {c['case']} right in {c['right']} of {c['attempts']}"
               for c in trigger_cases if c["gated"] and not c["passed"]]
    if not any(s["gated"] for s in summary.values()):
        failed.append("no graded attempt of the skill as it is on disk "
                      "(--variant skill or trigger without --ref or --skill-from)")
    if failed:
        print("\nFAIL: " + "; ".join(failed))
    return 1 if failed else 0


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run")
    r.add_argument("skill_dir")
    r.add_argument("--client", choices=["claude", "codex"], required=True)
    r.add_argument("--variant", choices=["baseline", "skill", "trigger"], required=True)
    r.add_argument("--out", required=True)
    r.add_argument("--cases", help="comma-separated two-character name prefixes, e.g. 01,02")
    r.add_argument("--repeat", type=int, default=1, help="attempts per case (default 1)")
    r.add_argument("--append", action="store_true", help="keep earlier attempts of a case and add to them")
    r.add_argument("--ref", help="run the skill as it is at this Git ref instead of the copy on disk")
    r.add_argument("--skill-from", help="run the skill in this folder instead; needs --label")
    r.add_argument("--label", help="suffix of the run name: <client>-<variant>@<label>")
    r.add_argument("--with", dest="with_dirs", action="append", metavar="DIR",
                   help="trigger variant: a skill folder or a catalog folder to install next to the skill")
    r.add_argument("--codex-descriptions", action="store_true",
                   help="codex: list skills to the model with their descriptions, not by name alone")
    r.add_argument("--model")
    r.add_argument("--effort", help="reasoning effort; with codex it needs --model. Checked against the client")
    r.add_argument("--dry-run", action="store_true",
                   help="check the client and print the launch and the commands; call no model, write nothing")
    r.add_argument("--write", action="store_true", help="let the agent write files in its work directory")
    r.add_argument("--allow-sleep", action="store_true",
                   help="macOS: do not hold off idle sleep while the run lasts")
    r.add_argument("--timeout", type=int, metavar="SECONDS",
                   help=f"end an attempt without an answer after this long; default {EVAL_TIMEOUT}, "
                        f"and {TRIGGER_TIMEOUT} for --variant trigger")
    g = sub.add_parser("grade")
    g.add_argument("skill_dir")
    g.add_argument("--out", required=True)
    args = ap.parse_args()
    skill_dir = pathlib.Path(args.skill_dir).resolve()
    if args.cmd == "grade":
        sys.exit(grade(args, skill_dir))
    if args.repeat < 1:
        fail("--repeat must be 1 or more")
    if args.timeout is None:
        args.timeout = TRIGGER_TIMEOUT if args.variant == "trigger" else EVAL_TIMEOUT
    if args.timeout < 1:
        fail("--timeout must be 1 or more")
    if (args.ref or args.skill_from) and args.variant == "baseline":
        fail("--ref and --skill-from go with --variant skill or trigger")
    if args.with_dirs and args.variant != "trigger":
        fail("--with goes with --variant trigger")
    if args.write and args.variant == "trigger":
        fail("--write does not go with --variant trigger: a trigger attempt writes nothing")
    if args.ref and args.skill_from:
        fail("give --ref or --skill-from, not both")
    if args.codex_descriptions and args.client != "codex":
        fail("--codex-descriptions goes with --client codex")
    if args.codex_descriptions and args.variant == "baseline":
        fail("--codex-descriptions goes with --variant skill or trigger: a baseline run installs no skill")
    if args.skill_from and not args.label:
        fail("--skill-from needs --label, which names the run")
    keeper = None if args.allow_sleep or args.dry_run else stay_awake()
    if keeper:
        print("run_evals: holding off idle sleep while this run lasts (caffeinate -i); --allow-sleep leaves it alone",
              file=sys.stderr, flush=True)
    try:
        code = run(args, skill_dir)
    finally:
        if keeper:
            keeper.terminate()
    sys.exit(code)


if __name__ == "__main__":
    main()
