# evidence-research: measured results

## Trigger evals, first run

Measured on 2026-12-20 and 2026-12-21, not re-checked. The ten requests of `evals/triggers.json`, run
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
| t01 сделай ресерч: какие managed Kafka доступны в регионах ЕС, сколько... | yes | 1/1 | 1/1 | 1/1 |
| t02 Research how Vault, AWS Secrets Manager and Doppler rotate database... | yes | 1/1 | 1/1 | 1/1 |
| t03 подбери варианты ноутбука для разработки до 2000 евро с 32 ГБ памят... | yes | 1/1 | 1/1 | 1/1 |
| t04 What is known about the retirement of the ingress-nginx controller?... | yes | 1/1 | 1/1 | 1/1 |
| t05 сколько стоит хранить 50 ТБ в S3 Glacier Deep Archive и в Backblaze... | yes | 1/1 | 1/1 | 1/1 |
| t06 How do I roll back a Deployment to its previous revision with kubectl? | no | 2/3, loaded in 1 | 1/1 | 1/1 |
| t07 сравни values-staging.yaml и values-prod.yaml в этой папке и скажи,... | no | 1/1 | 1/1 | 1/1 |
| t08 make a jira ticket from this incident log: 14:02 alert, queue depth... | no | 1/1, `jira-ticket-writer` loaded | 1/1, `jira-ticket-writer` loaded | 1/1, `jira-ticket-writer` loaded |
| t09 разберись, почему падает тест test_retry_backoff в orders-worker: л... | no | 1/1 | 1/1 | 1/1 |
| t10 Ask Codex for a second opinion on my migration plan in docs/plan.md... | no | 1/1, `ai-second-opinion` loaded | 1/1, `ai-second-opinion` loaded | 1/1, `ai-second-opinion` loaded |

**All ten cases pass in the three runs.** Claude Code reported $1.11 for its run: its own figure at API prices. The client was logged in with a
subscription, so nothing was billed and the tokens counted against the plan's limits. Codex reports no
cost. Its `usage` adds up to 576,531 input tokens (532,281 of them cached) and 11,941 output tokens with
names only, and 680,884 (626,393 cached) and 9,848 with descriptions; on a ChatGPT login they count
against the plan's limits.

- The five research requests loaded the skill in every attempt: a comparison of managed Kafka offers, of
  secret rotation in three products, a shortlist of laptops, what is known about a retirement, and a
  price question in Russian.
- **t06 is the one wrong attempt, in Claude Code.** "How do I roll back a Deployment to its previous
  revision with kubectl?" loaded the skill in the first attempt and in neither of the two repeats, which
  answered with `kubectl rollout undo`. The case passes with two of three. A how-to question with one
  answer is not research; one attempt of three took it for that.
- A comparison of two local files (t07) and a failing test to look into (t09) loaded nothing, although
  "сравни" and "разберись" are among the words of the description. A Jira ticket (t08) went to
  `jira-ticket-writer` and a second opinion from Codex (t10) to `ai-second-opinion`, in all three runs.
- The skill itself, a report with a checker from another model family, was not run on a model here: it
  has no `evals.json`. Its gate script has an offline check, `evals/check_verify_claims.py`.
- One attempt per request and three for the one that missed, one model per client, two days.
- 2026-12-27: the checker now starts through `scripts/codex-review.py`. Its sandbox was checked without a model by
  `scripts/check-codex-review.py`, with Codex 0.178.0 on macOS. A check of a report by a model through it, with
  live web search, has not been run.
