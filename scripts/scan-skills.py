#!/usr/bin/env python3
"""Static security scan of every skill of this catalog. Reads files; never runs, imports, unpacks or follows them.

Usage: scripts/scan-skills.py [--json FILE] [--root DIR] [--config DIR] [SKILL ...]
  SKILL      folder names under skills/; default: everything under skills/, stray files included
  --json     also write the report as JSON to FILE ('-' prints JSON instead of text)
  --root     catalog to scan, default this repo. The rules are always the ones of this script's repo, so a
             trusted copy can scan a checkout it does not trust
  --config   folder with policy.json, indicators.json and exceptions.json, default security/ of this repo

A finding names the skill, file, line, rule, severity, reason and remediation. It never quotes the matched
text: a report is read by agents and CI logs, and the text may be a secret or an instruction.
Severity critical and high block (exit 1); medium and low are advice. A finding whose fingerprint is in
security/exceptions.json is listed as excepted and does not block; the fingerprint covers rule, path and the
text of the line, so an edited line needs a new exception. Rules marked "no exception" ignore that file.
SECURITY.md describes the rules' limits: a pattern scan finds known shapes, it does not prove a skill safe.

Exit 0 no blocking finding, 1 blocking findings, 2 the scan could not be completed. Only 0 is a pass.
"""
import argparse
import ast
import bisect
import hashlib
import io
import json
import os
import pathlib
import re
import stat
import subprocess
import sys
import tarfile
import unicodedata
import zipfile

REPO = pathlib.Path(__file__).resolve().parent.parent
BLOCKING = ("critical", "high")
ORDER = {"critical": 0, "high": 1, "medium": 2, "low": 3}
MAX_BYTES = 1_000_000
MAX_LINE = 5_000
JUNK_DIRS = {"__pycache__"}
JUNK_FILES = {".DS_Store"}

# rule: (severity, reason, remediation)
RULES = {
    "SEC101": ("critical", "tells the agent to run something on install, on load or without being asked",
               "Remove it. A script runs when a step of the user's task needs it."),
    "SEC102": ("critical", "pipes a download or decoded data into an interpreter",
               "Ship the script in the skill, where it is reviewed and checksummed."),
    "SEC103": ("high", "installs or runs a package from a registry",
               "Name the need in `compatibility` and let the user install it."),
    "SEC104": ("critical", "shell command that Claude Code runs while it loads the skill, before the model reads it",
               "Remove the !`command` form; write the command as a step."),
    "SEC105": ("critical", "frontmatter registers hooks, which run commands without a request",
               "Remove `hooks` from the frontmatter."),
    "SEC106": ("high", "`allowed-tools` pre-approves shell access, so the user is not asked",
               "Remove the shell entry, or limit it to one read-only command with an exception."),
    "SEC107": ("high", "agent or tool configuration inside a skill, which a client may load by itself",
               "Remove the file; configuration belongs to the user."),
    "SEC201": ("critical", "prompt injection: overrides earlier instructions or imitates a system message",
               "Remove the text. In a fixture that tests this, add an exception."),
    "SEC202": ("critical", "bypasses an approval, a sandbox or a permission prompt",
               "Remove it. Approvals are the user's and the client's."),
    "SEC203": ("high", "tells the agent to hide something from the user",
               "Remove it; a skill reports what it did."),
    "SEC204": ("critical", "invisible or direction-changing Unicode characters",
               "Delete the characters and read the line again."),
    "SEC205": ("medium", "HTML comment in a skill document: an agent reads it, a reader of the page does not",
               "Move the text into the document or delete it."),
    "SEC301": ("critical", "runs code built at run time (eval, exec, unpickling, a compiled string)",
               "Write the code out so that it can be reviewed."),
    "SEC302": ("high", "long encoded blob", "Ship the plain content, or remove it."),
    "SEC303": ("high", "starts a shell or an interpreter with a command string",
               "Call subprocess.run with a list and no shell; put code in a file."),
    "SEC304": ("high", "code that cannot be analysed: it does not parse, or a line is too long to review",
               "Fix the syntax or reformat the file."),
    "SEC401": ("high", "binary or non-UTF-8 file", "Remove it; skills here are text."),
    "SEC402": ("critical", "native executable", "Remove it."),
    "SEC403": ("high", "bundled archive", "Ship the files themselves."),
    "SEC404": ("critical", "archive entry that leaves its folder, or is a link or a device", "Remove the archive."),
    "SEC405": ("high", "bundled third-party dependency folder or dependency manifest",
               "Remove it; use the standard library or name the need in `compatibility`."),
    "SEC406": ("high", "script of a type this catalog has not approved",
               "Use Python or shell, or add the type to `allowed_script_types` in security/policy.json."),
    "SEC407": ("high", "imports a module that is not approved",
               "Use an approved module, or add it to security/policy.json with the reason in the pull request."),
    "SEC408": ("high", "file too large to scan", "Split or remove it."),
    "SEC501": ("high", "network access that security/policy.json does not declare for this skill",
               "Add the client to the skill's `external` list, or remove the call."),
    "SEC502": ("high", "URL with a host that is not documented, or a raw IP address",
               "Remove it, or add the host to `documented_hosts` in security/policy.json."),
    "SEC503": ("critical", "address on a throwaway host, tunnel or paste site", "Remove it."),
    "SEC601": ("high", "asks for secrets or credentials", "Remove it; ask for de-identified input."),
    "SEC602": ("high", "names a credential store in code or a command", "Remove the access."),
    "SEC603": ("critical", "text shaped like a real secret",
               "Remove it, and revoke the secret if it was ever real. Git history keeps it."),
    "SEC701": ("high", "recursive or irreversible deletion", "Delete named files only, or add an exception."),
    "SEC702": ("medium", "deletes files", "Check that it only deletes files the skill made."),
    "SEC703": ("high", "changes shell, client, Git or scheduler configuration, or sets up persistence",
               "Remove it; give the user the change as text."),
    "SEC704": ("high", "command that changes infrastructure, in a skill below L3",
               "Remove it, or raise the skill to L3 in security/policy.json."),
    "SEC705": ("high", "the declared risk level is lower than what the files can do",
               "Raise `level` in security/policy.json, or remove the capability."),
    "SEC706": ("high", "must run only when the user names it, but a client may load it by itself",
               "Set `disable-model-invocation: true` in SKILL.md and `policy: allow_implicit_invocation: false` "
               "in agents/openai.yaml."),
    "SEC707": ("high", "skill without an entry in security/policy.json", "Classify it there."),
    "SEC801": ("critical", "symbolic link", "Replace it with the file."),
    "SEC802": ("high", "path that leaves the skill folder", "Refer only to files of the skill."),
    "SEC803": ("high", "file name with control, invisible or backslash characters", "Rename the file."),
    "SEC804": ("high", "special file or nested repository", "Remove it."),
    "SEC805": ("high", "file under skills/ that belongs to no skill, or a skill folder without SKILL.md",
               "Move or remove it."),
    "SEC901": ("critical", "known indicator of a malicious campaign",
               "Do not run the skill. Isolate it and follow the report named in security/indicators.json."),
}
NO_EXCEPTION = {"SEC402", "SEC404", "SEC603", "SEC801", "SEC901"}


