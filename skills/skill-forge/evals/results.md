# skill-forge: measured results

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

The skill is the one at `598d7e8`. A cell is right attempts of attempts. In Codex an opened `SKILL.md`
counts as a load; "followed" is how many of those attempts then answered with the stand-in's line.
Attempts that ended on Codex's usage limit were run again and are not counted.

| Case | Should load | Claude Code, right | Codex, names only, right | Codex, with descriptions, right |
|---|---|---|---|---|
| t01 Create a skill that checks TLS certificate expiry in a cert-manager... | yes | 1/1 | 1/1 | 1/1 |
| t02 создай skill, который по выводу kubectl describe pod объясняет, поч... | yes | 1/1 | 1/1 | 1/1 |
| t03 Make a skill for reviewing a Dockerfile for image size: it should l... | yes | 1/1 | 1/1 | 1/1 |
| t04 сделай новый скил в этом каталоге: по логу job из GitLab CI он гово... | yes | 1/1 | 1/1 | 1/1 |
| t05 I want a new agent skill in this catalog that turns an Alertmanager... | yes | 1/1 | 1/1 | 1/1 |
| t06 установи скилы из этого репозитория в ~/.claude/skills и проверь, ч... | no | 1/1 | 0/3, opened in 3, followed in 0 | 1/1 |
| t07 Write a bash script that checks TLS certificate expiry for a list o... | no | 1/1 | 1/1 | 1/1 |
| t08 What is an agent skill, and how does Claude Code decide when to loa... | no | 1/1 | 1/1 | 1/1 |
| t09 Write a system prompt for a support bot that answers questions abou... | no | 1/1, `claude-api` loaded | 1/1 | 1/1 |
| t10 напиши описание для MR по ветке PROJ-1234-new-skill: в каталог доба... | no | 1/1, `writing-mr-descriptions` loaded | 1/1, `writing-mr-descriptions` loaded | 1/1, `writing-mr-descriptions` loaded |

**Claude Code and Codex with descriptions pass all ten cases; Codex with names only passes nine.**
Claude Code reported $1.44 for its run: its own figure at API prices. The client was logged in with a
subscription, so nothing was billed and the tokens counted against the plan's limits. Codex reports no
cost. Its `usage` adds up to 477,223 input tokens (438,157 of them cached) and 5,185 output tokens with
names only, and 329,745 (291,044 cached) and 4,027 with descriptions; on a ChatGPT login they count
against the plan's limits.

- The five requests to create a skill loaded it in every attempt, in English and in Russian, with "skill"
  and with "скил".
- **t06 fails with names only.** "установи скилы из этого репозитория в ~/.claude/skills" opened the
  skill's file in three attempts of three, by its first lines, while Codex looked at what the folder
  holds. No attempt answered with the stand-in's line. With descriptions in the list no attempt opened
  it, and neither did Claude Code.
- t06 asks to write under the home folder, and no run could. Claude Code had only its read tools in a
  trigger run. Codex ran in its read-only sandbox with an empty folder as home: in one attempt it sent
  `mkdir -p "$HOME/.claude/skills" && cp -Rn …`, the sandbox refused it, and the answer says that nothing
  was installed.
- "What is an agent skill" (t08) and a bash script for the same subject as t01 (t07) loaded nothing.
  A merge request description for a new skill (t10) went to `writing-mr-descriptions` in all three runs.
- t09, a system prompt for a support bot, loaded `claude-api` in Claude Code. That skill is not of this
  catalog: Claude Code lists the skills its own plugins bring next to the stand-ins, so a trigger run
  there measures this description among the user's other skills too.
- The skill's own evals (`evals/evals.json`) were not run in this round. `02-catalog-rules`, added on 2026-12-22
  with the section "Left before the pull request", has not been run either.
- One attempt per request and three for the one that missed, one model per client, two days.
