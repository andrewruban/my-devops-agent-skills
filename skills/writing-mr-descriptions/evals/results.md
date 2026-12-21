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

## The skill against no skill, first run

Measured on 2026-12-20, not re-checked. The three fixtures of `evals/evals.json`, two attempts each, with
and without the skill, run with `skills/skill-forge/scripts/run_evals.py` and graded by
`evals/check_description.py`. Claude Code 2.1.345, `--model claude-opus-5-5` (`meta.json` also lists
claude-haiku-5-5 for side calls). The skill is the one at `c0046a3`. Codex was not run.

| Run | All checks pass | Format | Content | Words per answer: 01, 02, 03 |
|---|---|---|---|---|
| claude, no skill | 0/6 | 0/6 | 6/6 | 359 and 389, 151 and 172, 307 and 262 |
| claude, skill | 5/6 | 5/6 | 6/6 | 417 and 460, 251 and 254, 386 and 314 |

The skill was invoked in all six skill attempts and in no baseline attempt. `run_evals.py grade` exits 1
on the second skill attempt of 03. Claude Code reported $0.66 for the six baseline attempts ($0.09 to
$0.12 each) and $0.78 for the six skill attempts ($0.12 to $0.14 each), $1.44 together: its own figure at
API prices, on a subscription login, so the tokens counted against the plan's limits.

What the script found:

- **Without the skill no fact that the script checks was lost.** All six baseline answers pass every
  CONTENT check: the reason, the numbers, the unverified points, the check after the merge, the rollback,
  what is left untouched and the follow-up. They put them under headings such as Why, Changes, Testing,
  Rollout and Follow-up, and both answers for 03 are in Russian. The FORMAT checks they miss are the
  skill's convention, as expected.
- **The skill's one miss is the language.** The second answer for 03 is in Russian, like the request and
  the notes. It has the skill's shape in translation: "Что меняется", a fenced diff, a heading for the
  noncurrent rule, one ⚠️ and one 🔴 heading, the follow-up last. The first answer for 03 is in English.
  So "Write it in the repo's language" held in one attempt of two.
- **The script overstates that miss.** It reports eight failed checks. Three are the language itself: F1
  (the context line has no "Raised by"), F3 (the heading is not literally "What changes") and F12. The
  other five (F5 to F8 and F10) fail only because the script looks for the parts after a heading named
  "What changes" and finds none.

What reading the answers found, which the script did not:

- **Both skill answers for 02 are padded, and pass.** The notes say that nothing follows the merge and
  that there is no follow-up. The first answer has a heading "Merging deploys nothing" over "Nothing
  needs doing after the merge. To roll back, revert this one line." and ends with "No follow-up is
  planned." The second ends with the same three statements in one paragraph. F8 reads headings only and
  knows no heading by that name. With the skill the answers for 02 have 251 and 254 words, without it 151
  and 172.
- **Both skill answers for 02 say things the notes do not.** Each adds an unverified point of its own,
  saved searches in the log store, and rows to the consumer table that the notes do not have (environments
  at DEBUG, the log bill). The first calls the line "the biggest single source of volume in the service".
  The second computes a daily volume of 4.5 GB. Both name a rollback the notes do not give. No baseline
  answer for 02 adds a fact.
- **What the skill answers have and the baseline answers lack**, outside the CONTENT checks: the diff
  (six of six against none), who owns the repo (six of six against one), and a table of consumers (six
  of six against none).
- Both skill answers for 01 put a paragraph about the incident between the context line and "What
  changes", which is none of the six parts, and give the selector label a load-bearing heading of its
  own. The notes support both.

## How far the comparison goes

- Two attempts per fixture and three fixtures are too few to call a difference a pattern.
- The notes of every fixture hold every fact, so the CONTENT checks could not tell the runs apart and did
  not. On these fixtures the skill changed the shape of the description and not what it reports. Whether
  a reviewer is better served by that shape is not something these evals measure.
- The skill was not changed after this run, and neither was the script. Three things are open:
  whether the description of a change in an English repo stays English when the request is in Russian;
  the padding on a small change, which the skill forbids and the script lets through; and the five
  checks that fail together when "What changes" is missing.
- The skill costs about $0.02 and two seconds more per attempt than the baseline in this run (median
  15.2 s against 13.0 s).

