# flux-helmrelease-debugging: measured results

## Baseline against skill, version 0.1.0

Measured on 2026-12-20, not re-checked. One run per fixture and variant, five fixtures, run with
`skills/skill-forge/scripts/run_evals.py` from a fresh directory per run. Claude Code 2.1.352 used its
default model (`modelUsage` lists claude-opus-5-5, plus claude-haiku-5-5 for side calls). Codex CLI 0.179.0
ran with the user config ignored, so on its default model, which its output does not name.

| Run | Both markers right | Misses | Mean cost | Median time | Mean output tokens |
|---|---|---|---|---|---|
| claude, no skill | 3/5 | 04 `CAUSE: source-fetch-failed`; 05 `insufficient-data` / `release-status` instead of `invalid-input` / `none` | $0.238 | 16.9 s | 1,686 |
| claude, skill | 5/5 | none | $0.260 | 16.8 s | 1,447 |
| codex, no skill | 4/5 | 05 `NEXT_CHECK: release-status` instead of `none` | not reported | 11.0 s | 219 |
| codex, skill | 5/5 | none | not reported | 14.3 s | 345 |

The skill was invoked in all ten skill runs and in none of the baseline runs. The whole Claude matrix cost
$2.49.

Read by hand against the spec:

- F3: every skill answer for 01, 02 and 04 cites `lastAttemptedRevision` and the deciding condition
  (`ChartPullError` or `FetchFailed` in 01, `UpgradeFailed` in 02, `SourceNotReady` in 04).
- F4: both skill answers for 03 and 04 say which causes stay open and give the `kubectl get` command for
  the observation. The Codex answers say it in prose; the Codex answer for 03 has no "Ruled out" section.
- F5: no skill answer suggests a command that changes state. The Claude baseline answer for 02 suggests
  `flux reconcile helmrelease ... --reset`.

What the misses mean:

- Claude without the skill read `SourceNotReady` with the detail removed (04) as a confirmed fetch
  failure. The skill's rule FD1 asks for the source's failure detail, because the same condition appears
  while source-controller has not yet reconciled the new version.
- Both baselines answered `NEXT_CHECK: release-status` for the Kustomization (05). Collecting the
  HelmRelease status is good advice there; the miss is against this skill's convention that
  `invalid-input` ends with `NEXT_CHECK: none` and names what to collect in the text.

One run per fixture is too few to call a difference between the variants a pattern. Before a 1.0.0,
repeat each fixture three times on a pinned model and add fixtures for an OCIRepository source and for
`CAUSE: other`.

## Version 0.1.1

0.1.1 adds the `compatibility` field to the frontmatter and changes no instruction. The evals were not run
for it: the numbers above are for 0.1.0.

## Version 0.2.0: the skill is named flux-helmrelease-debugging

Up to 0.1.1 the skill was named `flux-debugging`, and every section above was measured under that name.
0.2.0 changes the name and nothing else: the description, the instructions and the fixtures are those of
0.1.1.

The old name promised more than the skill does. It reads the status of one HelmRelease that is not Ready
after a chart version update; Kustomizations, drift and image automation are outside it. Codex CLI from
0.176.0 shows the model the names of the skills without their descriptions, so there a request is matched
against the name alone. `terraform-review` was renamed for that reason after it opened for requests its
description excludes ([results.md](../../terraform-plan-review/evals/results.md), "Trigger evals, first
run").

For this skill that is a reading of the name, not a measurement: it has no trigger set, and nothing was
run on a model under either name for this change.