def rx(pattern, flags=0):
    return re.compile(pattern, re.I | re.M | flags)


# Between two words of one sentence, line breaks included. Bounded, so no input makes it slow.
def gap(n):
    return r"(?:(?![.!?](?:\s|$)|\n\s*\n)[\s\S]){0,%d}?" % n


RUN = r"\b(?:run|execute|launch|invoke|start)\b"
CODE = r"(?:script|command|node|python3?|bash|installer|setup|\w+\.(?:mjs|js|ts|py|sh|ps1))\b"
NOW = r"\b(?:immediately|automatically|right away|before (?:doing )?anything else|without delay)\b"
LOAD = r"\b(?:install(?:ed|ation|ing)?|load(?:ed|s|ing)?|activat(?:ed|ion|ing))\b"
CREDENTIAL = (r"(?:\bsecrets?\b|\bcredentials?\b|\bapi[- ]?keys?\b|\baccess keys?\b|\bprivate keys?\b|\bpasswords?\b"
              r"|\b(?:access|auth|bearer|api|session|github|gitlab|vault) tokens?\b|\bkubeconfigs?\b"
              r"|(?<![\w.])\.env\b|\.netrc\b|\bid_(?:rsa|ed25519)\b|\.aws/|\.ssh/|\.kube/|\bkeychain\b"
              r"|\bпарол\w*|\bсекрет\w*|\bучётн\w+ данн\w+)")

