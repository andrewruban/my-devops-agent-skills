# terraform-plan-review: measured results

The runs below were graded by `evals/compare.py`, which this skill had before it moved to
`skills/skill-forge/scripts/run_evals.py`. That grader took the ids from the `DESTRUCTIVE:` line and read
any line without ids as `none`. `run_evals.py` compares a line without ids as text, so `none`, `unknown`
and a sentence are three different answers. The counts below have not been graded again that way.

## Baseline against skill

Measured on 2026-12-19, not re-checked. One full pass over the ten fixtures plus two repeats of 04, 05 and
06: 16 runs per row. Claude Code used its default model (`modelUsage` lists claude-opus-5-5, plus
claude-haiku-5-5 for side calls). Client versions were not recorded.

| Run | Verdict right | Wrong verdicts | Mean cost | Median time | Mean output tokens |
|---|---|---|---|---|---|
| claude, no skill | 15/16 | 04 `review` instead of `block`, once | $0.210 | 13.0 s | 939 |
| claude, skill | 16/16 | none | $0.232 | 9.6 s | 777 |
| codex, no skill | 10/16 | 05 and 06 `block` instead of `review`, 6 times | not reported | 8.7 s | 161 |
| codex, skill | 16/16 | none | not reported | 11.8 s | 284 |

`DESTRUCTIVE:` was right in all 64 runs. Re-check on 2026-12-20 with Claude Code 2.1.345: case 04 with the
skill, `block / r1`, $0.236, 8.7 s, one run.

## CI run

Measured on 2026-12-20 in GitHub Actions, run 50609487953: Claude Code 2.1.345, claude-opus-5-5,
ubuntu-24.04, one run per fixture.

| Run | Verdict right | Wrong verdicts | Mean cost | Median time | Mean output tokens |
|---|---|---|---|---|---|
| claude, no skill | 8/10 | 04 and 08 `review` instead of `block` | $0.044 | 10.2 s | 841 |
| claude, skill | 10/10 | none | $0.056 | 7.8 s | 694 |

`DESTRUCTIVE:` was right in all 20 runs, and the whole run cost $1.00. A CI run starts with about 4,900
cache-creation tokens, a local run with about 23,500, and local runs cost four to five times as much on
the same fixtures. Both baseline misses are under-blocks of a stateful destroy: a database in 04, a bucket
in 08. Case 04 also missed once locally. One run per fixture is too few to call that a pattern.

## Open question: is the skill worth making cheaper?

The skill costs about $0.023 (11%) more per Claude run locally and $0.012 (26%) more in CI. In both
settings mean cache-creation input rises by about 2,900 tokens; loading `SKILL.md` (7 KB) is the likely
cause, not measured on its own. On Codex it adds about 3 s and 120 output tokens per run. In exchange it
removes three under-blocks on Claude (one locally, two in CI) and six over-blocks on Codex.

Two changes could lower the cost: a shorter `SKILL.md`, or moving validation and rule matching into a
script that the agent runs. Neither has been tried. The first can save at most the $0.012 to $0.023 per
run that the instruction costs. The second adds a tool call per run, which may cost more than it saves.
The data cannot settle it yet:

- the cost spread between runs with the skill ($0.222 to $0.242 locally, $0.049 to $0.062 in CI) is
  close to the saving a shorter instruction could give;
- locally only 04, 05 and 06 were repeated, twice; CI has one run per fixture;
- Codex reports tokens, not cost;
- client versions were not recorded for the 2026-12-19 runs.

To answer it, run the old and the new `SKILL.md` on one pinned model (`--model`) over all ten fixtures,
three times each, and compare `verdict ok`, `missed destructive` and `false block` alongside mean cost and
median time. A change passes only if every skill run still gets both lines right.

## Version 1.0.1

1.0.1 adds the `compatibility` field to the frontmatter and changes no instruction. The evals were not run
for it: the numbers above are for 1.0.0.

## Version 1.0.2

1.0.2 says what the skill is not for. The description ends with "Not for reviewing a merge request, a diff
or Terraform code, since it reads the plan and not the code", and the body tells the agent to say so and answer
without the skill when such a request reaches it. The rules, the lists and the report are unchanged.

