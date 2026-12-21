---
name: writing-mr-descriptions
description: Use when writing, creating or editing a merge request or pull request description — GitLab MR, GitHub PR, `git push -o merge_request.create`, `glab mr create`, `gh pr create`, or a description handed to someone to paste.
compatibility: "Optional: `gh` or `glab` to send the description, and the humanizer skill for a last pass over the prose."
---

# Writing MR descriptions

## Overview
A description answers, in order, the questions a reviewer would otherwise ask: why, what, what is easy to break, how sure are you, what happens next. Write it in plain words, with facts and numbers, in the language the repo itself is written in: its README, its comments, its earlier merge requests. That holds when the request and the notes are in another language: the description is for the repo's reviewers, so translate the notes into it and answer the person in their own language around it. Part 2 is headed literally **What changes**; every other heading states a fact ("The pod will not start without X"), never "Summary" or "Notes". Emoji only on the two warning headings.

## The shape
The description is these parts, in this order. Leave out a part that has nothing to say; never pad one.

A part that is left out leaves no trace: no heading, and no sentence that says it is empty. Do not write "Nothing is required after merge" or "No follow-up is planned", and name a rollback only inside part 5. The reader takes a missing part to mean there is nothing there, and a line that says so only makes a small change read like a large one. A one-line change is often just parts 1, 2 and 4. A fact is not padding: when merging deploys nothing, how the change ships still goes in the context line.

1. **Context line** — `Part of <ticket> — <one-line context>. Raised by <who>; <owner> owns this repo.` Add `Merging to main deploys.` when true. When it deploys nothing, say what does: `Merging deploys nothing; it ships with <the release, job or apply step>.` Begin these sentences with their own words, `Raised by`, `Merging to main deploys` or `Merging deploys nothing; it ships with`, and put what is specific after them (`Merging to main deploys: Argo CD syncs the chart to stage within 3 minutes.`). A reviewer finds who asked and what a merge does by those words, so do not retell them in sentences of your own, and do not move how the change ships out of this line.
2. **What changes** — the path, one sentence, the minimal diff in a fenced block, and what in the same file or area is deliberately left untouched.
3. **`<line>` is load-bearing** — one heading per non-obvious line: why it is there, what breaks without it, precedent MRs that did the same.
4. **⚠️ What was verified (<date>), and what was not** — the evidence with numbers, then the unverified points. Who else reads this change: a table `consumer | effect`.
5. **🔴 Required after merge** — exact checks or commands, the expected result, what happens if skipped, and the rollback.
6. **Closing line** — the follow-up, proposed as its own MR and kept out of this one.

## Example (abridged)
```markdown
Part of PROJ-1234 — IAM module consolidation. Raised by SRE; Platform owns this repo.

**What changes**
`modules/iam/app-role` — the role moves onto the shared module.
(diff)
The iam-policy module in the same file is a different kind and is untouched.

**The `trusted_role_actions` pin is load-bearing**
The shared module defaults to `["sts:AssumeRole","sts:TagSession"]`; the registry module defaulted to AssumeRole alone. Without the pin the trust policy silently widens. Same fix: example-repo !123.

**⚠️ No plan was possible, and no state was touched**
Shared module, no state of its own. Consumers: | prod | pinned v0.1.0 | … — merging affects neither.

**🔴 Required when the consumers are bumped**
State move first (addresses below); without it the plan destroys and recreates the role.

I suggest cutting the tag and bumping the consumers as a follow-up with their own plans.
```

## Sending it
- `git push -o merge_request.description=…` cannot carry it: git refuses push options with newlines (`fatal: push options must not have new line characters`). Push options carry the title only.
- Write the description to a file. Then `gh pr create --body-file <file>` or `glab mr update <id> --description "$(cat <file>)"` when the tool exists.
- Without either tool, right after the MR is created: run `pbcopy < <file>` yourself and confirm with `pbpaste | head -3`. Then tell the user, in this order: the MR has no description yet; it is in the clipboard; open the MR → Edit → Description → Cmd+V → Save. Give `pbcopy < <file>` as a ready command to copy it again, plus the file path.

## Before sending
- Prose run through the `humanizer` skill in Embedded mode, when that skill is installed. It rewrites sentences only: the shape above wins, so headings, their order, the context-line format, diffs, code, commands and numbers stay as they are.
- Title carries the ticket; no AI attribution anywhere.
- Every claim in part 4 was re-run the same day and says so.
- Part 5, when there is one, names a rollback.
- No heading or sentence is there only to say that a part is empty.
