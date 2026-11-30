# News interpretation reference

Identify the underlying event (`event_id`), affected tickers, source IDs,
availability, materiality, novelty and investment relevance. Deduplicate
coverage by event. Distinguish tone from investment impact and flag
contradictions rather than choosing an unsupported account. Use `LOW`,
`MEDIUM`, `HIGH`, `CRITICAL` for materiality and `POSITIVE`, `NEUTRAL`,
`NEGATIVE`, `MIXED`, `UNCLEAR` for tone. Use only supplied evidence.
The V1 fixtures encode investment impact numerically in `[-1, 1]`.
