# Data contracts

| Contract | Contents |
| --- | --- |
| Run input | `as_of` (UTC calendar date), seed, available capital, risk profile, investment horizon in years, exclusions and portfolio input. |
| Portfolio input | `as_of`, existing USD cash and positions. Each position includes ticker, market value, asset type and equity sector where applicable. Values are pre-contribution. |
| Portfolio snapshot | Derived total value, cash, direct positions, allocation-bucket exposures, largest position and portfolio risk. |
| Market evidence | Benchmark price history, breadth, annualized market volatility, and provenance. Regime contains independent trend, risk appetite and volatility labels. |
| Security evidence | Asset type, sector, dated close/volume bars, equity or fund observations, normalized synthetic news with source identifiers, and evidence issues. |
| Security score | Component values and metric contributions, composite score, confidence and penalties, security risk, raw tier, exclusion reasons and evidence references. Missing component values are nullable. |
| Portfolio adjustment | Current exposures, overlap and sample coverage, fit, normalized priority, feasibility limits and allocation decisions. |
| Investment plan | Positive `BUY` allocations, separate analytical recommendation tiers, cash, thesis, risks and change triggers; see [`agent/output_schema.json`](../agent/output_schema.json). |
| Run record | Execution metadata, provider/version/seed, input, effective configurations, evidence, rankings, portfolio before/after, adjustments, validation and plan. |

Money is USD, represented internally as `Decimal` and as two-decimal strings
in JSON. Returns, rates and fund weights in evidence are ratios; portfolio
limits, allocation percentages and scores use 0–100. JSON enums use uppercase
machine tokens (`EQUITY`, `ETF`, `WEAK_BUY`, `VERY_HIGH`, etc.). Reports display
human-readable labels. `as_of` is an inclusive UTC calendar cutoff; execution
timestamps live separately in the run record.

Provenance identifies provider, source, snapshot, explicit synthetic/observed
classification, observation, effective and retrieval timestamps, availability
date, quality and optional version. Request receipts record status, requested
dates, confirmed coverage and failure reasons. Observed classifications
require an instrument ID; observed financial metrics require individual
sources. Price history specifies interval, calendar, currency and price basis.
Financial observations also identify the period to
which they refer. A news item's identity and attribution remain separate from
its impact, and duplicated coverage retains source IDs without being counted
twice. Models and application validators enforce invariants beyond JSON Schema,
including cent reconciliation, consistent allocation percentages and
exposure limits.

The run envelope now has `schema_version: 2`. Format-1 records retain their
original meaning and bytes; the format-2 verified reader refuses them rather
than synthesizing missing metadata. See [implementation decisions](implementation-decisions.md).
