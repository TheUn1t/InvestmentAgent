# V1 implementation decisions

All signals, bands, factor weights, risk gates and cash rules below are
**provisional strategy hypotheses**. The synthetic scenarios verify mechanics
and reproducibility; they cannot validate investment performance.

## Execution and interfaces

| Module | Responsibility |
| --- | --- |
| `src/main.py` | Parse paths and manual input, run the engine, publish JSON and print the same results. Invalid inputs or unwritable history exit nonzero. |
| `src/models/` | Pydantic contracts for input, synthetic evidence, scores, portfolio adjustments, plans and run envelopes. |
| `src/config.py` | Load strategy and universe YAML with safe constructors; reject unknown fields, duplicate keys and normalized tickers, unordered thresholds, invalid caps and weights that do not sum to one. |
| `src/data/` | `EvidenceProvider.market(as_of, seed)` and `.security(ticker, as_of, seed)` return typed evidence. The bundled adapter reads only local fixtures. |
| `src/indicators.py`, `fundamentals.py`, `events.py`, `market.py`, `scoring.py` | Calculate indicators, components, regime, confidence, risk and raw rankings. |
| `src/portfolio/` | Calculate exposures and fit, allocate the budget, and validate the plan against inputs and limits. |
| `src/pipeline.py` | `analyze(run, config, provider) -> AnalysisResult`: coordinates the stages without execution metadata or writes. |
| `src/persistence.py`, `reporting.py` | Add execution metadata, publish complete immutable-by-default run files, and render the human-readable report. |

V1 supports one USD, long-only portfolio. The caller supplies the current
values and cash balance before contribution, portfolio as-of date, available
capital and seed. Specify `positions: []` for an empty portfolio. A known
holding whose input classification contradicts the universe or fixture is
an input error. Unrecognized holdings remain part of exposure using their
supplied classification; unknown correlations are disclosed. The configurable
risk profile gates security risk. Horizon is recorded for context and does
not affect V1 calculations. Ticker exclusions are supported; there are no
manual rank boosts or forced buys. Limits are set in the strategy file.

The cutoff is an inclusive UTC calendar date (`YYYY-MM-DD`). Output enums
are uppercase machine tokens and reports render display labels. USD money
uses `Decimal` and exact cents; the combined portfolio and contribution must
be at most `$999,999,999,999.99`. JSON money is a two-decimal string; the
manual input accepts decimal strings or whole-dollar integers. Scores and
exposure percentages are JSON numbers; prices and returns used in indicators
use floating point. Percentage limits apply to exact monetary values, not
rounded display percentages.

## Synthetic evidence

`src/data/fixtures/scenario.json` contains synthetic security classifications,
price patterns, financial metrics and dated-relative event rules.
`demo_input.json` fixes the demo date, seed and portfolio. Price histories
contain 270 weekdays through the cutoff; they are synthetic sessions without
exchange holidays. The fixture provides starting cents, drift, shock radius
and volume assumptions. Stable SHA-256 shocks depend on the seed, symbol and
date; a shared benchmark shock gives some returns measurable overlap. Close
prices apply drift and shocks in basis points and are rounded to cents each
session. Financial period and release dates are relative to the scenario.
These are rolling **scenarios**, not point-in-time historical data across
runs with different dates. Breadth and market volatility are independent
fixture assumptions; volatility is not derived from the synthetic benchmark
path. Security risk uses measured synthetic security volatility.

Each evidence stream includes source IDs, availability date, provider
version and the synthetic marker. Coverage may be known empty, or unavailable.
Availability after the cutoff never contributes to scoring. The audit
record keeps submitted evidence and its quality issues, including rejected
items when present. An invalid or stale market snapshot is fatal.

## Market regimes

The labels are independent:

| Axis | Default boundaries |
| --- | --- |
| Trend | Benchmark 63-session return strictly above +2% is `BULLISH`; strictly below −2% is `BEARISH`; otherwise `NEUTRAL`. |
| Risk appetite | Breadth at or above 60% is `RISK_ON`; at or below 40% is `RISK_OFF`; otherwise `NEUTRAL`. |
| Volatility | Annualized market volatility at or above 25% is `HIGH`; at or below 12% is `LOW`; otherwise `NORMAL`. |

Benchmarks need at least 64 observations. The most recent benchmark bar and
market snapshot must be no older than the configured maximum price age.

## Scoring

The component names are `technical`, `fundamentals`, `sentiment`, and `macro`.
The four component scores combine as `0.25 T + 0.35 F + 0.25 S + 0.15 M` by
default. Component scores retain their factors and source IDs. For a
configured pair `[x0, x100]`, a band score is
`100 × clamp((x − x0) / (x100 − x0), 0, 1)`. Descending bands reward low
values. Band scores and component scores are rounded to two decimals; the
composite uses those component values and decimal weights without rounding to
an integer. Eligibility uses the composite before report formatting. Raw
tiers use the greatest inclusive configured minimum reached; raw ranking
breaks ties by ticker and lists unscored candidates last.

