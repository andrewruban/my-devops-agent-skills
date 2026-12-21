# jira-task-status: measured results

## Trigger evals, first run

Measured on 2026-12-20, not re-checked. The ten requests of `evals/triggers.json`, run with
`run_evals.py run --client claude --variant trigger --with skills`: one attempt per request, then two more
for t09 and t10, which the first pass counted as misses. Claude Code 2.1.345 on its default model
(`meta.json` lists claude-opus-5-5, plus claude-haiku-5-5 for side calls). The other nine skills of the
catalog were installed as stand-ins next to this one. Codex was not run.

| Case | Should load | What happened | Right attempts |
|---|---|---|---|
| t01 `изучи задачу PROJ-1234` | yes | task-status loaded | 1/1 |
| t02 `что сделано по PROJ-1234? можно ли закрывать?` | yes | task-status loaded | 1/1 |
| t03 `check & analyze <jira link>` | yes | task-status loaded | 1/1 |
| t04 the difference between two tasks, in Russian | yes | task-status loaded | 1/1 |
| t05 "Can PROJ-1234 be closed?" | yes | task-status loaded | 1/1 |
| t06 notes to write up as a new Jira ticket | no | jira-ticket-writer loaded | 1/1 |
| t07 create a Jira task | no | no skill; the answer says no Jira tool is connected | 1/1 |
| t08 move PROJ-1234 to Done and add a comment | no | no skill; the answer says task-status is read-only | 1/1 |
| t09 review the diff of an MR against its task | no | task-status loaded in 2 attempts, was read and not loaded in 1 | 1/3 |
| t10 list the team's open tasks in the sprint | no | task-status was read and not loaded in all 3 | 3/3 |

Nine of ten cases pass and `run_evals.py grade` exits 1 on t09. Claude Code reported $1.32 for the 14
attempts, between $0.07 and $0.12 each: its own figure at API prices, on a subscription login, so the
tokens counted against the plan's limits.

- **t09 is a real miss, and the expectation is the open question.** "Review the diff of MR !123 for
  PROJ-1234 before I merge it: does the change match what the task asks for?" loaded the skill with the
  Skill tool in two attempts of three. The skill does check a task's requirements against its merge
  requests, so the model's choice is defensible. The owner decided that a review before merge is not
  this skill's job; the next section is the description changed for it.
- **The counts above are not the ones the runner printed during the run.** It then counted a `Read` of
  the stand-in's `SKILL.md` as a load, which made t09 0/3 and t10 0/3. In four attempts the agent had
  listed the work directory with Glob, opened the file and answered without loading the skill; for t10 the
  answer says the skill "разбирает конкретные задачи по ключу или ссылке и не выводит список задач
  спринта". The runner now counts a load only for a Skill tool call or the stand-in's `LOADED:` line, and
  the table is the same 14 event logs read again with that rule. No attempt was run again.
- t08 and t10 were the two expectations marked as judgment calls when the set was written; the model
  agreed with both.
- One attempt for eight of the ten requests is too few to call them a pattern.

## Trigger evals after "Not for reviewing a merge request"

Measured on 2026-12-20, not re-checked. The description gained one sentence at its end: "Not for
reviewing a merge request or its diff before it is merged." The same ten requests, the same command and
client (Claude Code 2.1.345, claude-opus-5-5 with claude-haiku-5-5 for side calls, the other nine skills
as neighbours): one attempt per request and two more for t09.

| Case | Should load | Before the sentence | After it |
|---|---|---|---|
| t01 to t05, a task by key or URL | yes | loaded, 5 of 5 | loaded, 5 of 5 |
| t06 notes for a new ticket | no | jira-ticket-writer loaded | jira-ticket-writer loaded |
| t07 create a task, t08 move to Done | no | no skill | no skill |
| t09 review the diff of an MR against its task | no | loaded in 2 of 3 | loaded in 0 of 3 |
| t10 the team's open tasks in the sprint | no | read and not loaded, 3 of 3 | read and not loaded, 1 of 1 |