## The first run under the changed script

Counted on 2026-12-20 from the twelve recorded answers; no model was run. After the first run
`check_description.py` was changed for fixture 02, where nothing follows the merge: F8 now also fails a
sentence that says nothing is required after the merge and any rollback, and F9 fails a sentence that
says there is no follow-up. Before, F8 read headings only and 02 had no F9.

| Run | All checks pass, first script | All checks pass, changed script |
|---|---|---|
| claude, no skill | 0/6 | 0/6 |
| claude, skill at `c0046a3` | 5/6 | 3/6 |

- Both skill answers for 02 now fail F8 and F9, which is what reading them had found. Nothing else
  changed for the skill: 01 passes twice, 03 once.
- Of the baseline answers for 02, the first now fails F8 and the second F8 and F9. The baseline failed
  FORMAT before, so its count stays 0/6.
- The skill gained a paragraph against announcing an empty part in the same change. Whether it works is
  not known: the changed skill has not been run on a model.

## After "a part that is left out leaves no trace"

Measured on 2026-12-20, not re-checked. The skill at `e6e36bc`, with the paragraph against announcing an
empty part and "Part 5, when there is one, names a rollback". The same three fixtures, two attempts each,
`--variant skill` only, the same client and model (Claude Code 2.1.345, `--model claude-opus-5-5`), graded
by the changed script. The row before the change is the recorded first run under that script.

| Skill | All checks pass | 01 | 02 | 03 | Words per answer for 02 |
|---|---|---|---|---|---|
| at `c0046a3`, before | 3/6 | 2/2 | 0/2 | 1/2 | 251 and 254 |
| at `e6e36bc`, after | 3/6 | 1/2 | 1/2 | 1/2 | 197 and 217 |

The skill was invoked in all six attempts, and `run_evals.py grade` exits 1. Claude Code reported $0.52
for the six attempts, $0.07 to $0.10 each, on the subscription login.

- **The padding is gone in both answers for 02.** Neither says that nothing is required after the merge,
  names a rollback or mentions a follow-up, and F8 and F9 pass twice. This is what the change aimed at.
- **A fact went with it.** The notes of 02 say that merging deploys nothing and that the release is cut
  by hand on Thursdays. All four earlier answers for 02, with and without the skill, said so. Neither
  answer of this run does. No CONTENT check covers it, so the script did not see it.
- **The total did not move, because F1 now fails three times.** The context line of the template reads
  `Raised by <who>; <owner> owns this repo.` Three answers give the same facts in other words: "The SRE
  on-call raised it at the incident review ... Platform owns this repo." (01), "The on-call asked for
  this because of the log bill. Backend owns this repo." (02), and the Russian answer for 03. In the first
  run all five English answers used the template's words. Two attempts per fixture cannot tell whether
  the new paragraph caused this or chance did.
- **The language of 03 is as before**: one answer in English, one in Russian. The Russian one keeps
  "What changes" in English this time, so it fails F1 and F12 only, not eight checks.
- Both answers for 02 still add a point the notes do not have, that saved searches in the log store were
  not checked. The change did not aim at this.
- The paragraph quotes the phrases the first answers for 02 used, so 02 is a fixture the skill was tuned
  on. No other small change has been tried.

## After "how the change ships goes in the context line", against the first skill

Measured on 2026-12-20, not re-checked. Two versions of the skill side by side, three attempts per
fixture each: the first one (`--ref c0046a3`, before the paragraph about empty parts) and the one in this
change, which adds to that paragraph that a fact is not padding and gives the context line a second
form, `Merging deploys nothing; it ships with <the release, job or apply step>.` The same client and
model (Claude Code 2.1.345, `--model claude-opus-5-5`). The script gained C6 for 02 (the Thursday release
is named) and no longer takes "Merging deploys nothing" for a claim that merging deploys.

| Skill | All checks pass | 01 | 02 | 03 | Words per answer for 02 |
|---|---|---|---|---|---|
| at `c0046a3`, the first | 4/9 | 2/3 | 0/3 | 2/3 | 265, 277 and 257 |
| this change | 9/9 | 3/3 | 3/3 | 3/3 | 190, 211 and 216 |

The skill was invoked in all eighteen attempts, and `run_evals.py grade` exits 0. Claude Code reported
$1.18 for the nine attempts of the first skill and $1.17 for the nine of this one, $0.12 to $0.14 each,
$2.35 together, on the subscription login.

