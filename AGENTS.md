# AGENTS.md

Agent skills in the Agent Skills format: `skills/<name>/SKILL.md` plus optional `scripts/`, `references/`,
`assets/` and `evals/`, for Claude Code and Codex. An agent comes here to **install** the skills, **develop**
one from a spec, or **add** one drafted elsewhere. Repo prose is English.

## Install

1. Pick the skills folder your runtime loads skills from: `~/.claude/skills` for Claude Code, `~/.agents/skills`
   for Codex. For any other runtime, use the folder its documentation names; ask the user when you cannot find
   one. A user of both clients runs step 2 once per folder.
2. From the repo root, run `scripts/install.sh <skills-folder>`. It links each skill folder into the skills
   folder and moves anything already there under the same name to `<skills-folder>.trash/<name>-<date>`,
   next to the skills folder, not inside it.
   It also removes a link into this clone whose skill is gone from the catalog.
   It scans the catalog first and links nothing when the scan finds something: report that and stop.
   Done when it exits 0 and every line reads `ok`, `linked`, `moved` or `removed`.
3. Run `scripts/doctor.py` (add `--skills-dir <skills-folder>` for a folder other than the two above). It
   checks the links, the commit setup and the commands each skill names in `compatibility`, and changes
   nothing. Done when no line about a link starts with `FAIL`. A `FAIL` about a command concerns only the
   skill it names: report it and go on.
4. Tell the user which folders moved to `<skills-folder>.trash`, every `FAIL` and `warn` line of the doctor,
   and which of these local settings the skills they plan to use still need:
   - `TASK_STATUS_ROOT`: the folder that holds the user's local clones (jira-task-status);
   - in Codex: `codex features disable omit_skill_descriptions`, run once by the user, when the doctor
     warns that Codex lists skills by name, without their descriptions (`README.md`, "Codex: list skills
     with their descriptions"). It changes the user's Codex config, so name it and leave the choice to them;
   - for commits to this repo: the denylist `~/.config/skills-denylist` and
     `git config core.hooksPath .githooks`.

Installed skills are symlinks into this clone: `git pull` updates them, and every edit happens here.

### Running these skills outside Claude Code

- A skill calls its scripts by `<skill base directory>`: the folder that holds its `SKILL.md`, after resolving
  the symlink.
- `disable-model-invocation: true` (export-dialogs): run the skill only when the user names it. For Codex,
  `agents/openai.yaml` of the skill says the same.
  `argument-hint` lists the arguments the skill expects.
- `disallowed-tools` (terraform-plan-review, flux-helmrelease-debugging): Claude Code denies these tools while the
  skill is active. Other clients do not read the field, so there run no command and open no web page for that task.
- What a skill needs besides a shell is in the `compatibility` field of its `SKILL.md`. `scripts/doctor.py`
  checks the commands named there; MCP tools, web access and other skills it names are yours to check before
  you start.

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
   fixture's input files. `run_evals.py run --dry-run` first: it shows what the run starts with and calls no
   model. A run costs model tokens, so ask the user before it. Done when every fixture has a recorded result
   per client.
5. **Report** each check with client, version, model, effort and result (`inherited/unknown` for what the client
   does not name), and each check not run with the reason. A check counts as run only when its output is in front
   of you; the rest are "not run".

Then continue with "Add a skill" from step 6.

### Infrastructure skills

A skill that judges a plan, a cluster or an account keeps these apart in its report, under headings its spec names:

- **facts**, each with the field or line that shows it;
- **hypotheses and missing data**, each with the observation that would settle it;
- **proposed actions**, for a person to take;
- **how to verify the result** once the action is taken;
- **checks**, as `done:` and `not done:` lines. `done:` is only what ran in this session. Say what a check
  reached: valid syntax, rendered configuration, a plan or live behaviour. None of them proves the next one.

A command it hands over names its target: context and namespace, or profile and region. The skill never states
account, region, cluster or versions that its input does not show. "Never run X" in a skill is an instruction to a
model; access is limited by credentials, the client's permissions and its sandbox, so do not describe the one as
the other. `evals/check_report.py` of `terraform-plan-review` and `flux-helmrelease-debugging` check the shape.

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
4. **Paths and needs.** Scripts are called relative to `<skill base directory>`. Done when
   `grep -rn '\.claude/skills/' skills/<name>` prints nothing. What the skill needs besides a shell goes in
   `compatibility` in the frontmatter, one quoted line of at most 500 characters, written so that
   `scripts/doctor.py` can read it: each command in backticks; a sentence that starts with `Optional:` for
   commands only a part of the skill uses; `or` between alternatives; a minimum version as a number with a
   plus after the command (`` `codex` 0.172+ ``). Paths, MCP tools and other skills stay outside backticks. A
   skill that needs nothing may leave the field out. Done when `scripts/doctor.py <name>` lists the commands
   you expect.
5. **Check.** `scripts/check-anon.sh` exits 0 (exit 2 means the private denylist is missing: ask the user for
   it). `scripts/validate.sh skills/<name>` exits 0. `uvx --from skills-ref agentskills validate skills/<name>`
   reports nothing beyond `argument-hint`, `disable-model-invocation` and `disallowed-tools`, which Claude Code
   reads at the top level of the frontmatter.
6. **List and install.** Add a row to the table of the skill's group under "Skills" in `README.md` (add a
   group only when none fits), then run `scripts/install.sh`. A skill
   in `PILOT.md` also bumps `metadata.version` in its `SKILL.md` with every change to a file the installer
   copies (`PILOT.md`, "Versions").
7. **Security.** Classify a new skill in `security/policy.json`. `scripts/scan-skills.py <name>` exits 0; fix what
   it finds, and add an exception only for a false positive (`SECURITY.md`, "Scanner"). Every change to a file of a
   skill then needs `scripts/skills-trust.py approve <name>`, which the user runs: ask for it, and never run it or
   edit the review fields of `security/skills-lock.json` yourself. Done when `scripts/skills-trust.py verify`
   exits 0, or the user knows which approvals are open.
8. **Commit** when the user asks for it, under their personal git identity: `git config user.email` shows a
   personal or noreply address. The pre-commit hook runs `scripts/check-anon.sh` and `scripts/scan-skills.py` again.
   A pull request merges only when `offline-checks` and `security-gate` pass. One that changes a file of
   `protected_paths` in `security/policy.json` stays red until the user adds the label `security-reviewed`: say
   so, and never add it yourself.

## Report a papercut

Fill in `.github/ISSUE_TEMPLATE/papercut.md`: skill commit, client and model, the de-identified input,
expected and actual behaviour, impact and the commands that reproduce it. A confirmed papercut becomes a
regression case in `skills/<name>/evals/` that fails before the fix and passes after it; the case names
its report.
