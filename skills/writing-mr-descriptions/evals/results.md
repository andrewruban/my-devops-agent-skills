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
