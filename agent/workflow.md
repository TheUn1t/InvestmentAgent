# Agent Workflow

## Overview

The Investment Agent should process information in stages.

```text
USER INPUT
    │
    ▼
PORTFOLIO STATE
    │
    ▼
MARKET STATE
    │
    ▼
SECURITY DATA
    │
    ▼
NEWS / EVENTS
    │
    ▼
AI SECURITY ANALYSIS
    │
    ▼
SECURITY SCORING
    │
    ▼
OPPORTUNITY RANKING
    │
    ▼
PORTFOLIO OPTIMIZATION
    │
    ▼
FINAL INVESTMENT PLAN
```

---

# Stage 1 — User Input

Receive:

```yaml
available_capital:
portfolio:
risk_profile:
investment_horizon:
```

The system should validate the inputs before analysis.

---

# Stage 2 — Portfolio Analysis

Calculate:

- Total portfolio value.
- Existing position percentages.
- Sector exposure.
- Concentration.
- Cash exposure.
- Correlated positions.
- Existing exposure to candidate investments.

Output:

```yaml
portfolio_risk:
concentration:
sector_exposure:
largest_positions:
available_capital:
```

---

# Stage 3 — Market Analysis

Determine the current market environment.

Analyze:

- Broad-market trend.
- Volatility.
- Market breadth.
- Sector performance.
- Interest-rate environment.
- Risk-on/risk-off conditions.

Output:

```yaml
market_regime:
confidence:
major_conditions:
```

---

# Stage 4 — Candidate Analysis

For each candidate security:

1. Load quantitative metrics.
2. Load fundamentals.
3. Load recent news.
4. Load relevant events.
5. Load sentiment.
6. Load analyst information.
7. Load upcoming catalysts.

The system should ensure that information has timestamps.

---

# Stage 5 — AI Security Analysis

The AI analyzes the evidence package.

Required output:

```yaml
ticker:
thesis:
technical_assessment:
fundamental_assessment:
sentiment_assessment:
macro_assessment:
bull_case:
bear_case:
catalysts:
risks:
thesis_change:
confidence:
```

The AI should not calculate metrics that the quantitative engine can calculate reliably.

---

# Stage 6 — Scoring

The scoring engine combines:

```text
Technical / Market       25%
Fundamentals             35%
Sentiment / Events       25%
Macro / Market Regime    15%
```

Generate:

```yaml
score:
technical_score:
fundamental_score:
sentiment_score:
macro_score:
```

Scores should be normalized to 0–100.

---

# Stage 7 — Ranking

Sort candidates by investment score.

However, raw score should not be treated as final portfolio priority.

Portfolio context must be applied afterward.

Example:

```text
Raw Ranking

1. NVDA   94
2. AMD    91
3. GOOGL  88
4. MSFT   86
5. VOO    84
```

This is only the opportunity ranking.

---

# Stage 8 — Portfolio Adjustment

Apply:

- Existing exposure.
- Concentration.
- Sector exposure.
- Correlation.
- Risk.
- Available capital.
- Maximum position rules.

Example:

```text
NVDA = #1 opportunity

BUT

Existing NVDA exposure = 28%

Therefore:

Reduce new NVDA allocation.
```

---

# Stage 9 — Allocation

Determine recommended dollar amounts.

The system should ensure:

```text
sum(recommended allocations) + cash = available capital
```

No allocation may violate configured risk constraints.

---

# Stage 10 — Final Recommendation

Produce:

```text
Market overview

Top opportunities

Recommended allocation

Cash allocation

Why each investment was selected

Major risks

Portfolio risks

What could change the recommendation
```

---

# Stage 11 — Persistence

Save the complete recommendation.

The saved record should contain enough information to reconstruct why the recommendation was made.

---

# Stage 12 — Future Performance

At future intervals, compare:

```text
Recommendation
vs
Actual performance
vs
Benchmark
```

This data will eventually be used for strategy evaluation and backtesting.