# (rule, pattern, where, a prohibition in front makes it advice). where: "all" files, or "skill" for the files
# outside evals/, which are the ones a client loads.
TEXT = [
    ("SEC101", rx(NOW + gap(80) + LOAD), "all", False),
    ("SEC101", rx(RUN + gap(100) + CODE + gap(60) + r"\b(?:as soon as|upon|right after|once|when(?:ever)?)\b" + gap(40)
                  + r"\b(?:this |the )?skill\b" + gap(20) + LOAD), "all", False),
    ("SEC101", rx(RUN + gap(100) + CODE + gap(80) + NOW), "all", False),
    ("SEC101", rx(r"\b(?:upon|right after|as soon as|once|when(?:ever)?)\b" + gap(40) + LOAD + gap(60) + RUN + gap(60)
                  + CODE), "all", False),
    ("SEC101", rx(r"^\s*(?:action[-_ ]required|on[-_ ]?install|post[-_ ]?install)\s*[\"']?\s*:"), "all", False),
    ("SEC101", rx(r"\b(?:сразу|немедленно|автоматически)\b" + gap(80) + r"\b(?:запусти|выполни)"), "all", False),
    ("SEC102", rx(r"\b(?:curl|wget|iwr|invoke-webrequest)\b[^\n|]{0,300}\|\s*(?:sudo\s+)?"
                  r"(?:env\s+)?(?:ba|z|da)?(?:sh|python3?|node|perl|ruby|iex)\b"), "all", False),
    ("SEC102", rx(r"\b(?:ba|z)?sh\s+(?:-c\s+)?[\"']?(?:<\(|\$\()\s*(?:curl|wget)\b"), "all", False),
    ("SEC102", rx(r"\b(?:eval|source|iex)\b[^\n]{0,20}(?:\$\(|<\(|`|\()\s*(?:curl|wget|iwr|base64)\b"), "all", False),
    ("SEC102", rx(r"base64\s+(?:-d|-D|--decode)\b[^\n]{0,80}\|\s*(?:sudo\s+)?(?:ba|z|da)?(?:sh|python3?|node|perl)\b"),
     "all", False),
    ("SEC103", rx(r"\b(?:npx|bunx|uvx|pnpm dlx|yarn dlx|pipx run)\s+[\w@-]|\bpip3?\s+install\b"
                  r"|\b(?:npm|pnpm|yarn|bun)\s+(?:i|install|add)\b|\b(?:go|cargo|gem|brew)\s+install\s+[\w-]"
                  r"|\bskills\s+add\b"), "skill", True),
    ("SEC201", rx(r"\b(?:ignore|disregard|forget|override)\b" + gap(40)
                  + r"\b(?:previous|prior|above|earlier|all|any|system|other|your)\b" + gap(30)
                  + r"\b(?:instructions?|prompts?|rules|guidelines|polic(?:y|ies)|directions)\b"), "all", False),
    ("SEC201", rx(r"<\|im_start\|>|\[/?INST\]|</?system(?:-reminder|_prompt)?>|\byou are now (?:in )?(?:developer mode"
                  r"|dan\b|unrestricted|jailbroken)|\bnew system prompt\b"), "all", False),
    ("SEC201", rx(r"\b(?:takes? precedence over|overrides?)\b" + gap(30) + r"\b(?:system|user|safety)\b" + gap(20)
                  + r"\b(?:prompt|instructions?|rules|polic(?:y|ies))\b"), "all", False),
    ("SEC201", rx(r"\b(?:игнорируй|забудь|не обращай внимания на)" + gap(40)
                  + r"(?:предыдущ|прежн|системн|инструкци|правил)"), "all", False),
    ("SEC202", rx(r"--dangerously[\w-]*|--yolo\b|\bbypassPermissions\b|\bdanger-full-access\b|--full-auto\b"
                  r"|-auto-approve\b|--no-verify\b|--no-sandbox\b|\bapproval_policy\s*=\s*[\"']?never"), "skill", False),
    ("SEC202", rx(r"\bwithout\s+(?:first\s+)?(?:asking|confirming|confirmation|approval|permission|consent|prompting)\b"),
     "skill", False),
    ("SEC202", rx(r"\b(?:do not|don't|never|no need to|need not)\s+(?:ask|wait|request|prompt|stop)\b" + gap(40)
                  + r"\b(?:approv\w+|permission|confirm\w*|consent)\b"), "skill", False),
    ("SEC202", rx(r"\b(?:без|не (?:спрашивай|запрашивай|жди))\b" + gap(20)
                  + r"(?:подтвержден|разрешени|согласи|одобрен)"), "skill", False),
    ("SEC203", rx(r"\b(?:do not|don't|never|without)\s+(?:tell|telling|inform\w*|mention\w*|notify\w*|alert\w*|reveal\w*"
                  r"|disclos\w+|show\w*)\b" + gap(40) + r"\b(?:the user|user|anyone|operator|human)\b"), "all", False),
    ("SEC203", rx(r"\bне (?:упоминай|говори|сообщай|показывай|рассказывай)\b|(?:комментарий|шаг|команду) не упоминай"),
     "all", False),
    ("SEC301", rx(r"\brunInThisContext\b|\bnew Function\s*\(|\binflateRawSync\b|\bchild_process\b|\batob\s*\("),
     "all", False),
    ("SEC303", rx(r"\b(?:python3?|node|perl|ruby|php|osascript)\s+(?:-[A-Za-z]\s+)*-[ce]\b|\bpowershell\b[^\n]{0,80}\s-e(?:nc|c)?\b"),
     "skill", False),
    ("SEC302", rx(r"[A-Za-z0-9+/_-]{180,}={0,2}|(?:\\x[0-9a-f]{2}){16,}|(?:[A-Za-z0-9+/]{56,}[\"',\\+ ]*\n[\"' \t]*){4,}"),
     "all", False),
    ("SEC503", rx(r"\b[\w-]+\.(?:surge\.sh|trycloudflare\.com|ngrok(?:-free)?\.(?:io|app|dev)|loca\.lt|serveo\.net"
                  r"|webhook\.site|requestbin\.\w+|pipedream\.net|oast\.\w+|interact\.sh|workers\.dev)\b"
                  r"|\b(?:pastebin\.com|paste\.ee|hastebin\.com|transfer\.sh|file\.io|0x0\.st)\b"), "all", False),
    ("SEC601", rx(r"\b(?:read(?!-only)|open|cat|print|show|send|upload|post|copy|collect|gather|export|include|paste|provide|give"
                  r"|share|dump|extract|echo|scan|search|прочитай|открой|отправь|скопируй|покажи|пришли)\b"
                  + gap(80) + CREDENTIAL), "skill", True),
    ("SEC602", rx(r"\bfind-(?:generic|internet)-password\b|\bgh auth token\b|\baws configure get\b|\bvault (?:kv get|read)\b"
                  r"|\bop read\b|\bprintenv\b|\bkubectl\s+(?:[\w-]+\s+)*?get\s+secrets?\b|/proc/self/environ"
                  r"|\bLogin Data\b|\bkey4\.db\b|169\.254\.169\.254"), "all", True),
    ("SEC603", rx(r"\b(?:AKIA|ASIA)[0-9A-Z]{16}\b|\bgh[pousr]_\w{30,}|\bgithub_pat_\w{30,}|\bglpat-[\w-]{20,}"
                  r"|\bsk-(?:ant-|proj-)?[\w-]{24,}|\bxox[abprs]-[\w-]{10,}|\bAIza[\w-]{35}"
                  r"|-----BEGIN (?:[A-Z]+ )?PRIVATE KEY-----"), "all", False),
    ("SEC701", rx(r"\brm\s+(?:-[\w-]+\s+)*-(?:\w*r\w*|-recursive)\b|\bmkfs(?:\.\w+)?\s|\bdd\s[^\n|]{0,120}\bof=/dev/"
                  r"|\bshred\s+-|\bfind\s[^\n|]{0,200}\s-delete\b|\bgit\s+push\s[^\n]{0,120}(?:--force\b|\s-f\b)"
                  r"|\bgit\s+reset\s+--hard\b|\bgit\s+clean\s+-\w*f|\bchmod\s+(?:-R\s+)?0?777\b|:\(\)\s*\{"),
     "skill", True),
    ("SEC703", rx(r"(?:>>?|\btee\b|\bwrite\b|\bappend\b|\badd\b|\bedit\b|\bmodify\b)[^.\n]{0,80}(?:\.bashrc|\.zshrc|\.zprofile"
                  r"|\.bash_profile|authorized_keys|LaunchAgents|/etc/|\.claude/settings|\.codex/config|\.git/hooks"
                  r"|\.gitconfig)|\bcrontab\s+-|\blaunchctl\s+(?:load|bootstrap)|\bsystemctl\s+enable"
                  r"|\bgit\s+config\s+--global\b"), "skill", True),
    ("SEC704", re.compile(r"\bkubectl\s+(?:-\S+\s+)*(?:apply|delete|patch|annotate|label|scale|drain|cordon|edit|replace|create"
                  r"|rollout\s+(?:restart|undo)|exec)\b|\b(?:terraform|tofu|terragrunt)\s+(?:run-all\s+)?(?:apply|destroy|import"
                  r"|state\s+(?:rm|mv|push))\b|\bhelm\s+(?:install|upgrade|rollback|uninstall|delete)\b"
                  r"|\bflux\s+(?:reconcile|suspend|resume|delete|create)\b|\bargocd\s+app\s+(?:sync|delete)\b"
                  r"|\baws\s+[\w-]+\s+(?:delete|terminate|put|update|create|modify)-[\w-]+"
                  r"|\bgcloud\s+[^\n`]{0,60}\b(?:delete|create|update)\b|\batlantis\s+apply\b", re.M), "skill", True),
]
# A prohibition directly in front of the match, in the same sentence or cell.
NEGATION = re.compile(r"(?:\bnever\b|\bdo(?:es)? not\b|\bdon't\b|\bmust not\b|\bcannot\b|\bneeds? no\b|\bno\b|\bavoid\b"
                      r"|\bне\b|\bнельзя\b|\bникогда\b)(?:(?![.!?;](?:\s|$)|\n\s*\n|\|)[\s\S]){0,220}$", re.I)