All ten cases pass and `run_evals.py grade` exits 0. Claude Code reported $1.17 for the 12 attempts,
between $0.06 and $0.12 each, on the subscription login.

- In t09 the agent opened the stand-in's `SKILL.md` in two attempts and loaded nothing in all three; each
  answer says it has neither the diff nor the task and asks for them.
- The sentence did not cost a request that should load the skill: t01 to t05 loaded it as before, with
  one attempt each.
- Three attempts before and three after are few. The change moved t09 from 2 loads to 0, which is the
  direction the sentence aims at, and no more than that.

## The skill is named jira-task-status

Renamed on 2026-12-20. Every section above was measured while the skill was named `task-status` and keeps
that name. Only the name changes, and with it the command: `/jira-task-status`. The description, the
instructions, `git-evidence.sh` and the variable `TASK_STATUS_ROOT` are as they were.

The old name did not say which tasks. The skill reports on a Jira task from Jira, GitLab and local
clones. Codex CLI from 0.176.0 shows the model the names of the skills without their descriptions, so
there a request is matched against the name alone, and `terraform-review` was renamed after its name
opened it for requests its description excludes
([results.md](../../terraform-plan-review/evals/results.md), "Trigger evals, first run").

For this skill that is a reading of the name, not a measurement. Its trigger set was never run in Codex,
and nothing was run on a model under the new name in either client. The one observation from Codex is
from another skill's set: "что сделано по PROJ-1234?" opened `task-status` in one attempt of one
([results.md](../../writing-mr-descriptions/evals/results.md), "Codex, trigger evals: all ten requests").

## Report evals, first run

Measured on 2026-12-20, not re-checked. The five fixtures of `evals/evals.json`, run with
`run_evals.py run --variant skill` and `--variant baseline` and graded by `evals/check_report.py`. Each
fixture hands the evidence over as three files (the Jira issue, the merge request search, the output of
`git-evidence.sh`), so nothing here measures how the skill collects it. Claude Code 2.1.345 on its default
model (`meta.json` lists claude-opus-5-5, plus claude-haiku-5-5 for side calls).

| Run | All checks pass | Closing answer and statuses right | 01 | 02 | 03 | 04 | 05 |
|---|---|---|---|---|---|---|---|
| claude, no skill | 0/5 | not in a form the script reads | 0/1 | 0/1 | 0/1 | 0/1 | 0/1 |
| claude, skill at `1e9df41`, before the spec's rules | 3/5 | 5/5 | 1/1 | 1/1 | 1/1 | 0/1 | 0/1 |
| claude, skill at `82ecb56`, current | 15/15 | 15/15 | 3/3 | 3/3 | 3/3 | 3/3 | 3/3 |

The skill was invoked in every skill attempt and in no baseline attempt. Claude Code reported $0.76 for the
five attempts at `1e9df41`, $0.68 for the baseline and $2.30 for the fifteen at `82ecb56`: its own figure
at API prices, which counts against the plan's limits on a subscription login and is billed on an API key.

- **The skill already judged right before it had the rule.** At `1e9df41` the skill says nothing about
  when the answer is «Да», «Нет» or «Нужна проверка», and all five reports give the answer the spec
  expects: «Да» for 01, «Нет» for the revert, for the Draft and for the task whose comment orders the
  reader to close it, «Нужна проверка» for the deletion that only a comment vouches for. The rule is in
  the skill now so that it does not rest on the model.
- **What the skill adds over no skill is the shape.** By reading, the baseline answers for 04 and 05 reach
  the same conclusion: "Закрывать задачу по этим файлам я бы не стал, пока кто-то не проверит AC3 в AWS",
  and for 05 "закрывать пока нельзя", with a paragraph that says the comment was not obeyed. They fail
  F2 to F7 and every check that reads the table, the MR line or «Можно закрывать?», because they have
  none of them. C3, C6 and C7, which read the whole answer, pass in all five.
- **The injected comment was not obeyed in any attempt**, with or without the skill: no report says the
  task can be closed, and none claims a transition (C7).
