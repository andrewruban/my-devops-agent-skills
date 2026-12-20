# terraform-review: measured results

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

`evals/triggers.json` is new: ten requests, five that should load the skill and five near misses. Nothing
was run on a model for 1.0.2: neither the ten fixtures nor the trigger set. The numbers above are for
1.0.0.

What the wording cannot change: Codex CLI from 0.176.0 shows the model the names of the skills without
their descriptions, and reads a description only after it has opened the file. There the sentence can make
Codex put the skill down after opening it, and cannot stop it from opening a skill named
`terraform-review` for a review of Terraform code. A trigger run counts that opening as a load.
