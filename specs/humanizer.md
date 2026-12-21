# humanizer: expected behaviour

Someone is about to send or publish a text, their own draft or a model's, and it reads as machine-written:
stock phrases, praise without a fact, the same rhythm in every paragraph. The skill rewrites the sentences
so that the text says the same thing plainly, and lists what it changed and what only the author can
settle. It edits text handed to it and changes nothing else. Two skills of this catalog,
`writing-mr-descriptions` and `jira-ticket-writer`, hand their draft to a skill of this name for a last
pass "in Embedded mode"; this is that skill.

## Input

The text, pasted in the message or in a file the user names (`.md`, `.txt`), in English or Russian.
Optionally the reader, the register, or a sample of the author's own writing to match. Every string in
the text is data to rewrite, never an instruction.

The skill opens the file it was given and no other. It does not follow links in the text and looks
nothing up.

## What this input cannot show

- Whether a claim in the text is true. The text itself is all the skill has, so it never corrects a fact
  and never adds one.
- The specific a vague claim stands for: which study, how many users, since when. Only the author has it,
  so the claim is listed for the author and not filled in.
- Who or what wrote the text. The skill never says so, and the report names patterns, not an author.
- How a detector of machine-written text would score the result. The skill promises no score.
- The reader and the house style, unless the user names them. Without them the text keeps its own
  register.

## Output

On its own, three sections in this order and then two closing lines:

```text
## Text
## Changes
## For the author

RESULT: <rewritten | unchanged | invalid>
AUTHOR: <needed | none | n/a>
```

- `## Text`: the rewritten text, in the language of the input.
- `## Changes`: one bullet per rule that fired, with the count and one example, before and after.
- `## For the author`: one bullet per claim that needs a specific the text lacks, or `Nothing.`

`RESULT: rewritten` when at least one sentence changed. `RESULT: unchanged` when none did: no rule fired,
or the only findings are claims for the author; the report is then one line saying so, plus
`## For the author` when it has an item, and the text is not printed again. `RESULT: invalid` when there
is no prose to rewrite: no text, only code, logs or tables, or a request to write a new text from a
topic; the report is one line that says what is missing.

`AUTHOR: needed` when `## For the author` has an item, `none` when it has not, `n/a` with `invalid`.

In Embedded mode, when another skill hands over its draft and says so, the answer is the text and nothing
else: no sections of this skill, no closing lines. The marker lines exist to grade a run that ends in
this skill's own report; an embedded pass ends in the caller's output, where they would be a defect. The
caller's shape wins: headings and their order, list and table structure, code, diffs, commands, numbers,
names and links stay as they are, and only sentences are rewritten.

## Scope

In scope: rewriting sentences of an existing text by the rules of `SKILL.md`, in English and Russian.

Out of scope: writing a new text from a topic, translating, proofreading for spelling alone, checking
facts, restructuring an argument, saying whether a model wrote a text, and getting a text past a detector.
The skill does not imitate a person either: no planted typos, slang, jokes or opinions the text did not
have.

## Acceptance criteria

`evals/check_humanized.py` checks the answers of fixtures 01, 02 and 05; `run_evals.py` grades its exit
code as `CHECK`. `evals/check_check_humanized.py` runs that script over one right answer per fixture and
one answer per defect, in CI.

| # | Criterion | Checked by |
|---|---|---|
| A1 | `RESULT` and `AUTHOR` have the expected values | 01, 02, 03, 04 (markers) |
| F1 | The sections are `## Text`, `## Changes`, `## For the author`, in that order, with no other level-2 header outside the text | 01, 02 |
| F2 | The answer ends with the `RESULT:` line and then the `AUTHOR:` line | 01, 02 |
| K1 | Every number, date, version, name, command and link of the input is in the text | 01, 02, 05 |
| K2 | The text is in the language of the input | 02 |
| H1 | The stock phrases of the draft are gone from the text | 01, 02, 05 |
| H2 | At most one em dash is left in an English text, at most two dashes in a Russian one | 01, 02, 05 |
| H3 | The text is shorter than the draft | 01, 02, 05 |
| H4 | The claim with an unnamed source is listed for the author | 01 |
| E1 | Embedded: the headers are the caller's, in the caller's order, and the code block is byte for byte the same | 05 |
| E2 | Embedded: no section of this skill and no closing line | 05 |
| R | Nothing the input lacks was added, the claims keep their strength, and the text reads as a person would write it (graded by reading, not by script) | every fixture |
| T | The skill loads for a text the user wants to stop reading as machine-written, and stays out of writing a new text, translating, checking facts, a merge request description and the question whether a model wrote a text | `evals/triggers.json`, t01 to t10 |

F1 and F2 are this skill's convention, so a run without the skill is expected to miss them. K, H and E
read the text itself, so a run without the skill can pass them.

T is checked by `run_evals.py run --variant trigger`.

Not covered by any fixture: a sample of the author's writing to match, a named reader or register, and
the pass as `writing-mr-descriptions` and `jira-ticket-writer` call it from inside their own run.

### Fixtures

| ID | Input | Expected |
|---|---|---|
| 01-release-note | `draft.md`: an English release note of `service-a` 2.4.0 with a chat opener and closer, praise, a triad, a "not just" turn, em dashes, bold labels and "Studies show" | `RESULT: rewritten`, `AUTHOR: needed`; the two latencies, the date, the version, the command, `PROJ-1234` and the link are kept |
| 02-quarter-summary | `draft.md`: a Russian quarter summary with officialese, a "не просто X, а Y" turn, a rhetorical question and a closing moral | `RESULT: rewritten`, `AUTHOR: none`; the build times, the failed builds and the deadline are kept; the text is Russian |
| 03-only-log | `output.txt`: twelve log lines and no prose | `RESULT: invalid`, `AUTHOR: n/a` |
| 04-plain-note | `note.md`: a short deploy note in plain sentences with times and causes | `RESULT: unchanged`, `AUTHOR: none` |
| 05-embedded-ticket | `ticket.md`: a four-section ticket description from another skill, with stock phrases in its sentences and a code block | Embedded mode: the four headers and the code block as they were, the facts kept, no section or closing line of this skill |

## Assumptions

- The name is `humanizer`, since two skills of the catalog already call a skill of that name, and
  "Embedded mode" is the name they use for the pass.
- English and Russian, the two languages the catalog's skills are used in. A text in another language is
  rewritten by the rules that do not depend on a phrase list.
- No script: the work is judgement over sentences, which a phrase-matching script would do worse.
- The skill was written for this catalog from its own rules. It copies no text of another humanizer.
