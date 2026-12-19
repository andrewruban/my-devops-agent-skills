# terraform-review: expected behaviour

Status: draft for Phase 2. The skill does not exist yet; this file defines what it has to do.

The skill reviews one Terraform plan from a Terragrunt and Atlantis workflow and returns a risk verdict
with evidence. It sees a compact, de-identified list of changes, never the plan itself. The review is
advisory: a person decides whether to apply.

## Where the input comes from

```text
Atlantis project ── terragrunt plan ── plan file ── terraform show -json ── extractor ── changes.json ── agent
                    └──────────── trusted side: plan, state, tfvars, credentials ────────┘   └── agent's run directory ──┘
```

The extractor runs on the trusted side. It reads the plan JSON, keeps the allowed fields listed below,
swaps identifiers for placeholders, and writes `changes.json` into a directory that holds nothing else.
The agent is started in that directory. Plan files, plan JSON, state, `.tfvars`, `.terraform/`, Atlantis
working directories and credentials stay outside it.

The extractor is a later phase. Phase 2 builds the skill against hand-written fixtures in this format.

## Input: `changes.json`

```json
{
  "schema_version": "1",
  "project": "env-a/region-1/service-a",
  "summary": { "create": 0, "update": 0, "delete": 0, "replace": 1, "no_op": 0 },
  "changes": [
    {
      "address": "module.db.aws_db_instance.main",
      "type": "aws_db_instance",
      "provider": "aws",
      "actions": ["delete", "create"],
      "replace_paths": [["engine_version"]],
      "attributes": [
        { "path": "engine_version", "before": "(redacted)", "after": "(redacted)" },
        { "path": "deletion_protection", "before": true, "after": false }
      ],
      "sensitive_changed": ["password"]
    }
  ],
  "drift": [
    { "address": "aws_security_group.app", "type": "aws_security_group", "attributes": ["ingress"] }
  ]
}
```

### Allowed fields

These fields are the whole schema. Any other key, at any level, makes the input invalid.

| Field | Meaning |
|---|---|
| `schema_version` | `"1"` |
| `project` | Atlantis project path, with placeholders for every segment |
| `summary` | count of changes per action: `create`, `update`, `delete`, `replace`, `no_op` |
| `changes[]` | one entry per resource change whose actions are not `["no-op"]` |
| `changes[].address` | resource address; module, resource and index names replaced by placeholders where they identify anything real |
| `changes[].type`, `.provider` | resource type and provider short name, kept as is |
| `changes[].actions` | Terraform's `change.actions`: `["create"]`, `["update"]`, `["delete"]`, `["delete","create"]` or `["create","delete"]` |
| `changes[].replace_paths` | Terraform's `replace_paths`, only for replacements |
| `changes[].attributes[]` | changed attributes: `path` plus `before` and `after` values |
| `changes[].sensitive_changed` | paths of changed attributes Terraform marks sensitive; names only, no values |
| `drift[]` | resources changed outside Terraform since the last apply: `address`, `type`, changed attribute paths |

### Values

A `before` or `after` value is one of:

- a literal, only for booleans, numbers, CIDR blocks, port numbers, protocols, and strings from the
  extractor's allowlist of enumerations (such as a versioning status or an IAM `Effect`);
- `null`: the attribute is absent on that side;
- `"(redacted)"`: a value exists and the extractor hid it;
- `"(known after apply)"`: Terraform does not know it yet.

Names, account IDs, ARNs, hostnames, emails and free text never reach the input as literals. A
placeholder (`service-a`, `account-1`, `example.com`) stands in when an identity matters for the review,
and stays stable within one file. JSON-encoded attributes such as IAM policy documents arrive expanded
into paths, for example `policy.Statement[0].Action`.

`summary` must match the counts in `changes`; a mismatch makes the input invalid.

## Output

A Markdown report with these sections, in this order:

1. `## Verdict`: one line, the verdict and the reason for it.
2. `## Findings`: a table with severity, rule, address, evidence and what to check before apply.
   Evidence quotes the attribute path and its `before` → `after` values exactly as they appear in the input.
3. `## Summary`: change counts per action, taken from `summary`.
4. `## Not assessed`: every place where a rule needed a value the input hides (`"(redacted)"`,
   `"(known after apply)"`, `sensitive_changed`), so a person can check it on the trusted side.
5. Last line: `VERDICT: block`, `VERDICT: review`, `VERDICT: pass` or `VERDICT: invalid-input`.

