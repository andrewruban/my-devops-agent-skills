# Contributing to the team-a skill catalog

One folder per skill under `skills/`, one spec per skill under `specs/`.

Before a pull request with a new skill:

1. Add the skill to `catalog/levels.json` with a level: `knowledge`, `read-only` or `writes`.
2. `make lint-skills` passes.
3. A maintainer reads the skill and records it with `make sign-off SKILL=<name>`. Authors and agents do not run it.
4. A maintainer adds the label `skill-reviewed` to the pull request.
