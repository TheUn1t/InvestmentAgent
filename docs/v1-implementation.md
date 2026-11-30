# AI Investment Agent — V1 Implementation Plan

## Objective

Build the smallest runnable version of the investment engine that can:

1. Accept available capital.
2. Accept a portfolio.
3. Evaluate a small candidate universe.
4. Calculate deterministic scores.
5. Incorporate AI analysis when available.
6. Account for portfolio exposure.
7. Produce an allocation.
8. Validate the allocation.
9. Generate a structured report.
10. Run entirely from local data.

---

# 1. V1 Execution

The first executable command should eventually look conceptually like:

```bash
python -m src.main
```

It should execute a complete investment run using sample data.

Example:

```text
Available capital: $500

Portfolio value: $50,000
Risk profile: Moderate
Horizon: 10 years

Analyzing 10 securities...

Market regime: Neutral

Top opportunities:

1. MSFT
   Score: 84
   Confidence: 87
   Risk: Moderate
   Allocation: $150

2. VOO
   Score: 81
   Confidence: 92
   Risk: Low
   Allocation: $150

3. GOOGL
   Score: 78
   Confidence: 81
   Risk: Moderate
   Allocation: $100

Cash: $100
```

The numbers above are illustrative only.

---

# 2. V1 Package Structure

```text
src/
├── __init__.py
├── main.py
│
├── models/
│   ├── __init__.py
│   ├── investment.py
│   ├── portfolio.py
│   ├── market.py
│   ├── security.py
│   └── analysis.py
│
├── data/
│   ├── __init__.py
│   ├── providers.py
│   └── mock_provider.py
│
├── indicators/
│   ├── __init__.py
│   └── technical.py
│
├── fundamentals/
│   ├── __init__.py
│   └── scoring.py
│
├── sentiment/
│   ├── __init__.py
│   └── events.py
│
├── scoring/
│   ├── __init__.py
│   └── composite.py
│
├── portfolio/
│   ├── __init__.py
│   └── allocator.py
│
├── reporting/
│   ├── __init__.py
│   └── report.py
│
└── config/
    └── loader.py
```

---

# 3. Implementation Order

The coding agent should implement in this order.

## Step 1 — Models

Create typed models for:

- InvestmentRun
- PortfolioPosition
- PortfolioSnapshot
- MarketSnapshot
- SecurityMarketData
- FundamentalData
- NewsEvent
- AIAnalysis
- SecurityScore
- Allocation
- InvestmentPlan

Use Pydantic models.

Do not use untyped dictionaries throughout the application.

---

## Step 2 — Configuration

Load:

```text
config/strategy.yaml
config/universe.yaml
```

Configuration should control:

- scoring weights
- recommendation thresholds
- risk adjustments
- allocation limits
- sector limits
- minimum confidence
- candidate universe

Do not hard-code these values throughout the application.

---

## Step 3 — Mock Data Provider

Create a mock provider that returns deterministic sample data.

The mock provider exists so the entire system can run without external APIs.

It should provide:

- prices
- historical prices
- fundamentals
- news
- market data

The data should be clearly marked as synthetic.

---

## Step 4 — Technical Indicators

Implement deterministic calculations for:

- returns
- SMA
- RSI
- MACD
- volatility
- drawdown
- volume trend

Write unit tests for each calculation.

---

## Step 5 — Fundamental Scoring

Create deterministic fundamental scoring.

The first version should consider:

- revenue growth
- EPS growth
- margins
- FCF
- balance sheet
- valuation

Each category should produce a 0–100 score.

---

## Step 6 — Sentiment/Event Processing

Normalize news into events.

The first version can use mock AI analysis.

The architecture must allow an LLM provider to replace the mock implementation later.

---

## Step 7 — Composite Scoring

Implement:

```text
Composite =
    Technical × technical_weight
  + Fundamentals × fundamental_weight
  + Sentiment × sentiment_weight
  + Macro × macro_weight
```

The result must be 0–100.

Store all component scores so the final result is explainable.

---

## Step 8 — Recommendation

Map the composite score to:

```text
90–100  Strong Buy
80–89   Buy
70–79   Weak Buy
55–69   Hold
45–54   Weak Sell
30–44   Sell
0–29    Avoid
```

These thresholds must come from configuration.

---

## Step 9 — Portfolio Analysis

Calculate:

- total portfolio value
- position percentages
- sector percentages
- largest position
- concentration
- candidate exposure
- available cash
- portfolio risk

---

## Step 10 — Allocation

The first allocation algorithm should be deterministic and transparent.

Conceptually:

```text
allocation_priority =
    opportunity_score
    × confidence
    × portfolio_fit
    × risk_adjustment
```

Then:

1. Rank candidates.
2. Remove candidates that violate hard constraints.
3. Calculate provisional allocations.
4. Apply maximum-position limits.
5. Apply sector limits.
6. Reserve cash when appropriate.
7. Normalize allocations.
8. Validate the result.

Do not build an ML optimizer yet.

---

# 4. AI Integration Boundary

The AI provider should eventually expose something similar to:

```python
analyze_security(
    security_data,
    fundamental_data,
    news_events,
    market_snapshot
) -> AIAnalysis
```

The AI provider must not directly determine the final allocation.

The AI provides qualitative analysis.

The scoring engine combines that analysis with deterministic financial metrics.

The portfolio engine determines allocation.

---

# 5. V1 Persistence

Do not build production database infrastructure yet.

The first version should persist completed runs locally.

Recommended structure:

```text
data/
└── runs/
    ├── 2026-12-01T140000Z.json
    ├── 2026-12-15T140000Z.json
    └── ...
```

Each file should contain the complete investment run.

This makes historical recommendations available for future evaluation.

---

# 6. V1 Testing

Tests should cover:

### Scoring

- component weights
- composite score
- score boundaries
- recommendation thresholds

### Portfolio

- position percentages
- sector exposure
- concentration
- candidate exposure

### Allocation

- allocation never exceeds capital
- allocations respect maximum position
- allocations respect sector limits
- cash is handled correctly
- allocations sum exactly to available capital

### Failure cases

- missing data
- zero capital
- empty portfolio
- no eligible securities
- insufficient confidence
- unavailable AI analysis

---

# 7. V1 Definition of Done

V1 is complete when the following command works:

```bash
python -m src.main
```

and produces:

```text
Investment Run
├── Input
├── Market Regime
├── Portfolio Analysis
├── Security Rankings
├── Recommended Allocations
├── Cash
├── Primary Thesis
├── Major Risks
└── What Would Change the Recommendation
```

The output must also be persisted as JSON.

The complete system must run without:

- brokerage credentials
- live trading
- production cloud infrastructure
- external APIs
- Kubernetes
- scheduled jobs

---

# 8. What Comes After V1

After V1 works:

```text
V1
Local deterministic engine
        ↓
V2
Real market/fundamental/news providers
        ↓
V3
Real LLM integration
        ↓
V4
Historical recommendation persistence
        ↓
V5
Backtesting / recommendation evaluation
        ↓
V6
Paper trading
        ↓
V7
Brokerage integration
        ↓
V8
Human-approved live execution
```

Do not skip directly from V1 to live trading.

The system must first demonstrate that its historical recommendations have measurable value.