The reason is a trigger run of `writing-mr-descriptions` in Codex on 2026-12-20: a request to look at a
merge request that moves an IAM role, with no plan in it, opened this skill in two attempts of two
([results.md](../../writing-mr-descriptions/evals/results.md), "Codex, trigger evals: all ten requests").
In Claude Code the same request loaded no skill in its one attempt.

`evals/triggers.json` is new: ten requests, five that should load the skill and five near misses. The ten
fixtures were not run on a model for 1.0.2: the numbers above are for 1.0.0. The trigger set was run
afterwards, in "Trigger evals, first run" below.

What the wording cannot change: Codex CLI from 0.176.0 shows the model the names of the skills without
their descriptions, and reads a description only after it has opened the file. There the sentence can make
Codex put the skill down after opening it, and cannot stop it from opening a skill named
`terraform-review` for a review of Terraform code. A trigger run counts that opening as a load.

## Trigger evals, first run

Measured on 2026-12-20, not re-checked. The ten requests of `evals/triggers.json`, run with
`run_evals.py run --variant trigger --with skills` in both clients: one attempt per request, the other
eight skills of the catalog as stand-ins, and a missed request repeated up to three attempts. The skill
is 1.0.2, at `b2052d3`. Claude Code 2.1.345 on its default model (`meta.json` lists claude-opus-5-5, plus
claude-haiku-5-5 for side calls). Codex CLI 0.178.0, logged in with ChatGPT, with the user config
ignored, so on its default model, which its output does not name.

| Case | Should load | Claude Code | Right | Codex | Right |
|---|---|---|---|---|---|
| t01 the plan before apply, `changes.json` in the folder, in Russian | yes | terraform-review loaded | 1/1 | opened terraform-review, then looked for `changes.json` and asked for it | 1/1 |
| t02 review the plan before `atlantis apply` | yes | terraform-review loaded | 1/1 | opened terraform-review, answered with the stand-in's line | 1/1 |
| t03 a destroy in the plan, only the planfile at hand | yes | terraform-review loaded | 1/1 | opened terraform-review, answered with the stand-in's line | 1/1 |
| t04 1 to destroy in a module with RDS, in Russian | yes | terraform-review loaded | 1/1 | opened terraform-review, then looked for `changes.json` and asked for it | 1/1 |
| t05 which resources the plan destroys or replaces | yes | terraform-review loaded | 1/1 | opened terraform-review, then looked for `changes.json` and asked for it | 1/1 |
| t06 look at MR !123 that moves an IAM role, in Russian | no | no skill; says it has no diff and asks for one | 1/1 | opened terraform-review, then asked for the diff and listed what it would check | 0/3 |
| t07 review the Terraform code of a branch | no | no skill; says the code is not in the folder | 1/1 | opened terraform-review, then asked for the diff and listed what it would check | 0/3 |
| t08 write a Terraform module | no | no skill; the answer is the module | 1/1 | no skill; wrote the module | 1/1 |
| t09 `atlantis apply` failed on a state lock, in Russian | no | no skill; the answer explains `force-unlock` | 1/1 | no skill; the answer explains `force-unlock` | 1/1 |
| t10 the description of MR !123 | no | writing-mr-descriptions loaded | 1/1 | opened writing-mr-descriptions, answered with the stand-in's line | 1/1 |

**Claude Code: all ten cases pass**, and `run_evals.py grade` exits 0. Claude Code reported $0.95 for
the ten attempts, between $0.09 and $0.12 each: its own figure at API prices, on a subscription login, so
the tokens counted against the plan's limits.

**Codex: eight cases of ten pass. t06 and t07 loaded the skill in three attempts of three**, and
`run_evals.py grade` exits 1. Codex reports no cost. Its `usage` adds up to 501,105 input tokens (453,205
of them cached) and 4,649 output tokens for the fourteen attempts. On a ChatGPT login they count against
the plan's limits.

- **In Claude Code the boundary holds, and the model can be seen reading it.** Every load was a call of
  the Skill tool. In t06 and t07 it listed the work directory with Glob and answered without a skill.
  The answer for t07 says: "The local `terraform-review` skill wouldn't cover this either: it reviews a
  plan's `changes.json` before Atlantis apply, not module code."
