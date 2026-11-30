# AI Investment Agent — Data Model

## 1. Purpose

This document defines the normalized objects used throughout the investment engine.

The goal is to ensure that data providers, AI analysis, scoring, portfolio construction, and reporting communicate through stable contracts.

---

# 2. InvestmentRun

Represents one complete investment-analysis cycle.

```json
{
  "run_id": "string",
  "timestamp": "ISO-8601 timestamp",
  "available_capital": 500.00,
  "risk_profile": "moderate",
  "investment_horizon_years": 10,
  "portfolio_id": "string",
  "strategy_version": "string",
  "universe_version": "string"
}
```

---

# 3. PortfolioPosition

Represents an existing holding.

```json
{
  "ticker": "AAPL",
  "quantity": 10.0,
  "market_value": 2500.00,
  "cost_basis": 2000.00,
  "sector": "Technology",
  "asset_type": "equity"
}
```

The system should calculate portfolio percentages rather than requiring them as input.

---

# 4. PortfolioSnapshot

```json
{
  "total_value": 50000.00,
  "cash": 2500.00,
  "positions": [],
  "sector_exposure": {},
  "largest_position_percentage": 12.5,
  "concentration_risk": "Moderate"
}
```

---

# 5. MarketSnapshot

```json
{
  "timestamp": "ISO-8601 timestamp",
  "regime": "neutral",
  "sp500_trend": "bullish",
  "nasdaq_trend": "bullish",
  "volatility_regime": "normal",
  "breadth": "healthy",
  "interest_rate_trend": "stable"
}
```

---

# 6. SecurityMarketData

```json
{
  "ticker": "MSFT",
  "price": 400.00,
  "returns": {
    "1d": 0.01,
    "5d": 0.025,
    "1m": 0.04,
    "3m": 0.08,
    "6m": 0.15,
    "1y": 0.30
  },
  "moving_averages": {
    "sma_20": 390.00,
    "sma_50": 375.00,
    "sma_200": 340.00
  },
  "rsi_14": 62.0,
  "volatility": 0.22,
  "beta": 1.05,
  "drawdown": -0.08
}
```

All values are examples and must not be treated as actual market data.

---

# 7. FundamentalData

```json
{
  "ticker": "MSFT",
  "revenue_growth": 0.12,
  "eps_growth": 0.15,
  "gross_margin": 0.69,
  "operating_margin": 0.44,
  "free_cash_flow_growth": 0.10,
  "debt_to_equity": 0.35,
  "cash": 70000000000,
  "pe_ratio": 32.0,
  "forward_pe": 29.0,
  "peg_ratio": 2.0,
  "price_to_sales": 12.0
}
```

---

# 8. NewsEvent

Every article should be normalized into an underlying event when possible.

```json
{
  "event_id": "string",
  "source": "string",
  "published_at": "ISO-8601 timestamp",
  "tickers": ["MSFT"],
  "event_type": "earnings",
  "headline": "string",
  "summary": "string",
  "source_quality": "high",
  "novelty": "high",
  "materiality": "high"
}
```

Multiple articles covering the same event should reference the same underlying event when possible.

---

# 9. AIAnalysis

```json
{
  "ticker": "MSFT",
  "thesis": "string",
  "technical_assessment": "string",
  "fundamental_assessment": "string",
  "sentiment_assessment": "string",
  "macro_assessment": "string",
  "bull_case": ["string"],
  "bear_case": ["string"],
  "catalysts": ["string"],
  "risks": ["string"],
  "thesis_change": "positive",
  "confidence": 82
}
```

The AI must identify evidence supporting and contradicting the thesis.

---

# 10. SecurityScore

```json
{
  "ticker": "MSFT",
  "technical_score": 82,
  "fundamental_score": 91,
  "sentiment_score": 78,
  "macro_score": 74,
  "composite_score": 83,
  "confidence": 82,
  "risk": "Moderate",
  "recommendation": "Buy"
}
```

Composite score:

```text
Technical       × 0.25
Fundamentals    × 0.35
Sentiment       × 0.25
Macro           × 0.15
--------------------------------
Composite Score
```

---

# 11. Allocation

```json
{
  "ticker": "MSFT",
  "action": "Buy",
  "amount": 150.00,
  "percentage_of_new_capital": 30.0,
  "reason": "High fundamental quality with acceptable portfolio fit."
}
```

---

# 12. InvestmentPlan

The final plan must conform to:

```text
available capital
=
sum(all security allocations)
+
cash allocation
```

The plan must never allocate more capital than is available.

---

# 13. Data Provenance

Every externally sourced data point should eventually have provenance.

Example:

```json
{
  "value": 32.0,
  "source": "provider_name",
  "retrieved_at": "ISO-8601 timestamp",
  "as_of": "ISO-8601 timestamp"
}
```

This becomes important when debugging incorrect recommendations and performing historical backtests.

---

# 14. Versioning

Investment runs should record:

- strategy version
- scoring configuration version
- universe version
- prompt version
- provider version where applicable

A historical recommendation must be reproducible as closely as possible using the configuration that existed when the recommendation was generated.