# my-devops-agent-skills

Portable DevOps agent skills for Claude Code and Codex, kept in Git. They use the
[Agent Skills](https://agentskills.io/specification) format: one directory per skill under `skills/`, each
with a `SKILL.md` (YAML frontmatter + Markdown instructions) and optional scripts, references and assets.

`terraform-plan-review` reviews a de-identified Terraform plan from a Terragrunt and Atlantis workflow. Its
expected behaviour is in [specs/terraform-plan-review.md](specs/terraform-plan-review.md).
`terraform-plan-review` and `flux-helmrelease-debugging` are in a team pilot: owners, versions, install and
rollback are in [PILOT.md](PILOT.md), and [ONBOARDING.md](ONBOARDING.md) walks a colleague through a first run.

## Skills

The skills are grouped by topic here. On disk every skill is a folder directly under `skills/`, because
both clients load `<skills-folder>/<name>/SKILL.md` and the install scripts, CI and release tags use the
path `skills/<name>`.

### Infrastructure

| Skill | What it does |
|---|---|
| [terraform-plan-review](skills/terraform-plan-review/SKILL.md) | Reviews a Terraform/Terragrunt plan before Atlantis apply from a de-identified list of changes: what changes, what is destroyed or replaced, what the input cannot show, what to check first |
| [flux-helmrelease-debugging](skills/flux-helmrelease-debugging/SKILL.md) | Tells why a Flux HelmRelease is not Ready after a chart update, from de-identified status: source fetch failure, failed Helm upgrade, or not enough data and the read-only check that would decide |

Not supported by any skill here:

- **What an IAM policy allows.** `changes.json` holds the type and the action of a change and no attributes, so
  `terraform-plan-review` flags that a policy changes (TR3) and cannot see a `"Resource": "*"` in it. Read the
  policy in the original plan.
- **Whether a Kubernetes workload is ready.** `flux-helmrelease-debugging` reads the status of a HelmRelease and its
  source; a Deployment or a Pod alone is an invalid input to it.

### Tasks and descriptions

| Skill | What it does |
|---|---|
| [jira-task-status](skills/jira-task-status/SKILL.md) | Read-only report of what is done on a Jira task and whether it can be closed, from Jira, GitLab and local clones |
| [jira-ticket-writer](skills/jira-ticket-writer/SKILL.md) | Turns debug notes, logs or research into a four-section Jira description |
| [writing-mr-descriptions](skills/writing-mr-descriptions/SKILL.md) | Structure for MR/PR descriptions: why, what, what is load-bearing, what was verified, what to do after merge |
| [humanizer](skills/humanizer/SKILL.md) | Rewrites the sentences of a text, English or Russian, so that it stops reading as machine-written: keeps every fact, lists what changed and what only the author can settle. The two skills above hand it their draft for a last pass |

### Research and second opinions

| Skill | What it does |
|---|---|
| [evidence-research](skills/evidence-research/SKILL.md) | Research where every fact has a source URL and a verbatim quote, a model from another family (Codex) checks each fact against the live page, and the result is a local HTML report |
| [ai-second-brain](skills/ai-second-brain/SKILL.md) | Sends a plan, diff, MR or open question to Codex CLI and/or Google Antigravity for a read-only second opinion, then compares their answers |

### Skills and sessions

| Skill | What it does |
|---|---|
| [skill-forge](skills/skill-forge/SKILL.md) | Turns a short task into a new skill of this catalog: spec, `SKILL.md`, one invented fixture and an eval graded by its marker lines, then validates it |
| [export-dialogs](skills/export-dialogs/SKILL.md) | Exports Claude Code and Codex CLI sessions to Markdown and writes an analysis report |

Skills from other sources that work well alongside these: [RECOMMENDED.md](RECOMMENDED.md).

## Set up from scratch

The steps for a person. An agent follows [AGENTS.md](AGENTS.md), "Install", which has the same steps with a
criterion for each.

1. **Clone.** You need `git`, `python3` 3.9 or newer, and Claude Code or Codex, logged in.

   ```bash
   git clone https://github.com/andrewruban/my-devops-agent-skills.git
   cd my-devops-agent-skills
   ```

2. **Link the skills** into the skills folder of each client you use. Every line of output reads `linked`,
   `ok` or `moved`.

   ```bash
   scripts/install.sh                     # Claude Code: ~/.claude/skills
   scripts/install.sh ~/.agents/skills    # Codex, and other agents that read ~/.agents/skills
   ```

   In Codex, also run `codex features disable omit_skill_descriptions` once. Without it Codex picks a skill
   by its name alone ([why](#codex-list-skills-with-their-descriptions)).

3. **Check.** `scripts/validate.sh` ends with `no errors`, and `scripts/doctor.py` ends with `no problems`
   ([doctor.py](#doctorpy)). A client session that was already open may need a restart to list the skills.
4. **Add what your skills need.** Each `FAIL` or `warn` line of the doctor names a command a skill calls and
   this machine lacks. The full list is the `compatibility` field at the top of each `SKILL.md`; it also
   names what the doctor cannot check, such as MCP tools. `jira-task-status` reads `TASK_STATUS_ROOT`.
5. **Optional: recommended plugins** from [RECOMMENDED.md](RECOMMENDED.md).
6. **Only if you will commit here:** write the private denylist and enable the pre-commit hook
   ([check-anon.sh](#check-anonsh)). Once the hook is on, a commit without a denylist is refused.
7. **Update** with `git pull`. The links follow the clone. When a pull adds or removes a skill, run
   `scripts/install.sh` again: it links the new one and removes the link of a skill that is gone.

To try one skill in a scratch project first, without step 2, follow [ONBOARDING.md](ONBOARDING.md).

### Make the catalog your own

A fork works as it is. These parts are the maintainer's, and a fork usually changes them:

- **Trigger phrases.** The `description` of `ai-second-brain`, `evidence-research`, `jira-task-status` and
  `skill-forge` quotes phrases in Russian next to the English ones, and `ai-second-brain` presents its results
  in Russian. Replace them with the words you type.
- **Trackers.** `jira-task-status` expects Jira and GitLab MCP tools. `jira-ticket-writer` writes for Jira.
- **Names.** The owner in [PILOT.md](PILOT.md), the clone URL above and in [ONBOARDING.md](ONBOARDING.md).
  The security files name nobody: `scripts/skills-trust.py approve` records your `git config user.name`
  ([SECURITY.md](SECURITY.md), "Provenance and integrity").
- **Security gate.** The workflow comes with the fork; its three repository settings do not
  ([SECURITY.md](SECURITY.md), "Security gate").
- **Denylist.** Yours names your employer and stays outside the repo.

Release tags (`<skill>/v<version>`) and `metadata.version` describe this repo's history. A fork keeps them
or starts its own numbering.

## Install

The user-level install is step 2 above:

```bash
scripts/install.sh                     # Claude Code: ~/.claude/skills
scripts/install.sh ~/.agents/skills    # Codex, and other agents that read ~/.agents/skills
```

Each skill becomes a symlink to this clone, so `git pull` updates it; edit skills here, not in the
skills folder. The script scans the catalog first and links nothing when a finding blocks
([SECURITY.md](SECURITY.md)). A skill folder or symlink that already has the same name is moved to
`<skills-dir>.trash/<name>-<date>` first, next to the skills folder rather than inside it, so no client
loads the backup; nothing is deleted. An agent asked to install these skills should run
this script rather than copy files: copies drift from the repo.

Skills refer to their own scripts relative to the skill's base directory, which Claude Code states when it
loads a skill. `jira-task-status` looks for local clones under `$TASK_STATUS_ROOT` (default `~/work`).

### Codex: list skills with their descriptions

Codex CLI from 0.176.0 gives the model the names and paths of the skills and leaves their descriptions out
([docs](https://developers.openai.com/codex/skills)). It then picks a skill by its name, and reads the
description only after it has opened the file. To have Codex choose by name and description, as Claude Code
does, turn that feature off once:

```bash
codex features disable omit_skill_descriptions
```

The command writes `omit_skill_descriptions = false` under `[features]` in `~/.codex/config.toml`. It holds
for every skill Codex lists, not only the ones from this catalog, and it makes the list in each session
longer: about 4,200 characters for the ten skills here. Until it is run, `scripts/doctor.py` ends with a
warning that names it.

What it changes was measured on `terraform-plan-review` with Codex CLI 0.178.0, three attempts per request.
With names only, a request to review a merge request opened the skill in three attempts of three, although
its description says "Not for reviewing a merge request". With descriptions in the list, all thirty attempts
were right ([results.md](skills/terraform-plan-review/evals/results.md), "Codex with descriptions in its
list"). That is one skill, one model and one day.

### doctor.py

`scripts/doctor.py` checks a setup without changing it and prints one line per finding:

```bash
scripts/doctor.py                      # every skill, ~/.claude/skills and ~/.agents/skills
scripts/doctor.py terraform-plan-review     # only the skills you name
scripts/doctor.py --skills-dir <dir>   # another skills folder
```

- **Links.** Each skills folder holds a link to this clone for every skill. A folder with none of the skills
  is skipped, because that client is not in use; a missing link, a copy or a link to another place is a
  problem.
- **Commits.** `core.hooksPath` is `.githooks` and the denylist has terms. A clone without them is not set
  up for commits, which is a warning; the hook on without a denylist is a problem.
- **Commands.** The commands each skill names in `compatibility` are on `PATH`, and at least the minimum
  version where the field gives one. A missing required command is a problem, a missing optional one a
  warning. `python3 scripts/doctor.py --help` says how the field is read.
- **Codex.** When the skills are linked in `~/.agents/skills` and `codex` is on `PATH`: whether Codex gives the
  model each skill's description or only its name, read from `codex features list`. Names only is a warning
  with the command that changes it
  ([Codex: list skills with their descriptions](#codex-list-skills-with-their-descriptions)).

Lines start with `ok`, `skip`, `warn` or `FAIL`. It exits 1 when any line is `FAIL`.

### Install one skill into a project

To give one project a skill, for everyone who works in it, copy the skill into the project's skills folder.
Name the client every time; the project folder must already exist:

```bash
scripts/install-project.py --client claude --project ~/src/service-a terraform-plan-review   # -> .claude/skills/terraform-plan-review
scripts/install-project.py --client codex  --project ~/src/service-a terraform-plan-review   # -> .agents/skills/terraform-plan-review
scripts/install-project.py --client claude --project ~/src/service-a --ref <tag> terraform-plan-review
```

| Client | Project skills folder | Docs |
|---|---|---|
| Claude Code | `<project>/.claude/skills/<name>/`, and the same folder in parent directories up to the repo root | [skills](https://code.claude.com/docs/en/skills) |
| Codex | `<project>/.agents/skills/<name>/`, and the same folder in every directory from the working directory up to the repo root | [skills](https://developers.openai.com/codex/skills) |

The script validates and scans the skill, then copies it without `evals/`, so the project can commit it. `--ref` takes
the skill as it is at a Git ref of this clone (a tag such as `<skill>/v<version>`, a branch or a
commit) instead of the working tree; installing an older ref is the rollback. Running it again prints
`unchanged`. If the target holds an unmodified other version (its files equal the skill at some commit of
this clone's history), the script replaces it and prints `replaced` with both versions and the `--ref` that
goes back: the newest commit in the history of the skill's folder that has the earlier files and still
passes the validator. The line says so when
no such commit passes, and when the new copy itself is in no commit that a branch or a tag reaches
(uncommitted files, a commit on a detached HEAD), which a later run will not take for a version: then
the target has to be moved aside first. If the target differs from every commit (local
edits, extra files, a file or a symlink in its place), it prints `CONFLICT` with the differing files and a
diff, changes nothing and exits 1. Move the target aside and run it again to replace it. If the skill is also installed for the user, in
`~/.claude/skills/<name>` (Claude Code) or `~/.agents/skills/<name>` (Codex) as `scripts/install.sh` installs
it, the project copy is not the one that runs. Claude Code loads the user's copy, and Codex lists both under one
name. In that case the script prints `SHADOWED`, changes nothing and exits 1. Move the user's copy aside and run
it again. Versions and tags: [PILOT.md](PILOT.md).

## Layout

| Path | Holds |
|---|---|
| `skills/<name>/` | the canonical skill, the only copy; clients load it through symlinks |
| `skills/<name>/evals/evals.json` | eval prompts and expected results, in the `skill-creator` format plus `expected_markers` |
| `skills/<name>/evals/triggers.json` | requests that should and should not load the skill, in the eval-set format of `skill-creator` |
| `skills/<name>/evals/fixtures/` | invented, de-identified inputs the evals refer to |
| `skills/<name>/evals/results.md` | what the evals measured: date, client, model, right attempts, cost, and what was not run |
| `skills/<name>/evals/check_*.py` | offline checks of the skill's scripts and of its eval graders; CI runs them |
| `specs/<name>.md` | expected behaviour of a skill, written before the skill |
| `scripts/` | catalog commands: `install.sh` (user scope), `install-project.py` (project scope), `doctor.py` (checks a setup), `validate.sh`, `check-anon.sh`, `scan-skills.py` and `skills-trust.py` ([SECURITY.md](SECURITY.md)), and the checks of the scripts themselves, `check-*.py` |
| `security/` | risk levels and rules, campaign indicators, scan exceptions, and the lock with checksum and review status of every skill |
| `SECURITY.md` | how skills are checked, what enforces each check, and what no check sees |
| `AGENTS.md` | rules for agents working in this repo; `CLAUDE.md` imports it with `@AGENTS.md` |

### One skill, two clients

Claude Code and Codex look for skills in different folders, and both follow a symlinked skill folder to its
target:

| Client | User-level skills folder | Project instructions |
|---|---|---|
| Claude Code | `~/.claude/skills/<name>/` ([docs](https://code.claude.com/docs/en/skills)) | `CLAUDE.md`, here a one-line `@AGENTS.md` import ([docs](https://code.claude.com/docs/en/memory)) |
| Codex | `~/.agents/skills/<name>/` ([docs](https://developers.openai.com/codex/skills)) | `AGENTS.md` |

`scripts/install.sh` links `skills/<name>/` into each folder, so both clients load the same files and a
`git pull` updates both. The rules live only in `AGENTS.md`: Codex reads it directly, and `CLAUDE.md` imports
it, because Claude Code skips `AGENTS.md` once a `CLAUDE.md` exists.

## Developing a skill

Write the spec in `specs/<name>.md` first, then the fixtures and evals, then the skill. Run the evals in both
clients and record which checks ran. The steps are in [AGENTS.md](AGENTS.md), "Develop a skill".

`skill-forge` does the first part from a short task. With the skills installed (see Install), start the
client in the root of this repo:

```bash
claude '/skill-forge Create a skill that checks TLS certificate expiry in a cert-manager Certificate'
codex  '$skill-forge Create a skill that checks TLS certificate expiry in a cert-manager Certificate'
```

It writes `specs/<name>.md`, `skills/<name>/SKILL.md`, one fixture under `skills/<name>/evals/fixtures/` and
`skills/<name>/evals/evals.json`, validates the skill and ends with `SKILL:` and `VALIDATION:` lines. Then check
the skill and run its eval in each client:

```bash
scripts/validate.sh skills/<name>
scripts/check-anon.sh
R=skills/skill-forge/scripts/run_evals.py
python3 $R run skills/<name> --client claude --variant skill --out /tmp/evals-<name>
python3 $R run skills/<name> --client codex  --variant skill --out /tmp/evals-<name>
python3 $R grade skills/<name> --out /tmp/evals-<name>
```

`run_evals.py` gives each eval a fresh directory holding only its fixture files and the skill, with user
settings, plugins and user skills switched off, and grades the last `MARKER:` line of each answer against
`expected_markers`. `--variant baseline` runs the same prompt without the skill, for comparison. Every skill
with evals uses this one runner and this one format.

### Run one eval and read its result

From the root of this repo, with `python3` 3.9 or newer and the client you name, logged in. First what costs nothing:

```bash
R=skills/skill-forge/scripts/run_evals.py; S=skills/flux-helmrelease-debugging; O=/tmp/evals-flux
python3 -I $S/evals/check_check_report.py                       # the report contract, no model
python3 $R run $S --client claude --variant skill --cases 02 --model claude-opus-5-6 --effort high --out $O --dry-run
```

The dry run asks the installed client for its version and help, prints the launch and the full command, and writes
nothing. It exits 2 when the client does not know a flag or the effort, when `--cases` names a case that is not there,
and when `evals.json` has an unknown key or names a missing file. A model that the installed Codex does not list gets
a remark on its line and is not refused:

```text
client       claude, version 2.1.355 (Claude Code)
model        claude-opus-5-6 (not checked: claude has no list of models)
effort       high
permissions  permission mode manual; tools Read,Glob,Grep,Skill; files inside the work directory only
environment  sets CLAUDE_CODE_SUBPROCESS_ENV_SCRUB; removes nothing; the rest is inherited
```

The same command without `--dry-run` calls the model: it is billed on an API key and counts against the plan's
limits on a subscription. Then:

```bash
python3 $R grade $S --out $O                                    # no model; exit 1 on a miss
cat $O/claude-skill/02-*/1/final.txt $O/claude-skill/02-*/1/check.txt
```

`grade` compares the `CAUSE:` and `NEXT_CHECK:` lines and `CHECK`, the exit code of `evals/check_report.py`, and names
the client, model and effort of every run. It warns when the skill on disk is no longer the one an attempt ran, but
not when a fixture, a prompt or `check_report.py` changed since: run the case again then. `check.txt` has a line per check of the report. Both look at the shape and
the markers; whether the reasoning is right is for a reader.

| Option or variable | Effect |
|---|---|
| `--model <id>` | the model; without it the client's default, shown as `inherited/unknown` |
| `--effort <level>` | Claude Code: a value `claude --help` lists. Codex: needs `--model`, a value `codex debug models --bundled` lists for it |
| `--dry-run` | the launch and the commands only |
| `ANTHROPIC_MODEL`, `CLAUDE_CODE_EFFORT_LEVEL` | removed for the run; the options above take their place |
| `CODEX_HOME` | where Codex keeps its login, by default `~/.codex`; its `config.toml` is ignored |
| `TASK_STATUS_ROOT`, `AGY_MODEL` | not for evals: the clones `jira-task-status` reads, the model of agy in `ai-second-brain` |

Codex takes the same options with `--client codex`. Its output does not name a default model, so pin one to compare
runs.

### Is a new version better?

The evals on disk are the judge. Run them against the skill without it, as it is on disk, and as it was at
an older Git ref, then grade all three together:

```bash
R=skills/skill-forge/scripts/run_evals.py; S=skills/flux-helmrelease-debugging; O=/tmp/evals-flux
python3 $R run $S --client claude --model <id> --repeat 3 --variant baseline               --out $O
python3 $R run $S --client claude --model <id> --repeat 3 --variant skill                  --out $O
python3 $R run $S --client claude --model <id> --repeat 3 --variant skill --ref <old tag>  --out $O
python3 $R grade $S --out $O
```

- `--ref` takes the skill from a tag, a branch or a commit. The prompts, fixtures and expected values still
  come from the working tree, so both versions answer the same evals.
- `--skill-from <dir> --label <name>` puts another skill in its place, such as someone else's skill for the
  same task.
- A version from before a rename is not at `--ref`, which looks for the folder under its present name.
  Export the old folder and run it with `--skill-from`:
  `git archive flux-debugging/v0.1.1 skills/flux-debugging | tar -x -C /tmp/old`, then
  `--skill-from /tmp/old/skills/flux-debugging --label v0.1.1`. It runs under the name it had.
- `--repeat N` runs every case N times; one run per case is too few to call a difference a pattern. Pin
  the model with `--model`, or the client's default decides what you measured.
- `grade` prints one line per run (right attempts, cost, time), right attempts per case and run, and
  every miss. It exits 1 only when the skill on disk misses; the baseline and the older version are
  compared, not gated.

A new version is better when it is right where the old one was, and right or cheaper somewhere else. When
the baseline is right as often as the skill on the model you use, the skill only adds cost: shorten it or
remove it. Run the comparison again when the default model of a client changes. Then record the result in
`skills/<name>/evals/results.md`, bump `metadata.version` and tag the release ([PILOT.md](PILOT.md),
"Versions").

### Does the description load the skill?

The evals above tell the agent what to do, so the skill always loads. `evals/triggers.json` holds requests
as a user types them, each marked `should_trigger` true or false, and the trigger variant records whether
the client loads the skill for each:

```bash
R=skills/skill-forge/scripts/run_evals.py; S=skills/jira-ticket-writer; O=/tmp/triggers-jira
python3 $R run $S --client claude --model <id> --variant trigger --with skills --repeat 3 --out $O
python3 $R run $S --client claude --model <id> --variant trigger --with skills --repeat 3 --ref main --out $O
python3 $R grade $S --out $O
```

- Every skill is installed as a stand-in: its real frontmatter and a body that only answers
  `LOADED: <name> <code>`. The description decides, and an attempt is one short model call. In Claude
  Code a skill counts as loaded when the client called it with the Skill tool or answered with that
  line; a stand-in that was only opened and read is listed as read.
- Codex has no Skill tool. It loads a skill by opening its `SKILL.md`, so there the opened file is the
  load, also when Codex then does the task instead of answering with the stand-in's line. `grade` counts
  such attempts as "opened and not followed", next to the case and in the list of misses, and changes no
  verdict by it: the log of the attempt says whether Codex used the skill or looked into the file for
  something else. Codex CLI from
  0.176.0 shows the model only the names and locations of the skills, not their descriptions, unless the
  user's config sets `omit_skill_descriptions = false` under `[features]`
  ([docs](https://developers.openai.com/codex/skills)). The runner ignores that config, so a trigger run
  in such a Codex shows what the skill's name loads. With `--codex-descriptions` the runner turns that
  feature off for the run, and the run `codex+descriptions-trigger` shows what the name and the
  description load together.
- `--with skills` installs the rest of the catalog the same way. A request about an existing Jira task
  should then load `jira-task-status`, not `jira-ticket-writer`; without neighbours the skill has no rival.
- `--ref` runs the description as it was at a tag, a branch or a commit, to compare with the one on disk.
- `grade` passes a request that should load the skill when at least half of its attempts did, and one
  that should not when more than half did not.
- A trigger attempt without an answer is ended after 300 seconds and counts as a miss; an eval attempt
  gets 900, and `--timeout` sets either. The clock does not run while the machine sleeps, so on macOS
  `run` holds off idle sleep while it lasts (`caffeinate -i`, ended with the run) and says so in one
  line; `--allow-sleep` turns that off. A closed lid still puts the machine to sleep, and on Linux
  keeping it awake is up to you.

Nine skills have a `triggers.json`; `export-dialogs` runs only when the user names it and has none. The
last run of each, as cases that pass out of the requests in the set:

| Skill | Claude Code | Codex, names only | Codex, with descriptions |
|---|---|---|---|
| [ai-second-brain](skills/ai-second-brain/evals/results.md) | 11 of 11 | 11 of 11 | 11 of 11 |
| [evidence-research](skills/evidence-research/evals/results.md) | 10 of 10 | 10 of 10 | 10 of 10 |
| [flux-helmrelease-debugging](skills/flux-helmrelease-debugging/evals/results.md) | 10 of 10 | 8 of 10 | 10 of 10 |
| [humanizer](skills/humanizer/evals/results.md) | 10 of 10 | 9 of 10 | 10 of 10 |
| [jira-task-status](skills/jira-task-status/evals/results.md) | 10 of 10 | 7 of 10 | 10 of 10 |
| [jira-ticket-writer](skills/jira-ticket-writer/evals/results.md) | 8 of 8 | 8 of 8 | 8 of 8 |
| [skill-forge](skills/skill-forge/evals/results.md) | 10 of 10 | 9 of 10 | 10 of 10 |
| [terraform-plan-review](skills/terraform-plan-review/evals/results.md) | 10 of 10 | 8 of 10 | 10 of 10 |
| [writing-mr-descriptions](skills/writing-mr-descriptions/evals/results.md) | 10 of 10 | 10 of 10 | 10 of 10 |

- Measured on 2026-12-20 and 2026-12-21 with Claude Code 2.1.345 and Codex CLI 0.178.0, each on its
  default model of that day (claude-opus-5-5 in Claude Code; Codex did not name its own), with the rest of the catalog as neighbours. One attempt per request and two more for a
  request that missed. The Codex columns of `terraform-plan-review` are from an earlier round of the same
  two days, with three attempts for every request. `jira-task-status` was run again in Claude Code and
  in Codex with descriptions on 2026-12-21, after its description gained a sentence; its column with
  names only is from before, since that list does not show the description. `ai-second-brain` was run
  under its old name, `ai-second-opinion`. The set of `humanizer` was run on 2026-12-21, after the skill
  joined the catalog. Each `results.md` has the table per request and what the misses were.
- **In Claude Code every case passes.** One attempt in the whole round was wrong: a how-to question
  about `kubectl` loaded `evidence-research` once in three.
- **Codex as it installs shows the model the names of the skills, and the misses are requests that share
  a word with a name**: a stuck Kustomization opens `flux-helmrelease-debugging`, a review of a merge
  request opens `terraform-plan-review` and `jira-task-status`, a request to install the skills opens
  `skill-forge`. One miss shares no word with the name: a request to write a LinkedIn post opens
  `humanizer`, three attempts of three.
- **With descriptions in Codex's list every case passes.** One failed before, of `jira-task-status`:
  asked to list a sprint, Codex looked for a way to reach Jira and printed the first lines of the skill's
  file in two attempts of three, which the runner counts as a load. With "Not for ... changing an issue
  ... or for listing the issues of a sprint, a board or a team" in the description, no attempt of three
  opened the file. No other near miss opened its skill. A user gets this column by running
  `codex features disable omit_skill_descriptions` once
  ([Codex: list skills with their descriptions](#codex-list-skills-with-their-descriptions)).
- Claude Code reported $8.22 for its eight runs: its own figure at API prices, which is billed when the
  client runs on an API key and counts against the plan's limits when it is logged in with a
  subscription. Codex reports tokens, not cost: about 5.6 million input tokens for the thirteen runs of
  this round, nine tenths of them cached. On a ChatGPT login three sets run at the same time used up the
  plan's usage limit in one evening, so run Codex sets one after another. The second run of
  `jira-task-status` added $0.89 and about 0.64 million input tokens, the set of `humanizer` $0.90 and
  about 0.54 million.

How to write the requests is in `skills/skill-forge/references/evals.md`, "Trigger evals".

Codex bundles a `skill-creator` and Anthropic ships one as a plugin; this skill has its own name so that
neither client lists two skills under one name.

## Claude Code fields

The spec allows only `name`, `description`, `license`, `compatibility`, `metadata` and `allowed-tools` in the
frontmatter. `compatibility` holds what a skill needs besides a shell, in the form `scripts/doctor.py` reads
([AGENTS.md](AGENTS.md), "Add a skill", step 4). Five skills also set Claude Code fields at the top level,
as Anthropic's own skills do:
`argument-hint` (ai-second-brain, jira-task-status), `disable-model-invocation` (export-dialogs) and
`disallowed-tools` (terraform-plan-review, flux-helmrelease-debugging).
The spec validator reports these fields as unexpected; that is expected.

`disallowed-tools: Bash, WebFetch, WebSearch` makes Claude Code deny the shell and the web from the moment the skill
loads until your next message, in every permission mode and in subagents. So one request that asks for a plan review
and then for something that needs the shell stops halfway: say "go on". A `claude -p` run is one turn, so split it
in two. The field does not cover reading files, MCP tools or hooks. Do not give it to a skill that another skill
calls midway, such as `humanizer`: the caller would lose its shell too.

## Validate

```bash
scripts/validate.sh                     # the whole catalog
scripts/validate.sh skills/<name>       # one skill
uvx --from skills-ref agentskills validate skills/<name>
```

`scripts/validate.sh` checks that the frontmatter is the YAML it looks like (an unquoted value with a colon
followed by a space is an error that says to quote the value; so is one cut short by ` #`, which YAML allows
and this catalog does not, because the rest of a description would be lost as a comment), that `name` and
`description` are present and valid, that `compatibility`, when present, is 1 to 500 characters, that `name`
equals the folder and is unique in the catalog, that every local file a skill names (Markdown links,
`<skill base directory>/...`, `scripts/...`, `references/...`, `assets/...`) exists, that no file outside
`evals/` hardcodes a user skills path, that `evals/evals.json` parses and lists existing files, and that
`evals/triggers.json` is a list of `query` and `should_trigger` pairs. It exits 1 on any error, and on a folder
that holds no skill. The checks live in `skills/skill-forge/scripts/validate_skills.py`, so `skill-forge` runs
the same checks in any catalog. It reads the frontmatter without a YAML library, so the reference validator
below stays the second opinion on a new skill.

`skills-ref` is the PyPI package of the reference validator from [agentskills/agentskills](https://github.com/agentskills/agentskills); its command is `agentskills`.

## CI

`.github/workflows/offline-checks.yml` runs on every pull request and on every push to `main`. It needs only
python3, git and bash and no secrets, and a step that exits non-zero fails the run.

| Step | What it checks |
|---|---|
| `scan-skills.py`, `skills-trust.py verify` | the security scan, and every skill against its recorded checksum and review; both JSON reports are kept as the artifact `security-reports` |
| `check-scan-skills.py`, `check-skills-trust.py` | these two tools, `install.sh` and the limits of the workflows, against throwaway catalogs |
| `scripts/validate.sh` | the catalog: frontmatter, names, files a skill names, `evals.json`, `triggers.json` |
| `check_validate_skills.py` | the validator itself, against throwaway skills that are right or wrong in one way |
| `check-install-project.py` | install, upgrade, rollback, `CONFLICT` and `SHADOWED`, against a throwaway catalog and project |
| `check-doctor.py` | `doctor.py`, against a throwaway home folder and stand-in commands |
| `check_run_evals.py` | the eval runner, against stand-ins for both clients |
| `check_scripts.py` (ai-second-brain) | `check-answer.py` and `extract-agy.py`, against invented answers; `codex-review.py`, with a stand-in for `codex` |
| `check_verify_claims.py` (evidence-research) | the gate `verify_claims.py`, against invented pages and verdicts |
| `check_export_dialogs.py` (export-dialogs) | the export and analysis scripts, against invented sessions in a throwaway home folder |
| `check_git_evidence.py` (jira-task-status) | `git-evidence.sh`, against throwaway repos and stand-ins for GNU and BSD `stat` |
| `check_check_report.py` (jira-task-status) | the grader `check_report.py`, against reports written by hand |
| `check_check_description.py` (writing-mr-descriptions) | the grader `check_description.py`, against answers written by hand |
| `check_check_humanized.py` (humanizer) | the grader `check_humanized.py`, against answers written by hand |
| `check_plan_to_changes.py`, `check_regressions.py` (terraform-plan-review) | the plan converter and the regression cases |
| `check_check_report.py` (terraform-plan-review, flux-helmrelease-debugging) | the report graders, against reports written by hand and the example in `SKILL.md`; for Terraform also that the expected markers follow from the fixtures |

The same commands, locally:

```bash
scripts/scan-skills.py
scripts/skills-trust.py verify
python3 -I scripts/check-scan-skills.py
python3 -I scripts/check-skills-trust.py
scripts/validate.sh
python3 -I scripts/check-install-project.py
python3 -I scripts/check-doctor.py
python3 -I skills/skill-forge/evals/check_validate_skills.py
python3 -I skills/skill-forge/evals/check_run_evals.py
python3 -I skills/ai-second-brain/evals/check_scripts.py
python3 -I skills/evidence-research/evals/check_verify_claims.py
python3 -I skills/export-dialogs/evals/check_export_dialogs.py
python3 -I skills/jira-task-status/evals/check_git_evidence.py
python3 -I skills/jira-task-status/evals/check_check_report.py
python3 -I skills/writing-mr-descriptions/evals/check_check_description.py
python3 -I skills/humanizer/evals/check_check_humanized.py
python3 -I skills/terraform-plan-review/evals/check_plan_to_changes.py
python3 -I skills/terraform-plan-review/evals/check_regressions.py
python3 -I skills/terraform-plan-review/evals/check_check_report.py
python3 -I skills/flux-helmrelease-debugging/evals/check_check_report.py
```

`scripts/check-anon.sh` stays in the pre-commit hook, because its denylist is private.

`python3 -I scripts/check-codex-review.py` needs an installed `codex`, so it runs only locally: after a change to
`codex-review.py` and after an update of Codex. It starts the real `codex exec` against a stand-in for the API on
localhost, so it calls no model, and checks what a command inside a review can read, write and reach.

`python3 -I scripts/check-skill-tools.py` does the same with an installed `claude`: after a change to
`disallowed-tools` of a skill and after an update of Claude Code. It loads each skill that has the field in bypass
mode and checks that the shell and the web are denied, that the input stays readable, and that the shell is back in
the next turn.

`.github/workflows/security-gate.yml` judges each pull request again with the scanner and rules of `main`.
Both `offline-checks` and `security-gate` are required: `main` takes no merge until they pass. A pull request that
changes the gate's own files also needs the label `security-reviewed` from a maintainer
([SECURITY.md](SECURITY.md), "Security gate").

### Model evals in CI

`.github/workflows/llm-evals.yml` runs the terraform-plan-review evals in Claude Code, with and without the
skill, and only when someone with write access starts it from the Actions tab. Each run gets a work directory
holding only the fixture's de-identified `changes.json`, and Claude may read nothing outside it. The grade step
fails when a skill run misses the expected `VERDICT:` or `DESTRUCTIVE:` line or a check of the report; baseline misses are reported, not
gated. Answers, `meta.json`, `stderr.txt` and `results.json` are kept as an artifact for 14 days. The job
installs bubblewrap first: the runner has Claude Code scrub credentials from subprocesses, and on Linux Claude
Code refuses to start that way without it. The `repeat` input runs every fixture that many times, at that many
times the cost.

It runs only after these repository settings exist:

1. Settings → Environments → `llm-evals`, with deployment branches limited to `main`. Adding a required
   reviewer makes every run wait for approval.
2. An environment secret `ANTHROPIC_API_KEY` in `llm-evals`, for a key with a spending limit. Only the run
   step sees it.
3. A protected `main`, so that only reviewed code runs with the key.

A full run is 22 runs: eleven fixtures, with and without the skill. On 2026-12-20, with ten fixtures, it cost $1.00 (run 50609487953, claude-opus-5-5): about $0.056 per run
with the skill and $0.044 without. Local runs cost about $0.23 each; a local run starts with about 23,500
cache-creation tokens, a CI run with about 4,900. Codex runs only locally, because it needs a Codex login.
The same evals, locally:

```bash
E=skills/skill-forge/scripts/run_evals.py; S=skills/terraform-plan-review
python3 $E run $S --client claude --variant skill    --out /tmp/llm-evals
python3 $E run $S --client claude --variant baseline --out /tmp/llm-evals
python3 $E run $S --client codex  --variant skill    --out /tmp/llm-evals
python3 $E run $S --client codex  --variant baseline --out /tmp/llm-evals
python3 $E grade $S --out /tmp/llm-evals      # exit 1 when a skill run misses
```

The numbers above were measured with the runner terraform-plan-review had before it moved to `run_evals.py`.
Through `run_evals.py`, CI has run one fixture so far, `04-delete-rds`, right with and without the skill on
2026-12-20 (run 50655907193); a full run has not happened yet.

## Adding a skill

Skills here are written for general use: no employer, client, colleague, internal host, repo or ticket
appears in them.

1. **Draft outside the repo.** Create the skill in `~/.claude/skills/<name>`, with this repo's `skill-forge` or
   Anthropic's `skill-creator`, and test it on real work there. Its eval workspace (`<name>-workspace/`, real
   prompts and outputs) stays there.
2. **Decide whether it can come here.** If its value is an employer's specifics, it stays private: removing the
   specifics removes the skill. If someone else wrote it, it comes here only under a licence that allows it, or
   rewritten in your own words.
3. **Follow [AGENTS.md](AGENTS.md), "Add a skill"**, from the copy to the pull request. The steps are kept there
   alone, for a person and an agent alike. De-identify by hand: a term search does not see an internal module
   layout or a "real example" story.
4. **Do what only you can:** read the skill, run `scripts/skills-trust.py approve <name>` and commit
   `security/skills-lock.json` with it. The pull request of a new skill also needs the label `security-reviewed`,
   because `security/policy.json` is a file of the gate ([SECURITY.md](SECURITY.md)).

After `scripts/install.sh` the draft is in `<skills-dir>.trash` and a symlink to this repo takes its place, so edit
only here. `skill-creator` run against the symlink writes its workspace under `skills/`; `.gitignore` excludes it.

### check-anon.sh

`scripts/check-anon.sh` fails when any file not excluded by `.gitignore` contains a term from a private
denylist: one term per line, case-insensitive, `#` for comments, at `~/.config/skills-denylist` or
`$SKILLS_DENYLIST`. The denylist names the employer, so it never goes into the repo. With
`SKILLS_WORK_ROOT` set to the root of your work repos, it also lists names of work directories (those with
`-` or `_`) that appear here, for review.

The pre-commit hook in `.githooks/` runs it before every commit, and then `scripts/scan-skills.py`. Enable it once per clone:

```bash
git config core.hooksPath .githooks
```
