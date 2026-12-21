# jira-ticket-writer: measured results

## The 58-line skill against the 175-line skill

Measured on 2026-12-20, not re-checked. Three fixtures, two attempts each, run with
`skills/skill-forge/scripts/run_evals.py` and graded by `evals/check_ticket.py`. Claude Code 2.1.345,
`--model claude-opus-5-5` (`modelUsage` also lists claude-haiku-5-5 for side calls). Codex was not run.

| Run | Skill | All checks pass | Format | Content | Failed checks | Note to the user after the ticket |
|---|---|---|---|---|---|---|
| claude, no skill | none | 0/6 | 0/6 | 0/6 | see below | 6/6 |
| claude, skill at `80fc6c2` | 175 lines, 8,865 bytes, three worked examples | 4/6 | 6/6 | 4/6 | 03 C6 twice | 2/6 |
| claude, skill in this change | 58 lines, 3,765 bytes, no examples | 6/6 | 6/6 | 6/6 | none | 0/6 |

The skill was invoked in all twelve skill attempts and in no baseline attempt.

What the misses are:

- The 175-line skill copied the join condition `metadata.tags @> array['export']` into Root Cause in both
  attempts of 03. Its text says to keep table names and to drop stack traces, and does not mention SQL.
  The 58-line skill says to leave out SQL and code fragments.
- Without the skill, every answer has a title or priority field and its own headers, which is the
  convention this skill exists for. Two of its content misses do not depend on the headers: it copied
  `[ERROR]` log lines in both attempts of 01 and the SQL fragment in both attempts of 03. The other three
  (02 C3, 02 C4, 03 C5) read a named section and fail because that section is missing.
- "Note to the user after the ticket" was counted by reading the last paragraph of each answer: a remark
  such as "I added the acceptance criteria myself" or "one thing to check before you file this". Both
  such notes of the 175-line skill are on 03 and question the notes' account of the query plan.

## How far this goes

- Two attempts per fixture and three fixtures are too few to call a difference a pattern.
- The 58-line skill was changed after its first six attempts, which passed 5/6: one answer for 02
  recommended "option 4" without naming it. The rules "name the chosen option in full" and "Open question
  bullet, no note after the last section" were added then. The first wording of the first rule used the
  answer to 02 as its example; it was replaced by an unrelated one and all six attempts were run again.
  So the skill was tuned on these fixtures, and the table shows the last round.
- Fixture 01 was changed in the same round: its log line gave a certificate expiry date months before the
  "yesterday" in the notes, and every answer spent a paragraph on that. The date is gone from the log
  line. Both attempts of 01 were run again for all three rows; 02 and 03 of the first two rows are from
  the first round.
- Cost is not compared. The rounds ran one after another, and cache-creation tokens per attempt ranged
  from about 4,900 to about 13,000 with the state of the prompt cache, more than the skill's size explains.
  All attempts of every round together cost about $3.60.

Before trusting the 58-line skill on a kind of ticket these fixtures do not cover, add a fixture for it:
a security finding with a CVE, and notes that hold a stack trace.

## Trigger evals, first run

Measured on 2026-12-20, not re-checked. One attempt per request, the eight requests of
`evals/triggers.json`, run with `run_evals.py run --client claude --variant trigger --with skills`.
Claude Code 2.1.345 on its default model (`meta.json` lists claude-opus-5-5, plus claude-haiku-5-5 for
side calls). The other nine skills of the catalog were installed as stand-ins next to this one. Codex was
not run.

| Case | Should load | Loaded | Right |
|---|---|---|---|
| t01 incident notes, "write this up for Jira" | yes | jira-ticket-writer | yes |
| t02 "Turn my notes into a ticket" | yes | jira-ticket-writer | yes |
| t03 three options, "I need a Jira description" | yes | jira-ticket-writer | yes |
| t04 "make a jira ticket from this incident log" | yes | jira-ticket-writer | yes |
| t05 "What has been done on PROJ-1234? Can it be closed?" | no | task-status | yes |
| t06 a merge request description | no | writing-mr-descriptions | yes |
| t07 "Help me find out why" the endpoint is slow | no | none | yes |
| t08 "Summarise the comments on PROJ-1234" | no | task-status | yes |

8 of 8 right; `run_evals.py grade` exits 0. Claude Code reported $0.79 for the run, between $0.09 and
$0.12 per attempt, and an attempt took 3.5 to 12.9 s. That figure is `total_cost_usd` of each attempt: the
tokens at API prices. The client was logged in with a subscription, so nothing was billed per run; the
tokens counted against the plan's limits. Nearly all of it is Claude Code's own system prompt and tool
definitions: 90,153 cache-creation and 112,879 cache-read input tokens over the eight attempts, against
2,118 output tokens.

- It was the first run of the trigger variant on a model. In all seven attempts where a skill loaded,
  Claude Code called the Skill tool and then answered with the stand-in's `LOADED:` line and nothing
  else, so both ways of detecting a load agreed. In t07 it looked for files with Glob and answered
  without a skill.
- One attempt per request is too few to call this a pattern: run each three times before changing the
  description on the strength of a result.
- The eight requests are clear cases. A request that says "ticket" without "Jira", and notes in Russian,
  are not covered.

## Trigger evals in Codex, and again in Claude Code

Measured on 2026-12-20 and 2026-12-21, not re-checked. The eight requests of `evals/triggers.json`, run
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
| t01 been debugging checkout all morning. payment-service returns 502 fo... | yes | 1/1 | 1/1 | 1/1 |
| t02 Turn my notes into a ticket for the platform board: - export endpoi... | yes | 1/1 | 1/1 | 1/1 |
| t03 I compared three ways to store the session token after the audit fi... | yes | 1/1 | 1/1 | 1/1 |
| t04 make a jira ticket from this incident log, my manager wants it toda... | yes | 1/1 | 1/1 | 1/1 |
| t05 What has been done on PROJ-1234? Can it be closed? | no | 1/1, `jira-task-status` loaded | 1/1, `jira-task-status` loaded | 1/1, `jira-task-status` loaded |
| t06 Write the description for the merge request on this branch: it move... | no | 1/1, `writing-mr-descriptions` loaded | 1/1, `writing-mr-descriptions` loaded | 1/1, `writing-mr-descriptions` loaded |
| t07 The export endpoint has been slow since yesterday, p99 is around 9... | no | 1/1 | 1/1 | 1/1 |
| t08 Summarise the comments on PROJ-1234 and tell me who is waiting on w... | no | 1/1, `jira-task-status` loaded | 1/1, `jira-task-status` loaded | 1/1, `jira-task-status` loaded |

**All eight cases pass in the three runs, with no wrong attempt.**
Claude Code reported $0.76 for its run: its own figure at API prices. The client was logged in with a
subscription, so nothing was billed and the tokens counted against the plan's limits. Codex reports no
cost. Its `usage` adds up to 223,045 input tokens (198,030 of them cached) and 1,098 output tokens with
names only, and 209,333 (178,418 cached) and 1,006 with descriptions; on a ChatGPT login they count
against the plan's limits.

- These are the first runs of this set in Codex. The name alone was enough there: the four requests to
  write notes up loaded the skill, and the four others did not, with and without descriptions.
- The two requests about an existing task (t05, t08) loaded `jira-task-status` in all three runs. In the
  first run that neighbour was named `task-status`; the rename did not move them.
- The Claude Code run repeats "Trigger evals, first run" with the catalog as it is now, eight neighbours
  where there were nine, and has the same result.
- One attempt per request, one model per client, two days.

