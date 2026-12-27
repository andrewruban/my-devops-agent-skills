---
name: evidence-research
description: Use when the user asks for research, a report, an overview, a comparison, a shortlist or a fact sheet ("ресерч", "сделай ресерч", "исследование", "research", "разберись в…", "собери всё про…", "что известно про", "сравни", "подбери варианты", "сколько стоит"). Every fact carries a source URL and a verbatim quote, a model from another family checks each fact against the live page, and the result is a single-file HTML report saved locally.
compatibility: "Requires web access and `python3`. Optional: `codex` and `timeout` to run the checker; without them two subagents on the session's model check the facts, which is a weaker check."
---

# Evidence research

A research answer is done when every fact in it has a source, a model from another family has checked each
fact against the live page, and the user has the path to the report. Nothing is published or posted: the
report stays on disk unless the user asks to share it.

`<ROOT>` is the research folder, `~/research/<YYYYMMDD>-<slug>` unless the user names another.
`K` is this skill's base directory, given when the skill loads.

## Pipeline

| # | Step | Done when |
|---|---|---|
| 1 | Scope | question, deliverable and stop condition stated in one message |
| 2 | Facts with evidence | every claim is a line in `<ROOT>/evidence/*.jsonl` with URL and verbatim quote |
| 3 | Report page | `<ROOT>/index.html` from `templates/page.html`; every fact wrapped in `data-claim` |
| 4 | Check by another model | `<ROOT>/verdicts.json` from the checker |
| 5 | Gate | `scripts/verify_claims.py` prints `OK N/N` |
| 6 | Hand over | layout checked; path and a short summary given to the user |

## 1. Scope

State the research question, what the user gets (comparison, shortlist, recommendation) and when to stop.
For a topic wider than one search session, split it into 4–8 independent sections, each researched by its
own subagent into its own file: `evidence/<section>.jsonl`. Eight subagents is the limit. Ask each subagent
for the evidence lines and a short summary, so the pages it read stay out of this session's context.

## 2. Facts with evidence

Each claim with a number, date, price, law, specification or "this link leads to this item" is one line:

```json
{"id": "m4-price", "text": "MacBook Air M4 16 GB costs $1,199", "url": "https://…", "quote": "<verbatim from the page>"}
```

- No verbatim quote, no claim. Not "about", not "reportedly": leave it out.
- Prices and sizes come from the item's own page, not from a card in a listing.
- A page returns 403 or a captcha: try another route (cache, mirror, another outlet). Still nothing: the fact
  goes to the "Not found" section of the report.

## 3. Report page

Copy `templates/page.html` to `<ROOT>/index.html` and fill it:

- `<h1>` with the title, then **Summary**: a direct verdict first, then 5–7 points, each with a number,
  the last one saying what to do.
- Sections with the strongest numbers first; details, method and long lists inside `<details>`.
- At least one visual block from the template (key numbers, comparison bars, steps) where it helps.
- Every factual statement: `<span data-claim="<id>">…</span>`, the id matching the evidence line.
- **Not found**: what could not be confirmed. **Sources** inside `<details>`.
- Language: the language of the conversation, unless the user asks for another.

## 4. Check by another model

The model that wrote the text does not see its own additions, so a model from another family checks it.
A younger model of the same family adds nothing.

**Claude wrote it → Codex (GPT) checks**, with live web search, read-only. Run it as one Bash call with
`run_in_background: true` and wait for the notification:

```bash
R=<ROOT>; K=<skill base directory>
sed "s#<ROOT>#$R#g" "$K/references/checker-prompt.md" > "$R/checker-request.md"
timeout --kill-after=30s 25m python3 -I "$K/scripts/codex-review.py" --root "$R" --live-search \
  --schema "$K/references/verdicts-schema.json" --out "$R/verdicts.json" \
  < "$R/checker-request.md" > "$R/checker.log" 2>&1; echo "exit=$?"
```

The checker opens pages nobody has vetted, so `codex-review.py` starts `codex exec` in a sandbox whose commands
read only `<ROOT>`, and first checks that the sandbox holds. Never start `codex exec` directly instead. A
non-zero exit or an empty `verdicts.json`: show the last 20 lines of `checker.log` and use the fallback.

**Fallback, Codex unavailable:** two independent `general-purpose` subagents on the model of this session,
never a smaller one, each given `references/checker-prompt.md` with `<ROOT>` filled in. Merge their verdicts
into `verdicts.json`: a claim is SUPPORTED only when both say so. Record the checker as
`"<model of this session> ×2 (same model family)"`: a weaker check, not enough for money or legal claims.

Judgements without a URL (grouping, ranking, scoring) are checked blind: the other model does the same task
on the same inputs without seeing the author's labels; report the share of matches.

## 5. Gate

```bash
python3 -I "$K/scripts/verify_claims.py" <ROOT>/index.html --verdicts <ROOT>/verdicts.json \
  --author "<model that wrote the text>" --checker "<model that checked it>"
```

`--checker` is the id on the `model:` line at the top of `checker.log`, not a guess; without that line write
`Codex, model unknown`.

The gate fails, and writes nothing, when a `data-claim` has no SUPPORTED verdict with URL and quote, when a claim
has two verdicts that differ (keep one per claim), when the checker found facts without `data-claim`, or when
author and checker are the same model. Fix or remove each listed claim, check those again, and rerun until
`OK N/N`. After the third run of the checker, stop: remove what is still unsupported or tell the user what is
left. On success it puts a verification line under the
`<h1>` and writes `<ROOT>/evidence.json`. A disagreement you keep in the text gets its own line saying the
checker disagrees.

## 6. Hand over

Check the page in the built-in browser, including at 375 px width: nothing overflows, `details` open,
the summary reads in a minute. Then give the user the path to `<ROOT>/index.html`, the verdict and the
`N of N` line. Open it in the user's own browser only when asked.

## Do not

- State a fact without a verbatim quote, or keep a claim the checker did not support.
- Let the model that wrote the text check it.
- Publish the report, push it to a repo or post it anywhere without the user asking.
- Hand over a folder of notes instead of the finished page.
