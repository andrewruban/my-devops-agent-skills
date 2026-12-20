---
name: jira-ticket-writer
description: Use when the user has debug findings, investigation notes, incident logs, performance data or research results and wants them written up as a Jira ticket description ("write this up for Jira", "make a Jira ticket", "write a Jira description", "turn my notes into a ticket"). Returns a four-section description body for a technical manager. Not for reporting on an existing Jira task or deciding whether it can be closed.
compatibility: "Optional: the humanizer skill for a last pass over the prose."
---

# Jira Ticket Writer

Turn raw debug notes, logs or research findings into a Jira description body. The reader is a technical
manager: someone who understands distributed systems and does not know this service's internals.

## Output

Write exactly these four sections, in this order, and nothing else:

```
## Summary
[2-3 sentences. What happened or was investigated, and the impact on users or the system, without jargon.]

## Root Cause
[The technical explanation, precise enough to act on: what you would tell a tech lead in two minutes.]

## Details
[Supporting facts as bullet points a reader can scan. What belongs here depends on the type below.]

## Recommended Solution
[What has to happen next. The steps to take, not how to implement them.]
```

- No text before the first header or after the last section, and no code block around the answer.
- No other header. No ticket title, priority, component or label: the user sets those.

## What each section holds, by type of issue

Pick the type from the input. When it is unclear, use Bug/Incident.

| Type | Signals in the input | Summary | Details | Recommended Solution |
|---|---|---|---|---|
| Bug/Incident | error, crash, 5xx, outage, regression, users affected | impact and affected scope (users, services, share of requests) | who and what is affected, how to reproduce, timeline, workaround | the fix, and what confirms the issue is resolved |
| Research/Investigation | options, alternatives, spike, trade-off, "should we" | the question and the conclusion | one bullet per option with its trade-offs; the evidence | the recommendation, why, and the decision that is needed |
| Performance/Infra | latency, p99, timeout, CPU, memory, baseline, threshold | which metric regressed, by how much, against which threshold | where the bottleneck is, load conditions, numbers before and after | the fix, the improvement to expect, how to verify it held |
| Security/Compliance | CVE, vulnerability, exposure, token, permission, leak | risk level (High, Medium or Low) and what is exposed | attack surface, affected data or users, the CVE or audit finding | remediation steps in order of priority |

When the input has two causes, name both in Root Cause and give a fix for each. Recommended Solution names
the chosen option in full ("move the queue to SQS FIFO", not "option B"): a manager may read that section
alone.

When the notes contradict themselves or leave out something the ticket needs, add one "Open question"
bullet at the end of Details. Do not add a note to the user after the last section.

## What to keep and what to leave out

- Keep the specifics: service names, API endpoints, table names, config keys, error codes, metric values,
  dates and times. They let a manager scope and prioritise.
- Leave out the noise: raw log lines, stack traces, SQL and code fragments, memory addresses, line numbers,
  internal variable names. From a log or a stack trace, take which service failed, in which operation and
  with which error, and write that as a sentence.

**Last pass:** when the `humanizer` skill is installed, run the draft through it in Embedded mode before output. The four sections above win: the headers, their order and every specific (names, numbers, error codes) stay; humanizer rewrites sentences only.
