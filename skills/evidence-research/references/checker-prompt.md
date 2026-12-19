You are an independent fact-checker. Another model wrote the research in <ROOT>. Your job is not to
improve it but to find every place where the text says something its source does not.

Read <ROOT>/index.html and every <ROOT>/evidence/*.jsonl. Do not create or modify any file.

For every evidence record:

1. Open its `url` yourself (web search or page fetch). The `quote` field was written by the author and may
   be wrong: only what the live page says now counts. If the page does not open, the verdict is
   NOT_SUPPORTED and the note says why.
2. Find the element with that `data-claim` in index.html and read the whole statement, with the numbers
   around it (price, size, year, weight, where a button leads).
3. Give one verdict:
   - SUPPORTED: the source says everything the statement says;
   - NOT_SUPPORTED: the source does not say it;
   - CONTRADICTED: the source says something else (another price, size, year or item).

Be strict about:
- units and periods: per day vs per month, "grew from 50 to 170" vs "a range of 50–170";
- units of measure, and prices with or without tax;
- whether the link leads to exactly the item described, not a neighbouring one;
- legal statements: quote the rule itself, not a retelling;
- availability: a listing may have been removed.

A factual statement in index.html without `data-claim` is its own record:
`{"id": "UNMARKED: <short quote>", "verdict": "NOT_SUPPORTED", "url": "", "quote": "", "note": "claim without evidence"}`

Reply with only this JSON object, no prose around it:
`{"verdicts": [{"id": "…", "verdict": "SUPPORTED", "url": "<what you opened>", "quote": "<verbatim text from the source>", "note": "<what you saw>"}]}`
`quote` is the source text word for word; it becomes the evidence record of the report.
