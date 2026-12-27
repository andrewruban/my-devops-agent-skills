# Team pilot

Two skills are in the team pilot: `terraform-plan-review` and `flux-helmrelease-debugging`. For each one, this
page gives the owner, the input it supports, the current version, how to install, check and roll it back, and
what the pilot measures. A colleague trying a skill for the first time starts with
[ONBOARDING.md](ONBOARDING.md).

## Skills

| | terraform-plan-review | flux-helmrelease-debugging |
|---|---|---|
| Owner | @andrewruban | @andrewruban |
| Supported input | `changes.json`, schema `"1"`, made by `scripts/plan_to_changes.py` from `terraform show -json` or `terragrunt show -json`; stateful and access-control lists cover the AWS provider | one Flux HelmRelease after a chart version update: de-identified `kubectl get helmrelease -o yaml`, optionally the HelmChart, HelmRepository and OCIRepository status, or `flux get helmreleases` output; APIs `helm.toolkit.fluxcd.io/v2` and `source.toolkit.fluxcd.io/v1` |
| Not supported | raw plans, state, `.tfvars`, review of HCL, of a diff or of a merge request, attribute-level rules | Kustomizations, drift, image automation, commands against a cluster, the workload's own failure after a failed upgrade |
| Current version | 1.2.0 | 0.3.0 |
| Install | `scripts/install-project.py --client claude\|codex --project <dir> --ref <ref> terraform-plan-review` | `scripts/install-project.py --client claude\|codex --project <dir> --ref <ref> flux-helmrelease-debugging` |
| Offline check | `python3 -I skills/terraform-plan-review/evals/check_plan_to_changes.py`, `python3 -I skills/terraform-plan-review/evals/check_regressions.py`, `python3 -I skills/terraform-plan-review/evals/check_check_report.py` | `scripts/validate.sh skills/flux-helmrelease-debugging`, `python3 -I skills/flux-helmrelease-debugging/evals/check_check_report.py` |
| Model check | `python3 skills/skill-forge/scripts/run_evals.py run skills/terraform-plan-review --client claude --variant skill --out <dir>`, then `run_evals.py grade skills/terraform-plan-review --out <dir>` | `python3 skills/skill-forge/scripts/run_evals.py run skills/flux-helmrelease-debugging --client claude --variant skill --out <dir>`, then `run_evals.py grade skills/flux-helmrelease-debugging --out <dir>` |
| Measured | [evals/results.md](skills/terraform-plan-review/evals/results.md) | [evals/results.md](skills/flux-helmrelease-debugging/evals/results.md) |

### Owner

The owner of a skill triages its papercuts, decides when a fix is a new version, and reviews changes to
its spec. To take a skill, open a pull request that puts your name in the Owner row. While a skill is
unassigned, papercuts reach the repository's issue list and nobody has committed to answer them.

## Versions

- The version is `metadata.version` in the skill's `SKILL.md`, in semver: patch for a fix that keeps
  every eval result, minor for new input, rules or fixtures, major when the input format or the marker
  values change. Bump it in the same commit as any change to a file the installer copies (everything in
  the skill folder except `evals/`).
- Any change to a skill, `evals/` included, also needs `scripts/skills-trust.py approve <skill>`, run by the
  reviewer after the version is bumped, and `security/skills-lock.json` in the same commit
  ([SECURITY.md](SECURITY.md), "Provenance and integrity").
- A released version gets an annotated tag `<skill>/v<version>` on the commit that sets it:

  ```bash
  git tag -a flux-helmrelease-debugging/v0.2.0 -m "flux-helmrelease-debugging 0.2.0" <commit>
  ```

  Tags stay local until the maintainer decides to push them. Without a tag, `--ref` takes a commit id or
  a branch.
- `terraform-plan-review` was named `terraform-review` up to 1.0.2. Those versions keep the old name: their
  tags are `terraform-review/v1.0.0` to `terraform-review/v1.0.2`, and a project installs them with
  `--ref terraform-review/v1.0.2 terraform-review`, into a folder of that name. From 1.1.0 the tags are
  `terraform-plan-review/v<version>`.
