---
name: Papercut
about: One small, reproducible defect in one skill
title: "papercut: <skill>: "
---

<!-- A papercut is one small, reproducible defect in one skill. Fill in every section. Someone who has
neither your session transcript nor your original input must be able to reproduce it from this report. -->

## Version

- Skill: `<name>` at commit `<git log -1 --format=%h -- skills/<name>>`
- Client: `<claude --version or codex --version>`, model `<model id>`

## Input

De-identified: invented ids, names and hosts (`service-a`, `example.com`, `PROJ-1234`), no values from the
original. Paste the whole input, or name the fixture it equals.

```text
<input>
```

Prompt, exactly as sent:

```text
<prompt>
```

## Expected

What the skill should have done, and the line in the spec or `SKILL.md` that says so.

## Actual

What it did: the relevant lines of the answer, verbatim and de-identified. Seen <N> times in <M> runs.

## Impact

Who it affects and how: wrong verdict, missed risk, false alarm, wasted run or cosmetic.

## Reproduce

```bash
<commands, from a clean checkout, that show the actual behaviour>
```
