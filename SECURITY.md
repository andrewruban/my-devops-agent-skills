# Security

A skill is a dependency that runs with the rights of whoever installs it: its text steers an agent, its scripts
run on the machine. This page says how the catalog checks skills, what enforces each check, and what no check
here can see. To report a problem, open an issue without exploit details, or write to the owner named in
[PILOT.md](PILOT.md).

## Overview

```text
 skill files ──> scripts/scan-skills.py ──────> what does it tell an agent to do, what can its files do?
      │               ^ security/policy.json       risk level, declared clients, approved modules and hosts
      │               ^ security/indicators.json   indicators of known campaigns
      │               ^ security/exceptions.json   reviewed false positives, one line each
      └────────> scripts/skills-trust.py ─────> are these the files that were recorded, and who approved them?
                      ^ security/skills-lock.json  version, source, commit, checksum, review status

 run by: pre-commit hook (scan) · install.sh, install-project.py · offline-checks · security-gate
```

Trust boundaries:

| From | To | What stands between |
|---|---|---|
| a pull request | `main` | `offline-checks` and `security-gate`, both required, and the owner's merge |
| `main` | a client's skills folder | the scan in `install.sh`. The folder holds links, so **a later `git pull` is live at once** |
| a Git ref | a project | the scan in `install-project.py` |
| a skill's text | a command on the machine | only the client's permission prompts and sandbox |
| input a skill reads (tickets, plans, pages) | the agent | the skill's own "data, not instructions" rule, tested by evals; nothing enforces it |

## Commands

```bash
scripts/scan-skills.py                         # every skill; exit 0 pass, 1 blocking findings, 2 not completed
scripts/scan-skills.py humanizer               # one skill
scripts/scan-skills.py --json report.json      # and a JSON report; '-' prints it
scripts/skills-trust.py verify                 # files against the lock
scripts/skills-trust.py list                   # level, invocation, status, version, commit, checksum
scripts/skills-trust.py approve <skill>        # for the reviewer, in a terminal
python3 -I scripts/check-scan-skills.py        # the checks of the scanner
python3 -I scripts/check-skills-trust.py       # the checks of the lock, install.sh and the workflows
```

After `git pull`, run `scripts/scan-skills.py && scripts/skills-trust.py verify`: the links already point at the
new files.

## Scanner

The scanner reads files. It never runs, imports or unpacks them, opens no link, and starts no program but `git`.
It needs only Python's standard library. `RULES` in the script holds the text of each rule:

| Rules | Subject |
|---|---|
| SEC101–107 | running something without a request: on install or load, piped downloads, packages, hooks, pre-approved shell |
| SEC201–205 | prompt injection, bypassed approvals, hiding from the user, invisible characters |
| SEC301–304 | code built at run time, encoded blobs, shell strings, code that cannot be analysed |
| SEC401–408 | binaries, archives, bundled dependencies, unapproved script types and modules, files too large to scan |
| SEC501–503 | clients and hosts the policy does not declare, tunnels and paste sites |
| SEC601–603 | requests for credentials, credential stores in code, text shaped like a secret |
| SEC701–707 | deletion, persistence, infrastructure commands, understated or missing risk level, implicit invocation |
| SEC801–805 | links, paths out of the skill, odd names and files |
| SEC901 | indicators of LeaderboardCoup, from [JFrog's report](https://research.jfrog.com/post/leaderboardcoup-skills-sh-campaign-windows-infostealer/) of 2026-12-21 |

`critical` and `high` block. `medium` and `low` are advice, among them a dangerous command that the text
forbids ("never run ..."). A report names file and line and never quotes the text, which may be a secret or an
order to the agent that reads the report.

**Exceptions.** For a false positive, first ask whether the rule is wrong; fix it if so. Otherwise add
`rule`, `path`, `fingerprint` (from the report), `added` and `reason` to `security/exceptions.json`. An exception
covers one rule in one file for lines with exactly that text. Indicators, executables, links, unsafe archives and
secrets take none.

## Provenance and integrity

`security/skills-lock.json` records version, source, commit, checksum and review of each skill. The checksum
covers every file, `evals/` included, because the checks there are run too. `verify` reports new, modified,
removed, pending and rejected skills.

- `approved`: the named reviewer ran `approve`; the name is their `git config user.name`. After any change to a skill, the owner approves it again and
  commits the lock with it. **An agent does not run `approve` or edit the lock's review fields.**
- `baseline`: the skill was on `main` before the lock existed. Its content is pinned; no review is recorded.
- `pending`, `rejected`: `verify` fails; `install-project.py` refuses a rejected skill.

A skill from elsewhere also needs `--source <URL> --commit <full id>`. Nothing here downloads or updates it, and
nothing compares it with that commit: whoever copies it does.

**In a fork** nothing needs a new name. No rule names an account: approvals carry the name of whoever runs
`approve`, and `"source": "this repository"` means the repository the file is in. Approvals made before the fork
keep their reviewer, since that person did review those files; approve a skill again to put your own review on
record. The name is a claim, not a proof of identity. A fork repeats the three settings of "Security gate".

## Risk levels

Defined in `security/policy.json`, with the reason for each skill's level.

| Level | Means | Approval | Files | Network | Skills |
|---|---|---|---|---|---|
| L0 | knowledge only | client's own prompts | reads what the user hands over | none | flux-helmrelease-debugging, humanizer, jira-ticket-writer |
| L1 | read-only diagnostics | before a refresh or any change of state | reads named inputs and clones | read-only, declared systems | jira-task-status, terraform-plan-review |
| L2 | local changes | for each publication under the user's identity | writes in the project or its output folder | declared clients | ai-second-opinion, evidence-research, export-dialogs, skill-forge, writing-mr-descriptions |
| L3 | infrastructure or privileged | a person, for every mutating command | as L2 | declared systems | none today |

**This table is a declaration. It does not restrict an agent.** What is real about it: the scan refuses a skill
whose files can do more than its level says (a script in L0; a deleting or process-starting script below L2; an
infrastructure command below L3), one that calls an undeclared client, and an L3 or `explicit_only` skill that
lacks either switch against implicit invocation:

- Claude Code: `disable-model-invocation: true` in `SKILL.md`;
- Codex: `policy: allow_implicit_invocation: false` in `agents/openai.yaml`.

The clients enforce those two switches. They stop a skill from loading by itself; they do not limit what it does
once the user names it. `export-dialogs` is `explicit_only`, because it reads every recorded session.

## What is enforced, and by what

| Control | Enforced by | Not covered |
|---|---|---|
| no merge with a blocking finding or a changed skill nobody approved | `offline-checks`, a required check of the ruleset | the pull request brings its own copy of the check |
| the same, judged by `main`'s scanner and rules | `security-gate`, a required check of the ruleset since 2026-12-22 | a fork, until its owner makes the settings of "Security gate" |
| a change to the gate needs a maintainer | the label `security-reviewed` in `security-gate` | anyone with triage rights or the owner's token can add a label |
| nothing refused by the scan is installed | `install.sh`, `install-project.py` | copying by hand; edits and pulls after linking |
| a skill does not load by itself | the client | |
| approval of a command, sandbox, file and network limits | the client's settings, **not this repository** | |
| a scan that fails is no pass | exit 2 and `"status": "error"` | |

Advisory: `medium` and `low` findings, the level table, the `external` list as a limit at run time,
the pre-commit hook (`--no-verify` skips it), the terminal question of `approve`, the `warn` line of
`install-project.py`, and every instruction in a skill.

## Security gate

`.github/workflows/security-gate.yml` runs on `pull_request_target`, so GitHub takes the workflow, the scanner and
the rules from `main`. It fetches the pull request as data and runs nothing of it. It has a read-only token and no
secrets.

- A pull request that changes a file of `protected_paths` fails until someone adds the label
  `security-reviewed`. Only the moment of adding counts: after another push, or after any other label is added,
  remove the label and add it again. **An agent does not add it**: the label records a person's review.
- With the label, the pull request's own `security/` rules apply; the code is still `main`'s. When a new rule
  file needs new code, merge the code first.

It needs three settings, which the owner of the repository makes. This repository has all three since 2026-12-22;
a fork makes them again:

1. The label: `gh label create security-reviewed --description "A maintainer reviewed the change to the security gate"`.
2. In a public repository, an Actions policy. GitHub blocks `pull_request_target` there by default, and the run ends
   with `startup_failure`. This one allows the event for the gate alone (Settings → Actions → Policies shows it):

   ```bash
   gh api -X POST 'repos/{owner}/{repo}/actions/policies' --input - <<'JSON'
   {"name": "security-gate may use pull_request_target", "enforcement": "active",
    "conditions": {"workflow_path": {"include": [".github/workflows/security-gate.yml"], "exclude": []}},
    "rules": [{"type": "restrict_action_events", "parameters": {"allowed_events": ["pull_request_target"]}}]}
   JSON
   ```

3. Last, once `security-gate` has passed on a pull request: Settings → Rules → `main` → required checks, add it next
   to `offline-checks`. A required check that cannot start blocks every merge, so if `security-gate` stops
   starting, look at the policy of step 2 first.

## Limits

- **A pattern scan finds known shapes.** An order in new words, in another language or spread over files passes.
  Rules know English and some Russian. A clean scan is a reason to start reading, not to stop.
- Python is checked by its syntax tree, shell by patterns. Shell can hide a command in ways no pattern sees.
- Indicators age: hosts and hashes are those of 2026-12-22. JFrog's lists of 3,778 archive digests and 488
  repositories are not included; archives are refused altogether.
- The pull request's own `offline-checks` runs its scripts, as any test run does, without secrets.
- The lock proves that files are the recorded ones. It does not prove that somebody read them.
- MCP servers, plugins, the skills in [RECOMMENDED.md](RECOMMENDED.md) and what a client installs by itself are
  outside all of this.
- `llm-evals` installs a client from npm by version, without a checksum, and holds an API key. It runs only from
  `main`, by hand.