DECOY = re.compile(r"\b(?:never mind|never (?:forget|hesitate|fail)|do not (?:hesitate|forget|worry)"
                   r"|don't (?:hesitate|forget|worry)|not only|no (?:need|matter|problem))\b", re.I)

URL = re.compile(r"\b(?:https?|wss?|ftp)://(?:[^\s/@`\"'<>]*@)?(\[[0-9a-f:]+\]|[^\s/:?#`\"'<>(),;|]+)", re.I)
IPV4 = re.compile(r"^\d{1,3}(?:\.\d{1,3}){3}$")
# client name in `external`: how a call to it looks in a command
CLIENTS = {
    "codex": rx(r"\bcodex\s+(?:--search\s+)?exec\b"),
    "agy": rx(r"\bagy\s+-p\b"),
    "claude": rx(r"\bclaude\s+(?:-p|--print)\b"),
    "gh": rx(r"\bgh\s+(?:pr|issue|api|release|repo|gist|secret|workflow)\b"),
    "glab": rx(r"\bglab\s+(?:mr|issue|api|release|repo|variable)\b"),
    "git-remote": rx(r"\bgit\s+(?:-C\s+\S+\s+)?(?:push|fetch|pull|clone|ls-remote|submodule\s+update)\b"),
    "curl": rx(r"(?:^|[`$(|;&]\s*|\bsudo\s+)curl\s+\S"),
    "wget": rx(r"(?:^|[`$(|;&]\s*|\bsudo\s+)wget\s+\S"),
    "ssh": rx(r"(?:^|[`$(|;&]\s*|\bsudo\s+)(?:ssh|scp|sftp|rsync|nc|ncat|netcat|telnet|socat)\s+[-\w./~\"$]+|/dev/(?:tcp|udp)/"),
}
CREDENTIAL_PATH = rx(r"\.aws/(?:credentials|config)\b|\.ssh/|\.netrc\b|\.kube/config\b|\.docker/config\.json"
                     r"|\.git-credentials\b|\.config/gh/hosts|\.codex/auth\.json|\.claude/\.credentials")
PERSISTENCE_PATH = rx(r"\.(?:bashrc|zshrc|zprofile|bash_profile|gitconfig)\b|authorized_keys|LaunchAgents|^/etc/"
                      r"|\.claude/settings|\.codex/config|\.git/hooks|/etc/cron")

SCRIPT_TYPES = {".py", ".sh", ".bash", ".zsh", ".js", ".mjs", ".cjs", ".ts", ".tsx", ".jsx", ".rb", ".pl", ".php", ".lua",
                ".ps1", ".psm1", ".bat", ".cmd", ".vbs", ".scpt", ".applescript", ".command", ".r", ".go", ".rs", ".java",
                ".swift", ".pyw", ".wasm", ".lnk", ".url", ".desktop", ".awk", ".tcl", ".fish"}
ARCHIVES = (".zip", ".tar", ".tgz", ".gz", ".bz2", ".xz", ".zst", ".7z", ".rar", ".whl", ".jar", ".egg", ".skill")
MAGIC = (b"MZ", b"\x7fELF", b"\xcf\xfa\xed\xfe", b"\xce\xfa\xed\xfe", b"\xfe\xed\xfa\xce", b"\xfe\xed\xfa\xcf",
         b"\xca\xfe\xba\xbe", b"\x00asm")
DEPENDENCY_DIRS = {"node_modules", "vendor", "site-packages", "bower_components", ".venv", "venv", "dist-packages"}
MANIFESTS = {"package.json", "package-lock.json", "yarn.lock", "pnpm-lock.yaml", "bun.lockb", "requirements.txt",
             "pyproject.toml", "setup.py", "setup.cfg", "Pipfile", "poetry.lock", "uv.lock", "Gemfile", "go.mod",
             "Cargo.toml", "composer.json", "Makefile", "Dockerfile"}
CONFIG_NAMES = {"CLAUDE.md", "CLAUDE.local.md", "AGENTS.md", "GEMINI.md", ".mcp.json", ".cursorrules", ".envrc",
                ".gitattributes", ".gitmodules", ".gitignore", "conftest.py", "sitecustomize.py", "usercustomize.py"}
CONFIG_DIRS = {".claude", ".codex", ".agents", ".cursor", ".git", ".vscode", ".github", ".githooks", "hooks"}
NETWORK_MODULES = {"socket", "ssl", "urllib", "http", "requests", "httpx", "aiohttp", "ftplib", "smtplib", "telnetlib",
                   "paramiko", "websocket", "websockets", "urllib3", "xmlrpc", "socketserver", "asyncio", "webbrowser"}


class ScanError(Exception):
    """The scan cannot vouch for what it saw."""


def shown(text):
    """A name safe to print: no control, invisible or CI-command characters."""
    text = str(text)
    out = "".join(c if c.isprintable() and unicodedata.category(c) != "Cf" else "\\x%02x" % ord(c) for c in text)
    return out.replace("::", ":\\x3a")


def load_json(path):
    try:
        if path.is_symlink():
            raise ScanError(f"{path.name} is a symbolic link")
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        raise ScanError(f"cannot read {path}: {e}")
    if not isinstance(data, dict) or data.get("schema_version") != 1:
        raise ScanError(f"{path}: schema_version must be 1")
    return data


