# my-devops-agent-skills

The agent skills I use most, in the [Agent Skills](https://agentskills.io/specification) format:
one directory per skill under `skills/`, each with a `SKILL.md` (YAML frontmatter + Markdown instructions)
and optional scripts, references and assets.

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
| [code-architect](skills/code-architect/SKILL.md) | Turns a short feature or project idea into a ready-to-use prompt for a coding agent: architecture decided up front, 11-section prompt, quality check |

## Install

Copy or symlink a skill directory into the agent's skills folder, keeping the directory name:

```bash
ln -s "$PWD/skills/writing-mr-descriptions" ~/.claude/skills/writing-mr-descriptions   # Claude Code
```

Some skills call their own scripts by the path `~/.claude/skills/<name>/...`; install them there or adjust the path.

## Claude Code fields

The spec allows only `name`, `description`, `license`, `compatibility`, `metadata` and `allowed-tools` in the
frontmatter. The Claude Code fields `argument-hint` (ai-consilium, task-status) and `disable-model-invocation`
(export-dialogs, code-architect) are kept under `metadata`, where Claude Code does not read them. To get that behaviour back
in Claude Code, move them to the top level of the frontmatter in the installed copy.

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
6. **List it** in the table above and replace the installed copy with a symlink to this repo:
   `rm -r ~/.claude/skills/<name> && ln -s "$PWD/skills/<name>" ~/.claude/skills/<name>`.
   From then on, edit only here. `skill-creator` run against the symlink writes its workspace under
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
