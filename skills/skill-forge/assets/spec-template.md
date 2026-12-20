# <name>: expected behaviour

<Two or three sentences: who uses the skill, on what input, to decide what. Say that it is advisory and
changes nothing, if so.>

## Input

<The files or text the user hands over, and the command that produces them. What the skill must not open.>

## What this input cannot show

- <a fact the skill must not claim, and the field or command that would show it>

## Output

<Sections in order.> Closing lines:

```text
<MARKER>: <value-a | value-b | value-c>
```

<When each value applies. The output for invalid or incomplete input.>

## Scope

<In scope. Out of scope: anything that changes state, other tools' jobs.>

## Acceptance criteria

| # | Criterion | Fixture |
|---|---|---|
| A1 | <the marker equals the expected value> | 01-<slug> |

### Fixtures

| ID | Input | Expected |
|---|---|---|
| 01-<slug> | <what the invented input holds> | `<MARKER>: <value>` |
