# Investment strategy

The system evaluates risk-adjusted opportunities for a long-term, primarily
biweekly contributor. A fixed contribution and existing portfolio inform a
recommendation. The system may retain all new capital in cash, and does not
liquidate or rebalance existing holdings.

## Evidence and opportunity scoring

The long-term universe goal is roughly 100–200 liquid U.S. equities and
20–30 major ETFs; V1 uses a small configurable synthetic universe.

| Component | Weight | Intended inputs |
| --- | ---: | --- |
| Technical | 25% | Momentum, trend, relative strength, volume and risk metrics |
| Fundamentals | 35% | Equity growth, profitability, cash flow, debt and valuation; fund costs, liquidity, diversification, concentration, tracking and holdings quality for ETFs |
| Sentiment / events | 25% | Material investment impact, source credibility, recency, duplicate coverage, relevance and conflicting evidence |
| Macro | 15% | Market trend, risk appetite, volatility and security sensitivity |

Quality and valuation are distinct. Positive tone alone does not establish
positive investment impact. Duplicated reporting is one underlying event.
Volatility, beta, drawdown, valuation uncertainty, earnings, leverage and
binary events may inform risk. Confidence measures evidence coverage, quality
and consistency; it is distinct from score and is not a return probability.
All scoring rules and weights are provisional. See
[implementation decisions](implementation-decisions.md) for exact formulas.

Market regime has independent axes: `BULLISH` / `NEUTRAL` / `BEARISH`,
`RISK_ON` / `NEUTRAL` / `RISK_OFF`, and `LOW` / `NORMAL` / `HIGH`.
Risk classifications are `LOW`, `MODERATE`, `HIGH` and `VERY_HIGH`.
Raw score tiers, in descending order, are `STRONG_BUY`, `BUY`, `WEAK_BUY`,
`HOLD`, `WEAK_SELL`, `SELL`, and `AVOID`; these do not authorize an action. The
strategy configuration defines inclusive minima; portfolio rules determine
what actually receives dollars.

## Portfolio construction

Consider the portfolio's position and sector concentration, existing
exposure, correlation and risk. A lower raw score may receive more as a result.
Apply total-position and total-sector caps to the post-contribution portfolio
including cash, and single-security contribution caps and reserve rates to
the contribution alone. Hold cash when opportunities fail quality or risk
gates or usable capacity runs out. Report inherited over-limit exposures and
prevent purchases that increase a still-over-limit exposure. V1 tracks funds
in a separate exposure bucket and does not infer full ETF look-through.

The plan describes market conditions, portfolio risk, ranked opportunities,
score and confidence, new dollar allocations, cash, thesis, risks and what
would change the recommendation. Preserve each complete local run.

## Future evaluation

Later versions may add observed data and qualitative analysis, then track
hypothetical outcomes after 1 and 2 weeks and 1, 3, 6 and 12 months. Evaluate
against buy-and-hold S&P 500, Nasdaq-100, and periodic VOO contributions;
compare risk-adjusted performance and drawdowns as well as returns. Historical
experiments must use point-in-time data and avoid look-ahead, revised-data and
universe survivorship biases; validate provisional assumptions out of sample.
Paper trading and any live execution are separate future stages. None of
these capabilities are requirements for the local synthetic V1.
