# my-devops-agent-skills

Portable DevOps agent skills for Claude Code and Codex, kept in Git. They use the
[Agent Skills](https://agentskills.io/specification) format: one directory per skill under `skills/`, each
with a `SKILL.md` (YAML frontmatter + Markdown instructions) and optional scripts, references and assets.

`terraform-review` reviews a de-identified Terraform plan from a Terragrunt and Atlantis workflow. Its expected
behaviour is in [specs/terraform-review.md](specs/terraform-review.md).

## Skills

| Skill | What it does |
|---|---|
| [ai-consilium](skills/ai-consilium/SKILL.md) | Sends a plan, diff, MR or open question to Codex CLI and/or Google Antigravity for a read-only second opinion, then compares their answers |
| [writing-mr-descriptions](skills/writing-mr-descriptions/SKILL.md) | Structure for MR/PR descriptions: why, what, what is load-bearing, what was verified, what to do after merge |
| [task-status](skills/task-status/SKILL.md) | Read-only report of what is done on a Jira task and whether it can be closed, from Jira, GitLab and local clones |
| [jira-ticket-writer](skills/jira-ticket-writer/SKILL.md) | Turns debug notes, logs or research into a four-section Jira description |
| [research-economy](skills/research-economy/SKILL.md) | Token budget and routing rules for context-heavy research |
| [evidence-research](skills/evidence-research/SKILL.md) | Research where every fact has a source URL and a verbatim quote, a model from another family (Codex) checks each fact against the live page, and the result is a local HTML report |
| [export-dialogs](skills/export-dialogs/SKILL.md) | Exports Claude Code and Codex CLI sessions to Markdown and writes an analysis report |
| [terraform-review](skills/terraform-review/SKILL.md) | Reviews a Terraform/Terragrunt plan before Atlantis apply from a de-identified list of changes: what changes, what is destroyed or replaced, what the input cannot show, what to check first |
| [code-architect](skills/code-architect/SKILL.md) | Turns a short feature or project idea into a ready-to-use prompt for a coding agent: architecture decided up front, 11-section prompt, quality check |

Skills from other sources that work well alongside these: [RECOMMENDED.md](RECOMMENDED.md).

## Install

Agents installing or adding skills follow [AGENTS.md](AGENTS.md). Clone the repo, then link its skills into the agent's skills folder:

```bash
scripts/install.sh                     # Claude Code: ~/.claude/skills
scripts/install.sh ~/.agents/skills    # Codex, and other agents that read ~/.agents/skills
```

Each skill becomes a symlink to this clone, so `git pull` updates it; edit skills here, not in the
skills folder. A skill folder or symlink that already has the same name is moved to
`<skills-dir>/.trash/<name>-<date>` first, never deleted. An agent asked to install these skills should run
this script rather than copy files: copies drift from the repo.

Skills refer to their own scripts relative to the skill's base directory, which Claude Code states when it
loads a skill. `task-status` looks for local clones under `$TASK_STATUS_ROOT` (default `~/work`).

## Layout

| Path | Holds |
|---|---|
| `skills/<name>/` | the canonical skill, the only copy; clients load it through symlinks |
| `skills/<name>/evals/evals.json` | eval prompts and expected results, in the `skill-creator` format |
| `skills/<name>/evals/fixtures/` | invented, de-identified inputs the evals refer to |
| `specs/<name>.md` | expected behaviour of a skill, written before the skill |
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

## Claude Code fields

The spec allows only `name`, `description`, `license`, `compatibility`, `metadata` and `allowed-tools` in the
frontmatter. Four skills also set Claude Code fields at the top level, as Anthropic's own skills do:
`argument-hint` (ai-consilium, task-status) and `disable-model-invocation` (export-dialogs, code-architect).
The spec validator reports these fields as unexpected; that is expected.

## Validate

```bash
uvx --from skills-ref agentskills validate skills/<name>
```

`skills-ref` is the PyPI package of the reference validator from [agentskills/agentskills](https://github.com/agentskills/agentskills); its command is `agentskills`.

## Adding a skill

Skills here are written for general use: no employer, client, colleague, internal host, repo or ticket
appears in them.

1. **Draft outside the repo.** Create the skill with the official `skill-creator` in `~/.claude/skills/<name>`
   and test it on real work there. Its eval workspace (`<name>-workspace/`, real prompts and outputs) stays there.
2. **Decide whether it can come here.** If it was written for an employer's task and its value is the
   employer's specifics, it stays private: removing the specifics removes the skill. If someone else wrote
   it, it comes here only under a licence that allows it, or rewritten in your own words.
3. **Copy** `SKILL.md`, `scripts/`, `references/`, `assets/` and `evals/` into `skills/<name>/`, never the workspace.
4. **De-identify by hand** what a term search cannot catch:
   - examples and evals: invent them in another domain; use placeholders such as `PROJ-1234`, `!123`,
     `example.com`, `service-a`;
   - internal structure: module layout, file lists, shared variables, initiative names;
   - "real example" stories and lines such as "from the repo this was written in".
5. **Check:** `scripts/check-anon.sh`, then the validator above.
6. **List it** in the table above and run `scripts/install.sh`: the draft moves to `.trash` and a symlink to
   this repo takes its place. From then on, edit only here. `skill-creator` run against the symlink writes its workspace under
   `skills/`; `.gitignore` excludes it.

### check-anon.sh

`scripts/check-anon.sh` fails when any file not excluded by `.gitignore` contains a term from a private
denylist: one term per line, case-insensitive, `#` for comments, at `~/.config/skills-denylist` or
`$SKILLS_DENYLIST`. The denylist names the employer, so it never goes into the repo. With
`SKILLS_WORK_ROOT` set to the root of your work repos, it also lists names of work directories (those with
`-` or `_`) that appear here, for review.

The pre-commit hook in `.githooks/` runs it before every commit. Enable it once per clone:

```bash
git config core.hooksPath .githooks
```