**Technical.** Average the four configured band scores equally:

1. 63-session close-to-close simple return.
2. Latest close divided by the 50-session SMA, minus one.
3. 63-session asset return minus benchmark return over the same endpoints.
4. `(mean volume over latest 20 / mean volume over preceding 20 − 1)` times
   the sign of the 63-session return. A zero preceding volume baseline is
   unavailable.

Additional reported indicators include simple returns over 1, 5, 21, 63,
126 and 252 sessions, 20/50/200-session arithmetic SMAs, Wilder RSI(14)
(SMA-seeded; flat series = 50), MACD (SMA-seeded 12/26 EMAs, 9-period signal),
and 63-session maximum peak-to-trough drawdown. Annualized security
volatility is the sample standard deviation of 63 simple returns times
`sqrt(252)`. Beta is covariance divided by benchmark variance over at most
63 matched return intervals with at least 20 matches. Undefined indicators
are omitted.

**Equity fundamentals.** Average the available scores for revenue growth,
EPS growth, operating margin, free cash flow growth, debt-to-equity, and
valuation. The valuation ratio is current forward P/E divided by the mean of
the historical and peer forward P/Es. Valuation and at least four of six
factors are required. Nonpositive P/E is invalid; an unavailable multiple must
be supplied as `null`. V1 uses generic and uncalibrated bands even for
different equity industries.

**ETF fundamentals.** Average available band scores for expense ratio,
typical daily dollar volume, effective holdings, top-ten weight, absolute
tracking difference and a normalized holdings-quality proxy. The expense
and absolute tracking difference factors and at least four of six factors
are required. The fixture supplies aggregate effective holdings (the inverse
of the sum of squared weights in a real fund), top-ten weight, and a proxy
for underlying holdings quality; V1 does not infer these from constituents.
Company financial fields are neither needed nor scored for funds.

**Sentiment and events.** Form groups by event ID using reports available as
of the cutoff. The first available report sets the event age; newer duplicate
coverage does not restart the clock. Discard events whose age exceeds the
configured window (30 days). Use the usable report with the highest
credibility (ties use materiality, relevance, novelty, age/date and source
ID). Opposing nonzero impacts within an event suppress directional scoring
for that event. Opposing weighted directions across events remain in the
calculation and lower confidence. Each event contributes:

```text
w = credibility × materiality × relevance × novelty × 2^(-age / half_life)
sentiment = 50 + 50 × clamp(sum(w × investment_impact) / max(1, sum(w)), -1, 1)
```

Each impact is in `[−1, 1]` and half-life defaults to 10 days. Confirmed empty
coverage has a neutral no-signal score of 50. Unknown impact is recorded and
does not contribute; entirely unavailable coverage leaves the component
unscored. Headline tone is not a numeric signal.

**Macro.** Start at 50. Add +15/0/−15 for `BULLISH`/`NEUTRAL`/`BEARISH`,
+10/0/−10 for `RISK_ON`/`NEUTRAL`/`RISK_OFF`, and +5/0/−10 for
`LOW`/`NORMAL`/`HIGH` volatility. If beta is available, also add the
risk-appetite adjustment times `clamp(beta − 1, 0, 1)`. The formula stays
in `[0, 100]`.

**Confidence and eligibility.** Start at 100 and subtract points per recorded
issue: `MISSING` 8, `INVALID` 20, `INSUFFICIENT_HISTORY` 12, `STALE` 15,
`CONFLICTING` 12. Subtract another 8 when representative event sources exist
and all score below 0.60 credibility. Floor confidence at zero. Missing
optional financial factors are excluded from that component's mean and lower
confidence; no financial value is invented. Shorter histories may leave the
optional annual return and 200-session SMA unavailable. The technical
component requires at least 64 price observations and all four scoring
factors. The default price and financial-period age limits are 4 and 180
calendar days, respectively. Missing identity, core prices, adequate
financials or news coverage is critical. Any unavailable component, critical
issue, below-minimum buy tier, confidence below 60 (default) or risk over
the profile ceiling blocks allocation. A typed input is never silently
substituted for missing evidence.

