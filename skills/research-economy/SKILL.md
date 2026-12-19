---
name: research-economy
description: Use before web research, large source reads, or other context-expensive investigation to budget tokens and route overview work to the cheap research-free subagent.
---

# Research Economy

Protect the main session's practical context budget without reducing useful autonomy.

## Before research

1. State one research question, the expected output, and a stopping condition.
2. Set a main-context budget. Default to at most 5,000 additional tokens for one research block.

## Route work by cost

- Use the `research-free` subagent (runs on Haiku) for a general overview or broad source discovery. Request a compact answer with sources and uncertainties.
- Add a second subagent only for genuinely parallel coverage or focused criticism, not duplicate work.
- Keep synthesis and project-specific judgment in the main model.
- Verify only decision-critical claims.
- Do not import raw research material when a bounded summary will answer the question.

## Source retrieval gate

- Do not fetch article pages or PDFs of unknown size directly into the main context.
- For verification, first obtain an abstract, metadata record, or one exact excerpt.
- Route required full-source reading to `research-free` and request at most 600 tokens with a URL and precise locator.
- Fetch a full source directly only when the claim is decision-critical and the compact route is insufficient; state a per-source budget first.
- Never batch-fetch multiple sources of unknown size.