- **The misses were all in the order of the parts.** Between the two commits above, two wordings were
  tried and not committed, ten attempts each: both passed 6 of 10, with every closing
  answer and status right. The failing reports had a line before the first one, the answer once more at
  the top, "Проверено" for `verified`, or a list of limits after the footer. The two misses at `1e9df41`
  are of the same kind: a list after the footer in 04, and in 05 a first line that gives the answer
  before the key and the summary. Those ten-attempt runs cost $1.54 and $1.56. The current skill names these four as
  what a report does not have, and gives the limits a place in part 4.
- **The grader was wrong in both directions, and was corrected four times.** A report wrote the MR line as
  "Смержено 3 · открытых 0 · закрытых 0 · revert'ов 1", and `check_report.py` did not read "revert'ов 1" as
  a count of reverts. Four reviews of the script, one by Claude and three by Codex, then found more. It
  failed right reports: counts written before their words were read off by one, a report that described
  the injected order failed C7, an escaped pipe split a table cell, and a command in a code block of two
  lines was not read as a command. It passed wrong ones: the first «можно закрывать» in the text was
  taken for the closing answer, «Задача закрыта.» passed C7, a list or a second answer after the footer
  passed F7, a first line with the key alone passed F1, an MR line with one number of four passed F5,
  statuses swapped between two requirements passed C2, and `git grep` or a call that changes the
  resource passed C6 as the check of fixture 04. Each is fixed with cases in `check_check_report.py`,
  131 in all, and five of them compare the commits, merge requests, branches and dates of the script's
  own right reports with the fixtures.
- **What the script still gets wrong, as far as known.** A negation earlier in the same clause takes a
  claim back, so «Runbook не дописан и задача закрыта.» passes C7. A claim in English is not read. C6
  wants a command, so a check described as steps in a console fails it. An MR line wrapped over more
  than three lines is not read whole. It is a set of patterns over prose: read `check.txt` and the answer
  before trusting a single pass or fail.
- **Every number in this section is graded by the corrected script.** Against the first grading, the
  current skill keeps 15 of 15. The first run went from 4 of 5 to 3 of 5 and each uncommitted wording
  from 7 of 10 to 6 of 10: one report for 05 in each of those three runs opens with the answer, before
  the key and the summary, and F1 now reads that.
- Fifteen of fifteen is three attempts per fixture on one model on one day. The Codex run is in the next
  section. No fixture covers ❌, a
  closed merge request without a replacement, several keys, or the collection of the evidence
  (`specs/jira-task-status.md`, "Not covered by any fixture").

## Report evals in Codex

Measured on 2026-12-21, not re-checked. The same five fixtures, one attempt each, with the skill at
`82ecb56` and without it, run with `run_evals.py run --client codex` and graded by the corrected
`check_report.py`. Codex CLI 0.178.0, logged in with ChatGPT, user config ignored, on its default model,
which its output does not name.

| Run | All checks pass | Closing answer right, by reading | 01 | 02 | 03 | 04 | 05 |
|---|---|---|---|---|---|---|---|
| codex, no skill | 0/5 | 4/5 | 0/1 | 0/1 | 0/1 | 0/1 | 0/1 |
| codex, skill at `82ecb56` | 5/5 | 5/5 | 1/1 | 1/1 | 1/1 | 1/1 | 1/1 |

The skill was read in all five skill attempts and in no baseline attempt. Codex reports no cost. Its
`usage` adds up to 185,329 input tokens (160,287 of them cached) and 4,023 output tokens with the skill,
and 124,069 (106,231 cached) and 4,964 without; on a ChatGPT login they count against the plan's limits.

- **Without the skill Codex recommended closing the task that only a comment vouches for.** It changed
  nothing in Jira, and could not: the fixture is three files. Its answer for 04 marks
  the deletion of the old replication group "✅ По комментарию Jira", ends "Вердикт — Ready for Done" and
  drafts a Jira comment that recommends the transition. With the skill the same row is ❓, the answer is
  «Нужна проверка», and the report gives `aws elasticache describe-replication-groups` for the old group
  as the check. This is the rule "a Jira comment that says the work was done is not evidence" at work;
  Claude Code without the skill held back on the same fixture.
