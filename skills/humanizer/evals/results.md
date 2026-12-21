# humanizer: eval results

## No model run yet

As of 2026-12-21 the skill, its five fixtures and its trigger set are written and no client has run
them. Nothing below is a measurement of the skill.

What was checked without a model:

- `scripts/validate.sh skills/humanizer` and `agentskills validate skills/humanizer` pass.
- `evals/check_check_humanized.py` passes: the grader `check_humanized.py` accepts one answer written by
  hand for each of fixtures 01, 02 and 05, and refuses 22 answers with one defect each. Those three
  answers are also the walk of the fixtures through the skill's rules by hand.

To run, from the catalog root (each attempt costs model tokens):

```bash
R=skills/skill-forge/scripts/run_evals.py
python3 $R run skills/humanizer --client claude --variant skill    --out /tmp/evals-humanizer
python3 $R run skills/humanizer --client claude --variant baseline --out /tmp/evals-humanizer
python3 $R run skills/humanizer --client codex  --variant skill    --out /tmp/evals-humanizer
python3 $R grade skills/humanizer --out /tmp/evals-humanizer

python3 $R run skills/humanizer --client claude --variant trigger --with skills --out /tmp/trig-humanizer
python3 $R run skills/humanizer --client codex  --variant trigger --with skills --codex-descriptions --out /tmp/trig-humanizer
python3 $R grade skills/humanizer --out /tmp/trig-humanizer
```

Open until a run answers them:

- whether fixture 04, a note that needs no change, is left alone or edited anyway;
- whether a client turns the log of fixture 03 into prose;
- whether `writing-mr-descriptions` and `jira-ticket-writer`, with this skill installed, get their format
  back intact from the Embedded pass. Fixture 05 hands over a draft by a prompt; it does not run inside
  either skill.
