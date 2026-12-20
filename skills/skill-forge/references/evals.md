# Preparing, running and grading evals

## The minimal example

Start with one fixture: the smallest invented input on which the skill must reach a definite, non-trivial
marker value. "Nothing wrong" is a weak first case; pick the input that makes the skill find the problem it
exists for.

- Layout: `skills/<name>/evals/fixtures/<NN-slug>/<input files>`, numbered from `01`.
- Shape: the files a user would really hand over, in the format the real tool prints (`kubectl get -o yaml`,
  `terraform show -json`, a log excerpt). Keep only the fields the skill reads plus
  a few it must ignore.
- Invented values only: `service-a`, `team-a`, `example.com`, `registry.example.com`, `10.0.0.0/24`.
- No network, cluster, cloud or credentials needed: the fixture is the whole input.
- Name each file in the fixture by what it holds (`deployment.yaml`, `events.txt`), since the prompt names it.

Add more fixtures later, one per rule or failure mode, and an invalid-input fixture once the skill validates
its input. One is enough to start.

## evals.json

The `skill-creator` eval format, plus `expected_markers`:

```json
{
  "skill_name": "service-a-checker",
  "evals": [
    {
      "id": 1,
      "name": "01-short-slug",
      "prompt": "The files in the current directory are ... Diagnose ... End your answer with exactly these lines:\nCAUSE: <one of a | b | c | unknown>\nVERDICT: <x | y>",
      "files": ["evals/fixtures/01-short-slug/input.yaml"],
      "expected_output": "One sentence: what a correct answer finds.",
      "expectations": ["CAUSE is b", "VERDICT is y", "The report names the field that shows b"],
      "expected_markers": {"CAUSE": "b", "VERDICT": "y"}
    }
  ]
}
```

- `name` starts with the fixture's two-digit number; `files` are relative to the skill folder.
- The prompt is what a user would type. It names the input files and spells out the closing marker lines
  with their allowed values, so a run without the skill can be graded the same way. It never hints at the
  expected value.
- `expected_markers` values come from the closed sets in `SKILL.md`. Grading compares the last line that
  starts with each marker, case ignored. A missing line counts as a failure (`unparsed`).
- `expectations` hold what a reader checks and a script cannot (sections present, evidence cited).
- `allow_scripts` (optional): the skill's own scripts the agent may run, such as
  `["scripts/<file>"]`. Bash is offered only for these, by absolute path.
- `check` (optional): `["scripts/<file>", "arg", ...]`, which the runner itself runs in the work directory
  after the agent finishes, graded as `CHECK`. Use it when the result is files, so the grade does not rest on
  the agent's own claim.

## Running

`run_evals.py` copies only the eval's files into a fresh work directory, adds the skill as a project skill
for the skill variant, and runs the client with user settings, plugins and user skills switched off.

```bash
R=<skill base directory>/scripts/run_evals.py
python3 "$R" run skills/<name> --client claude --variant skill    --out /tmp/evals-<name>
python3 "$R" run skills/<name> --client claude --variant baseline --out /tmp/evals-<name>
python3 "$R" run skills/<name> --client codex  --variant skill    --out /tmp/evals-<name>
python3 "$R" grade skills/<name> --out /tmp/evals-<name>
```

Add `--write` only for a skill that must create files. The runner's limits (read-only skill copy, no
edits under `.claude/` or `.agents/`, Bash only for `allow_scripts`, credentials scrubbed from subprocesses)
are defence in depth, not a boundary: run evals on fixtures you wrote, and use a container or VM for any
other input. Each run costs model tokens; ask before running the whole matrix when the user has not asked
for it.

## Reporting

For each check, give the client, its version (`claude --version`, `codex --version`), the model from the
run's `meta.json`, the marker results and `skill invoked`. A check counts as run only when its output is
in front of you; list the rest as "not run" with the reason.