- `flux-helmrelease-debugging` was named `flux-debugging` up to 0.1.1, in the same way: the tags
  `flux-debugging/v0.1.0` and `flux-debugging/v0.1.1` stay, a project installs those versions with
  `--ref flux-debugging/v0.1.1 flux-debugging`, and from 0.2.0 the tags are
  `flux-helmrelease-debugging/v<version>`.
- `run_evals.py --ref` looks for the skill's folder at the ref, so it cannot reach a version from before a
  rename. `README.md`, "Is a new version better?", has the two commands that can.
- The installer names a version by `metadata.version` and the commit that last changed a file it installs,
  such as `0.1.0 (1a2b3c4)`, so one version has one commit id. A commit that touches only `evals/` does not
  change it.
- Before a release, compare the new version with the last tag on the same evals:
  `run_evals.py run skills/<skill> --variant skill --ref <skill>/v<old version> ...` next to a run without
  `--ref`, then `run_evals.py grade`. The steps are in `README.md`, "Is a new version better?".

## Install, upgrade and roll back in a project

Project scope copies one skill into `<project>/.claude/skills/` (Claude Code) or `<project>/.agents/skills/`
(Codex), so the project can commit it:

```bash
scripts/install-project.py --client claude --project ~/src/service-a --ref <skill>/v<version> <skill>
scripts/install-project.py --client claude --project ~/src/service-a --ref <skill>/v<newer version> <skill>   # upgrade
scripts/install-project.py --client claude --project ~/src/service-a --ref <skill>/v<version> <skill>         # roll back
```

| Output | Meaning |
|---|---|
| `installed <skill> <version> (<commit>)` | the skill was not there and is now |
| `unchanged <skill> <version> (<commit>)` | the target already holds exactly this version |
| `replaced  <skill> <old> -> <new>; to go back: --ref <commit>` | the target held an unmodified version from the catalog's Git history and now holds the new one. `<commit>` is the newest one in the history of the skill's folder that has the earlier files and still passes the validator; when none does, the line says so and gives no `--ref` |
| `CONFLICT ...`, exit 1 | the target matches no commit of the catalog, usually because of local edits; the differences are printed and nothing changes |
| `SHADOWED ...`, exit 1 | the user's skills folder holds a skill of the same name, such as a link made by `scripts/install.sh`, so the project copy would not be the one that runs; nothing changes |

On `CONFLICT`, the local edits stay where they are. To take the new version, move the target aside, install
again, then carry the edits over from the moved copy, or send them as a change to the catalog.
On `SHADOWED`, move the user's copy aside, as `scripts/install.sh` does with `<skills-dir>.trash`, and install
again.

User scope (`scripts/install.sh`) links every skill to the clone, so the installed version is whatever the
clone has checked out. Checking out a tag there moves all skills at once; pin a single skill with project
scope instead.

`python3 -I scripts/check-install-project.py` checks install, upgrade, rollback and the conflict case
against a throwaway catalog and project; CI runs it on every pull request.

## Feedback

Report a defect with the papercut template, `.github/ISSUE_TEMPLATE/papercut.md`. The repository is public,
so an issue is visible to anyone: de-identify the input first, and when the defect cannot be shown without
real names, describe it to the skill's owner directly instead of filing it.

## What the pilot collects

The pilot has no usage data yet. Each participant records, per run of a pilot skill:

| Field | Why |
|---|---|
| skill, version, client and model | ties a result to what ran |
| whether the answer was right, by the participant's own check | the only measure of value outside the fixtures |
| minutes from collecting the input to a decision, and the same for a case handled without the skill, when there is one | the time the skill saves or costs |
| minutes spent de-identifying the input | the cost a converter would remove |
| papercuts filed | defects per run |

The maintainer records, per change to a pilot skill: minutes spent on the manual steps (running the evals
in each client, writing `results.md`, bumping the version and tagging), the eval cost from `meta.json`,
and whether a run failed for a setup reason rather than the skill.
