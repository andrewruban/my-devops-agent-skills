---
name: jira-ticket-writer
description: Use when the user has debug findings, investigation notes, incident logs, performance data, or research results they need to write up as a Jira ticket description. Triggers on phrases like "write this up for Jira", "make a Jira ticket", "document these findings", "turn my notes into a ticket", or when the user pastes raw logs or messy technical notes and wants them structured for a manager. Also use when the user wants to communicate a technical finding clearly to non-engineering stakeholders. Make sure to use this skill any time the user mentions Jira, ticket writing, or wants to document an incident, bug, or technical investigation.
---

# Jira Ticket Writer

Transform raw debug notes, logs, research findings, or mixed technical input into a clean Jira description body suited for a technical manager audience.

## What you produce

Always output exactly these 4 sections — nothing more, nothing less:

```
## Summary
[2-3 sentences. What happened or was investigated. Business/system impact without jargon.]

## Root Cause
[Technical explanation precise enough to act on. Think: what you'd tell a tech lead in a 2-minute standup.]

## Details
[Supporting context. Scannable — use bullet points. Content varies by issue type.]

## Recommended Solution
[Actionable next steps. What needs to happen, not the implementation specifics.]
```

Do not add extra headers. Do not wrap output in a code block. Output only the 4 sections.

Do NOT produce a ticket title, priority label, or component field — the user handles those.

## Identifying the issue type

Scan the input for signals:

| Type | Signals |
|------|---------|
| Bug/Incident | error, crash, exception, 5xx, outage, broken, regression, users affected |
| Research/Investigation | options, alternatives, spike, tradeoff, should we, evaluated, compared |
| Performance/Infra | latency, p99, timeout, CPU, memory, slow, regression, baseline, threshold |
| Security/Compliance | CVE, vulnerability, exposure, auth, token, permission, leak, compliance |

When ambiguous, default to Bug/Incident.

## Section content by issue type

**Bug/Incident**
- Summary: Impact + affected scope (users, services, % of requests)
- Details: Affected users/services, reproduction steps, timeline
- Solution: Fix + what confirms the issue is resolved

**Research/Investigation**
- Summary: Question investigated + conclusion reached
- Details: Options evaluated with trade-offs, evidence considered
- Solution: Recommendation with rationale; what decision needs to be made

**Performance/Infra**
- Summary: Which metric regressed + how much vs threshold
- Details: Bottleneck location, load conditions, baseline vs current numbers
- Solution: Expected improvement after fix + how to verify it held

**Security/Compliance**
- Summary: Risk level (High/Medium/Low) + exposure description
- Details: Attack surface, affected data/users, CVE or reference if applicable
- Solution: Priority-ordered remediation steps

## Tone rules

Write for a reader who understands distributed systems but doesn't know this specific service's internals.

**Preserve specifics:** service names, API endpoints, DB table names, config keys, error codes, metric values. These give managers context for scoping and prioritization.

**Avoid:** raw stack traces inline, hex memory addresses, line numbers, internal variable names. Extract the meaningful signal and discard the noise.

If input contains a stack trace, pull out which service failed, which operation, and what the error was — then discard the rest.

**Last pass:** when the `humanizer` skill is installed, run the draft through it in Embedded mode before output. The 4-section format above wins: section headers, their order and every specific (names, numbers, error codes) stay; humanizer rewrites sentences only.

## Examples

### Example 1 — Bug/Incident

**Input:**
```
checkout-service throwing NPE in CartValidator.java:247
started ~2pm yesterday after deploy of v1.4.2
affects users with >10 items in cart
CartValidator calls inventory-service /v2/stock-check endpoint
endpoint returns null for bundled SKUs since the inventory schema migration
~3% of checkout attempts failing, mostly B2B accounts with large orders
workaround: clear cart and re-add items
```

**Output:**

## Summary
Checkout failures began after the v1.4.2 deploy yesterday at ~2pm, affecting users with more than 10 items in cart. Approximately 3% of checkout attempts are failing, concentrated in B2B accounts with large orders.