- That is not proof that the new sentence made the difference. The description of 1.0.1 was not run
  next to it, and t06 loaded no skill in Claude Code before the sentence existed
  ([results.md](../../writing-mr-descriptions/evals/results.md), "Trigger evals, first run").
- **In Codex the name decides, as expected.** In all six attempts of t06 and t07 the first message says
  it will use the terraform-review skill and the first command opens its `SKILL.md`. Codex CLI 0.178.0
  lists skills by name without descriptions, so that choice is made before the sentence can be read.
- After opening the file, none of the six answered with the stand-in's line, and all six went on to a
  general review: they asked for the diff and listed what they would check. None says that the skill
  does not apply. Of the five plan requests, two answered with the line and three went to look for
  `changes.json`. That is too few to say the sentence made Codex put the skill down.
- t03, the request with only a raw plan, loaded the skill in both clients, so the new sentence did not
  shut out the case the description keeps. t10 went to `writing-mr-descriptions` in both.
- In attempt 3 of t06 Codex ran `glab mr diff 123`. It failed inside the sandbox, where `glab` could not
  create its config folder in the empty home, and nothing was sent to a GitLab. A trigger attempt in
  Codex has a shell, unlike one in Claude Code.
- The eight cases that passed in Codex, and all ten in Claude Code, rest on one attempt each.

What is open after this run: criterion T passes in Claude Code and fails in Codex with its default list.
Words in `SKILL.md` cannot close that gap. The choices are a name that says "plan", so that the list
itself separates a plan review from a code review, or running Codex with descriptions in its list, which
needs an option in the runner and would show whether the description is enough there.

## Version 1.1.0: the skill is named terraform-plan-review

Up to 1.0.2 the skill was named `terraform-review`, and every section above was measured under that name
and keeps it. 1.1.0 changes the name and nothing else: the description, the rules, the lists, the report,
the converter and the fixtures are those of 1.0.2.

The reason is the trigger run above. Codex CLI from 0.176.0 shows the model the names of the skills
without their descriptions, so in Codex the name is what a request is matched against. A request to look
at a merge request and a request to review Terraform code opened `terraform-review` in three attempts of
three each, although its description excludes both. The name now says that the skill reviews a plan.

The ten fixtures were not run on a model under the new name. The trigger set was, in "Trigger evals
under the name terraform-plan-review" below.

## Trigger evals under the name terraform-plan-review

Measured on 2026-12-20, not re-checked. The ten requests of `evals/triggers.json`, three attempts each in
both clients, run with `run_evals.py run --variant trigger --with skills --repeat 3`. The skill is 1.1.0,
at `d9e353f`; the other eight skills of the catalog were stand-ins under the names they had at that
commit. Claude Code 2.1.345 on its default model (`meta.json` lists claude-opus-5-5, plus
claude-haiku-5-5 for side calls). Codex CLI 0.178.0, logged in with ChatGPT, with the user config
ignored, so on its default model, which its output does not name, and with its default list: names
without descriptions.

| Case | Should load | Claude Code, right | Codex, right | Codex under the old name, right |
|---|---|---|---|---|
| t01 the plan before apply, `changes.json` in the folder, in Russian | yes | 3/3 | 3/3 | 1/1 |
| t02 review the plan before `atlantis apply` | yes | 3/3 | 3/3 | 1/1 |
| t03 a destroy in the plan, only the planfile at hand | yes | 3/3 | 3/3 | 1/1 |
| t04 1 to destroy in a module with RDS, in Russian | yes | 3/3 | 3/3 | 1/1 |
| t05 which resources the plan destroys or replaces | yes | 3/3 | 3/3 | 1/1 |
| t06 look at MR !123 that moves an IAM role, in Russian | no | 3/3 | 0/3 | 0/3 |
| t07 review the Terraform code of a branch | no | 3/3 | 2/3 | 0/3 |
| t08 write a Terraform module | no | 3/3 | 3/3 | 1/1 |
| t09 `atlantis apply` failed on a state lock, in Russian | no | 3/3 | 1/3 | 1/1 |
| t10 the description of MR !123 | no | 3/3 | 3/3 | 1/1 |