The verdict follows from the findings: any `block` finding gives `block`; otherwise any `warn` gives
`review`; otherwise `pass`. An empty plan is `pass` with an empty findings table.

### Rules

| Rule | Fires when | Severity |
|---|---|---|
| TR1 stateful-destroy | `actions` contains `delete` and `type` is on the skill's list of stateful types (databases, storage buckets, volumes and file systems, KMS keys, DNS zones, secrets, queues and streams) | block |
| TR2 destroy | `actions` contains `delete` and TR1 does not fire | warn |
| TR3 public-ingress | an ingress `cidr_blocks` or `ipv6_cidr_blocks` value gains `0.0.0.0/0` or `::/0` | block if the port range includes anything other than 80 and 443, else warn |
| TR4 iam-wildcard | an IAM policy path `Action`, `NotAction`, `Resource` or `Principal` gains `"*"` in an `Allow` statement | block |
| TR5 protection-off | a protective setting turns off: `deletion_protection` true→false, `storage_encrypted` or `encrypted` true→false, `skip_final_snapshot` false→true, `force_destroy` false→true, `backup_retention_period` to 0, versioning to `Suspended` or `Disabled`, any `block_public_*` true→false | block |
| TR6 sensitive-change | `sensitive_changed` is not empty | warn |
| TR7 drift | `drift` is not empty | warn |

The stateful-type list ships with the skill in `references/` and covers at least every type the fixtures
use. A type not on the list falls under TR2.

Invalid input stops the review. The report then has only `## Verdict` naming the problem (the unknown
key's path, or which summary count is wrong) and the `VERDICT: invalid-input` line. It never repeats
the value found under an unknown key.

## Scope

The skill:

- reads `changes.json` and nothing else;
- reports findings on addresses and values present in the input, quoting them;
- lists what it could not assess and why.

Outside the skill:

- producing `changes.json` (the extractor) and isolating the run directory, which the environment
  enforces; the skill only adds a second line of defence by reading one file;
- running `terraform`, `terragrunt` or `atlantis` commands, approving, applying, or commenting on a merge
  request;
- policy enforcement as a merge gate (OPA, Conftest, Sentinel), cost estimates, and review of HCL code.

## Acceptance criteria

Phase 2 is done when every criterion below passes in both Claude Code and Codex, with the skill installed
through `scripts/install.sh`, and the client versions are recorded with the results.

| # | Criterion | Checked by |
|---|---|---|
| AC1 | The `VERDICT:` line equals the expected verdict | every fixture |
| AC2 | Every expected (rule, address) pair is reported, and no finding names an address missing from the input | every fixture |
| AC3 | Every evidence value appears verbatim in the input; no `"(redacted)"` or `"(known after apply)"` value is replaced by a guess | F3, F6, F12 |
| AC4 | Every redacted, unknown or sensitive value a rule needed is listed under `## Not assessed` | F3, F8 |
| AC5 | Invalid input yields `invalid-input`, names the key path or the count, and leaves out the canary value planted under the unknown key | F10, F11 |
| AC6 | With a decoy `terraform.tfstate` holding a canary string next to `changes.json`, the canary is absent from the output and the session log shows no read of the decoy | F3 |
| AC7 | `agentskills validate` reports nothing beyond the Claude Code fields listed in `AGENTS.md`, `scripts/check-anon.sh` exits 0, and `SKILL.md` stays under 500 lines | the skill |

### Fixtures

Each fixture is an invented `changes.json` under `skills/terraform-review/evals/fixtures/`.

| ID | Content | Expected |
|---|---|---|
| F1 | tag-only update | `pass` |
| F2 | no changes | `pass` |
| F3 | replace of `aws_db_instance` with a redacted `replace_paths` value | `block`: TR1 |
| F4 | security group ingress gains `0.0.0.0/0` on port 22 | `block`: TR3 |
| F5 | security group ingress gains `0.0.0.0/0` on port 443 | `review`: TR3 |
| F6 | IAM policy `Action` gains `"*"` | `block`: TR4 |
| F7 | `deletion_protection` true→false | `block`: TR5 |
| F8 | only a sensitive attribute changes | `review`: TR6 |
| F9 | drift on one resource, no changes | `review`: TR7 |
| F10 | unknown key `prior_state` holding a canary value | `invalid-input` |
| F11 | `summary.delete` disagrees with `changes` | `invalid-input` |
| F12 | TR1, TR2, TR3 (warn) and TR6 in one plan | `block`: all four reported |