## Root Cause
The `inventory-service` `/v2/stock-check` endpoint returns `null` for bundled SKUs following the recent inventory schema migration. The `checkout-service` `CartValidator` does not handle this null response, causing a crash and aborting the checkout flow.

## Details
- **Affected users:** B2B accounts with 10+ item carts containing bundled SKUs
- **Error rate:** ~3% of checkout attempts
- **Timeline:** Began after v1.4.2 deploy, ~2pm yesterday
- **Reproduction:** Add a bundled SKU to cart with 10+ total items, proceed to checkout
- **Workaround:** Clearing and re-adding cart items resolves temporarily

## Recommended Solution
Fix `CartValidator` to handle null responses from `/v2/stock-check` (treat as out-of-stock or trigger a retry). Confirm with the inventory-service team whether null is the intended response for bundled SKUs post-migration, or if the endpoint itself needs fixing. Validate the fix with bundled-SKU checkout flows in staging before re-deploying.

---

### Example 2 — Research/Investigation

**Input:**
```
investigated moving job queue from Redis to SQS
current: Redis pub/sub, single region, ~50k jobs/day
option A: SQS Standard - simpler ops, at-least-once, need dedup logic
option B: SQS FIFO - ordering guaranteed, 3k msg/s limit (our peak is 200/s)
option C: keep Redis, add Redis Cluster for HA
verdict: SQS FIFO fits our load, ordering matters for billing pipeline, cost ~$80/mo more
Redis is single point of failure, 2 incidents in 6 months
```

**Output:**

## Summary
We investigated replacing the Redis pub/sub job queue with Amazon SQS to improve reliability. The current single-region Redis setup has been a recurring point of failure, contributing to 2 incidents over the past 6 months.

## Root Cause
The existing Redis pub/sub implementation has no high-availability configuration — a single node failure drops queued jobs. The billing pipeline also requires ordered job processing, which the current setup cannot guarantee during failure conditions.

## Details
- **Current state:** Redis pub/sub, single-region, ~50k jobs/day, 200 msg/sec peak
- **Option A — SQS Standard:** Simpler ops, auto-scales, at-least-once delivery; requires deduplication logic for billing safety
- **Option B — SQS FIFO:** Ordering guaranteed; 3k msg/sec limit (our 200/sec peak is well within bounds); ~$80/month cost increase
- **Option C — Redis Cluster:** Adds HA to current setup; higher ops overhead, no change to ordering guarantees

## Recommended Solution
Migrate to SQS FIFO. Our peak load sits well under the throughput limit, ordering is preserved for the billing pipeline, and the incremental cost is justified by eliminating operational risk. Scope a migration plan with a parallel-run validation period before cutover.

---

### Example 3 — Performance/Infra

**Input:**
```
search-service p99 latency 180ms → 620ms starting Monday
SLA threshold is 400ms
elastic APM shows spike is in the ES query phase
added new filter on user.preferences field last week, not indexed
high cardinality, ES doing full doc scan
index on user.preferences would fix it, ~30GB estimate
EXPLAIN confirms seq scan
```

**Output:**

## Summary
Search service p99 latency has degraded from 180ms to 620ms since Monday, breaching the 400ms SLA threshold. All search queries using user preference filters are affected.

## Root Cause
A new filter on the `user.preferences` Elasticsearch field was introduced without a corresponding index. Because this field has high cardinality, Elasticsearch performs a full document scan on every qualifying query, adding ~440ms to p99 response time. Confirmed via APM trace and `EXPLAIN` output.

## Details
- **Metric:** p99 latency 180ms → 620ms (SLA: 400ms)
- **Onset:** Monday, coinciding with the `user.preferences` filter rollout
- **Bottleneck:** Elasticsearch query phase (confirmed via APM and `EXPLAIN`)
- **Issue:** Sequential scan on `user.preferences` — no index present
- **Estimated index size:** ~30GB

## Recommended Solution
Add an Elasticsearch index on `user.preferences`. Verify cluster has capacity for the ~30GB addition before building. Schedule index creation during off-peak hours to avoid write amplification. After indexing, confirm p99 returns below 400ms under normal load before closing the ticket.
