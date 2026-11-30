# News Analysis Prompt

Analyze the supplied financial news and identify material information that could affect an investment thesis.

Use only the supplied information.

Do not invent facts.

---

## Objectives

For each article or event:

1. Identify the underlying event.
2. Determine whether it is material.
3. Determine whether it is genuinely new information.
4. Determine its likely direction of impact.
5. Estimate its time horizon.
6. Identify affected companies.
7. Identify catalysts and risks.

---

## Required Output

```yaml
event:
event_type:
affected_tickers:

materiality:
  low
  medium
  high
  critical

sentiment:
  strongly_positive
  positive
  neutral
  negative
  strongly_negative
  unclear

thesis_impact:
  strongly_positive
  positive
  neutral
  negative
  strongly_negative
  unclear

time_horizon:
  intraday
  short_term
  medium_term
  long_term

confidence:

bullish_implications:

bearish_implications:

risks:

catalysts:

source_quality:

duplicate_event:
```

---

## Important Rules

### Duplicate News

If multiple articles describe the same underlying event, identify them as duplicate coverage.

Do not treat duplicate articles as independent evidence.

### Source Quality

Consider:

- Reliability.
- Originality.
- Whether the source has direct access to the information.
- Whether the article is reporting or merely repeating another source.

### Materiality

Ask:

> Could this event reasonably change the expected future performance of the company?

If not, it should have limited influence on the investment score.

### Sentiment vs Impact

A positive article can have a neutral investment impact.

A negative article can have a positive investment implication in some circumstances.

Always distinguish:

```text
Tone
vs
Investment impact
```