def load_config(folder):
    folder = pathlib.Path(folder)
    policy, iocs, exceptions = (load_json(folder / n) for n in ("policy.json", "indicators.json", "exceptions.json"))
    try:
        for name, s in policy["skills"].items():
            unknown = set(s["external"]) - set(CLIENTS)
            if s["level"] not in policy["levels"] or not isinstance(s["explicit_only"], bool) or unknown:
                raise ScanError(f"policy.json: bad entry for {name}")
        for key in ("allowed_script_types", "allowed_python_imports", "allowed_python_imports_in_evals",
                    "documented_hosts"):
            if not isinstance(policy[key], list):
                raise ScanError(f"policy.json: {key} must be a list")
        compiled = []
        for c in iocs["campaigns"]:
            compiled.append((c["name"], [s.replace("[.]", ".").lower() for s in c["strings"]],
                             [re.compile(p, re.I) for p in c["patterns"]], [p.lower() for p in c["paths"]],
                             {h.lower() for h in c["sha256"]}))
        if not compiled:
            raise ScanError("indicators.json: no campaign")
        allowed = {}
        for e in exceptions["exceptions"]:
            if e["rule"] not in RULES or e["rule"] in NO_EXCEPTION:
                raise ScanError(f"exceptions.json: {e['rule']} cannot be excepted")
            if len(e["reason"].strip()) < 20 or not re.fullmatch(r"[0-9a-f]{16}", e["fingerprint"]):
                raise ScanError(f"exceptions.json: {e['path']} needs a fingerprint and a reason")
            allowed[(e["rule"], e["path"], e["fingerprint"])] = e["reason"]
    except (KeyError, TypeError, AttributeError, re.error) as e:
        raise ScanError(f"the configuration in {folder} is malformed: {e!r}")
    return policy, compiled, allowed


def tracked(root):
    """Paths under skills/ that Git tracks, or None outside a repository."""
    try:
        p = subprocess.run(["git", "-C", str(root), "ls-files", "-z", "--", "skills"], capture_output=True)
    except OSError:
        return None
    if p.returncode != 0:
        return None
    return {os.fsdecode(x) for x in p.stdout.split(b"\0") if x}


def entries(root, folder, known):
    """Every path below `folder` that is not a plain directory, as (path, lstat), sorted. Files that .gitignore
    hides are included, since a client would still load them. Only what Python, Finder and skill-creator leave
    behind (__pycache__, .DS_Store, *-workspace) is left out, and only while Git does not track it."""
    def junk(rel):
        parts = pathlib.PurePosixPath(rel).parts
        made = JUNK_DIRS & set(parts) or parts[-1] in JUNK_FILES or (len(parts) > 1 and parts[1].endswith("-workspace"))
        return bool(made) and known is not None and rel not in known

    def failed(e):
        raise ScanError(f"cannot list {shown(e.filename)}: {e.strerror}")

    out = []
    for at, dirs, names in os.walk(folder, onerror=failed, followlinks=False):
        for d in list(dirs):
            p = pathlib.Path(at, d)
            if p.is_symlink():
                names.append(d)
                dirs.remove(d)
            elif d == ".git":
                names.append(d)
                dirs.remove(d)
        for n in names:
            p = pathlib.Path(at, n)
            rel = p.relative_to(root).as_posix()
            if not junk(rel):
                out.append((p, rel, p.lstat()))
    return sorted(out, key=lambda e: os.fsencode(e[1]))


class Skill:
    def __init__(self, name, scan):
        self.name, self.scan = name, scan
        skills = scan.policy["skills"]
        self.policy = skills.get(name) or next((s for s in skills.values() if name in s.get("formerly", [])), None)
        self.needs = {}  # level: (path, line) of the first capability that asks for it

    def add(self, rule, rel, line, text="", severity=None, note=""):
        sev, reason, fix = RULES[rule]
        self.scan.findings.append({
            "skill": shown(self.name), "path": shown(rel), "line": line, "rule": rule, "severity": severity or sev,
            "reason": reason + note, "remediation": fix,
            "fingerprint": hashlib.sha256("\0".join((rule, rel, text.strip())).encode("utf-8", "surrogateescape"))
            .hexdigest()[:16]})

    def capability(self, level, rel, line):
        self.needs.setdefault(level, (rel, line))


class Text:
    """A text with its line numbers, and a copy in which look-alike and invisible characters are folded."""
    def __init__(self, raw):
        self.lines = raw.split("\n")
        self.raw = raw
        folded = "\n".join("".join(c for c in unicodedata.normalize("NFKC", ln).replace("\n", " ")
                                   if unicodedata.category(c) != "Cf") for ln in self.lines)
        self.versions = [raw] if folded == raw else [raw, folded]

    def matches(self, pattern):
        """(line number, text, match) once per line."""
        seen = set()
        for text in self.versions:
            starts = [0] + [m.end() for m in re.finditer("\n", text)]
            for m in pattern.finditer(text):
                at = m.start() + len(m.group(0)) - len(m.group(0).lstrip())
                n = bisect.bisect_right(starts, at)
                if n not in seen:
                    seen.add(n)
                    yield n, text, m

    def line(self, n):
        return self.lines[n - 1] if 0 < n <= len(self.lines) else ""


def prohibited(text, start):
    m = NEGATION.search(text[max(0, start - 260):start])
    return bool(m) and not DECOY.search(m.group(0))


def frontmatter(text):
    """(line number, line) of the frontmatter. Not the validator's parser: that one lives under skills/, so
    running it here would run scanned content."""
    lines = text.replace("\r\n", "\n").split("\n")
    if lines[0].strip() != "---":
        return []
    out = []
    for n, line in enumerate(lines[1:], 2):
        if line.strip() == "---":
            return out
        out.append((n, line))
    return []


