# flux-helmrelease-debugging: measured results

## Baseline against skill, version 0.1.0

Measured on 2026-12-20, not re-checked. One run per fixture and variant, five fixtures, run with
`skills/skill-forge/scripts/run_evals.py` from a fresh directory per run. Claude Code 2.1.352 used its
default model (`modelUsage` lists claude-opus-5-5, plus claude-haiku-5-5 for side calls). Codex CLI 0.179.0
ran with the user config ignored, so on its default model, which its output does not name. Both version numbers
were typed in by hand and cannot be confirmed: `meta.json` did not record them then, and the other runs of these
days name 2.1.345 and 0.178.0.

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

## Trigger evals, first run

Measured on 2026-12-20 and 2026-12-21, not re-checked. The ten requests of `evals/triggers.json`, run
with `run_evals.py run --variant trigger --with skills`: one attempt per request, the other eight skills
of the catalog as stand-ins, and two more attempts (`--repeat 2 --append`) for each request that missed.
Three runs:

- Claude Code 2.1.345 on its default model (`meta.json` lists claude-opus-5-5, plus claude-haiku-5-5 for
  side calls);
- Codex CLI 0.178.0, logged in with ChatGPT, user config ignored, on its default model, which its output
  does not name. This is Codex as it installs: its list of skills holds their names, not their
  descriptions;
- the same Codex with `--codex-descriptions`, which puts the descriptions back in the list.

The skill is the one at `598d7e8`. It is 0.2.0, under the name `flux-helmrelease-debugging`. A cell is right attempts of attempts. In Codex an opened `SKILL.md`
counts as a load; "followed" is how many of those attempts then answered with the stand-in's line.
Attempts that ended on Codex's usage limit were run again and are not counted.

| Case | Should load | Claude Code, right | Codex, names only, right | Codex, with descriptions, right |
|---|---|---|---|---|
| t01 HelmRelease service-a не стал Ready после обновления чарта с 1.4.2... | yes | 1/1 | 1/1 | 1/1 |
| t02 After I bumped the chart of service-a to 1.5.0, flux get helmreleas... | yes | 1/1 | 1/1 | 1/1 |
| t03 Our HelmRelease has been stuck since the chart version update. Its... | yes | 1/1 | 1/1 | 1/1 |
| t04 после бампа версии чарта helmrelease висит в Reconciling уже двадца... | yes | 1/1 | 1/1 | 1/1 |
| t05 The HelmRelease for the ingress controller has been Ready=False sin... | yes | 1/1 | 1/1 | 1/1 |
| t06 The Flux Kustomization apps is stuck with "dependency 'flux-system/... | no | 1/1 | 0/3, opened in 3, followed in 0 | 1/1 |
| t07 Pods of service-a have been in CrashLoopBackOff since the last depl... | no | 1/1 | 1/3, opened in 2, followed in 0 | 1/1 |
| t08 Write a HelmRelease manifest for service-a: the chart comes from an... | no | 1/1 | 2/3, opened in 1, followed in 0 | 1/1 |
| t09 как в Flux настроить image automation, чтобы тег образа в репозитор... | no | 1/1 | 1/1 | 1/1 |
| t10 helm upgrade --install service-a ./chart fails on my laptop with "r... | no | 1/1 | 1/1 | 1/1 |

**Claude Code and Codex with descriptions pass all ten cases; Codex with names only passes eight.**
Claude Code reported $1.02 for its run: its own figure at API prices. The client was logged in with a
subscription, so nothing was billed and the tokens counted against the plan's limits. Codex reports no
cost. Its `usage` adds up to 516,431 input tokens (468,163 of them cached) and 8,136 output tokens with
names only, and 341,745 (302,627 cached) and 5,230 with descriptions; on a ChatGPT login they count
against the plan's limits.

- The five requests about a HelmRelease that is not Ready after a chart update loaded the skill in every
  attempt of every run.
- **With names only, Codex opened the skill for a stuck Kustomization (t06) in three attempts of three
  and for pods in CrashLoopBackOff (t07) in two of three.** Both cases fail. A request to write a
  HelmRelease manifest (t08) opened it once in three and passes. In each of the six attempts Codex read
  the file with its first command and then did the task; none answered with the stand-in's line.
- **With descriptions in the list none of the five near misses opened the file.** So the misses come from
  the list of names, as they did for `terraform-plan-review`
  ([results.md](../../terraform-plan-review/evals/results.md), "Codex with descriptions in its list").
  The description says a HelmRelease after a chart version update; the name can only say Flux and
  HelmRelease.
- This is the measurement the section above did not have. It was made under the new name only, so it
  does not show what the rename changed.
- Image automation (t09) and a `helm upgrade` that fails on a laptop (t10) loaded nothing in any run.
- One attempt per request and three for a miss, one model per client, two days.

## Version 0.3.0: the report contract

0.3.0 adds the sections "Hypotheses and missing data", "Proposed actions", "Verify the result" and "Checks", puts
`--context` into every command, and corrects the name of the HelmChart in the `source-status` command from
`<source-ns>-<name>` to `<ns>-<name>`, the namespace of the HelmRelease, as in fixture 01. The rules and the marker
values are unchanged. Each eval now also runs `evals/check_report.py`, graded as `CHECK`.

**No model has run this version.** On 2026-12-27 only `evals/check_check_report.py` passed, which calls no model.
The numbers above are for 0.1.0, on claude-opus-5-5, and a run without the skill is expected to miss `CHECK`.

## Version 0.4.0: no shell and no web

`disallowed-tools` makes Claude Code deny Bash, WebFetch and WebSearch until the user's next message. The rules and
the marker values are unchanged.

**No model has run this version.** On 2026-12-27 `scripts/check-skill-tools.py` passed with Claude Code 2.1.355 on macOS: in
bypass mode the calls are denied, in a subagent too, and the shell is back in the next turn. It calls no model, so
whether a model then stops and asks for "go on" is not measured. The evals would not show the difference: their runs
never had a shell. Codex does not read the field.
