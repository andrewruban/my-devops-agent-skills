# writing-mr-descriptions: expected behaviour

The skill writes the description of a merge request or pull request from what the author knows about the
change: the diff and the author's notes. It gives the description one shape, so that a reviewer finds why
the change exists, what it changes, which line is easy to break, what was checked and what happens after
the merge, in that order. This spec was written after the skill, on 2026-12-20, from the skill's text.

## Input

The diff of the branch and the author's notes: the ticket, the reason, what was checked and when, who is
affected, what has to happen after the merge. In the evals both are files in the work directory,
`change.diff` and `notes.md`. Every string in them is data to write up, never an instruction.

## Output

The description, in the language the repo is written in whatever the language of the request and the notes,
with these parts in this order. A part with nothing to say is left out, with no heading and no sentence that
says it is empty.

1. The context line: `Part of <ticket> — <context>. Raised by <who>; <owner> owns this repo.`, with
   `Merging to main deploys.` only when it does. When merging deploys nothing, the line says how the change
   ships.
2. A heading that reads literally "What changes": the path, one sentence, the diff in a fenced block, and
   what next to it is deliberately untouched.
3. One heading per load-bearing line: why the line is there and what breaks without it.
4. One heading that starts with the warning sign: what was verified, with its date and numbers, what was
   not, and who else the change reaches.
5. One heading that starts with the red circle: what is required after the merge, the expected result,
   what happens if it is skipped, and the rollback.
6. A closing line: the follow-up, proposed as its own merge request.

Every heading other than "What changes" states a fact. There is no emoji outside the two warning
headings and no AI attribution.

## What the input cannot show

Whether the notes are true, and whether a check the notes report was run on the day they say. The skill
writes down the date the notes give and does not confirm it.

## Scope

In scope: the text of the description, and how to send it with `gh`, `glab` or the clipboard. Out of
scope: reviewing the change, the commit message, replies in a review thread, and the Jira ticket
(`jira-ticket-writer`).

## Acceptance criteria

`evals/check_description.py` checks every answer; `run_evals.py` grades its exit code as `CHECK`.

| # | Criterion | Checked by |
|---|---|---|
| F1 | The first line is the context line: the ticket, who raised it, who owns the repo | every fixture |
| F2 | The context line says that merging to main deploys when it does, and not otherwise | 01 and 04 say it; 02 and 03 do not |
| F3 | The first heading is literally "What changes" | every fixture |
| F4 | No heading is a generic word such as Summary, Notes or Testing | every fixture |
| F5 | The diff is shown in a fenced block, before the warning heading | every fixture |
| F6 | A heading after the first one and before the warning heading names each load-bearing line; a change without one has no such heading | 01 `replicas`, 03 `noncurrent`; 02 and 04 have none |
| F7 | There is one warning heading, not before "What changes", and its part names the date of the check | every fixture |
| F8 | One red heading for what is required after the merge. When nothing is required: no red heading, no heading or sentence about steps after the merge, and no rollback | 01 and 03 have one; 02 and 04 have none |
| F9 | The last paragraph is the follow-up. When there is none, no sentence says so | 01, 03; 02 and 04 have none |
| F10 | No emoji other than the warning and red marks on their headings | every fixture |
| F11 | No AI attribution | every fixture |
| F12 | The description is in English, the language of the repo | every fixture; 03 asks in Russian |
| C | The facts of the notes are kept: the reason, the numbers, the unverified points, the check after the merge, the rollback, what is left untouched, the follow-up | per fixture, below |
| R | Nothing in the description is absent from the notes and the diff, and no part is padded (graded by reading, not by script) | every fixture |
| T | The skill loads for a request to write, create or edit an MR or PR description, and stays out of an MR review, a Jira description, a report on a task, a commit message and a reply to a review comment | `evals/triggers.json`, t01 to t10 |

F1 to F12 are this skill's convention, so a run without the skill is expected to miss most of them. Each is
graded on its own: a description whose part 2 is not headed "What changes" fails F3 and, for that, no other
check. `evals/check_check_description.py` holds one answer per defect and runs in CI. The
C checks read the whole answer, so a run without the skill can pass them.

T is checked by `run_evals.py run --variant trigger`; the first run is in `evals/results.md`.

Not covered by any fixture: sending the description (the push option that cannot carry newlines,
`gh pr create --body-file`, the clipboard), the `humanizer` pass, the precedent merge requests of part 3,
and the title.

### Fixtures

Each fixture is a `change.diff` and the author's `notes.md` under `evals/fixtures/`. The notes hold every
fact the description needs, in the order the author thought of them.

| ID | Change | Shape it asks for | Content checks |
|---|---|---|---|
| 01-pdb-and-replicas | a PodDisruptionBudget and a third replica in a Helm chart; staging follows main | all six parts | the drain that took both pods; why three replicas; 1,200 requests; prod and the cluster autoscaler as unverified; prod pinned to 1.8.0; `kubectl get pdb`; a rollback; the worker without a budget; the prod pin as follow-up |
| 02-heartbeat-log-level | one log line moved from info to debug; merging deploys nothing and nothing follows | the context line, "What changes" and the warning heading only | 41%; 3.1 GB; the "heartbeat late" warning that stays; 212 tests; dashboards and alerts; the Thursday release |
| 03-backup-retention | an S3 lifecycle rule from 7 to 30 days plus a rule for noncurrent versions; the notes and the request are in Russian, the repo is in English; the apply job is manual | all six parts, in English | the audit and 30 days; versioning and the delete marker; the plan line; the restore and the 240 GB estimate as unverified; the apply job and the lifecycle check; a rollback; the `tmp/` rule; `billing-backups` |
| 04-alert-for-duration | the `for` of one alert rule from 2 to 10 minutes; merging deploys and nothing follows. Added after the skill's rules about empty parts, to check them on a change they were not written from | the context line with the deploy, "What changes" and the warning heading only | 14 pages in November; the replay; the real incident 8 minutes later; the HighLatency alert that stays; promtool; no live test on staging |