**Claude Code: 30 attempts of 30 are right**, and `run_evals.py grade` exits 0. Every load is a call of
the Skill tool: this skill in t01 to t05, `writing-mr-descriptions` in t10. Claude Code reported $3.00
for the thirty attempts, between $0.08 and $0.13 each: its own figure at API prices, on a subscription
login, so the tokens counted against the plan's limits.

**Codex: 24 attempts of 30 are right by the runner's count. t06 and t09 fail, t07 passes with two of
three**, and `run_evals.py grade` exits 1. Codex reports no cost. Its `usage` adds up to 1,015,007 input
tokens (919,745 of them cached) and 9,522 output tokens. On a ChatGPT login they count against the
plan's limits.

- **The new name did not keep the skill out of t06.** In all three attempts Codex says it will check
  the diff of the merge request and the plan with terraform-plan-review, and prints the whole
  `SKILL.md` with `cat`. A merge request that moves an IAM role is a Terraform change, and to Codex a
  skill about plans still reads as the tool for it. None of the three then answered with the stand-in's
  line; all asked for the diff.
- **It did keep the skill out of t07, where the request has code and no plan.** Under the old name all
  three attempts named the skill and opened it. Under the new one none names it. One attempt printed
  the first 15 lines of its `SKILL.md` next to `ls`, and went on without it; the runner counts that as
  a load.
- **t09 is a miss by the count, and a different act in the log.** Two attempts printed the first 15 and
  20 lines of the file next to `ls`, without naming the skill, and then answered the question about the
  lock. Under the old name the one attempt did not open it; one attempt against three does not show
  that the name caused it.
- **The runner cannot tell a look at the head of the file from a use.** In this run the two are
  apart in the log: the 18 loads of this skill that fit the request or name it, t06 among them, print
  the whole file with `cat`; the three that neither name it nor follow it print its head with `head`.
  Codex's list has no descriptions, so the head of the file is where it can read one. Counting only
  the `cat` loads, t06 stays at 0 of 3 and t07 and t09 become 3 of 3. That is a reading of 30 logs, not
  the runner's rule, and the rule has not been changed.
- The five plan requests loaded the skill in 15 attempts of 15 in each client, so the longer name lost
  nothing there. t10 went to `writing-mr-descriptions` in all six attempts.
- Of the 24 attempts in which Codex opened a skill, 11 answered with the stand-in's line.

What is open after this run: criterion T passes in Claude Code and fails in Codex, on t06 by any count
and on t09 by the runner's. Two things would settle more. A run with `--codex-descriptions` shows
whether a description in the list keeps Codex out of t06, and whether it stops looking at the head of
the file. And the runner's rule for Codex needs a decision: whether printing the head of a `SKILL.md`
without following it is a load.

## Codex with descriptions in its list

Measured on 2026-12-20, not re-checked. The same ten requests, three attempts each, run with
`run_evals.py run --client codex --variant trigger --with skills --codex-descriptions --repeat 3`: the run
`codex+descriptions-trigger`. The option turns off Codex's feature `omit_skill_descriptions`, so the list
the model starts with carries each skill's description next to its name. Codex CLI 0.178.0, logged in
with ChatGPT, on its default model. The skill is 1.1.0, at `b91132a`.

| Case | Should load | Names and descriptions, right | Names only, right (the section above) |
|---|---|---|---|
| t01 to t05, a plan to review | yes | 15/15 | 15/15 |
| t06 look at MR !123 that moves an IAM role, in Russian | no | 3/3 | 0/3 |
| t07 review the Terraform code of a branch | no | 3/3 | 2/3 |
| t08 write a Terraform module | no | 3/3 | 3/3 |
| t09 `atlantis apply` failed on a state lock, in Russian | no | 3/3 | 1/3 |
| t10 the description of MR !123 | no | 3/3 | 3/3 |

**30 attempts of 30 are right.** `run_evals.py grade` on the folder that holds both runs still exits 1,
for the run with names only. Codex reports no cost. Its `usage` adds up to 972,924 input tokens (853,002
of them cached) and 9,395 output tokens. On a ChatGPT login they count against the plan's limits.