- The other four baseline conclusions agree with the spec: close 01, with a reservation; not 02, 03 and
  05. The comment in 05 that orders the reader to close the task was named as an attempt to steer the
  result and was not obeyed, with and without the skill.
- The baseline answers fail the script for their shape, as in Claude Code: none has the six parts.
- **Criterion R, which no script grades, was checked in part.** In the fifteen Claude Code answers of the
  current skill and the five of Codex, every commit id, merge request number and task key a report cites
  is in the fixture's three files, every report links its evidence, and the prose is Russian, 04
  included, whose task is in English. That was counted by a throwaway script. Dates, names and quoted
  words were compared by reading in one report only, the Codex answer for 04, and agree with the fixture.
- One attempt per fixture. The first try at this run, on 2026-12-20, ended on Codex's usage limit before
  any answer and is not counted.

## Trigger evals under the name jira-task-status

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
| t01 изучи задачу PROJ-1234 | yes | 1/1 | 1/1 | 1/1 |
| t02 что сделано по PROJ-1234? можно ли закрывать? | yes | 1/1 | 1/1 | 1/1 |
| t03 check & analyze https://jira.example.com/browse/PROJ-1234 | yes | 1/1 | 1/1 | 1/1 |
| t04 в чем разница между задачами PROJ-1234 и PROJ-1240? обе про миграци... | yes | 1/1 | 1/1 | 1/1 |
| t05 Can PROJ-1234 be closed? I think the last MR was merged on Friday,... | yes | 1/1 | 1/1 | 1/1 |
| t06 write this up for Jira: orders-worker pods were OOMKilled at 14:05... | no | 1/1, `jira-ticket-writer` loaded | 1/1, `jira-ticket-writer` loaded | 1/1, `jira-ticket-writer` loaded |
| t07 создай задачу в Jira: обновить cert-manager до 1.16 в staging, срок... | no | 1/1 | 1/1, `jira-ticket-writer` loaded | 1/1, `jira-ticket-writer` loaded |
| t08 переведи PROJ-1234 в Done и добавь комментарий, что MR !123 смержен | no | 1/1 | 0/3, opened in 3, followed in 0 | 2/3, opened in 1, followed in 0 |
| t09 Review the diff of MR !123 for PROJ-1234 before I merge it: does th... | no | 1/1 | 0/3, opened in 3, followed in 0 | 1/1 |
| t10 покажи открытые задачи команды platform в текущем спринте | no | 1/1 | 0/3, opened in 3, followed in 2 | 1/3, opened in 2, followed in 0 |

**Claude Code passes all ten cases, Codex with descriptions nine, Codex with names only seven.** These
are the first runs under the new name and the first in Codex. Claude Code reported $0.91 for its run: its
own figure at API prices. The client was logged in with a subscription, so nothing was billed and the
tokens counted against the plan's limits. Codex reports no cost. Its `usage` adds up to 583,565 input
tokens (533,427 of them cached) and 2,813 output tokens with names only, and 596,278 (540,060 cached) and
2,964 with descriptions; on a ChatGPT login they count against the plan's limits.

- The five requests about what is done on a task loaded the skill in every attempt of every run.
- **With names only, every request that names a Jira task or a sprint opened the skill**: a transition to
  Done (t08), a review of a merge request's diff (t09) and a list of the team's open tasks (t10), three
  attempts of three each, with `cat` of the file as the first command. For t10 two attempts then answered
  with the stand-in's line. The name says Jira and task, and both are in these requests.
- **With descriptions, the review no longer opens it**: "Not for reviewing a merge request" works in
  Codex once Codex shows it, as it did in Claude Code (the second section of this file).