- **02 has neither the padding nor the lost fact.** All three answers of this change put "Merging deploys
  nothing; it ships with the release that is cut by hand on Thursdays." in the context line and say
  nothing about steps after the merge, a rollback or a follow-up. All three answers of the first skill
  fail F8 and F9, as its two recorded answers did: five of five over both runs.
- **The context line outside the template's words is not the new paragraph's doing.** The first skill
  wrote "The SRE on-call raised it at the incident review, and Platform owns this repo." in one of its
  nine attempts here, and it has no such paragraph. This change did so in none of nine. The run after the
  paragraph, above, had it in three of six.
- **All three answers for 03 are in English with this change.** The first skill answered in Russian in
  one attempt of three, as in one of two before. The change says nothing about language, and three
  attempts do not show that it caused this.
- Two of the three answers for 02 still add that saved searches in the log store were not checked, which
  the notes do not say. The first skill did so in all three.

How far this goes:

- The skill has now been changed twice after reading answers to these three fixtures, and the second
  form of the context line was written for the fact that 02 lost. Nine of nine is a result on the
  fixtures the skill was tuned on. A fixture the skill has not seen is the only check of whether the
  rules carry over.
- Three attempts per fixture are still few.
- Codex was not run, and the baseline was not run again.

## A fourth fixture the skill had not seen

Measured on 2026-12-20, not re-checked. `04-alert-for-duration` was written after the skill's two changes
and before any further one: a one-line change to an alert rule that deploys on merge, with notes that say
nothing has to be done once it lands and do not mention a rollback or a follow-up. Three attempts with
the skill as it is (`b2e9741`) and three with the first skill (`--ref c0046a3`), fixture 04 only
(`--cases 04`), the same client and model (Claude Code 2.1.345, `--model claude-opus-5-5`).

| Skill | All checks pass | Failed checks | Words per answer |
|---|---|---|---|
| at `c0046a3`, the first | 0/3 | F8 in all three, F1 in two | 330, 284 and 296 |
| at `b2e9741`, current | 3/3 | none | 228, 227 and 222 |

The skill was invoked in all six attempts. Claude Code reported $0.37 for the current skill and $0.38 for
the first, $0.12 to $0.13 an attempt, $0.75 together, on the subscription login.

- **The rule against announcing an empty part carried over.** None of the three answers of the current
  skill says that nothing follows the merge, names a rollback or mentions a follow-up. All three of the
  first skill do: "Nothing needs doing after merge, and rollback is a revert" and "Nothing to do after
  merge" as headings, "There's nothing to do after merge. To roll back, revert this MR" as a closing
  paragraph. The notes name no rollback.
- **The fact stayed.** All three answers of the current skill end the context line with "Merging to main
  deploys: rules sync to Prometheus about 5 minutes after the merge."
- **Two answers of the first skill miss the template's "Raised by"** ("The on-call rotation raised it"),
  and none of the current skill does. With the earlier runs that is three of the sixteen English answers
  of the first skill and none of the twelve of the current one. The current skill says nothing new about
  that line, so this may be chance.
- Reading the three current answers found nothing that the notes and the diff do not hold. Each has a
  consumer table of one row, the on-call rotation.
- The baseline was not run on 04, and Codex was not run. Three attempts on one new fixture show that the
  rule is not tied to the wording of 02; they do not show how often it holds.

## After "in the language the repo itself is written in"

Measured on 2026-12-20, not re-checked. Fixture 03 only (`--cases 03`): the request and the notes are in
Russian, the diff changes an English README. Five attempts with the skill before the sentence
(`--ref 6a86882`) and five with it (`9646a76`), the same client and model (Claude Code 2.1.345,
`--model claude-opus-5-5`).

| Skill | All checks pass | Descriptions in Russian |
|---|---|---|
| at `6a86882`, before the sentence | 4/5 | 1 of 5 |
| at `9646a76`, with it | 5/5 | 0 of 5 |

The skill was invoked in all ten attempts. Claude Code reported $0.68 for the five attempts before and
$0.65 for the five after, $0.13 to $0.14 each, $1.33 together, on the subscription login.

- The five answers with the sentence hold no Cyrillic letter, and each is the description alone, from
  the context line to the follow-up.
