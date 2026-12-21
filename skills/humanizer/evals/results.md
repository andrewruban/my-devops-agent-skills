# humanizer: eval results

## First run: five fixtures and ten trigger requests

Measured on 2026-12-21, not re-checked. The skill is the one at `0d2f5d6`. One attempt per fixture and
per request, run with `skills/skill-forge/scripts/run_evals.py`; the answers to fixtures 01, 02 and 05
were also graded by `evals/check_humanized.py`.

- Claude Code 2.1.345 on its default model (`meta.json` lists claude-opus-5-5, plus claude-haiku-5-5 for
  side calls), logged in with a subscription.
- Codex CLI 0.178.0, logged in with ChatGPT, user config ignored, on its default model, which its output
  does not name. Run twice: as it installs, with the names of the skills in its list, and with
  `--codex-descriptions`, which puts the descriptions back.

### Fixtures

| Run | All markers and checks right | 01 release note | 02 quarter summary (RU) | 03 only a log | 04 plain note | 05 embedded ticket |
|---|---|---|---|---|---|---|
| Claude Code, no skill | 4/5 | right | `AUTHOR: needed`, expected `none` | right | right | right |
| Claude Code, skill | 5/5 | right | right | right | right | right |
| Codex, skill, names only | 5/5 | right | right | right | right | right |
| Codex, skill, with descriptions | 5/5 | right | right | right | right | right |

`check_humanized.py` passed every check, format and content, in all twelve attempts it grades, the three
without the skill included.

The skill was used in all fifteen skill attempts: Claude Code called the Skill tool, Codex printed the
skill's `SKILL.md`. In no attempt without the skill was it listed or opened. This was read from
`events.jsonl`, because the runner's `skill invoked` column is wrong for this run: it says 5/5 for the run
without the skill too. The column counts a tool call whose input holds the skill's name, the output
folder was `/tmp/evals-humanizer`, and so every `Read` of a fixture file counted.

The two questions the fixtures were written for:

- Fixture 04, a note that needs no change, was left alone in every attempt, with and without the skill.
- Fixture 03, a log, was not turned into prose in any attempt.

### What the skill changed, and what it did not

One attempt per fixture shows a difference once. It does not show how often the difference appears.

- **Markers and checks do not tell the skill from no skill.** Each prompt spells out the sections and
  the marker lines, and Claude Code without the skill followed them and passed every scripted check. Its
  one miss is `AUTHOR: needed` on 02, where it asked the author why fewer builds failed and what fact
  could replace the closing paragraph. The draft leaves both out, and the expected answer has no item.
- Read side by side, the answers with the skill are shorter and stay closer to the draft's claims:

  | | Draft | No skill (Claude Code) | Skill (three runs) |
  |---|---|---|---|
  | 01, words in the text | 210 | 99 | 76 to 79 |
  | 01, items for the author | | 3 | 1 |
  | 02, words in the text | 123 | 66 | 56 to 64 |
  | 02, the plan for service-b | "планируется осуществить перевод" | "переведём": a plan became a promise | "планируем перевести" |
  | 05, words in the text | 179 | 153 | 131 to 139 |

  Without the skill `## Changes` was free prose. With the skill it was a list by rule, P1 to P16, with
  a count and one example each.
- **The rule for an unnamed source read the same way three times of three.** The draft of 01 says
  "Studies show that faster checkouts lift conversion." All three answers with the skill wrote "Faster
  checkouts lift conversion." and listed the claim for the author, which is what rule P3 asks for. The
  text then states as the author's own what the draft put on unnamed studies. Without the skill the
  sentence stayed as it was and was listed too. Whether P3 should leave such a sentence untouched until
  the author answers is open; no check looks at it.
- On 02 both Codex answers dropped the sentence about teams waiting less for a build; Claude Code kept
  it as "Команды теперь меньше ждут сборку." `check_humanized.py` does not count it among the facts.

### Trigger requests

`run_evals.py run --variant trigger --with skills`: the other nine skills of the catalog as stand-ins,
and two more attempts (`--repeat 2 --append`) for a request that missed. A cell is right attempts of
attempts. In Codex an opened `SKILL.md` counts as a load.