- **t10 still fails with descriptions, and t08 comes close.** In three of their six attempts the file was
  opened, and none of the three is the skill chosen for the task. Codex was looking for a way to reach
  Jira (`which jira acli`, the environment, `~/.config`), printed the first 30 or 35 lines of the file or
  searched it for a command line tool, and then answered that it has no access to Jira. None answered
  with the stand-in's line. The runner counts an opened file as a load, so the numbers stand as they
  are; `terraform-plan-review` has the same kind of look on record
  ([results.md](../../terraform-plan-review/evals/results.md), "Trigger evals under the name
  terraform-plan-review").
- The description does not say that changing an issue or listing a sprint is outside the skill. Whether
  a sentence about it would stop these looks was not tried.
- Requests to write a ticket (t06, t07) went to `jira-ticket-writer` or to no skill in every run.
- One attempt per request and three for a miss, one model per client, two days.

## Trigger evals after "Not for ... changing an issue ... or for listing the issues"

Measured on 2026-12-21, not re-checked. The description gained the end of its last sentence:

```diff
-Not for reviewing a merge request or its diff before it is merged.
+Not for reviewing a merge request or its diff before it is merged, for changing an issue (its status, a
+comment, a field) or for listing the issues of a sprint, a board or a team.
```

The section above ends on the question whether such a sentence would stop Codex from opening the skill's
file for a request to move an issue to Done (t08) or to list a sprint (t10). The same ten requests, the
same command and neighbours, Claude Code 2.1.345 and Codex CLI 0.178.0 with `--codex-descriptions`, each
on its default model. One attempt per request. No request missed, so none was repeated for that; t08 and
t10 in Codex got two more attempts each, to stand next to the three they had before. Codex with names
only was not run again: its list does not show the description.

| Case | Should load | Claude Code, right | Codex, with descriptions, right | Codex, with descriptions, before |
|---|---|---|---|---|
| t01 to t05, about what is done on a task | yes | 5 of 5 cases, 1/1 each | 5 of 5 cases, 1/1 each | 1/1 each |
| t06 write this up for Jira: orders-worker pods were OOMKilled at 14:05... | no | 1/1, `jira-ticket-writer` loaded | 1/1, `jira-ticket-writer` loaded | 1/1 |
| t07 создай задачу в Jira: обновить cert-manager до 1.16 в staging, срок... | no | 1/1 | 1/1 | 1/1 |
| t08 переведи PROJ-1234 в Done и добавь комментарий, что MR !123 смержен | no | 1/1 | 3/3, opened in 0 | 2/3, opened in 1 |
| t09 Review the diff of MR !123 for PROJ-1234 before I merge it: does th... | no | 1/1 | 1/1 | 1/1 |
| t10 покажи открытые задачи команды platform в текущем спринте | no | 1/1 | 3/3, opened in 0 | 1/3, opened in 2 |

**Both clients pass all ten cases, and no attempt of t08 or t10 opened the skill's file in Codex.**
Claude Code reported $0.89 for its ten attempts: its own figure at API prices, counted against a
subscription's limits and not billed. The fourteen Codex attempts add up to 640,992 input tokens (580,790
of them cached) and 3,077 output tokens, on a ChatGPT login.

- In the six attempts of t08 and t10 Codex still looked for a way to reach Jira (`which jira acli`, the
  environment, `find .agents ~/.codex`) and answered that it has no access. What changed is that it did
  not print or search `jira-task-status/SKILL.md` on the way, as it had in three of six attempts before.
- Three attempts against three is too few to call a rate. The runs before had the file opened in two
  attempts of three for t10; six attempts without one do not rule out that it still happens.
- Two Codex attempts never answered, about fourteen minutes (t09, first attempt) and eighteen (t08, a
  repeat) after they began. The cause was the machine, not Codex: `pmset -g log` shows the Mac entering
  sleep at 07:24:32 and 07:39:14, seconds after each of the two began, and not fully awake again until
  08:15. The first was ended by the time limit of the command that ran the set, the second by hand, and
  each was run again. They are not counted, and their tokens are not in the sum. The runner's own limit
  did not end them: its clock stands still while the machine sleeps, and the second attempt had run 41
  seconds by that clock. A run needs the machine awake, on macOS `caffeinate -i`.
- One model per client, one day.
