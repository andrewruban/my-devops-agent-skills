# Recommended skills

Skills from other sources that work well next to the ones in this repo. Each one is here because it is in
regular use, not because it looked useful.

All four come from Anthropic's official Claude Code marketplace. In Claude Code:

```text
/plugin marketplace add anthropics/claude-plugins-official   # once, if the marketplace is not listed yet
/plugin install <plugin>@claude-plugins-official
```

| Plugin | Skills worth knowing | Use it for |
|---|---|---|
| `superpowers` | `brainstorming`, `writing-plans`, `executing-plans`, `systematic-debugging`, `writing-skills` | the process around a change: shape it, plan it, carry the plan out, debug from evidence |
| `skill-creator` | `skill-creator` | drafting and evaluating a new skill before it comes into this repo (see [AGENTS.md](AGENTS.md), "Add a skill") |
| `mattpocock-skills` | `writing-for-agents` | writing a `SKILL.md`, `AGENTS.md` or `CLAUDE.md` that an agent follows the same way every run |
| `claude-code-setup` | `claude-automation-recommender` | finding which hooks, subagents, skills or MCP servers a repository would benefit from |

## Used by skills in this repo when installed

- `writing-mr-descriptions` and `jira-ticket-writer` run their draft through a skill named `humanizer` as a
  last pass, when one is installed. This repo ships one, [skills/humanizer](skills/humanizer/SKILL.md),
  and `scripts/install.sh` links it with the rest. Another skill installed under that name takes its
  place only when it has an Embedded mode that returns the text alone and leaves the caller's headings,
  code and numbers as they are. Without any, both skills skip the pass and work as written.
