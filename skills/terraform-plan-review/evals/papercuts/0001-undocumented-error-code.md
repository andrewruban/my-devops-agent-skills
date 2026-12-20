# 0001: the converter writes an error code the skill does not list

Found on 2026-12-20 by reading `scripts/plan_to_changes.py` against the spec. It did not come from an
eval run or from a production incident.

## Version

- Skill: `terraform-review` (now `terraform-plan-review`) at commit `453eae9`
- Client: none. The defect sits in the files a client reads; the converter ran under Python 3.9.6.

## Input

Fixture `evals/fixtures/04-delete-rds/plan.json`, converted with a `--map` path in a folder that does
not exist.

## Expected

Every error code the converter writes appears in the list in `specs/terraform-plan-review.md` ("The codes
are ...") and in step 4 of `SKILL.md`, which lets the agent repeat a code only when it is on that list.

## Actual

```text
$ python3 scripts/plan_to_changes.py evals/fixtures/04-delete-rds/plan.json --map missing/ids.json
plan_to_changes: unwritable_map
{"schema_version": "1", "error": "unwritable_map"}
exit 2
```

`unwritable_map` is on neither list. The converter is deterministic: 1 of 1 runs.

## Impact

Low. The conversion still fails closed and the review still ends with `VERDICT: invalid-input`. The
report cannot name the cause, though, and the engineer has to find it on stderr.

## Reproduce

```bash
python3 skills/terraform-plan-review/evals/check_regressions.py   # R1 fails before the fix, passes after
```