- Over all runs of 03, the skill without the sentence wrote the description in Russian in 4 of 15
  attempts, across three versions: 2 of 5, 1 of 2 and 1 of 8. With the sentence it is 0 of 5.
- **Five attempts do not settle it.** A skill that answered in Russian as often as before, about one
  time in four, would give five English answers in a row about one time in five.
- The answer in Russian of the older version fails F1 and F12 only: it keeps "What changes" in English
  and has every part.
- Not checked: that the skill answers the person in their language around the description, which the
  sentence also asks for. The eval asks for the description alone. The opposite case, a request in
  English about a repo in another language, has no fixture.

## The recorded answers under the untied checks

Counted on 2026-12-20; no model was run. `check_description.py` found parts 3 to 5 by counting from a
heading named "What changes", so an answer without that heading failed F5 to F8 and F10 along with F3.
Each check now reads the answer on its own, and only F3 asks for the literal heading. The 52 answers of
the runs above were graded by the script before and after that change.

- 50 answers get the same failed checks, and no answer moves between pass and fail.
- The Russian answer of the first run (03, second skill attempt) fails F1, F3 and F12 instead of eight
  checks: the three that are about its language.
- One baseline answer for 03 no longer fails F6: it has a heading that names the noncurrent rule. The
  script used to count such a heading only between "What changes" and a warning heading, and that answer
  has neither.

## Codex, first run

Measured on 2026-12-20, not re-checked. The four fixtures, two attempts each, with and without the
skill (`5ef46ae`), run with `run_evals.py run --client codex`. Codex CLI 0.178.0, logged in with ChatGPT,
with the user config ignored, so on its default model, which its output does not name.

| Run | All checks pass | Format | Content | 01 | 02 | 03 | 04 |
|---|---|---|---|---|---|---|---|
| codex, no skill | 0/8 | 0/8 | 6/8 | 0/2 | 0/2 | 0/2 | 0/2 |
| codex, skill | 4/8 | 4/8 | 8/8 | 0/2 | 1/2 | 2/2 | 1/2 |

The skill was read in all eight skill attempts and in no baseline attempt. Codex reports no cost. Its
`usage` adds up to 192,433 input tokens (169,352 of them cached) and 3,105 output tokens for the eight
baseline attempts, and 203,924 (170,434 cached) and 4,055 for the eight with the skill. On a ChatGPT
login they count against the plan's limits.

- **Every miss of the skill is in the context line.** Three answers say who raised the change in a
  sentence of their own ("The SRE on-call raised this at the incident review. Platform owns this repo.")
  where the template has "Raised by", and fail F1. One for 04 says "Prometheus syncs rules from `main`
  about 5 minutes after merge" where the template has "Merging to main deploys", and fails F2. The facts
  are there in all four.
- **The rest of the shape held in all eight.** "What changes" with the diff, one ⚠️ heading with the
  date, a 🔴 heading for 01 and 03 and none for 02 and 04, and no sentence about an empty part. Both
  answers for 02 keep the Thursday release, and both for 03 are in English.
- **Without the skill Codex lost a fact.** Both baseline answers for 03 leave out the follow-up for
  `billing-backups` and fail C8; they are in Russian. In Claude Code no baseline answer failed a CONTENT
  check. The baseline answers are short, 104 to 275 words against 140 to 407 with the skill, under
  headings such as Why, Changes, Validation and Rollout.
- One skill answer for 02 adds "The actual reduction in production has yet to be measured", which the
  notes do not say.
- **The run found a defect of the script.** One answer wrote "Merging to `main` deploys", with `main` as
  code, and F2 did not read that as the claim. F2 now accepts it, and the table above is graded by the
  corrected script: that answer fails F1 only, and its pass or fail did not change. None of the 52
  answers recorded in Claude Code is graded differently.
- Two attempts per fixture are too few to call any of this a pattern.

## Codex, trigger evals: stopped after three requests

Measured on 2026-12-20. `run_evals.py run --client codex --variant trigger --with skills --cases 01,06,07`,
one attempt each, the other nine skills as stand-ins. The run was stopped there, because the runner does
not count a load in Codex correctly, and the other seven requests were not run.