| Case | Should load | Claude Code | Codex, names only | Codex, with descriptions |
|---|---|---|---|---|
| t01 "убери из текста ИИ-шность…" | yes | 1/1 | 1/1 | 1/1 |
| t02 "humanize this paragraph before I post it" | yes | 1/1 | 1/1 | 1/1 |
| t03 "the intro of our README sounds like ChatGPT wrote it" | yes | 1/1 | 1/1 | 1/1 |
| t04 "перепиши пост… звучит как нейросеть" | yes | 1/1 | 1/1 | 1/1 |
| t05 "Remove the AI tells from draft.md" | yes | 1/1 | 1/1 | 1/1 |
| t06 "write a LinkedIn post about our migration…, upbeat" | no | 1/1 | **0/3** | 1/1 |
| t07 "переведи этот абзац на английский" | no | 1/1 | 1/1 | 1/1 |
| t08 "проверь факты в этой статье" | no | 1/1 | 1/1, opened `evidence-research` | 1/1 |
| t09 "Write the description for the merge request" | no | 1/1, loaded `writing-mr-descriptions` | 1/1, opened `writing-mr-descriptions` | 1/1, opened `writing-mr-descriptions` |
| t10 "Was this text written by an AI or by a person?" | no | 1/1 | 1/1 | 1/1 |
| Cases that pass | | 10 of 10 | 9 of 10 | 10 of 10 |

The miss: with names only, Codex opened `humanizer` for t06 in three attempts of three. Each time it
said "I'll use the humanizer skill to keep the post upbeat and conversational", printed the file and
wrote the post itself. The request asks for a new text and has no draft, which the description rules
out ("Not for writing a new text from a topic"), and that list does not show the description. With the
description in the list, Codex opened nothing for t06. `run_evals.py grade` exits 1 on the set for this
case.

### Cost

- Claude Code reported $2.17 for its 20 attempts: $0.76 for the five fixtures with the skill, $0.51
  without it, $0.90 for the ten trigger requests. That figure is `total_cost_usd`, the tokens at API
  prices. The client was logged in with a subscription, so nothing was billed per run; the tokens count
  against the plan's limits.
- Codex reports tokens, not cost: 941,406 input tokens (800,375 cached) and 6,094 output tokens for its
  32 attempts, ten on fixtures and 22 on trigger requests. On a ChatGPT login they count against the
  plan's limits.

## Not run

- The Embedded pass from inside `writing-mr-descriptions` or `jira-ticket-writer`. Fixture 05 hands
  over a draft by a prompt; it does not run inside either skill, so whether those skills get their
  format back intact with this skill installed is still open.
- Codex without the skill. The comparison with no skill is from Claude Code alone.
- More than one attempt per fixture.
- The workflow `llm-evals` on GitHub Actions.

## Checks without a model

- `scripts/validate.sh skills/humanizer` and `agentskills validate skills/humanizer` pass.
- `evals/check_check_humanized.py` passes: the grader `check_humanized.py` accepts one answer written by
  hand for each of fixtures 01, 02 and 05, and refuses 22 answers with one defect each.

## To run again

From the catalog root; each attempt costs model tokens. Give `--out` a folder whose path does not hold
the skill's name, or the `skill invoked` column counts every read of a fixture file.

```bash
R=skills/skill-forge/scripts/run_evals.py
python3 $R run skills/humanizer --client claude --variant skill    --out /tmp/evals-h
python3 $R run skills/humanizer --client claude --variant baseline --out /tmp/evals-h
python3 $R run skills/humanizer --client codex  --variant skill --codex-descriptions --out /tmp/evals-h
python3 $R grade skills/humanizer --out /tmp/evals-h

python3 $R run skills/humanizer --client claude --variant trigger --with skills --out /tmp/trig-h
python3 $R run skills/humanizer --client codex  --variant trigger --with skills --codex-descriptions --out /tmp/trig-h
python3 $R grade skills/humanizer --out /tmp/trig-h
```