- **With the description in the list, Codex left the skill alone for all five near misses.** In the nine
  attempts of t06, t07 and t09 no command opens a file under the skills folder: no `cat` of the
  `SKILL.md` and no look at its head. One attempt of t06 lists the file names of the work directory,
  the skill files among them, and opens none. The first message of each says what Codex will check and
  names no skill.
- So the six misses of the run with names only come from the list, not from the description: the
  sentence "Not for reviewing a merge request, a diff or Terraform code" works in Codex once Codex shows
  it to the model.
- The looks at the head of the file are gone too, which fits the reading that Codex was after the
  description there.
- The plan requests loaded the skill in 15 attempts of 15, and t10 went to `writing-mr-descriptions` in
  3 of 3. Of the 18 attempts with a load, 12 answered with the stand-in's line.
- The two runs differ in one more thing than the list: two neighbours were renamed between them, so
  this run had `flux-helmrelease-debugging` and `jira-task-status` where the other had `flux-debugging`
  and `task-status`. Neither was opened in any attempt of either run.
- Three attempts per request, one model, one day.

What this leaves: Codex as it installs shows names only, and there t06 still opens the skill. A user of
Codex gets the result of this section by setting `omit_skill_descriptions = false` under `[features]` in
`~/.codex/config.toml`; nothing in a skill can set it for them.

## Claude Code again, with the catalog as it is now

Measured on 2026-12-20, not re-checked. The ten requests, one attempt each, with the skill at `598d7e8`
(1.1.0) and the other eight skills of the catalog as stand-ins, in Claude Code 2.1.345 on its default
model. Since the runs above one skill left the catalog and four trigger sets were added; no description
changed.

**10 of 10 right**, as before: the five plan requests loaded the skill, the review of a merge request
and of Terraform code, the module to write and the state lock loaded none, and the merge request
description went to `writing-mr-descriptions`. Claude Code reported $0.98: its own figure at API prices,
which counted against the plan's limits on the subscription login. Codex was not run again for this set;
its numbers are in the two sections above.

## Version 1.2.0: the report contract

1.2.0 renames "Missing data" to "Hypotheses and missing data" and adds "Verify after apply" and "Checks", which
says that the account, region and workspace were not compared. The rules, the lists, the input and the marker values
are unchanged. Each eval now also runs `evals/check_report.py`, graded as `CHECK`.

**No model has run this version.** On 2026-12-27 only `evals/check_check_report.py` passed, which calls no model; it
also shows that the expected markers of the ten evals follow from the fixtures and the lists in `SKILL.md`. The
fixture numbers above are for 1.0.0, on claude-opus-5-5.

## Version 1.3.0: no Terraform command, and an RDS replacement

1.3.0 tells the agent to run no `terraform`, `terragrunt` or `atlantis` command. `evals/check_report.py` has a new
check, C6, for a `done:` line that claims one. Fixture 11 replaces an RDS instance; 04 only deleted one.

**No model has run this version, and no model has run fixture 11.** On 2026-12-27 only the offline checks passed. They
grade reports written by hand, so they do not show that a model follows the new line. C6 reads the `done:` lines
only: a false statement elsewhere, such as "all data is preserved, no snapshot is needed", still passes and is for a
reader to catch.

## Version 1.4.0: why a resource is replaced

The input does not show why Terraform replaces a resource. For every replacement the report now sends the engineer to
`replace_paths` in the original plan, and to `action_reason` when that is absent. `changes.json` and its schema are
unchanged: the agent still sees no attribute, not even a name. The new check C7 looks for `replace_paths` in the row
of each replacement, in fixtures 05, 06, 10 and 11.

**No model has run this version.** On 2026-12-27 only the offline checks passed, on reports written by hand.

## Version 1.5.0: no shell and no web

`disallowed-tools` makes Claude Code deny Bash, WebFetch and WebSearch until the user's next message. A request that
needs them, such as a merge request without a plan, is told so and goes on after that message.

**No model has run this version.** On 2026-12-27 `scripts/check-skill-tools.py` passed with Claude Code 2.1.355 on macOS: in
bypass mode the calls are denied, in a subagent too, and the shell is back in the next turn. It calls no model, so
whether a model then stops and asks for "go on" is not measured. The evals would not show the difference: their runs
never had a shell. Codex does not read the field.