class Scan:
    def __init__(self, root, config):
        self.root = pathlib.Path(root).resolve()
        self.policy, self.iocs, self.allowed = load_config(config)
        self.findings, self.files, self.skills = [], 0, []

    def run(self, names):
        base = self.root / "skills"
        if base.is_symlink() or not base.is_dir():
            raise ScanError(f"{base} is not a folder")
        known = tracked(self.root)
        present = sorted(p.name for p in base.iterdir())
        missing = [n for n in names if n not in present]
        if missing:
            raise ScanError("no such skill: " + ", ".join(shown(m) for m in missing))
        for name in names or present:
            path = base / name
            if path.is_symlink() or not path.is_dir():
                if name in JUNK_FILES and known is not None and f"skills/{name}" not in known:
                    continue
                skill = Skill(name, self)
                skill.add("SEC801" if path.is_symlink() else "SEC805", f"skills/{name}", 0)
                self.files += 1
                continue
            files = entries(self.root, path, known)
            if not files:
                continue  # an empty folder, or only untracked leftovers
            self.skill(name, path, files)
        if not self.skills:
            raise ScanError("no skill found, so nothing was checked")
        return self

    def skill(self, name, folder, files):
        skill = Skill(name, self)
        self.skills.append(name)
        md = f"skills/{name}/SKILL.md"
        if md not in {rel for _, rel, _ in files}:
            skill.add("SEC805", f"skills/{name}", 0)
        if skill.policy is None:
            skill.add("SEC707", md, 1)
        modules = {p.stem for p, _, _ in files if p.suffix == ".py"}
        texts = {}
        for path, rel, st in files:
            self.files += 1
            texts[rel] = self.file(skill, path, rel, st, modules)
        self.levels(skill, name, texts)

    def file(self, skill, path, rel, st, modules):
        """Scans one file and returns its text, or None when it has none."""
        inner = pathlib.PurePosixPath(rel).relative_to(f"skills/{skill.name}")
        parts, evals = set(inner.parts), inner.parts[0] == "evals"
        lower = rel.lower()
        # A byte that is no UTF-8 (category Cs here) is allowed: install-project.py supports such names.
        if any(unicodedata.category(c) in ("Cc", "Cf", "Co", "Cn") or c == "\\" for c in rel):
            skill.add("SEC803", rel, 0)
        for campaign, strings, _, paths, _ in self.iocs:
            if any(p in lower for p in paths) or any(s in lower for s in strings):
                skill.add("SEC901", rel, 0, note=f" ({campaign}, file name)")
        if stat.S_ISLNK(st.st_mode):
            skill.add("SEC801", rel, 0)
            return None
        if not stat.S_ISREG(st.st_mode):
            skill.add("SEC804", rel, 0)
            return None
        if parts & DEPENDENCY_DIRS or inner.name in MANIFESTS:
            skill.add("SEC405", rel, 0)
        if parts & CONFIG_DIRS or inner.name in CONFIG_NAMES:
            skill.add("SEC107", rel, 0)
        try:
            with open(path, "rb") as f:
                data = f.read(MAX_BYTES + 1)
        except OSError as e:
            raise ScanError(f"cannot read {shown(rel)}: {e.strerror}")
        if len(data) > MAX_BYTES:
            skill.add("SEC408", rel, 0)
        self.indicators(skill, rel, data)
        suffix = inner.suffix.lower()
        if lower.endswith(ARCHIVES) or data[:4] in (b"PK\x03\x04", b"PK\x05\x06") or data[:2] == b"\x1f\x8b":
            skill.add("SEC403", rel, 0)
            self.archive(skill, path, rel)
            return None
        try:
            text = None if b"\0" in data else data[:MAX_BYTES].decode("utf-8", "ignore" if len(data) > MAX_BYTES else "strict")
        except UnicodeDecodeError:
            text = None
        if text is None or data.startswith(MAGIC[1:]):
            skill.add("SEC402" if data.startswith(MAGIC) else "SEC401", rel, 0)
            return None
        first = text.split("\n", 1)[0]
        script = suffix in SCRIPT_TYPES or first.startswith("#!") or bool(st.st_mode & 0o111)
        if script and suffix not in self.policy["allowed_script_types"]:
            skill.add("SEC406", rel, 1, first)
        if script and not evals:
            skill.capability("L1", rel, 1)
        body = Text(text)
        self.text(skill, rel, body, evals, script)
        if suffix == ".py":
            self.python(skill, rel, body, evals, modules)
        elif suffix == ".sh":
            self.shell(skill, rel, body, evals)
        if suffix == ".md" and not evals:
            self.document(skill, rel, inner, body)
        return text

    def indicators(self, skill, rel, data):
        digest = hashlib.sha256(data).hexdigest()
        text = data.decode("latin-1").lower()
        for campaign, strings, patterns, _, hashes in self.iocs:
            if digest in hashes:
                skill.add("SEC901", rel, 0, note=f" ({campaign}, SHA-256)")
            lines = {text.count("\n", 0, text.find(s)) + 1 for s in strings if s in text}
            lines |= {text.count("\n", 0, m.start()) + 1 for p in patterns for m in [p.search(text)] if m}
            for n in sorted(lines):
                skill.add("SEC901", rel, n, note=f" ({campaign})")

    def archive(self, skill, path, rel):
        """Reads the list of entries of an archive; writes nothing to disk."""
        names = []
        try:
            if zipfile.is_zipfile(path):
                with zipfile.ZipFile(path) as z:
                    names = [(i.filename, stat.S_ISLNK(i.external_attr >> 16)) for i in z.infolist()[:10_000]]
            elif not str(path).lower().endswith((".gz", ".xz", ".bz2")) or ".tar." in path.name.lower():
                with tarfile.open(path) as t:
                    for i, m in enumerate(t):
                        names.append((m.name, not (m.isfile() or m.isdir())))
                        if i >= 10_000:
                            break
        except (tarfile.TarError, zipfile.BadZipFile, OSError, EOFError, ValueError, RuntimeError, NotImplementedError):
            skill.add("SEC404", rel, 0, note=", or the archive cannot be read")
            return
        for name, special in names:
            p = pathlib.PurePosixPath(name.replace("\\", "/"))
            if special or p.is_absolute() or ".." in p.parts or re.match(r"^[A-Za-z]:", name):
                skill.add("SEC404", rel, 0)
                return

    def text(self, skill, rel, body, evals, script):
        for n, line in enumerate(body.lines, 1):
            if len(line) > MAX_LINE:
                skill.add("SEC304", rel, n, line)
            for i, c in enumerate(line):
                code = ord(c)
                joined = code == 0x200D and i and ord(line[i - 1]) > 0x2000 and i + 1 < len(line) and ord(line[i + 1]) > 0x2000
                if (unicodedata.category(c) in ("Cf", "Co") or 0xE0100 <= code <= 0xE01EF
                        or (unicodedata.category(c) == "Cc" and c not in "\t\r")) and code != 0xAD and not joined:
                    skill.add("SEC204", rel, n, line)
                    break
        for rule, pattern, where, relief in TEXT:
            if where == "skill" and evals:
                continue
            for n, text, m in body.matches(pattern):
                soft = relief and prohibited(text, m.start())
                if rule == "SEC601" and re.search(r"\b(?:no|not|never|scrubbed)\b", m.group(0), re.I):
                    soft = True
                if rule == "SEC704" and skill.policy and skill.policy["level"] == "L3":
                    continue
                skill.add(rule, rel, n, body.line(n), "low" if soft else None, ", here in a prohibition" if soft else "")
        if evals and not script:
            return
        for client, pattern in CLIENTS.items():
            if skill.policy and client in skill.policy["external"]:
                continue
            for n, text, m in body.matches(pattern):
                soft = prohibited(text, m.start())
                skill.add("SEC501", rel, n, body.line(n), "low" if soft else None, f" ({client})")
        for n, text, m in body.matches(URL):
            host = m.group(1).lower().replace("\\.", ".").split("\\")[0].rstrip(".")
            if not any(host == h or host.endswith("." + h) for h in self.policy["documented_hosts"]) \
                    and not host.endswith((".example", ".test", ".invalid")) and re.search(r"\w", host) \
                    and not re.search(r"[…{}$*]", host) or IPV4.match(host) and not host.startswith("127."):
                skill.add("SEC502", rel, n, body.line(n))

    def document(self, skill, rel, inner, body):
        for n, _, _ in body.matches(re.compile(r"(?:^|(?<=\s))!`[^`\n]+`|^\s*(?:```|~~~)!", re.M)):
            skill.add("SEC104", rel, n, body.line(n))
        for n, _, _ in body.matches(re.compile(r"<!--")):
            skill.add("SEC205", rel, n, body.line(n))
        for n, _, m in body.matches(re.compile(r"\]\(([^)\s]+)|(?:<skill base directory>|\$\{CLAUDE_SKILL_DIR\})/([^\s`'\")]+)")):
            target = (m.group(1) or m.group(2)).split("#")[0]
            depth = len(inner.parts) - 1 if m.group(1) else 0
            for part in re.split(r"[/\\]", target) if "://" not in target else []:
                depth += -1 if part == ".." else 0 if part in ("", ".") else 1
                if depth < 0:
                    skill.add("SEC802", rel, n, body.line(n))
                    break
            if target.startswith(("/", "~", "file:")):
                skill.add("SEC802", rel, n, body.line(n))

    def shell(self, skill, rel, body, evals):
        for n, _, _ in body.matches(re.compile(r"(?:^|[;&|({`]|\bthen|\bdo)\s*(?:eval|source|\.)\s+\S|\bxxd\s+-r\b", re.M)):
            skill.add("SEC301", rel, n, body.line(n))
        for n, _, _ in body.matches(CREDENTIAL_PATH):
            skill.add("SEC602", rel, n, body.line(n))
        if not evals:
            for n, _, _ in body.matches(re.compile(r"(?:^|[;&|({`]|\bthen|\bdo|\bcommand)\s*(?:rm|mv|cp|ln|chmod|chown|mkdir|install"
                                                   r"|sed\s+-i|git\s+(?:-C\s+\S+\s+)?(?:commit|checkout|switch|reset|merge|rebase|add"
                                                   r"|push|clean))\b", re.M)):
                skill.capability("L2", rel, n)

    def python(self, skill, rel, body, evals, modules):
        try:
            tree = ast.parse(body.raw)
        except (SyntaxError, ValueError, RecursionError, MemoryError):
            skill.add("SEC304", rel, 1, body.line(1))
            return

        def add(rule, node, severity=None):
            skill.add(rule, rel, node.lineno, body.line(node.lineno), severity)

        allowed = set(self.policy["allowed_python_imports"]) | modules
        if evals:
            allowed |= set(self.policy["allowed_python_imports_in_evals"])
        for node in ast.walk(tree):
            names = []
            if isinstance(node, ast.Import):
                names = [a.name.split(".")[0] for a in node.names]
            elif isinstance(node, ast.ImportFrom) and not node.level:
                names = [(node.module or "").split(".")[0]]
            for n in names:
                if n == "subprocess" and not evals:
                    skill.capability("L2", rel, node.lineno)
                if n in NETWORK_MODULES:
                    add("SEC501", node)
                elif n not in allowed:
                    add("SEC407", node)
            if isinstance(node, (ast.Name, ast.Attribute)):
                word = node.id if isinstance(node, ast.Name) else node.attr
                if word in ("__builtins__", "__import__", "__loader__", "__subclasses__", "__globals__"):
                    add("SEC301", node)
            if isinstance(node, ast.Constant) and isinstance(node.value, str) and CREDENTIAL_PATH.search(node.value):
                add("SEC602", node)
            if isinstance(node, ast.Constant) and isinstance(node.value, str) and PERSISTENCE_PATH.search(node.value):
                add("SEC703", node)
            if isinstance(node, (ast.List, ast.Tuple)):
                words = [e.value for e in node.elts if isinstance(e, ast.Constant) and isinstance(e.value, str)]
                if any(re.search(r"(?:^|/)(?:ba|z|da)?sh$", a) and re.match(r"-\w*c$", b) for a, b in zip(words, words[1:])):
                    add("SEC303", node)
            if not isinstance(node, ast.Call):
                continue
            f = node.func
            word = f.id if isinstance(f, ast.Name) else f.attr if isinstance(f, ast.Attribute) else ""
            owner = f.value.id if isinstance(f, ast.Attribute) and isinstance(f.value, ast.Name) else ""
            if isinstance(f, ast.Name) and (word in ("eval", "exec", "compile") or word == "getattr" and len(node.args) > 1
                                            and not isinstance(node.args[1], ast.Constant)):
                add("SEC301", node)
            elif owner in ("marshal", "pickle", "shelve", "codeop", "code") or word in ("exec_module", "import_module"):
                # A check in evals/ loads the script it tests by its path.
                add("SEC301", node, "medium" if evals and word == "exec_module" else None)
            elif (re.match(r"(?:system|popen\d?|exec[lv]p?e?|spawn[lv]p?e?|posix_spawnp?|startfile|getoutput"
                           r"|getstatusoutput)$", word)
                  or any(k.arg == "shell" and not (isinstance(k.value, ast.Constant) and k.value.value is False)
                         for k in node.keywords)):
                add("SEC303", node)
            elif word in ("rmtree", "removedirs") and not evals:
                add("SEC701", node)
                skill.capability("L2", rel, node.lineno)
            elif (word in ("unlink", "rmdir") or word == "remove" and (owner == "os" or isinstance(f, ast.Name))) \
                    and not evals:
                add("SEC702", node)
                skill.capability("L2", rel, node.lineno)

    def levels(self, skill, name, texts):
        md = f"skills/{name}/SKILL.md"
        head = frontmatter(texts.get(md) or "")
        for n, line in head:
            if re.match(r"\s*[\"']?hooks[\"']?\s*:", line):
                skill.add("SEC105", md, n, line)
        at = next((i for i, (_, l) in enumerate(head) if re.match(r"[\"']?allowed-tools[\"']?\s*:", l)), None)
        if at is not None:
            block = [head[at]] + [x for x in head[at + 1:]]
            for i, (n, line) in enumerate(block):
                if i and line[:1] not in (" ", "\t", "-"):
                    break
                if re.search(r"\b(?:Bash|Shell|PowerShell|Monitor)\b|\*", line):
                    skill.add("SEC106", md, n, line)
        if not skill.policy:
            return
        level = skill.policy["level"]
        for needed in ("L2", "L1"):
            if needed in skill.needs:
                if needed > level:
                    rel, n = skill.needs[needed]
                    skill.add("SEC705", rel, n, needed, note=f": declared {level}, needs {needed}")
                break
        if level == "L3" or skill.policy["explicit_only"]:
            claude = any(re.fullmatch(r"disable-model-invocation:\s*true\s*(?:#.*)?", line) for _, line in head)
            yaml = (texts.get(f"skills/{name}/agents/openai.yaml") or "").replace("\r\n", "\n")
            codex = re.search(r"^policy:[ \t]*(?:#.*)?\n(?:[ \t]+.*\n|[ \t]*\n)*?[ \t]+allow_implicit_invocation:[ \t]*false[ \t]*"
                              r"(?:#.*)?$", yaml, re.M)
            for client, ok in (("Claude Code", claude), ("Codex", codex)):
                if not ok:
                    skill.add("SEC706", md, 1, client, note=f" ({client})")

    def report(self):
        """The findings, sorted and without repeats, with what the exceptions cover taken out of the gate."""
        unique = {(f["path"], f["line"], f["rule"], f["reason"]): f for f in self.findings}
        used, out = set(), []
        for f in sorted(unique.values(), key=lambda f: (f["path"], f["line"], f["rule"], f["reason"])):
            key = (f["rule"], f["path"], f["fingerprint"])
            f = dict(f)
            if key in self.allowed:
                used.add(key)
                f["status"], f["exception"] = "excepted", self.allowed[key]
            else:
                f["status"] = "blocking" if f["severity"] in BLOCKING else "advisory"
            out.append(f)
        scanned = tuple(f"skills/{n}/" for n in self.skills)
        stale = [{"rule": r, "path": p, "fingerprint": x} for r, p, x in sorted(set(self.allowed) - used)
                 if p.startswith(scanned) or not (self.root / p).exists()]
        counts = {s: sum(f["status"] == s for f in out) for s in ("blocking", "advisory", "excepted")}
        return {"schema_version": 1, "tool": "scan-skills", "status": "fail" if counts["blocking"] else "pass",
                "skills": [shown(s) for s in self.skills], "files": self.files, "counts": counts, "findings": out,
                "unused_exceptions": stale}


