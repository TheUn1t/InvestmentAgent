# AI Investment Agent — System Architecture

## 1. Purpose

The AI Investment Agent is a decision-support system that evaluates securities and produces a biweekly investment plan for a fixed amount of available capital.

The initial system does **not** execute trades.

The system must separate:

- deterministic financial calculations
- external data collection
- AI interpretation
- portfolio construction
- final reporting

The LLM should interpret evidence rather than perform calculations that can be performed deterministically in code.

---

## 2. High-Level Architecture

```text
                         ┌─────────────────────┐
                         │       User          │
                         │                     │
                         │ Capital: $500       │
                         │ Portfolio           │
                         │ Risk Profile        │
                         │ Investment Horizon  │
                         └──────────┬──────────┘
                                    │
                                    ▼
                         ┌─────────────────────┐
                         │   Investment Run    │
                         │                     │
                         │ Creates run ID      │
                         │ Captures timestamp  │
                         │ Captures inputs     │
                         └──────────┬──────────┘
                                    │
                 ┌──────────────────┼──────────────────┐
                 │                  │                  │
                 ▼                  ▼                  ▼
        ┌────────────────┐ ┌────────────────┐ ┌────────────────┐
        │ Market Data    │ │ Fundamentals   │ │ News / Events  │
        │                │ │                │ │                │
        │ Prices         │ │ Revenue        │ │ News           │
        │ Returns        │ │ EPS            │ │ SEC filings    │
        │ Volume         │ │ Margins        │ │ Earnings       │
        │ Volatility     │ │ FCF            │ │ Analyst views  │
        │ Indicators     │ │ Debt           │ │ Events         │
        └───────┬────────┘ └───────┬────────┘ └───────┬────────┘
                │                  │                  │
                └──────────────────┼──────────────────┘
                                   ▼
                         ┌─────────────────────┐
                         │ Security Evidence  │
                         │                     │
                         │ Normalized data     │
                         │ Provenance           │
                         │ Timestamps           │
                         │ Data quality         │
                         └──────────┬──────────┘
                                    │
                                    ▼
                         ┌─────────────────────┐
                         │ AI Analysis Layer  │
                         │                     │
                         │ Thesis             │
                         │ Bull case           │
                         │ Bear case           │
                         │ Events             │
                         │ Catalysts           │
                         │ Risks               │
                         │ Confidence          │
                         └──────────┬──────────┘
                                    │
                                    ▼
                         ┌─────────────────────┐
                         │ Quant Scoring       │
                         │                     │
                         │ Technical  25%      │
                         │ Fundamentals 35%    │
                         │ Sentiment 25%       │
                         │ Macro 15%           │
                         └──────────┬──────────┘
                                    │
                                    ▼
                         ┌─────────────────────┐
                         │ Opportunity Ranking │
                         │                     │
                         │ Score               │
                         │ Confidence           │
                         │ Risk                │
                         │ Recommendation      │
                         └──────────┬──────────┘
                                    │
                                    ▼
                         ┌─────────────────────┐
                         │ Portfolio Engine    │
                         │                     │
                         │ Existing holdings   │
                         │ Sector exposure     │
                         │ Concentration       │
                         │ Correlation         │
                         │ Risk                │
                         │ Available capital   │
                         └──────────┬──────────┘
                                    │
                                    ▼
                         ┌─────────────────────┐
                         │ Investment Plan     │
                         │                     │
                         │ Buy / Hold / Cash   │
                         │ Dollar allocation   │
                         │ Reasoning            │
                         │ Risks               │
                         └──────────┬──────────┘
                                    │
                                    ▼
                         ┌─────────────────────┐
                         │ Persistence         │
                         │                     │
                         │ Recommendation      │
                         │ Evidence            │
                         │ Scores              │
                         │ Portfolio snapshot  │
                         │ Final allocation     │
                         └─────────────────────┘
```

---

## 3. Core Design Principle

The system has three distinct reasoning domains.

### Deterministic code

The application should calculate:

- returns
- moving averages
- RSI
- MACD
- volatility
- beta
- drawdown
- volume metrics
- valuation ratios
- growth rates
- margins
- portfolio weights
- sector exposure
- concentration
- correlations
- risk adjustments
- composite scores
- allocation amounts
- constraint validation

These calculations should not be delegated to the LLM.

### AI

The LLM should analyze:

- financial news
- earnings commentary
- SEC filings
- management commentary
- analyst commentary
- event significance
- conflicting evidence
- investment thesis
- bull case
- bear case
- catalysts
- risks
- thesis changes
- qualitative confidence

The LLM should receive structured evidence rather than independently searching for arbitrary facts.

### Portfolio engine

The portfolio engine should determine:

- how much capital can be allocated
- which opportunities fit the existing portfolio
- whether concentration is excessive
- whether a high-scoring security should actually receive capital
- whether cash should be retained
- final dollar allocations

The portfolio engine should initially use transparent rules rather than an opaque machine-learning optimizer.

---

## 4. Data Flow

Every investment run should follow this sequence:

```text
Run Input
    ↓
Portfolio Snapshot
    ↓
Market Snapshot
    ↓
Security Universe
    ↓
Market/Fundamental Data
    ↓
News/Event Data
    ↓
Normalized Evidence
    ↓
AI Security Analysis
    ↓
Quantitative Scoring
    ↓
Opportunity Ranking
    ↓
Portfolio Adjustment
    ↓
Allocation
    ↓
Validation
    ↓
Investment Plan
    ↓
Persistence
```

No stage should silently skip a failed dependency.

If important data is unavailable, the system should record the missing data and reduce confidence rather than inventing a value.

---

## 5. Provider Independence

External data providers must be accessed through interfaces.

Example:

```text
MarketDataProvider
FundamentalsProvider
NewsProvider
SecProvider
LLMProvider
```

The scoring and portfolio systems must not depend directly on a specific vendor.

This allows providers to be replaced later without rewriting the investment engine.

---

## 6. Investment Run

Every execution creates a unique run.

Example:

```text
run_id: 2026-12-01T14:00:00Z-a81f
```

The run should capture:

- timestamp
- available capital
- portfolio snapshot
- risk profile
- investment horizon
- universe version
- strategy version
- configuration version
- market regime
- candidate securities
- evidence
- AI analysis
- scores
- allocations
- final recommendation

This is required for future backtesting and evaluating whether the agent was actually useful.

---

## 7. Failure Handling

The system should fail safely.

Examples:

### Missing price data

Do not calculate technical indicators using fabricated values.

### Missing fundamental data

Mark the affected metrics unavailable and reduce confidence.

### News provider unavailable

Continue only if sufficient other evidence exists and explicitly record the limitation.

### LLM unavailable

Do not fabricate an AI analysis.

The system may still produce a quantitative-only result if explicitly configured to allow it.

### Portfolio data unavailable

Do not produce a portfolio-aware allocation.

---

## 8. V1 Scope

V1 should support:

1. Manual investment input
2. Static/mock market data
3. Static/mock fundamentals
4. Static/mock news
5. Deterministic scoring
6. Portfolio-aware allocation
7. Structured investment plan
8. JSON output
9. Human-readable report
10. Unit tests

V1 does not require:

- brokerage integration
- live trading
- cloud deployment
- database infrastructure
- automated scheduling
- real-time streaming
- Kubernetes
- Kafka
- machine-learning models

The goal is to prove that the investment decision engine works before adding infrastructure.