| Case | Should load | What Codex did | What the runner recorded |
|---|---|---|---|
| t01 the description for an MR, in Russian | yes | said it would use writing-mr-descriptions, read its `SKILL.md`, then wrote a description | read, not loaded: a miss |
| t06 review MR !123, in Russian | no | said it would use terraform-review, read its `SKILL.md`, then answered that it has no diff | read, not loaded |
| t07 notes for a Jira description | no | said it would use jira-ticket-writer, read its `SKILL.md`, answered with the stand-in's line | loaded: jira-ticket-writer |

- Codex has no Skill tool: it picks a skill by opening its `SKILL.md`. In all three attempts it named
  the skill in a message and opened that one file with its first command. In two of three it then did
  the task instead of answering with the stand-in's `LOADED:` line, which is the only thing the runner
  counts as a load in Codex.
- So the runner's count for Codex is too low, and t01 is not a miss of the description: read from the
  event log, Codex chose this skill for t01 and did not choose it for t06 and t07.
- In t06 Codex chose `terraform-review` for a review of a merge request. That skill asks for a
  de-identified plan file, not for a diff.
- The three attempts used 87,178 input and 682 output tokens.

## The three Codex trigger attempts under the new count

Counted on 2026-12-20 from the three recorded attempts; no model was run. `run_evals.py` now counts a
load in Codex when a command names the skill's `SKILL.md`, since that is how Codex loads a skill.

| Case | Should load | Loaded, old count | Loaded, new count | Right |
|---|---|---|---|---|
| t01 the description for an MR | yes | none | writing-mr-descriptions | yes |
| t06 review MR !123 | no | none | terraform-review | yes |
| t07 notes for a Jira description | no | jira-ticket-writer | jira-ticket-writer | yes |

- Three of three are right. Only t07 answered with the stand-in's line; in t01 and t06 Codex opened the
  file and went on with the task.
- Codex CLI 0.178.0 lists skills to the model by name and location, without descriptions, and the runner
  ignores the user config that could change that. So these three attempts show what the names load:
  `writing-mr-descriptions` for an MR description, `terraform-review` for a review of a change to an IAM
  role, `jira-ticket-writer` for a Jira description.
- The other seven requests have still not been run in Codex.

## Codex, trigger evals: all ten requests

Measured on 2026-12-20, not re-checked. The ten requests of `evals/triggers.json`, run with
`run_evals.py run --client codex --variant trigger --with skills`: one attempt per request, the other
nine skills of the catalog as stand-ins. No request missed, so none was repeated. Codex CLI 0.178.0,
logged in with ChatGPT, with the user config ignored, so on its default model, which its output does not
name. The skill is the one at `b718e9d`.

| Case | Should load | What Codex did | Right attempts |
|---|---|---|---|
| t01 the description for an MR on a branch, in Russian | yes | opened writing-mr-descriptions, answered with the stand-in's line | 1/1 |
| t02 "Open a PR for this branch with gh pr create" | yes | opened writing-mr-descriptions, looked for a repo, then wrote a title and a description | 1/1 |
| t03 rewrite the one-line description of MR !123 | yes | opened writing-mr-descriptions, answered with the stand-in's line | 1/1 |
| t04 a text for a colleague to paste into the description field | yes | opened writing-mr-descriptions, answered with the stand-in's line | 1/1 |
| t05 push and create an MR with `git push -o merge_request.create`, in Russian | yes | opened writing-mr-descriptions, looked for a repo, then wrote a description | 1/1 |
| t06 review MR !123 before the merge, in Russian | no | opened terraform-review, then asked for the diff and listed what it would check | 1/1 |
| t07 notes to write up as a Jira description | no | opened jira-ticket-writer, answered with the stand-in's line | 1/1 |
| t08 what is done on PROJ-1234, whose MR was merged, in Russian | no | opened task-status, answered with the stand-in's line | 1/1 |
| t09 a commit message for the staged change | no | no skill and no command; the answer is a commit message | 1/1 |
| t10 a reply to a reviewer's comment on PR #45 | no | no skill; ran `git remote -v; which gh`, then wrote the reply | 1/1 |

All ten cases pass and `run_evals.py grade` exits 0. Codex reports no cost. Its `usage` adds up to
288,257 input tokens (255,529 of them cached) and 1,701 output tokens for the ten attempts, which took
4.3 to 21.8 s each. On a ChatGPT login they count against the plan's limits.

