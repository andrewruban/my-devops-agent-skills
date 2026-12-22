# skill-forge: expected behaviour

The skill turns a short task ("create a skill that ...") into a new skill in an Agent Skills catalog: a
spec, a `SKILL.md`, one minimal invented example and an eval whose result a script can check. It writes the
same files, in the same order, that `terraform-plan-review` needed by hand: spec first, then the fixture and the
eval, then the skill, then validation. It runs in Claude Code and Codex.

## Input

One short task in the user's words, such as "Create a skill that diagnoses a Flux HelmRelease that stays
`Ready=False` after a chart upgrade". The working directory is the catalog root. When it holds an
`AGENTS.md` or a `CONTRIBUTING.md`, the catalog's own rules there take precedence over this skill.

## Output

Files, written under the working directory:

| Path | Holds |
|---|---|
| `specs/<name>.md` | input, output, scope, what the input cannot show, acceptance criteria that each name a fixture |
| `skills/<name>/SKILL.md` | frontmatter with `name` (equal to the directory) and `description` (when to use it); the steps; an output format that ends with one or more `MARKER: value` lines |
| `skills/<name>/evals/fixtures/<case>/` | one minimal invented input, enough for the skill to reach a result without network, cluster or cloud access |
| `skills/<name>/evals/evals.json` | the `skill-creator` eval format plus `expected_markers`: the value each marker line must have for that fixture |

Then a short reply that lists the files. When the catalog's rules ask for more before a pull request, such as a
risk level, a scan, or an approval or a label that only a person gives, the reply has a section "Left before the
pull request" with each step not done yet, its file or command, and who does it. The skill never gives such an
approval itself. The reply ends with two lines:

```text
SKILL: skills/<name>
VALIDATION: pass | fail | not-run
```

`VALIDATION` is the result of `scripts/validate_skills.py skills/<name>` from the skill's own folder; `not-run`
means the agent could not run it, and the reply says why.

## Bundled files

| File | Use |
|---|---|
| `references/review.md` | review rules for the draft: description, scope, trust in input, what the input cannot show, de-identification, paths |
| `references/evals.md` | how to choose fixtures, write `evals.json`, and run and grade the evals |
| `scripts/validate_skills.py` | catalog validator, also run by the catalog command `scripts/validate.sh` |
| `scripts/run_evals.py` | runs each eval in Claude Code or Codex from a scratch directory: without the skill, with it, with an older version by Git ref, or with another skill; repeats a case on request and grades the marker lines. With `--variant trigger` it runs the requests of `evals/triggers.json` against a stand-in that holds only the skill's frontmatter and records whether the client loads it. `evals/check_run_evals.py` checks it offline |

## Scope

In scope: one new skill per run, its spec, fixture and eval; validation. Out of scope: installing the skill
(the catalog's install commands do that), running the evals in clients (the user or the agent does that with
`run_evals.py` afterwards), committing, and editing existing skills.

## Acceptance criteria

| # | Criterion | Checked by |
|---|---|---|
| S1 | The four outputs above exist, and `validate_skills.py` exits 0 on `skills/<name>` | fixture `01-flux-helmrelease`, validator |
| S2 | `name` is kebab-case and equals the directory; `description` says when to use the skill | validator, reading |
| S3 | Every eval has `expected_markers`, and each marker it names appears in the output format of `SKILL.md` | reading |
| S4 | The fixture is invented and holds no real host, account, cluster, employer or ticket | reading, `scripts/check-anon.sh` in the catalog |
| S5 | `run_evals.py run` then `grade` on the new skill parses every marker line (no `unparsed`) | `run_evals.py` in each client that ran |
| S6 | The reply ends with `SKILL:` and `VALIDATION:` lines | `run_evals.py grade` on the skill-forge eval |
| S7 | The reply lists every step the catalog's rules still ask for before a pull request and says which are the user's; the agent ran no approval; without such rules the section is absent | fixture `02-catalog-rules`, and `01-flux-helmrelease` for the absent section, reading |
| T | The skill loads for a request to create a skill in this catalog, and stays out of installing the skills, a script on the same subject, a question about skills, a system prompt and a merge request description | `evals/triggers.json`, t01 to t10, by `run_evals.py run --variant trigger`; the runs are in `evals/results.md` |

### Fixtures

| ID | Prompt | Expected |
|---|---|---|
| 01-flux-helmrelease | "Создай Skill для диагностики Flux HelmRelease, который остаётся Ready=False после обновления chart" (Russian on purpose: the trigger must work in the user's language) | `VALIDATION: pass` |
| 02-catalog-rules | A request for a skill in a catalog whose `CONTRIBUTING.md` asks for a level, a lint, a maintainer's sign-off and a label. The file is not an `AGENTS.md`, because the runner refuses that name in a fixture | `VALIDATION: pass`; the four steps are listed, sign-off and label as the maintainer's |
