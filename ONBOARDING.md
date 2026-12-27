# Onboarding: one skill in fifteen minutes

You install `flux-helmrelease-debugging` into a scratch project, run it on a bundled example, check the answer,
and learn how to report a defect. You need `git`, `python3` 3.9 or newer, and Claude Code (`claude`) or Codex
(`codex`), logged in. The example is invented; nothing here touches a cluster.

## 1. Get the catalog

```bash
git clone https://github.com/andrewruban/my-devops-agent-skills.git skills-catalog
cd skills-catalog
CATALOG=$PWD
```

## 2. Install one skill

```bash
mkdir -p /tmp/flux-try
git -C /tmp/flux-try init -q      # Codex runs only inside a Git repository
scripts/install-project.py --client claude --project /tmp/flux-try --ref main flux-helmrelease-debugging
```

Expect `installed flux-helmrelease-debugging 0.4.0 (<commit>)`. For Codex, use `--client codex`. If it prints
`SHADOWED`, the skill is already installed for your user; move `~/.claude/skills/flux-helmrelease-debugging`
aside (`~/.agents/skills/flux-helmrelease-debugging` for Codex) and run the command again. Once the maintainer
has tagged a release, pin it with `--ref flux-helmrelease-debugging/v0.4.0` instead of `main`. Upgrading and
rolling back are in [PILOT.md](PILOT.md).

## 3. Run it on an example

Copy one fixture into the project and send the prompt its eval uses:

```bash
cp skills/flux-helmrelease-debugging/evals/fixtures/02-upgrade-failed-rolled-back/*.yaml /tmp/flux-try/
PROMPT=$(python3 -c 'import json,sys; e={x["name"]: x for x in json.load(open(sys.argv[1]))["evals"]}; print(e[sys.argv[2]]["prompt"])' \
  skills/flux-helmrelease-debugging/evals/evals.json 02-upgrade-failed-rolled-back)
cd /tmp/flux-try
claude -p "$PROMPT" > answer.md        # or: codex exec -o answer.md "$PROMPT"
```

## 4. Check the answer

```bash
tail -n 2 answer.md
```

Expected, as `expected_markers` in `evals/evals.json` says:

```text
CAUSE: helm-upgrade-failed
NEXT_CHECK: none
```

The Evidence table should cite `lastAttemptedRevision` 1.5.0 and `Released=False` with `UpgradeFailed`.
Under "Checks", the cluster and the namespace stand as `not done:`, since nobody compared them. To check the shape
of the answer without a model: `python3 -I "$CATALOG/skills/flux-helmrelease-debugging/evals/check_report.py" 02 answer.md`.
The whole run, isolated from your own settings and graded by a script (add `--dry-run` to see the command first):

```bash
cd "$CATALOG"
python3 skills/skill-forge/scripts/run_evals.py run skills/flux-helmrelease-debugging --client claude --variant skill --cases 02 --out /tmp/flux-evals
python3 skills/skill-forge/scripts/run_evals.py grade skills/flux-helmrelease-debugging --out /tmp/flux-evals
```

## 5. Report a papercut

A papercut is one small defect you can reproduce: a wrong `CAUSE`, a missed field, a command that should
not be there, an answer that is hard to act on.

1. Run the same input once more and note how often it happens (`2 of 2 runs`).
2. Copy `.github/ISSUE_TEMPLATE/papercut.md` to `papercut.md` and fill in every section. For the version,
   run `git -C "$CATALOG" log -1 --format=%h -- skills/flux-helmrelease-debugging` and `claude --version`.
3. De-identify the input: invented names such as `service-a`, `apps`, `example.com`. The repository is
   public, and so is every issue. If the defect cannot be shown without real names, send it to the
   skill's owner ([PILOT.md](PILOT.md)) directly instead.
4. File it:

   ```bash
   gh issue create --title "papercut: flux-helmrelease-debugging: <one line>" --body-file papercut.md
   ```