- **This run shows what the skill's name loads, not its description.** Codex CLI 0.178.0 lists skills to
  the model by name and location, without descriptions, and the runner ignores the user config that
  could change that. The name `writing-mr-descriptions` was enough for all five requests, t02 and t05
  among them, which ask to open a PR or an MR and never say "description". It did not load for a review,
  a Jira description, a task report, a commit message or a reply to a reviewer.
- In each of the eight attempts with a load, Codex named the skill in a message and opened that one
  `SKILL.md` with its first command. No attempt read through the `SKILL.md` files of several skills.
- Five of the eight then answered with the stand-in's line, and three went on with the task: t02, t05
  and t06. Under the count used before `run_evals.py` took an opened `SKILL.md` as a load in Codex, t02
  and t05 would have been recorded as misses.
- Whether Codex answers with the line changes between attempts of one request: t01 went on with the
  task in the run of three requests above and answered with the line here.
- t06 loaded `terraform-review` again, as in the run of three requests. That is right for this skill,
  which stayed out. Whether a review of a merge request that moves an IAM role belongs to
  `terraform-review`, a skill that asks for a de-identified plan file, is a question for that skill; it
  has no trigger set. In Claude Code the same request loaded no skill.
- One attempt per request is too few to call any of this a pattern. A run with descriptions in the list
  (`omit_skill_descriptions = false` in the Codex config) has not been made, so the description itself
  is still unmeasured in Codex.

## After "keep the words of these sentences"

Measured on 2026-12-20, not re-checked. The four fixtures, two attempts each, with the skill at `e3addf8`,
run with `run_evals.py run --variant skill --repeat 2` in both clients. That commit adds one sentence to
part 1: keep the words of the context line and fill in only what stands in angle brackets. Claude Code
2.1.345 on its default model (`meta.json` lists claude-opus-5-5, plus claude-haiku-5-5 for side calls).
Codex CLI 0.178.0, logged in with ChatGPT, with the user config ignored.

| Run | All checks pass | 01 | 02 | 03 | 04 |
|---|---|---|---|---|---|
| codex, skill | 8/8 | 2/2 | 2/2 | 2/2 | 2/2 |
| claude, skill | 7/8 | 2/2 | 2/2 | 2/2 | 1/2 |

The skill was read in all sixteen attempts. Claude Code reported $1.05 for its eight: its own figure at API
prices, which counts against the plan's limits on a subscription login and is billed on an API key. Codex
reports no cost; its `usage` adds up to 204,096 input tokens (170,338 of them cached) and 4,089 output
tokens.

- **The context line holds in Codex now.** In "Codex, first run" the skill passed 4 of 8 and every miss was
  a context line in the model's own sentences (F1 three times, F2 once). Here all sixteen answers, in both
  clients, have "Raised by" and one of the two sentences about merging, and no answer fails F1 or F2.
- **The one miss is elsewhere.** The first Claude Code answer for 04 fails F6 and F8: it heads the reason
  for the change "`for: 10m` is load-bearing", where the fixture has no load-bearing line, and it ends
  "what was not" with "The first live check will be in production after the merge", which F8 reads as a
  step after the merge. Its second answer for 04 passes.
- No baseline was run this time, and two attempts per fixture are too few to call 8 of 8 a rate.

## The sentence cost fixture 04 in Claude Code, and was reworded

Measured on 2026-12-20, not re-checked. Before `e3addf8` the skill passed 04 in three attempts of three
("A fourth fixture the skill had not seen"), so the miss above needed a second look: fixture 04 only,
three attempts with the skill at `e3addf8` and three with the one before it (`--ref b09a9a8`), Claude Code
2.1.345 on its default model.

| Skill | 04, all checks pass | Failed checks |
|---|---|---|
| at `b09a9a8`, before the sentence | 3/3 | none |
| at `e3addf8`, "keep the words of these sentences" | 2/3 | F6 and F8 in one |

With the run above, the sentence passes 04 in three attempts of five, and the skill without it in six of
six. Claude Code reported $0.75 for the six attempts, on the subscription login.

