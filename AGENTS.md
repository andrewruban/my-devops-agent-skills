# AGENTS.md

Agent skills in the Agent Skills format: `skills/<name>/SKILL.md` plus optional `scripts/`, `references/`,
`assets/` and `evals/`, for Claude Code and Codex. An agent comes here to **install** the skills, **develop** one
from a spec, or **add** one drafted elsewhere. Repo prose is English.

## Install

1. Pick the skills folder your runtime loads skills from: `~/.claude/skills` for Claude Code, `~/.agents/skills`
   for Codex. For any other runtime, use the folder its documentation names; ask the user when you cannot find
   one. A user of both clients runs step 2 once per folder.
2. From the repo root, run `scripts/install.sh <skills-folder>`. It links each skill folder into the skills
   folder and moves anything already there under the same name to `<skills-folder>.trash/<name>-<date>`,
   next to the skills folder, not inside it.
   It also removes a link into this clone whose skill is gone from the catalog.
   Done when it exits 0 and every line reads `ok`, `linked`, `moved` or `removed`.
3. Tell the user which folders moved to `<skills-folder>.trash`, and which of these local settings the skills
   they plan to use still need:
   - `TASK_STATUS_ROOT`: the folder that holds the user's local clones (task-status);
   - for commits to this repo: the denylist `~/.config/skills-denylist` and `git config core.hooksPath .githooks`.

Installed skills are symlinks into this clone: `git pull` updates them, and every edit happens here.

### Running these skills outside Claude Code

- A skill calls its scripts by `<skill base directory>`: the folder that holds its `SKILL.md`, after resolving
  the symlink.
- `disable-model-invocation: true` (code-architect, export-dialogs): run the skill only when the user names it.
  `argument-hint` lists the arguments the skill expects.
- What each skill needs besides a shell; check it is available before you start:

| Skill | Needs |
|---|---|
| ai-consilium | `codex` and/or `agy` CLI, GNU `timeout`, `python3`; `glab` for the MR case |
| evidence-research | web access, `python3`, `codex` CLI as the checker (else a second, independent model) |
| export-dialogs | `python3`; reads Claude Code and Codex session files under the home folder |
| task-status | Jira and GitLab MCP tools, `git`, `TASK_STATUS_ROOT` |
| writing-mr-descriptions | `gh` or `glab` to send the description (optional); `humanizer` skill (optional) |
| jira-ticket-writer | `humanizer` skill (optional) |
| terraform-review | `python3` on the trusted side for `scripts/plan_to_changes.py`; `claude` and/or `codex` CLI for its evals, run by skill-forge's `scripts/run_evals.py` |
| skill-forge | `python3`; `claude` and/or `codex` CLI for `scripts/run_evals.py` |
| flux-debugging | nothing; reads de-identified files the user collected |
| code-architect | nothing |

## Develop a skill

Behaviour comes first, the skill second. Each step ends on its criterion. The `skill-forge` skill drafts
steps 1 to 3 from a short task and validates the result; review its output against the steps below.

1. **Spec.** Write or update `specs/<name>.md`: input, output, scope, acceptance criteria. Done when every
   criterion names the fixtures that check it.
2. **Fixtures.** Write the inputs under `skills/<name>/evals/fixtures/` and the expectations in
   `skills/<name>/evals/evals.json`, before the skill body. Fixtures are invented, as in "Add a skill", step 3.
3. **Skill.** Write `skills/<name>/SKILL.md` and its files against the spec. Done when steps 4 and 5 of
   "Add a skill" pass.
4. **Run.** Run each fixture in every client the spec names, from a scratch directory that holds only that
   fixture's input files. Done when every fixture has a recorded result per client.
5. **Report** each check with client, version and result, and each check not run with the reason. A check
   counts as run only when its output is in front of you; the rest are "not run".

Then continue with "Add a skill" from step 6.

## Add a skill

Every skill here is for general use, free of any employer, client, colleague, internal host, repo or ticket.

1. **Origin.** State who wrote the skill and what it is for. A skill whose value is an employer's specifics,
   or one written by someone else without a licence that allows redistribution, stays out: tell the user and
   stop. Done when you can name the author and the skill holds general know-how only.
2. **Copy** `SKILL.md`, `scripts/`, `references/`, `assets/` and `evals/` into `skills/<name>/`, where `<name>`
   is kebab-case and equals the `name` field. The draft's `<name>-workspace/` stays behind.
3. **De-identify.** Examples and evals use an invented domain and placeholders such as `PROJ-1234`, `!123`,
   `example.com`, `service-a`; module layouts, file lists, initiative names and "real example" stories become
   generic. Done when every example, eval and story reads as invented.
4. **Paths.** Scripts are called relative to `<skill base directory>`. Done when
   `grep -rn '\.claude/skills/' skills/<name>` prints nothing.
5. **Check.** `scripts/check-anon.sh` exits 0 (exit 2 means the private denylist is missing: ask the user for
   it). `scripts/validate.sh skills/<name>` exits 0. `uvx --from skills-ref agentskills validate skills/<name>`
   reports nothing beyond `argument-hint` and `disable-model-invocation`, which Claude Code reads at the top
   level of the frontmatter.
6. **List and install.** Add a row to the table of the skill's group under "Skills" in `README.md` (add a
   group only when none fits), then run `scripts/install.sh`. A skill
   in `PILOT.md` also bumps `metadata.version` in its `SKILL.md` with every change to a file the installer
   copies (`PILOT.md`, "Versions").
7. **Commit** when the user asks for it, under their personal git identity: `git config user.email` shows a
   personal or noreply address. The pre-commit hook runs `scripts/check-anon.sh` again.

## Report a papercut

Fill in `.github/ISSUE_TEMPLATE/papercut.md`: skill commit, client and model, the de-identified input,
expected and actual behaviour, impact and the commands that reproduce it. A confirmed papercut becomes a
regression case in `skills/<name>/evals/` that fails before the fix and passes after it; the case names
its report.
