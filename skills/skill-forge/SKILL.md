---
name: skill-forge
description: Use when the user asks to create a new agent skill from a short task ("create a skill that ...", "make a skill for ...", "создай skill ...") in an Agent Skills catalog with specs/ and skills/ folders. Writes the spec, SKILL.md, one minimal invented fixture and an eval whose marker lines a script grades, then validates the result.
compatibility: "Requires `python3`. Optional: `claude` or `codex` to run evals with scripts/run_evals.py, which costs model tokens."
---

# skill-forge

Turn one short task into a new skill that a script can check. The order is fixed: spec, fixture and eval,
skill, review, validation. Behaviour is decided before the skill text is written.

Work from the catalog root: the folder that holds `skills/` (create `specs/` and `skills/` when the folder
is empty). If it has an `AGENTS.md` or a `CONTRIBUTING.md`, read it first; its rules win over this skill.

## 1. Pin the task

From the user's words, decide and write down:

- `<name>`: kebab-case, 1-64 characters, saying what the skill does (`terraform-plan-review`,
  `cert-expiry-check`). It must not already exist under `skills/` and must not match a skill the clients
  bundle, such as `skill-creator` or `skill-installer`.
- who uses it and what they decide with it;
- the input: which files or command output the user hands over, and what the skill must never open;
- the output: report sections and one or two closing `MARKER: value` lines with a closed set of values,
  including one for invalid or incomplete input;
- what the input cannot show, so the skill never claims it.

When the task leaves one of these open, choose the smallest reasonable option, write it under
"Assumptions" in the spec and go on; ask the user only when two options would give different skills.

Done when every item above has a value.

## 2. Write the spec

Copy `assets/spec-template.md` to `specs/<name>.md` and fill it in. Every acceptance criterion names the
fixture that checks it.

Done when the spec has input, what the input cannot show, output with marker values, scope and acceptance
criteria.

## 3. Write the minimal example and the eval

Read `references/evals.md`, then:

- write one invented fixture under `skills/<name>/evals/fixtures/01-<slug>/`: the smallest input on which the
  skill must reach a definite marker value;
- write `skills/<name>/evals/evals.json` with that eval, its prompt, `files` and `expected_markers`.

Done when the fixture needs no network, cluster or credentials, and each expected marker value is in the
closed set of step 1.

## 4. Write the skill

Copy `assets/skill-template.md` to `skills/<name>/SKILL.md` and fill it in against the spec. Add
`scripts/` only for work a model does badly (parsing, conversion, counting) and call each script as
`<skill base directory>/scripts/<file>`. Keep detail that only some runs need in `references/`.

Done when every rule in the spec appears in `SKILL.md`, and the output format ends with the marker lines.

## 5. Review

Read `references/review.md` and check the draft against each rule. Fix what fails. Walk the fixture through
the skill by hand and confirm it reaches the expected marker values.

Done when every rule passes or the spec says why it does not apply.

## 6. Validate

```bash
python3 <skill base directory>/scripts/validate_skills.py skills/<name>
```

If the catalog has `<catalog root>/scripts/check-anon.sh`, run it too. Fix and repeat until the validator exits 0.

Done when the validator prints `ok    <name>`, or you report why it could not run.

## 7. Report

List the files written, the assumptions from step 1, and the commands that run and grade the eval in each
client (from `references/evals.md`, with `<skill base directory>` replaced by the real path). Do not run the
evals unless the user asked: they cost model tokens. Do not install or commit.

When the catalog's rules ask for more before a pull request, such as a risk level, a security scan, or an
approval or a label that only a person gives, add a section "Left before the pull request": one line per step
not done yet, in the catalog's order, with its file or exact command and who does it, you or the user. Never run
an approval or add a label that records a person's review; the user does that after reading the skill. Without
such rules, leave the section out.

End the reply with exactly these two lines:

```text
SKILL: skills/<name>
VALIDATION: pass | fail | not-run
```