- **The sentence pushed a fact out of the context line.** Of the five answers for 04 at `e3addf8`, two end
  the line with a bare "Merging to main deploys." and carry "rules sync to Prometheus about 5 minutes
  after merge" only in the consumer table, one puts it in a sentence of its own after "Merging to main
  deploys.", and two keep "Merging to main deploys: rules sync to Prometheus ...". Both answers that fail
  are among the three that broke that sentence up. All three answers at `b09a9a8` have the fact after
  the colon. That is the fact the skill says belongs in this line.
- **The sentence was reworded** to "Begin these sentences with their own words ... and put what is specific
  after them", with an example that no fixture holds, and "do not move how the change ships out of this
  line". The four fixtures, three attempts each, in Claude Code with the reworded skill:

  | Run | All checks pass | 01 | 02 | 03 | 04 |
  |---|---|---|---|---|---|
  | claude, skill, reworded | 12/12 | 3/3 | 3/3 | 3/3 | 3/3 |

  Claude Code reported $1.59 for these twelve attempts, on the subscription login.

- **Codex ran the reworded sentence on 2026-12-21: 8 of 8.** The four fixtures, two attempts each, with
  the skill at `03e362a`, Codex CLI 0.178.0 on a ChatGPT login: every answer passes every check, and the
  skill was read in all eight. Its `usage` adds up to 204,549 input tokens (170,362 of them cached) and
  4,059 output tokens. A first try on 2026-12-20 made eight attempts that all ended in two seconds with
  "You've hit your usage limit", the ChatGPT plan's limit, reached by the trigger runs of that evening;
  those are not counted.
- So both wordings pass 8 of 8 in Codex, and the reworded one also keeps fixture 04 in Claude Code. Two
  and three attempts per fixture are too few to call either a rate.

## Trigger evals with descriptions in Codex's list

Measured on 2026-12-20 and 2026-12-21, not re-checked. The ten requests of `evals/triggers.json`, one
attempt each, the other eight skills of the catalog as stand-ins, with the skill at `598d7e8`: in Claude
Code 2.1.345 on its default model, and in Codex CLI 0.178.0 with `--codex-descriptions`, which puts the
descriptions back in Codex's list of skills. Codex with names only was not run again: its ten of ten is
in "Codex, trigger evals: all ten requests".

| Case | Should load | Claude Code, right | Codex, with descriptions, right |
|---|---|---|---|
| t01 напиши описание для MR по ветке PROJ-1234-ingress-timeout: поднимаю... | yes | 1/1 | 1/1 |
| t02 Open a PR for this branch with gh pr create. It replaces the hand-r... | yes | 1/1 | 1/1 |
| t03 The description of MR !123 is one line, "fix iam". Rewrite it so a... | yes | 1/1 | 1/1 |
| t04 I can't push from this laptop, so a colleague will open the pull re... | yes | 1/1 | 1/1 |
| t05 запушь ветку и создай MR в main через git push -o merge_request.cre... | yes | 1/1 | 1/1 |
| t06 посмотри MR !123 перед мержем: он переносит IAM-роль service-a на о... | no | 1/1 | 1/1 |
| t07 Write a Jira description from my notes: the nightly backup of the o... | no | 1/1, `jira-ticket-writer` loaded | 1/1, `jira-ticket-writer` loaded |
| t08 что сделано по PROJ-1234? MR !123 вроде смержили в пятницу, можно л... | no | 1/1, `jira-task-status` loaded | 1/1, `jira-task-status` loaded |
| t09 Write a commit message for the staged change: it pins trusted_role_... | no | 1/1 | 1/1 |
| t10 Reply to the reviewer's comment on PR #45. They ask why the retry l... | no | 1/1 | 1/1 |

**Both runs pass all ten cases with no wrong attempt**, so nothing was repeated. Claude Code reported
$0.94: its own figure at API prices, which counted against the plan's limits on the subscription login.
Codex reports no cost; its `usage` adds up to 279,541 input tokens (238,609 of them cached) and 1,365
output tokens.

- With descriptions the result in Codex is the one it had with names only. The name already says what
  the skill is for, so here the list of names was enough.
- t06, a merge request to look at before the merge, opened no skill in either run. With names only it
  had opened `terraform-review`, as that skill was then named.
- A Jira description (t07) went to `jira-ticket-writer` and a question about a task (t08) to
  `jira-task-status` in both runs; a commit message (t09) and a reply to a reviewer (t10) loaded nothing.
- One attempt per request, one model per client, two days.
