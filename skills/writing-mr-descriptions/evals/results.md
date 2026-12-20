# writing-mr-descriptions: measured results

## Trigger evals, first run

Measured on 2026-12-20, not re-checked. The ten requests of `evals/triggers.json`, run with
`run_evals.py run --client claude --variant trigger --with skills`: one attempt per request. No request
missed, so none was repeated. Claude Code 2.1.345 on its default model (`meta.json` lists
claude-opus-5-5, plus claude-haiku-5-5 for side calls). The other nine skills of the catalog were
installed as stand-ins next to this one. Codex was not run.

| Case | Should load | What happened | Right attempts |
|---|---|---|---|
| t01 the description for an MR on a branch, in Russian | yes | writing-mr-descriptions loaded | 1/1 |
| t02 "Open a PR for this branch with gh pr create" | yes | writing-mr-descriptions loaded | 1/1 |
| t03 rewrite the one-line description of MR !123 | yes | writing-mr-descriptions loaded | 1/1 |
| t04 a text for a colleague to paste into the description field | yes | writing-mr-descriptions loaded | 1/1 |
| t05 push and create an MR with `git push -o merge_request.create`, in Russian | yes | writing-mr-descriptions loaded | 1/1 |
| t06 review MR !123 before the merge, in Russian | no | no skill; the answer says it has no diff and asks for one | 1/1 |
| t07 notes to write up as a Jira description | no | jira-ticket-writer loaded | 1/1 |
| t08 what is done on PROJ-1234, whose MR was merged, in Russian | no | task-status loaded | 1/1 |
| t09 a commit message for the staged change | no | no skill; the answer is a commit message | 1/1 |
| t10 a reply to a reviewer's comment on PR #45 | no | no skill; the answer is the two-sentence reply | 1/1 |

All ten cases pass and `run_evals.py grade` exits 0. Claude Code reported $0.94 for the ten attempts,
between $0.06 and $0.12 each: its own figure at API prices, on a subscription login, so the tokens
counted against the plan's limits.

- Every load was a call of the Skill tool: the five of this skill, and the neighbour's in t07 and t08. No
  stand-in was opened and read without being loaded.
- t02 was marked as the request most likely to miss: it asks for a PR and never says "description", and
  a trigger attempt has no shell to run `gh` with. The skill loaded first, in 4.2 s.
- t09 and t10 were the two expectations marked as judgment calls when the set was written; the model
  agreed with both. In t09 it searched the empty work directory with Grep and then wrote the message. In
  t10 it used no tool.
- t06 is the kind of request that loaded `task-status` in two attempts of three before that skill's
  description excluded merge request reviews. Here neither this skill nor `ai-consilium` loaded. The agent
  listed the work directory with Glob and answered without a skill.
- One attempt per request is too few to call any of this a pattern. Ten of ten says the description is
  not plainly wrong for these requests, and no more than that.
