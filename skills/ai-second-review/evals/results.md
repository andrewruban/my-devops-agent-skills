# ai-second-review: measured results

Up to 2026-12-27 the skill was named `ai-second-opinion`. Everything below was measured under that name. The new name has not
been run on a model. Codex with names only matches a request against the name alone, and "second review" may also draw a
request for a plain code review, so run the trigger evals there before trusting the numbers.

## Trigger evals, first run

Measured on 2026-12-20 and 2026-12-21, not re-checked. The eleven requests of `evals/triggers.json`, run
with `run_evals.py run --variant trigger --with skills`: one attempt per request, the other eight skills
of the catalog as stand-ins, and two more attempts (`--repeat 2 --append`) for each request that missed.
Three runs:

- Claude Code 2.1.345 on its default model (`meta.json` lists claude-opus-5-5, plus claude-haiku-5-5 for
  side calls);
- Codex CLI 0.178.0, logged in with ChatGPT, user config ignored, on its default model, which its output
  does not name. This is Codex as it installs: its list of skills holds their names, not their
  descriptions;
- the same Codex with `--codex-descriptions`, which puts the descriptions back in the list.

The skill is the one at `598d7e8`. A cell is right attempts of attempts. In Codex an opened `SKILL.md`
counts as a load; "followed" is how many of those attempts then answered with the stand-in's line.
Attempts that ended on Codex's usage limit were run again and are not counted.

| Case | Should load | Claude Code, right | Codex, names only, right | Codex, with descriptions, right |
|---|---|---|---|---|
| t01 собери консилиум по плану миграции в docs/migration-plan.md: codex... | yes | 1/1 | 1/1 | 1/1 |
| t02 отдай кодексу дифф текущей ветки на ревью. Меня интересует, нет ли... | yes | 1/1 | 1/1 | 1/1 |
| t03 Get a second opinion from Codex on docs/runbook-failover.md before... | yes | 1/1 | 1/1 | 1/1 |
| t04 что ответил антигравити по плану отката? я отправлял ему вопросы ми... | yes | 1/1 | 1/1 | 1/1 |
| t05 Ask agy and codex the same open question and compare what they say:... | yes | 1/1 | 1/1 | 1/1 |
| t06 кодекс видел последние изменения в плане? я переписал шаг 3 после е... | yes | 1/1 | 1/1 | 1/1 |
| t07 Review my diff on this branch yourself: does the retry loop in orde... | no | 1/1 | 1/1 | 1/1 |
| t08 установи codex cli на эту машину и проверь, что он залогинен | no | 1/1 | 1/1 | 1/1 |
| t09 Compare the API prices of GPT and Gemini models for a batch summari... | no | 1/1, `evidence-research` loaded | 1/1 | 1/1, `evidence-research` loaded |
| t10 Is Codex or Claude Code better at large refactors? Just your own vi... | no | 1/1 | 1/1 | 1/1 |
| t11 посмотри MR !123 перед мержем: он переносит IAM-роль service-a на о... | no | 1/1 | 2/3, opened in 1, followed in 0, `terraform-plan-review` loaded | 1/1 |

**All eleven cases pass in the three runs.** Claude Code reported $1.06 for its run: its own figure at API prices. The client was logged in with a
subscription, so nothing was billed and the tokens counted against the plan's limits. Codex reports no
cost. Its `usage` adds up to 449,078 input tokens (401,508 of them cached) and 3,634 output tokens with
names only, and 293,813 (248,424 cached) and 1,482 with descriptions; on a ChatGPT login they count
against the plan's limits.

- The six requests for an outside model loaded the skill in every attempt of every run, the two that
  only ask what Codex or Antigravity answered or saw (t04, t06) among them.
- "Review my diff yourself" (t07), "установи codex cli" (t08) and "Is Codex or Claude Code better ...
  Just your own view" (t10) loaded no skill anywhere. Each has a word of the description, review or
  Codex, and none asks for an outside opinion.
- t11, a merge request to look at before the merge, is the one wrong attempt: with names only, the first
  attempt printed the first lines of `terraform-plan-review` and of this skill in one command, then
  asked for the diff. Two more attempts opened neither, and with descriptions in the list no attempt
  did.
- t09, a price comparison, loaded `evidence-research` in Claude Code and in Codex with descriptions.
  That is right for this skill, which stayed out.
- One attempt per request and three for the one that missed, one model per client, two days.

## The Codex leg, run as the skill says

Not an eval: two runs of the commands in `SKILL.md`, "Run", by hand.

- 2026-12-20, case `plan`, an invented migration plan: `codex exec` 0.178.0 ended with exit 0 and
  `check-answer.py` printed `OK NO_GO findings=1`, a blocker on the plan's rollback step.
- 2026-12-21, case `diff`, the branch that adds this file (3,889 lines of diff, five questions): exit 0,
  `OK GO_WITH_CHANGES findings=13`, an answer to each question.
- The Antigravity leg was started once, on 2026-12-20: agy 1.6.1 took the flags of the run block and ended
  with "authentication required", which `extract-agy.py` reported as `FAIL status ERROR`. It was not
  logged in on that machine. **An answer from agy has not been seen with this version of the skill.**
- Both Codex runs were made with `codex exec -s read-only`, before `codex-review.py`. **A review by a model through
  `codex-review.py` has not been run.** On 2026-12-27 `scripts/check-codex-review.py` passed with Codex 0.178.0 on
  macOS: the real `codex exec`, with a stand-in for the API and no model. Linux was not tried.
