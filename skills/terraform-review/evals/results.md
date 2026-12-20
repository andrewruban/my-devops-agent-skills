# terraform-review: measured results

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

## Open question: is the skill worth making cheaper?

The skill costs about $0.023 (11%) more per Claude run. Mean cache-creation input rises by about 2,950
tokens; loading `SKILL.md` (7 KB) is the likely cause, not measured on its own. On Codex it adds about 3 s
and 120 output tokens per run. In exchange it removes one under-block on Claude and six over-blocks on
Codex.

Two changes could lower the cost: a shorter `SKILL.md`, or moving validation and rule matching into a
script that the agent runs. Neither has been tried. The first can save at most the ~$0.02 that the
instruction costs. The second adds a tool call per run, which may cost more than it saves. The data
cannot settle it yet:

- the cost spread between runs ($0.222 to $0.242 with the skill) is close to the saving a shorter
  instruction could give;
- only 04, 05 and 06 were repeated, and only twice;
- Codex reports tokens, not cost;
- client versions were not recorded.

To answer it, run the old and the new `SKILL.md` on one pinned model (`--model`) over all ten fixtures,
three times each, and compare `verdict ok`, `missed destructive` and `false block` alongside mean cost and
median time. A change passes only if every skill run still gets both lines right.
