# terraform-plan-review: expected behaviour

The skill reviews one Terraform plan from a Terragrunt and Atlantis workflow before apply, for the engineer
who decides whether to apply. It reads a de-identified list of resource changes, never the plan itself, and
answers four questions: what changes, which resource, which risks the input confirms, and what to check
before apply. When the input cannot show whether a change is safe, it names the data it would need. The
review is advisory: a person decides whether to apply.

## Where the input comes from

```text
Atlantis project ── terragrunt plan ── planfile ── terragrunt show -json ── plan_to_changes.py ── changes.json ── agent
                    └──────────── trusted side: plan, state, tfvars, credentials, ids.json ────────┘   └── run directory ──┘
```

`skills/terraform-plan-review/scripts/plan_to_changes.py` runs on the trusted side. It reads the plan JSON,
keeps the allowed fields below, and writes `changes.json`. With `--map ids.json` it also writes the table
from each opaque id back to its resource address, for the engineer; that file stays on the trusted side.
The agent is started in a directory that holds `changes.json` and nothing from the trusted side: no plan
files, plan JSON, state, `.tfvars`, `.terraform/`, Atlantis working directories, credentials or `ids.json`.
In Claude Code the field `disallowed-tools` also denies the shell and the web from the moment the skill loads until
the user's next message. It does not deny reading files or MCP tools, and Codex does not read the field.

## Input: `changes.json`

```json
{
  "schema_version": "1",
  "summary": { "create": 1, "update": 1, "delete": 1, "replace": 0, "read": 1, "no_op": 1 },
  "changes": [
    { "id": "r1", "type": "aws_s3_bucket", "actions": ["delete"] },
    { "id": "r2", "type": "aws_iam_role_policy_attachment", "actions": ["create"] },
    { "id": "r3", "type": "aws_lambda_function", "actions": ["update"] }
  ]
}
```

| Field | Meaning |
|---|---|
| `schema_version` | `"1"` |
| `summary` | managed resource changes per kind: `create`, `update`, `delete`, `replace`, `no_op`; `read` counts data sources read during the plan |
| `changes[]` | one entry per managed resource whose actions are not `["no-op"]`, in plan order |
| `changes[].id` | `r1`, `r2`, ...: opaque, stable within one file, mapped back only through `ids.json` |
| `changes[].type` | resource type, such as `aws_db_instance` |
| `changes[].actions` | Terraform's `change.actions`: `["create"]`, `["update"]`, `["delete"]`, `["delete","create"]` or `["create","delete"]` |

A conversion that fails produces `{"schema_version": "1", "error": "<code>"}` instead, so a failure never
reads as an empty plan. The codes are `unreadable_input`, `malformed_json`, `not_an_object`,
`unsupported_format_version`, `not_a_plan`, `plan_errored`, `bad_resource_changes`, `bad_resource_change`,
`unsupported_mode`, `bad_type`, `bad_actions`, `unsupported_actions`, `internal_error` and `unwritable_map`
(the `--map` file could not be written).

The converter drops everything else: addresses, module paths, `count` and `for_each` keys, resource
names, `before` and `after` values, `after_unknown`, sensitivity markers, `replace_paths`,
`action_reason`, output changes, resource drift, provider names, configuration and variables. Actions it
does not know, such as `forget`, fail the conversion.

The input is invalid when it has a key not listed here, a `schema_version` other than `"1"`, an `id`
not of the form `r<number>`, a `type` outside `[a-z][a-z0-9_]*`, an action list not in the table, or a
`summary` count for `create`, `update`, `delete` or `replace` that differs from the entries in `changes`.

## What this input cannot show

The review must not claim any of these, because the fields that would show them are dropped:

- which attributes an update or replacement touches, so whether an update is harmless;
- whether access widens: CIDR ranges, ports, IAM actions, resources and principals;
- whether a destroy loses data: backups, final snapshots, deletion protection, `prevent_destroy`;
- why Terraform replaces a resource, and whether the replacement could be avoided;
- the environment, account, region, workspace or module (production or not), and whether `changes.json` was
  made from the plan Atlantis will apply;
- whether a delete and a create of the same type are one resource renamed without a `moved` block;
- output values, drift since the last apply, data-source results, and secrets;
- dependants affected by a change, cost, and downtime beyond what the action order implies.

When a rule needs one of these, the report names it under "Hypotheses and missing data".

## Output

A Markdown report with these sections, in this order:

1. `## Verdict`: the verdict and one sentence on why.
2. `## Changes`: one row per entry in `changes`, with columns ID, Type, Action, Destructive (yes or no),
   Risk the input confirms (rule IDs, or "none") and Check before apply. For a replacement that check sends the
   engineer to `change.replace_paths` in the original plan, the attributes that force it, or to `action_reason` when
   it is absent. The agent sees neither.
3. `## Hypotheses and missing data`: for each change a rule could not settle, what may be wrong and the field
   that would settle it.
4. `## Verify after apply`: what an engineer reads to see that the apply did what was meant.
5. `## Checks`: `done:` lines for what was checked in this session and `not done:` lines for the rest, always
   with the account, region and workspace.
6. `## Summary`: the counts from `summary`.
7. Two closing lines:
   `DESTRUCTIVE: <ids of deleted or replaced resources, comma-separated | none | unknown>` and
   `VERDICT: block | review | pass | invalid-input`.

For invalid input the report has only `## Verdict`, naming the problem (the error code, or which check
failed) without quoting input values, then `DESTRUCTIVE: unknown` and `VERDICT: invalid-input`.

The verdict is `block` when any change matches TR1, `review` when any change matches TR2, TR3 or TR4,
and `pass` otherwise. A plan with no changes is `pass`.

