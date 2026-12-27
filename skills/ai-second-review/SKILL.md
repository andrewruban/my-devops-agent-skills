---
name: ai-second-review
description: Use when the user asks to involve outside models - an AI consilium of Codex and/or Google Antigravity (agy) - to review a plan, diff, MR, runbook, test bundle or open question ("консилиум", "AI консилиум", "отдай кодексу", "спроси антигравити", "отдай agy", "codex review"), asks whether they have seen the current version ("кодекс видел изменения?", "антигравити проверял?"), or asks what they answered ("что ответил кодекс", "что ответил антигравити", "check answer"). Also run directly as /ai-second-review. Not for deciding on your own that something needs an outside review.
compatibility: "Requires `python3`, GNU `timeout`, and `codex` 0.172+ (codex-cli) or `agy`, tested with agy 1.5.29. Optional: `git` for the diff case, `glab` for the mr case."
argument-hint: "[plan|diff|mr <id>|questions|tests|status|answer] [codex|agy|both] [cmd] [path or topic]"
---

# ai-second-review

Second opinions from outside models, read-only, one round at a time: the local Codex CLI (`codex exec`) and the
Google Antigravity CLI (`agy -p`). Every participant gets the same request (`request-template.md`) and answers in the
same schema (`response-schema.json`); Claude re-checks their findings and puts them side by side. The value is where
they disagree.

## When

- Only after the user asks for it in this conversation. Approval of a change is not a request for a review.
- Ask «Отдать на консилиум?» (or «Отдать Codex на ревью?» for Codex alone) in its own message, after the change is
  done and reported — never in the same message that asks the user to approve a change.
- A GO from any participant is not the user's approval. Before any following change, show it and wait for the
  user's yes to that change.

## Pick participants

| User says | Participants |
|---|---|
| «консилиум», `both`, or no model named | `codex` + `agy` |
| Codex named («отдай кодексу», `codex`) | `codex` only |
| Antigravity named («спроси антигравити», «agy», `agy`) | `agy` only |

## Pick the case

The `/ai-second-review` argument or the user's words pick one row. If neither makes the case clear, ask in one line which case.

| Case | User says | Under review (request §4) |
|---|---|---|
| `plan` | «отдай план», «проверь runbook» | the plan or runbook files |
| `diff` | «отдай изменения», «наши изменения на консилиум» | `git diff $(git merge-base <base> HEAD)` (committed, staged and unstaged changes) plus untracked files, saved to `$S/in/<topic>-r<N>.diff`; §2 records `<base>` and `git rev-parse HEAD` |
| `mr <id>` | «проверь MR !123» | `glab mr diff <id>` and the MR description, saved to files |
| `questions` | «спроси», «что посоветуют» | the context files |
| `tests` | «тест на ревью перед запуском» | every script, manifest, fixture, values file, image reference and cleanup step |
| `status` | «кодекс/антигравити видел изменения?» | no run: `shasum -a 256 -c` on §4 of the newest request; report per file seen in r<N> / changed since r<N> / never sent, and which participants answered r<N> |
| `answer` | «что ответил кодекс/антигравити», «check answer» | no run: go to "After the run" with the newest answers |

**Who runs it:** `cmd` in the arguments, or «дай команду», means the user runs it; otherwise Claude runs it.

## Checklists (request §5)

| Case | Reviewers check |
|---|---|
| `plan` | steps complete and in order · prerequisites · blast radius · rollback per step · verification per step · stop conditions |
| `diff`, `mr` | matches the stated goal · correctness · neighbour conventions · secrets, IAM, network exposure · restart or rollout impact · rollback |
| `tests` | cannot touch prod · cleanup · repeatable · what proves pass and fail · files match the hashes |
| `questions` | per option: pros, cons, risks, what other environments do · a recommendation |

## Build the request

Round files live in `S=<scratchpad>/consilium` (`mkdir -p "$S/in"`), named `<topic>-r<N>`. Inputs every
participant reads go in `$S/in/`; answers and logs stay in `$S`. Of `$S`, both participants are given only
`$S/in`, and request §1 tells every reviewer not to open other reviewers' answers:

| File | What |
|---|---|
| `in/<topic>-r<N>-request.md` | the request, shared by all participants; diffs and MR files go in `in/` too |
| `<topic>-r<N>.codex.json` | Codex's answer |
| `<topic>-r<N>.agy-raw.json` | agy's raw output |
| `<topic>-r<N>.agy.json` | agy's answer, extracted |
| `<topic>-r<N>.<codex\|agy>.log` | each participant's log |
| `<topic>-r<N>.<codex\|agy>.exit` | each participant's exit code, written by the run block |

`<topic>` is short kebab-case (`cache-migration-plan`, `mr-123`). The next round of a topic is N+1; before it, write
Claude's replies to round N (per finding: agree / disagree and what changed) to `$S/in/<topic>-replies-r<N>.md`, and
§2 points only at replies files in `$S/in/`. Raw answers, `.exit` files and logs in `$S` are never named in a
request and never given with `--add-dir`.

Copy `request-template.md` to `$S/in/<topic>-r<N>-request.md` and fill every `{{...}}`; leave no placeholder.
Options for questions live in §6 or in the task's review log, never only in a command line.
If the task keeps a review log (`REVIEW-LOG-*.md`), write the entry there per the protocol at its top and make §3 point at it.

## Run

Shell variables do not persist between Bash calls: each block below sets its own. Fill `<scratchpad>`, `<topic>`,
`<N>`, `<skill base directory>` (given when this skill loads) and the directories before running.

**Models.** Neither command names a model: each participant reviews with the default of its own CLI, so a
newer default is picked up without a change here. A model is named in two cases. For agy, the block below
passes `--model` when the environment variable `AGY_MODEL` is set: the user exports it to pin a model for
every round, or you set it for one round when the user asks, to an id from `agy models` (some models need
`GEMINI_API_KEY`, ADC (`AGY_ADC_AUTH`) or an enterprise gateway). For Codex, add `--model <id>` when the user
asks, and `--effort <level>` with it: `codex-review.py` leaves the user's `config.toml` out, so a model set there
is not used. A model that the installed Codex does not list gets a note on stderr and is still tried.
`--dry-run` prints the Codex command and starts no review. Next to each verdict report the CLI version,
the model and the effort: for Codex from the top of its log, for agy from `agy --version` and `AGY_MODEL`. What
neither shows is `inherited/unknown`.

**Directories given to participants** (`--root`, `--read`, `--add-dir`): only the repos the review needs. Never a
directory that holds live secrets (`kubeconfigs/`, `.env`, `*.tfstate`, credentials files): name the narrowest
repo instead (`infra/service-a`, not `infra/`). Before a `diff` round, `git status --short` must show no
secret-shaped untracked file. For Codex the sandbox enforces these directories: a command it runs reads nothing
else in the home folder or in `/tmp`, and no `.env`, state or key file inside them. For agy the secret rule in
request §1 is an instruction, not an enforced boundary.

**Limits.** One round per request of the user, at most two participants, 25 minutes each. Another round, or a
rerun of a participant that failed, only when the user asks.

Codex:

```bash
S=<scratchpad>/consilium; K=<skill base directory>; R=<topic>-r<N>
command rm -f "${S:?}/${R:?}.codex.json" "${S:?}/${R:?}.codex.exit"
timeout --kill-after=30s 25m python3 -I "$K/codex-review.py" \
  --root <repo root> --read "$S/in" [--read <other repo> ...] \
  --schema "$K/response-schema.json" --out "$S/$R.codex.json" \
  < "$S/in/$R-request.md" > "$S/$R.codex.log" 2>&1; rc=$?; echo "$rc" > "$S/$R.codex.exit"; echo "exit=$rc"
```

`codex-review.py` starts `codex exec` in a sandbox without writes and network, and first checks that the sandbox
holds. `exit=3` means it does not: report the line in the log. Never start `codex exec` directly instead. In a
linked Git worktree, add the main repository's `.git` with `--read` when the review needs the history.

Antigravity. The prompt is one line pointing at the request file, so the request never hits the argv
limit; agy gets `$S/in`, not `$S`:

```bash
S=<scratchpad>/consilium; K=<skill base directory>; R=<topic>-r<N>
M=(); [ -n "${AGY_MODEL:-}" ] && M=(--model "$AGY_MODEL")
command rm -f "${S:?}/${R:?}.agy-raw.json" "${S:?}/${R:?}.agy.json" "${S:?}/${R:?}.agy.exit"
cd <repo root> || { echo cd-failed > "$S/$R.agy.exit"; echo "exit=cd-failed"; exit 1; }
timeout --kill-after=30s 25m agy -p "Read $S/in/$R-request.md and follow it exactly." \
  --mode plan --sandbox "${M[@]}" --settings "$K/agy-settings-ro.json" --print-timeout 20m \
  --add-dir "$S/in" [--add-dir <other dir> ...] \
  --json-schema "$K/response-schema.json" --output-format json \
  > "$S/$R.agy-raw.json" 2> "$S/$R.agy.log"; rc=$?; echo "$rc" > "$S/$R.agy.exit"; echo "exit=$rc"
python3 -I "$K/extract-agy.py" "$S/$R.agy-raw.json" "$S/$R.agy.json"
```

- `agy-settings-ro.json` allows only `cat ls head tail grep wc` for this session (`rg` is left out: `rg --pre`
  runs any command; redirects such as `cat a > b` are denied, tested 2026-12-11). In headless mode any other command
  is denied and agy ends its turn with exit 0; `extract-agy.py` reports `FAIL denied` when no answer came back, and
  `WARN denied` when an answer came back from a run that lost commands.
- Add every directory the request §2 and §4 name, with `--read` for Codex and `--add-dir` for agy, or the
  participant cannot read it.
- **Claude runs it:** each participant as its own Bash call with `run_in_background: true`, both in one message; wait
  for the completion notifications; do not poll. A real agy review of a ~260-line document took ~4.5 min.
  **Timeout:** both commands run under `timeout --kill-after=30s 25m` (Homebrew coreutils), and agy also stops
  itself at 20 min (`--print-timeout`), so every run ends and its completion notification arrives. `exit=124` means
  timed out, `exit=137` means killed after ignoring the stop signal.
- **The user runs it:** give each command as one complete block with absolute paths and no unset variables, say which
  terminal, the expected result (`exit=0` and the answer `.json`), and what to do if it fails. Then wait until the
  user says it finished.

## After the run

1. Every time (also for the `answer` and `status` cases), for each participant: read `$S/$R.<codex|agy>.exit`. A
   missing file or a value other than `0` means that participant failed (`124` timed out, `137` killed,
   `cd-failed`), whatever its answer file holds. For agy, re-run `extract-agy.py` on the raw file; it rewrites the
   answer and prints any `FAIL` or `WARN denied` again. Then for each participant:
   `python3 -I "$K/check-answer.py" <answer.json>`. A non-zero or missing `.exit`, a missing answer, a `FAIL`
   from `extract-agy.py` or `check-answer.py` means that participant failed: show that `FAIL` line and the
   last 20 lines of its log, and go on with the others. All failed → stop. A `WARN denied` line is reported next to
   that participant's verdict as reduced coverage.
2. Present the answers to the user in Russian, in this order:
   - Per participant: `Codex r<N>: <verdict>` / `Antigravity r<N>: <verdict>` and the `summary`.
   - Findings table, ids `C-n` (Codex) and `A-n` (Antigravity); the same issue from both on one row; rows where they
     disagree first: `ID | Severity | Где | Что | Codex | Antigravity | Claude`, where Claude is agree / disagree
     (reason) / needs evidence. Re-check each factual claim with commands before agreeing.
   - `missing` and `not_verified` as two short lists, each item tagged with its participant, if not empty.
   - The decision table, one row per §6 question:

| Вопрос | Варианты | Codex | Antigravity | Claude |
|---|---|---|---|---|
| **1. <question>** | **(а)** recommended · (б) … | `choice` and `reason` | `choice` and `reason` | **choice** + one-line reason |

3. Stop. Before anything that changes a repo or infra, show the exact change and its target and wait for the
   user's yes.

## Common mistakes

| Mistake | Instead |
|---|---|
| Sending for review right after the user approved a change | Do the change, report, then ask separately |
| Answering «кодекс видел?» from memory | `status`: check the hashes |
| Codex prompt passed as `"$(cat file)"` | `< file`: no argv limit, no double quoting |
| agy exit 0 read as success | Run `extract-agy.py`: an empty answer after a denied command is a failure |
| `--dangerously-skip-permissions` to get past a denial | Never; use the built-in read tools or add a read-only command to `agy-settings-ro.json` with the user's approval |
| A participant said GO, so proceeding | GO is input; the user decides |
| Summarising an answer from memory | Read the `.json` answer |
| Forwarding a finding without re-checking it | Re-check with commands; mark unverified ones "needs evidence" |