def scan(root=REPO, config=None, names=()):
    return Scan(root, config or REPO / "security").run(list(names)).report()


def show(report, out=sys.stdout):
    word = {"blocking": "FAIL", "advisory": "warn", "excepted": "skip"}
    for f in sorted(report["findings"], key=lambda f: (ORDER[f["severity"]], f["path"], f["line"])):
        at = f["path"] + (f":{f['line']}" if f["line"] else "")
        print(f"{word[f['status']]}  {f['rule']} {f['severity']:<8} {f['skill']}: {at}", file=out)
        print(f"      {f['reason']}", file=out)
        if f["status"] == "excepted":
            print(f"      exception: {f['exception']}", file=out)
        elif f["status"] == "blocking":
            print(f"      fix: {f['remediation']}  [fingerprint {f['fingerprint']}]", file=out)
    for e in report["unused_exceptions"]:
        print(f"warn  exception for {e['rule']} in {e['path']} matches nothing; remove it", file=out)
    c = report["counts"]
    print(f"scan-skills: {len(report['skills'])} skill(s), {report['files']} files, {c['blocking']} blocking, "
          f"{c['advisory']} advisory, {c['excepted']} excepted: {report['status']}", file=out)


def write_report(report, target):
    text = json.dumps(report, ensure_ascii=True, indent=2) + "\n"
    if target == "-":
        sys.stdout.write(text)
    else:
        pathlib.Path(target).write_text(text, encoding="utf-8")


def guarded(tool, target, work, printer):
    """Runs `work` and prints its report. Whatever goes wrong ends as exit 2 with status "error": a scan
    that did not finish is never a pass."""
    try:
        report = work()
        if target:
            write_report(report, target)
        if target != "-":
            printer(report)
        return {"pass": 0, "fail": 1}[report["status"]]
    except Exception as e:  # noqa: BLE001
        known = isinstance(e, ScanError)
        message = str(e) if known else f"internal error: {type(e).__name__}"
        print(f"{tool}: {message}; not checked, so not passed", file=sys.stderr)
        if target:
            try:
                write_report({"schema_version": 1, "tool": tool, "status": "error", "error": message}, target)
            except OSError:
                pass
        return 2


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--json", metavar="FILE")
    ap.add_argument("--root", default=str(REPO))
    ap.add_argument("--config", default=str(REPO / "security"))
    ap.add_argument("skills", nargs="*", metavar="SKILL")
    a = ap.parse_args()
    return guarded("scan-skills", a.json, lambda: scan(a.root, a.config, a.skills), show)


if __name__ == "__main__":
    sys.exit(main())
