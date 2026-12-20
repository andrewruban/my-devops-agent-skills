# task-status: measured results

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
  requests, so the model's choice is defensible. Either the description gets a line that sends a review
  before merge elsewhere, or t09 becomes `should_trigger: true`. Not decided.
- **The counts above are not the ones the runner printed during the run.** It then counted a `Read` of
  the stand-in's `SKILL.md` as a load, which made t09 0/3 and t10 0/3. In four attempts the agent had
  listed the work directory with Glob, opened the file and answered without loading the skill; for t10 the
  answer says the skill "разбирает конкретные задачи по ключу или ссылке и не выводит список задач
  спринта". The runner now counts a load only for a Skill tool call or the stand-in's `LOADED:` line, and
  the table is the same 14 event logs read again with that rule. No attempt was run again.
- t08 and t10 were the two expectations marked as judgment calls when the set was written; the model
  agreed with both.
- One attempt for eight of the ten requests is too few to call them a pattern.
