#!/usr/bin/env python3
"""Runs `codex exec` as a reviewer that can read only the folders it is given.

Usage: codex-review.py --root DIR [--read DIR ...] --schema FILE --out FILE [--live-search]
                       [--model ID [--effort E]] [--dry-run] < request
       codex-review.py --root DIR [--read DIR ...] --check

`codex exec -s read-only` stops writes and network access of commands, and lets them read every file the user
can. This script uses a permission profile of Codex instead. Commands the model runs can read
  --root, --read   these folders, minus the files that match DENIED, such as Terraform state
  the system       what Codex calls `:minimal`: system tools and libraries
and nothing else: not the home folder, not /tmp. They write nothing, have no network, and see only the basic
environment variables (HOME, PATH, ...).
The user's config.toml is not loaded. With it Codex also loads the config of a repository the user trusts, and
starts the MCP servers named there outside the sandbox. So the model is the default of Codex, or --model.

Before the run, the same profile has to refuse a file outside the folders and to list --root; if either goes
wrong, Codex is not started. --check does only that. --dry-run does that and prints the command.
The approval policy is `on-request`, and `codex exec` rejects every such request by itself: what the profile
refuses stays refused. Codex writes its version, model, effort and approval policy at the top of its log. It takes any word
as an effort, so --effort is first looked up in its own list for --model. A --model that is not in that list gets a
remark on stderr and is not refused, since the list is as old as the installed Codex.
Not covered: web search, which Codex runs outside the sandbox, and what the request itself contains.
Exit: the exit code of Codex; 2 on a wrong argument; 3 when the sandbox does not hold.
The copies in ai-second-review and evidence-research are the same file.
"""
import argparse
import json
import os
import pathlib
import shlex
import shutil
import subprocess
import sys
import tempfile

DENIED = ("**/*.env", "**/.env.*", "**/*.tfstate", "**/*.tfstate.*", "**/kubeconfigs/**", "**/*kubeconfig*",
          "**/*.pem", "**/*.key")


def stop(code, message):
    print(f"codex-review: {message}", file=sys.stderr)
    sys.exit(code)


def folder(text):
    path = pathlib.Path(text).expanduser().resolve()
    if not path.is_dir():
        stop(2, f"{text} is not a folder")
    home = pathlib.Path.home().resolve()
    if path == home or path in home.parents:
        stop(2, f"{text} holds the whole home folder; name the narrowest folder the review needs")
    return str(path)


def table(pairs):
    """A TOML inline table. A JSON string is a valid TOML string, also with quotes or backslashes in it."""
    return "{" + ",".join(f"{json.dumps(k, ensure_ascii=False)}={v}" for k, v in pairs) + "}"


def options(codex, extra):
    roots = table([(".", '"read"')] + [(glob, '"deny"') for glob in DENIED])
    files = table([("glob_scan_max_depth", 6), (":minimal", '"read"'), (":slash_tmp", '"deny"'),
                   (":workspace_roots", roots), (codex, '"read"')])  # Codex starts itself inside the sandbox
    values = ['default_permissions="review"', f"permissions.review.filesystem={files}",
              "permissions.review.network={enabled=false}",
              # Git stops when it may not read ~/.gitconfig, so it is told to use none.
              'shell_environment_policy={inherit="core",set={GIT_CONFIG_GLOBAL="/dev/null"}}']
    if extra:
        values.append("permissions.review.workspace_roots=" + table([(d, "true") for d in extra]))
    return [word for value in values for word in ("-c", value)]