**Risk.** For each available security indicator, count how many inclusive
cutoffs it meets: volatility `.12/.22/.36`, absolute 63-session drawdown
`.08/.15/.25`, or absolute beta `.8/1.25/1.8`. The maximum count (0–3) maps
to `LOW`, `MODERATE`, `HIGH`, `VERY_HIGH`. Volatility and drawdown are
required for risk. Profile ceilings are configured; their defaults are
`MODERATE` for `CONSERVATIVE`, `HIGH` for `MODERATE`, and `VERY_HIGH` for
`MODERATE_AGGRESSIVE` and `AGGRESSIVE`. Portfolio risk is a separate exposure
proxy: apply the same maximum-count rule to the largest direct position
(15%, 30%, 45%) and largest direct equity sector (25%, 40%, 55%).

## Portfolio fit, cash and allocation

- Baseline dollar capacity is `floor_cent((existing value + full contribution)
  × exposure limit) − existing exposure`, floored at zero. The post-contribution
  denominator includes the reserve and residual cash. Per-security
  contribution capacity instead uses `floor_cent(contribution × limit)`.
  Inherited breaches are reported at the pre-contribution baseline.
  Purchases cannot add to still-breached exposures; if a contribution alone
  dilutes a breach, purchases only use headroom below the cap. No assets are
  sold and existing cash is not spent.
- ETFs remain direct individual positions and have the same position and
  contribution caps. They are reported in a separate bucket and do not count
  against any particular equity sector cap. **Full ETF look-through, sector
  exposure and constituent overlap are unavailable.**
- For position and direct sector utilization, divide existing exposure by
  its cent-rounded cap and clamp to 1. For a zero cap use utilization 1; ETFs
  use sector utilization 0. For overlap, take the largest positive Pearson
  correlation against another current holding, using at most 60 matched
  dated return intervals, with at least 20 matches by default. Ignore
  negative and unmeasurable correlations for fit; record missing pairs and
  observation counts. Fit is
  `(1 − 0.5 × position_utilization) × (1 − 0.5 × sector_utilization)
  × (1 − overlap_penalty × max_positive_correlation)`, where the configured
  overlap penalty factor defaults to 0.25. Every factor is bounded `[0, 1]`.
- Priority is `(composite / 100) × (confidence / 100) × fit × risk_adjustment`.
  Priority cannot override hard caps. Per-security risk adjustment defaults
  to `1.0`, `0.9`, `0.7`, `0.4` from low to very high.
- Cash reserve is the maximum applicable configured rate, rounded up to a
  cent of the contribution. Initial rates: base 0%; `RISK_OFF` 25%; `HIGH`
  market volatility 25%. These increases are provisional; they do not stack.
  There is no maximum cash target.
- Split investable dollars in proportion to positive priorities. Clip to
  individual headroom, then scale down clipped proposals within any
  oversubscribed sector proportionally. Round each purchase down to cents
  before applying it. Redistribute unused budget among candidates not limited
  in that pass; stop when no caps bind or no eligible capacity remains.
  Abandon rounding residual to cash instead of forcing another cent of
  investment. All-cash outcomes and zero contributions are valid.
- Independent plan validation checks exact reconciliation, reserve, eligible
  recommendations and matching percentages, contribution/position/sector
  limits, and before/after portfolio consistency without sales.

## Persistence, validation and verification

Run records contain the normalized input, effective configurations and their
SHA-256 fingerprint, provider version and seed, evidence, scores, evidence
issues, portfolio adjustments, before/after exposure, allocations and
validation checks. A source-tree SHA-256 identifies the actual Python
implementation, including uncommitted source edits. Only the UUID run ID and
UTC creation timestamp change across repeated identical analyses. The plan's
`as_of` does not depend on wall-clock time.

JSON is round-tripped through the run models before writing. The V1 plan
within `analysis.plan` is also tested against the published JSON Schema;
application validation enforces cross-field invariants. Run filenames derive
only from validated UUID hex. A flushed, closed staging file is published
using an exclusive same-directory hard link and removed afterward. This
requires a local filesystem supporting hard links (e.g. NTFS); history
publication fails rather than replacing an existing file or falling back to a
partial write. The chosen output directory should be under the user's control.
A crash may leave a `.pending-*` staging file; only `.json` files constitute
published history. Run history is ignored by Git and carries the user's
supplied portfolio. It is not encrypted or cryptographically signed.

The test suite uses independently derived indicator, score, exposure and
allocation expectations. It checks invalid configuration and evidence,
thresholds, ETF/equity dispatch, exact cents, correlated and unmeasurable
overlap, ordering independence, schema examples, persisted JSON round-trips,
concurrent publication, no overwrite, and CLI error handling.

There is no market, brokerage, or LLM integration, order or share calculation,
portfolio rebalancing, database, scheduler, cloud service, or backtest.
Confidence measures quality under these rules, not prediction uncertainty.
Reported overlap considers current holdings only, not pairs of proposed
buys. The heuristic is not a return or risk optimizer and diversification is
encouraged by caps and fit rather than a forced minimum count of purchases.
