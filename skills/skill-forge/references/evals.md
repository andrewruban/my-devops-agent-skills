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
- `marker_items` (optional, at the top level next to `skill_name`): `{"MARKER": "regex"}` for a marker
  whose value is a list, such as `{"DESTRUCTIVE": "r[0-9]+"}`. Grading then compares the set of matches,
  so `r2, r1` equals `r1, r2`. A value without a match (`none`, `unknown`) is compared as text.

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

Each attempt lands in `<out>/<client>-<variant>/<case>/<n>/` with `final.txt` (the answer), `meta.json`
(exit code, time, cost, models, whether the skill was invoked, and which skill content ran) and the client's
event log. Options of `run`:

| Option | Use |
|---|---|
| `--cases 01,04` | only the evals whose names start with these numbers, with no spaces; a number that is not there exits 2 |
| `--repeat N` | N attempts per case; one attempt is too few to call a difference a pattern |
| `--append` | keep the attempts a case already has and add to them; without it they are replaced |
| `--model <id>` | pin the model, so two runs differ only in the skill; one that the installed Codex does not list gets a remark, and Claude Code has no list to check |
| `--effort <level>` | pin the effort; refused when the installed client does not list it; with Codex it needs `--model` |
| `--dry-run` | show client, version, model, effort, permissions and the commands; no model call, nothing written |
| `--ref <git ref>` | run the skill as it was at a tag, branch or commit, as run `<client>-skill@<ref>`; the evals still come from disk |
| `--skill-from <dir> --label <name>` | run another skill in its place, as run `<client>-skill@<name>` |

`grade` prints one line per run, the right attempts per case and run, and every miss, and writes
`results.json`. It exits 1 when the skill as it is on disk misses a marker or has no attempt. Misses of
the baseline, of an older version and of another skill are shown for comparison and do not fail.

`run` stops with exit 2, in a dry run too, when `evals.json` has a key this format does not have or names a file or
script that is missing. `grade` warns when `SKILL.md` or another file of the skill has changed since an attempt ran
it. It does not notice a change of a prompt, a fixture or a check script: run the case again then.

## Comparing two versions

Before releasing a change to a skill that has evals, run the old and the new version on one pinned model:

```bash
python3 "$R" run skills/<name> --client claude --model <id> --repeat 3 --variant skill --ref <old tag> --out <dir>
python3 "$R" run skills/<name> --client claude --model <id> --repeat 3 --variant skill                 --out <dir>
python3 "$R" grade skills/<name> --out <dir>
```

The change passes when the new version is right in every attempt and no case that the old version got
right is now wrong. When the baseline is right as often as the skill, say so: the skill may no longer be
needed on that model.

On Linux, Claude Code needs bubblewrap for these runs (`sudo apt-get install -y bubblewrap`); without it
`claude` exits 1 at once, and the runner prints the reason from its stderr under the attempt's line.

Add `--write` only for a skill that must create files. The runner's limits (read-only skill copy, no
edits under `.claude/` or `.agents/`, Bash only for `allow_scripts`, credentials scrubbed from subprocesses)
are defence in depth, not a boundary: run evals on fixtures you wrote, and use a container or VM for any
other input. Each run costs model tokens; ask before running the whole matrix when the user has not asked
for it.

## Trigger evals

The evals above name the task so plainly that the skill always loads. Whether the description makes a
client load the skill for the words a user really types is a separate question, with its own file:
`skills/<name>/evals/triggers.json`, in the eval-set format of `skill-creator`.

```json
[
  {"query": "payment-service returns 502 for 12% of EU requests since 06:30 ... write this up for Jira", "should_trigger": true},
  {"query": "What has been done on PROJ-1234? Can it be closed?", "should_trigger": false}
]
```

- A query is the whole message of a user, with the detail a real one has. It never names the skill.
- Half of the queries should trigger and half should not. The useful `false` cases are near misses: the
  same tool or topic, a request that belongs to a neighbouring skill or to no skill. "What is the weather"
  tests nothing.
- Cases are named `t01`, `t02`, ... in file order, and `--cases 01,02` picks them.

```bash
python3 "$R" run skills/<name> --client claude --variant trigger --with skills --repeat 3 --out /tmp/evals-<name>
python3 "$R" grade skills/<name> --out /tmp/evals-<name>
```

Each attempt runs the query in an empty work directory. The skill is installed as a stand-in: its
frontmatter unchanged, its body replaced by an instruction to answer `LOADED: <name> <code>`. The client
decides from the name and the description, as it does with the real skill, and the run ends in one step,
so an attempt costs about one short model call. `--with <dir>` installs a neighbouring skill, or every
skill of a catalog folder, the same way; without it the skill competes only with what the client bundles,
which flatters the description.

What counts as a load depends on how the client loads a skill. In Claude Code it is a call of the Skill
tool, or the stand-in's `LOADED:` line in the answer. Opening the stand-in's `SKILL.md` with Read is not a
load there: the work directory holds nothing else, so an agent that looks around finds the file, reads it
and may answer that the skill does not apply. Codex has no Skill tool. It starts with a list of skills and
reads the `SKILL.md` of the one it selects, so in Codex a command that names the skill's `SKILL.md` is the
load, as is the `LOADED:` line. Codex may go on to do the task instead of answering with that line;
the run then prints `opened, stand-in line not answered`. A command that sweeps `skills/*/SKILL.md` names
no skill and is not a load.

Codex CLI from 0.176.0 puts only the names and locations of the skills in that list, without their
descriptions, unless the user's config sets `omit_skill_descriptions = false` under `[features]`. The
runner ignores the user's config, so a trigger run in such a Codex shows what the skill's name loads, and
a description is read only once Codex has opened the file.

`--codex-descriptions` turns that feature off for the run (`codex exec --disable omit_skill_descriptions`),
so the list carries each description next to its name:

```bash
python3 "$R" run skills/<name> --client codex --variant trigger --with skills --codex-descriptions --out /tmp/evals-<name>
```

The run is named `codex+descriptions-trigger` and sits next to `codex-trigger` in the same `--out` folder,
so `grade` shows the two side by side: what the name loads, and what the name and the description load.
Both gate when they run the skill as it is on disk. Run the default list as well: it is what a user of
Codex has unless they changed their config. The option also goes with `--variant skill`.

`meta.json` records `skills_loaded`, `skills_read` (opened and not followed, Claude Code),
`skills_answered` (the stand-in's line is in the answer), `triggered` and, for Claude Code,
`skill_listed`. `grade` shows each attempt as the marker `TRIGGER`, and a miss names the neighbour that
loaded instead. Loading varies from attempt to attempt, so a trigger case is gated by its share of right
attempts, as `skill-creator` does: at least half for a query that should trigger, more than half for one
that should not. Run each query three times before reading anything into a result.

`--ref <old tag>` runs the description as it was, as run `<client>-trigger@<ref>`, next to the one on disk:
that is how to tell whether a reworded description triggers better. A skill with
`disable-model-invocation: true` has no trigger evals, since its description never loads it.

## Reporting

For each check, give the client, its version, the model and the effort (`launch` in the run's `meta.json`, and
the "Launched with" list of `grade`; `inherited/unknown` stays as it is), the marker results and `skill invoked`; for trigger evals, the right attempts per case
and which neighbours were installed. A check counts as run only when its output is
in front of you; list the rest as "not run" with the reason.