def holds(codex, opts, root):
    """None when the profile is in force, else what went wrong. Runs no model."""
    with tempfile.TemporaryDirectory() as tmp:
        home, probe = pathlib.Path(tmp, "codex-home"), pathlib.Path(tmp, "probe")
        home.mkdir()
        probe.write_text("readable", encoding="utf-8")

        def inside(*command):
            return subprocess.run([codex, "sandbox", *opts, "-P", "review", "--", *command], cwd=root, timeout=60,
                                  env=dict(os.environ, CODEX_HOME=str(home)), stdin=subprocess.DEVNULL,
                                  capture_output=True, text=True, errors="replace")
        try:
            seen, outside = inside("/bin/ls", root), inside("/bin/cat", str(probe.resolve()))
        except (OSError, subprocess.TimeoutExpired) as e:
            return f"`codex sandbox` did not run: {type(e).__name__}"
        if seen.returncode != 0:
            return "the sandbox cannot list the root folder: " + (seen.stderr.strip().splitlines() or ["no message"])[-1]
        if outside.returncode == 0 or "readable" in outside.stdout:
            return "a command in the sandbox read a file outside the given folders"
    return None


def check_model(codex, model, effort):
    """Says when the installed Codex does not list the model, and stops when it does not list the effort for it.
    Runs no model."""
    if not model:
        stop(2, "--effort needs --model: each model has its own list of efforts")
    try:
        r = subprocess.run([codex, "debug", "models", "--bundled"], stdin=subprocess.DEVNULL, capture_output=True,
                           text=True, timeout=60)
        models = {m["slug"]: [e["effort"] for e in m["supported_reasoning_levels"]]
                  for m in json.loads(r.stdout)["models"]}
    except (OSError, subprocess.TimeoutExpired, ValueError, KeyError, TypeError) as e:
        stop(2, f"cannot read the models from `codex debug models --bundled`: {type(e).__name__}")
    if model not in models:
        print(f"codex-review: {model} is not in the list of models of this Codex", file=sys.stderr)
    if effort and effort not in models.get(model, []):
        stop(2, f"Codex lists no effort '{effort}' for {model}; it lists: {', '.join(models.get(model, [])) or 'none'}")


def command(codex, opts, root, schema, out, live=False, model=None, effort=None):
    return [codex, "exec", "--ignore-user-config", "--disable", "plugins", "--disable", "apps",
            "--skip-git-repo-check", *opts, "-c", 'approval_policy="on-request"', "-c", f'web_search="{"live" if live else "cached"}"', "-C", root,
            "--output-schema", os.path.abspath(schema), "-o", os.path.abspath(out),
            *(["-m", model] if model else []),
            *(["-c", f"model_reasoning_effort={json.dumps(effort)}"] if effort else []), "-"]


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--root", required=True, help="working folder of the review")
    ap.add_argument("--read", action="append", default=[], metavar="DIR", help="another folder it may read")
    ap.add_argument("--schema", help="JSON schema of the answer")
    ap.add_argument("--out", help="file for the answer")
    ap.add_argument("--live-search", action="store_true", help="let the model open live web pages")
    ap.add_argument("--model", help="model id; the default is that of Codex")
    ap.add_argument("--effort", help="reasoning effort, one that Codex lists for --model")
    ap.add_argument("--dry-run", action="store_true", help="check the sandbox and print the command; start no review")
    ap.add_argument("--check", action="store_true", help="only check that the sandbox holds")
    a = ap.parse_args()
    if not a.check and not (a.schema and a.out):
        stop(2, "--schema and --out are needed for a run")
    root, extra = folder(a.root), [folder(d) for d in a.read]
    found = shutil.which("codex")
    if not found:
        stop(2, "codex is not on PATH")
    codex = os.path.realpath(found)  # the profile names this one file, so it is also the one to start
    if a.model or a.effort:
        check_model(codex, a.model, a.effort)
    opts = options(codex, extra)
    problem = holds(codex, opts, root)
    if problem:
        stop(3, f"{problem}; Codex was not started")
    if a.check:
        print("ok: the sandbox holds")
        return 0
    argv = command(codex, opts, root, a.schema, a.out, a.live_search, a.model, a.effort)
    if a.dry_run:
        print(f"model   {a.model or 'inherited/unknown'}\neffort  {a.effort or 'inherited/unknown'}\n"
              f"{shlex.join(argv)}\ndry run: the sandbox holds; no review was started")
        return 0
    return subprocess.run(argv).returncode


if __name__ == "__main__":
    sys.exit(main())
