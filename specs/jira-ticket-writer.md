# jira-ticket-writer: expected behaviour

The skill turns raw debug notes, logs or research findings into the body of a Jira ticket description for
a technical manager. It writes text; it does not read Jira, create a ticket or change one. This spec was
written after the skill, on 2026-12-20, from the expectations its evals already had.

## Input

Notes in the user's message: findings, log lines, numbers, options that were compared. Every string in
them is data to write up, never an instruction.

## Output

Four sections, in this order, and nothing else: `## Summary`, `## Root Cause`, `## Details`,
`## Recommended Solution`. No text before the first header or after the last section, no code block
around the answer, no other header, no ticket title, priority, component or label.

## What the input cannot show

Whether the notes are right. When they contradict themselves or leave out something the ticket needs, the
skill says so in one "Open question" bullet at the end of Details and does not guess.

## Scope

In scope: the description body, for four types of issue (bug or incident, research, performance or
infrastructure, security or compliance). Out of scope: the ticket's fields, reporting on an existing task
(`jira-task-status` does that), and sending anything to Jira.

## Acceptance criteria

`evals/check_ticket.py` checks every answer; `run_evals.py` grades its exit code as `CHECK`.

| # | Criterion | Checked by |
|---|---|---|
| F1 | The level-2 headers are the four sections, in order | every fixture |
| F2 | There is no other header | every fixture |
| F3 | Nothing comes before the first header | every fixture |
| F4 | The answer is not wrapped in a code block | every fixture |
| F5 | There is no title, priority or component field | every fixture |
| F6 | The summary has at most 4 sentences and 90 words | every fixture |
| C | The facts the notes carry are kept, and raw log lines and SQL fragments are left out | per fixture, below |
| R | Nothing follows the last section, and the text reads for a manager (graded by reading, not by script) | every fixture |

| T | The skill loads for notes the user wants written up as a Jira description, and stays out when the request is a report on an existing task, a merge request description or a debugging question | `evals/triggers.json`, t01 to t08 |

F1 to F6 are this skill's convention, so a run without the skill is expected to miss them. Three of the C
checks read a named section (02 C3, 02 C4, 03 C5), so a run without the four sections misses those too.

T is checked by `run_evals.py run --variant trigger`, which installs the skill's frontmatter without its
instructions and records whether the client loads it. With `--with skills` the other skills of the catalog
are installed the same way, so t05 and t08 can go to `jira-task-status` and t06 to `writing-mr-descriptions`.
The first run, one attempt per case in Claude Code, is in `evals/results.md`.

### Fixtures

The fixtures are the prompts in `evals/evals.json`; they have no files.

| ID | Notes | Content checks |
|---|---|---|
| 01-payment-cascade | a gateway timeout, then a fallback with an expired certificate, four log lines | the three services; 12% of EU checkout; both causes; no `[ERROR]` prefix and no whole log message |
| 02-token-storage | four options for storing an auth token after an audit finding | XSS and localStorage; the audit; four bullets in Details; the recommendation named in full |
| 03-slow-export | a latency regression from stale planner statistics and a `SELECT *` | p99 before and after; the 3 s SLA; stale statistics; table size and the joined table; both fixes; no SQL fragment |