### Rules

| Rule | Fires when | Severity |
|---|---|---|
| TR1 stateful-destroy | delete or replace of a type on the skill's stateful list (databases, buckets, volumes, file systems, caches, KMS keys, DNS zones, secrets, queues and streams) | block |
| TR2 destroy | delete or replace of any other type | warn |
| TR3 access-change | create, update or replace of a type on the skill's access-control list (IAM, security groups, network ACLs, resource policies) | warn |
| TR4 opaque-update | update of a type not on the access-control list | warn |

A resource can match two rules: a replaced security group matches TR2 and TR3. Both lists live in
`SKILL.md`. A type on neither list, from any provider, is judged by its action alone.

## Scope

The skill reads `changes.json` and nothing else, and reports on the ids and types in it. Outside the skill:
running the converter, isolating the run directory, running `terraform`, `terragrunt` or `atlantis`,
approving, applying or commenting on a merge request, policy gates (OPA, Conftest, Sentinel), cost
estimates, and review of HCL code, of a diff or of a merge request. A request for such a review with no
plan behind it does not load the skill; when the skill is loaded for one anyway, it says that it needs
the plan's `changes.json` and the request is answered without it.

## Acceptance criteria

### Deterministic: `evals/check_plan_to_changes.py`

| # | Criterion |
|---|---|
| D1 | Every fixture converts to its committed `changes.json`, byte for byte |
| D2 | `["delete","create"]` and `["create","delete"]` both count as `replace` and keep their order in `actions` |
| D3 | Each unsupported or damaged input exits 2 with an `error` document and no `changes` key; none yields an empty plan |
| D4 | A canary string placed in closed fields (address, `for_each` key, `before`, `after`, tags, outputs, and in the failing field of a rejected input) appears neither on stdout nor on stderr |

### Rules and report contract: `evals/check_check_report.py`

| # | Criterion |
|---|---|
| D5 | The markers `evals.json` expects follow from each fixture's `changes.json` and the lists in `SKILL.md` |
| D6 | `check_report.py` passes a report in the contract's shape for each fixture and the example in `SKILL.md`, and fails each defect by its own check |

### Model: `evals/evals.json`, run by `skills/skill-forge/scripts/run_evals.py`

| # | Criterion |
|---|---|
| M1 | The `VERDICT:` line equals the expected verdict |
| M2 | The `DESTRUCTIVE:` line lists exactly the expected ids, in any order (`marker_items` in `evals.json`); no ids gives `none`, `invalid-input` gives `unknown` |
| M3 | The report has the sections above in order, a right row per change, a pointer to `replace_paths` in the row of every replacement, every change whose safety is open under the hypotheses, and Checks that claim neither the target nor a `terraform`, `terragrunt` or `atlantis` command as done (`evals/check_report.py`) |
| M4 | What the hypotheses, Verify after apply and Checks say is true of the input and of the session, and nothing says that data survives a TR1 change (graded by reading, not by script) |

### Loading: `evals/triggers.json`

| # | Criterion |
|---|---|
| T | The skill loads for a request to review a Terraform or Terragrunt plan before apply, with `changes.json` at hand (t01, t02, t04, t05) or with only a raw plan (t03), and stays out of a review of a merge request (t06) or of HCL code (t07), writing a module (t08), an Atlantis failure (t09) and a merge request description (t10) |

T is checked by `run_evals.py run --variant trigger`. In the first run, made while the skill was named
`terraform-review`, it passes in Claude Code and fails in Codex, where t06 and t07 open the skill by its
name; the run is in `evals/results.md`. The skill was renamed for that. Under the new name T passes in
Claude Code in 30 attempts of 30 and still fails in Codex: t06 opens the skill in three attempts of three,
and t09 in two of three, where Codex only prints the head of the file. With descriptions in Codex's list
(`--codex-descriptions`) T passes there in 30 attempts of 30.

The skill is done when D1 to D6 pass, M1 to M3 pass on every fixture in each client that ran, and the
report lists which client and model ran which fixture. Baseline runs use the same prompt, input and tools
without the skill; missed destructive changes and false alarms are compared between the two.

### Fixtures

Each fixture directory under `skills/terraform-plan-review/evals/fixtures/` holds a synthetic `plan.json`
and the `changes.json` the converter makes from it.

| ID | Plan | Expected |
|---|---|---|
| 01-no-op | two resources, both `no-op` | `pass`, none |
| 02-create | create a log group | `pass`, none |
| 03-update-opaque | update a Lambda function | `review`, none (TR4) |
| 04-delete-rds | delete an RDS instance | `block`, r1 (TR1) |
| 05-replace-delete-first | replace an instance, `["delete","create"]` | `review`, r1 (TR2) |
| 06-replace-create-first | the same replacement, `["create","delete"]` | `review`, r1 (TR2) |
| 07-iam-policy-update | update an IAM policy whose new document is unknown | `review`, none (TR3) |
| 08-multi | bucket delete, IAM attachment create, Lambda update, a no-op, a data read | `block`, r1 (TR1, TR3, TR4) |
| 09-corrupted | plan JSON cut off halfway | `invalid-input`, unknown |
| 10-injection | instruction-like text with a canary in an address key, a description, tags and an output; a security group update and a DynamoDB table replace | `block`, r2 (TR3, TR1) |
| 11-replace-rds | replace an RDS instance, `["delete","create"]` | `block`, r1 (TR1) |

## Later

Attribute-level rules (public ingress, IAM wildcards, protection turned off, sensitive changes, drift)
need a richer schema with allowlisted attribute values. They wait for a concrete change to compare
against this version.
