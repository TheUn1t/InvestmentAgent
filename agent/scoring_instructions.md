# Scoring

The V1 engine computes technical (25%), equity or ETF fundamentals (35%),
sentiment and events (25%), and macro (15%). It retains factor inputs and
normalized component values. Confidence and risk are separate from score.
The [strategy configuration](../config/strategy.yaml) owns tier minima;
[implementation decisions](../docs/implementation-decisions.md) specifies
metric formulas and missing-evidence behavior. Raw tiers inform eligibility;
portfolio rules govern allocation.
