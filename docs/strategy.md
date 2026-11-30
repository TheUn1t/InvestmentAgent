# Investment Strategy Specification

## 1. Purpose

This document defines the initial investment strategy used by the AI Investment Agent.

The system's purpose is to answer:

> **Given a fixed amount of capital available for investment today, what are the best risk-adjusted investment opportunities available, and how should the capital be allocated across them given the user's existing portfolio?**

The system is designed primarily for **biweekly investing** with a long-term investment horizon.

This is a decision-support system, not an automated trading system.

---

# 2. User Inputs

Each investment cycle should accept:

```yaml
available_capital: 500
risk_profile: moderate-aggressive
investment_horizon: long-term
portfolio:
  - ticker: VOO
    value: 3000
  - ticker: NVDA
    value: 2000
  - ticker: GOOGL
    value: 1500
```

### Required

- Available capital
- Existing portfolio

### Optional

- Risk tolerance
- Investment horizon
- Securities to exclude
- Securities to prioritize
- Maximum individual position
- Maximum sector exposure

---

# 3. Investment Universe

The initial universe should contain:

### Equities

Approximately 100–200 highly liquid U.S. companies.

Prioritize:

- Large-cap companies
- High liquidity
- Strong historical data availability
- Significant institutional coverage

### ETFs

Approximately 20–30 major ETFs.

Include categories such as:

- Broad-market
- Large-cap
- Technology
- Healthcare
- Financials
- Energy
- Semiconductors
- Other major sectors

The universe should be configurable.

The system should not be required to produce a recommendation from every security in the universe.

---

# 4. Analysis Framework

Every candidate investment should be evaluated using four primary categories.

```text
Market / Technical      25%
Fundamentals            35%
Sentiment / Events      25%
Macro / Market Regime   15%
```

These percentages are initial assumptions.

They should eventually be validated and potentially optimized using historical data.

The system must not assume that these weights are permanently correct.

---

# 5. Technical / Market Analysis

Technical analysis represents approximately 25% of the initial investment score.

Potential inputs include:

### Momentum

- 1-day return
- 5-day return
- 1-month return
- 3-month return
- 6-month return
- 1-year return

### Trend

- Price vs 20-day moving average
- Price vs 50-day moving average
- Price vs 200-day moving average
- Moving-average crossovers

### Momentum Indicators

- RSI
- MACD
- Rate of change

### Volume

- Relative volume
- Volume trend
- Volume confirmation of price movement

### Risk

- Historical volatility
- Beta
- Maximum drawdown
- Recent volatility expansion

The system should avoid treating any single technical indicator as a buy/sell signal.

---

# 6. Fundamental Analysis

Fundamental analysis represents approximately 35% of the initial investment score.

Potential inputs include:

### Growth

- Revenue growth
- EPS growth
- Free cash flow growth
- Earnings growth expectations

### Profitability

- Gross margin
- Operating margin
- Net margin
- Return on equity
- Return on invested capital

### Balance Sheet

- Cash
- Debt
- Debt-to-equity
- Interest coverage

### Valuation

- P/E
- Forward P/E
- PEG
- Price-to-sales
- Price-to-free-cash-flow
- Enterprise-value ratios

### Earnings

- Recent earnings results
- Earnings surprises
- Forward guidance
- Analyst estimate revisions

The system should evaluate valuation relative to:

1. Historical valuation.
2. Company growth.
3. Industry peers.
4. Current market conditions.

A high-quality company should not automatically receive a high score if valuation makes the expected return unattractive.

---

# 7. News and Sentiment Analysis

News and sentiment represent approximately 25% of the initial investment score.

The system should analyze:

- Financial news
- Company announcements
- Earnings coverage
- Analyst commentary
- SEC filings
- Relevant social-media sentiment
- Major market events

The system should classify information into:

```text
Positive
Neutral
Negative
Unclear
```

However, sentiment should not simply be calculated by counting positive versus negative articles.

---

# 8. News Weighting

News should be weighted according to:

### Recency

New information should generally carry more weight than old information.

### Source credibility

Highly credible financial sources should receive more weight than low-quality sources.

### Novelty

Repeated coverage of the same underlying event should not be treated as independent evidence.

Example:

```text
Reuters publishes event
       ↓
20 websites repeat Reuters article
       ↓
System recognizes one underlying event
```

rather than treating it as 21 separate events.

### Magnitude

Minor events should not have the same impact as events that materially change a company's expected future performance.

### Relevance

News should only materially influence a company's score when it is relevant to that company's investment thesis.

---

# 9. AI Event Analysis

The AI analysis engine should identify meaningful events such as:

- Earnings results
- Guidance changes
- CEO/CFO changes
- Major product launches
- Product failures
- Acquisitions
- Divestitures
- Regulatory decisions
- Lawsuits
- Government actions
- Major partnerships
- Supply-chain disruptions
- Major customer wins/losses
- Analyst upgrades/downgrades
- Insider transactions
- Significant SEC filings

For each significant event, the AI should determine:

```yaml
event:
impact:
confidence:
thesis_change:
time_horizon:
risks:
catalysts:
```

Possible `thesis_change` values:

```text
strongly_positive
positive
neutral
negative
strongly_negative
unclear
```

---

# 10. Market Regime

The system should classify the broader market environment.

Initial classifications:

```text
Bullish
Neutral
Bearish
High Volatility
Risk-Off
Risk-On
```

Potential inputs:

- S&P 500 trend
- Nasdaq trend
- VIX
- Market breadth
- Treasury yields
- Interest-rate expectations
- Sector performance
- Volatility
- Credit conditions
- Economic indicators

The market regime should influence individual investment scores.

Example:

A high-beta technology stock may receive a stronger score during a strong risk-on environment than during a severe risk-off environment.

---

# 11. Investment Score

Every candidate should receive a normalized score from:

```text
0–100
```

Initial weighting:

```text
Technical / Market       25%
Fundamentals             35%
Sentiment / Events       25%
Macro / Market Regime    15%
```

Example:

```text
NVDA

Technical:       88
Fundamentals:    94
Sentiment:       91
Macro:           72

Composite:

88 × .25 = 22.0
94 × .35 = 32.9
91 × .25 = 22.75
72 × .15 = 10.8

Total = 88.45
```

The exact implementation should retain the component scores so the final score remains explainable.

---

# 12. Confidence

Investment score and confidence are separate concepts.

Example:

```text
Score: 91/100
Confidence: 67%
```

A stock may score extremely well but have low confidence because:

- Data is incomplete.
- Conflicting signals exist.
- A major upcoming event could materially change the thesis.
- News sentiment is inconsistent.
- Valuation data is uncertain.

Confidence should reflect the quality and consistency of the evidence.

---

# 13. Risk Score

Every investment should also receive a risk classification.

Initial categories:

```text
Low
Moderate
High
Very High
```

Potential risk factors:

- Volatility
- Beta
- Drawdown
- Valuation
- Earnings uncertainty
- Debt
- Concentration
- Upcoming binary events
- Regulatory exposure
- Sector risk
- Macroeconomic sensitivity

---

# 14. Portfolio-Aware Ranking

The highest-scoring security should **not automatically receive the largest allocation**.

The portfolio engine must consider:

- Existing position size
- Sector concentration
- Correlation
- Risk
- Diversification
- Existing exposure to the same company/sector
- New capital available

Example:

```text
NVDA score = 95
Current portfolio exposure = 25%

GOOGL score = 88
Current portfolio exposure = 5%
```

The system may reasonably allocate more new capital to GOOGL despite NVDA having the higher raw score.

The recommendation should optimize the **portfolio**, not simply buy the highest-ranked stock.

---

# 15. Allocation Rules

The portfolio engine should produce dollar allocations.

Example:

```text
Available capital: $500

VOO      $150
GOOGL    $125
MSFT     $100
NVDA      $75
Cash      $50
```

Allocations should respect configurable constraints.

Initial constraints should include:

- Maximum individual position
- Maximum new allocation to a single security
- Maximum sector concentration
- Minimum diversification
- Minimum cash reserve when conditions warrant

These values should be configurable rather than hard-coded permanently.

---

# 16. Cash Is an Allowed Position

The system must be allowed to recommend holding cash.

Example:

```text
Available capital: $500

Invest: $300
Cash: $200
```

The system may recommend holding additional cash when:

- Market conditions are unfavorable.
- Volatility is unusually high.
- Few opportunities meet minimum quality thresholds.
- Portfolio risk is already elevated.
- Valuations are unusually high.
- Evidence is conflicting.

The system must never force an investment simply because capital is available.

---

# 17. Recommendation Categories

Each security should receive one of:

```text
STRONG BUY
BUY
WEAK BUY
HOLD
WEAK SELL
SELL
AVOID
```

These categories should be based on score, confidence, risk, and portfolio context.

---

# 18. Final Investment Plan

The final recommendation should contain:

```text
Available Capital
Market Regime
Portfolio Risk
Recommended Investments
Recommended Dollar Amount
Investment Score
Confidence
Primary Thesis
Major Risks
Reason for Allocation
Cash Allocation
What Would Change the Recommendation
```

Example:

```text
BIWEEKLY INVESTMENT PLAN

Available Capital: $500

Market Regime:
Bullish

Portfolio Risk:
Moderate

RECOMMENDATIONS

1. VOO
   Score: 84
   Confidence: 95%
   Allocation: $150
   Action: BUY

2. GOOGL
   Score: 88
   Confidence: 89%
   Allocation: $125
   Action: BUY

3. MSFT
   Score: 84
   Confidence: 91%
   Allocation: $100
   Action: BUY

4. NVDA
   Score: 91
   Confidence: 82%
   Allocation: $75
   Action: BUY

Cash:
$50

PRIMARY THESIS:
...

MAJOR RISKS:
...

WHAT WOULD CHANGE THE RECOMMENDATION:
...
```

---

# 19. Recommendation Persistence

Every investment cycle must be persisted.

At minimum:

```yaml
timestamp:
available_capital:
portfolio:
market_regime:
candidates:
  - ticker:
    score:
    confidence:
    technical_score:
    fundamental_score:
    sentiment_score:
    macro_score:
    risk:
    recommendation:
    recommended_allocation:
final_plan:
```

The system should retain the exact recommendation generated at that time.

Historical recommendations must not be overwritten.

---

# 20. Performance Tracking

Once recommendations are being stored, the system should evaluate them later.

Track:

- Price at recommendation
- Price after 1 week
- Price after 2 weeks
- Price after 1 month
- Price after 3 months
- Price after 6 months
- Price after 1 year

Also track the hypothetical portfolio performance.

---

# 21. Strategy Evaluation

The strategy should eventually be evaluated against:

### Benchmark 1

S&P 500 buy-and-hold.

### Benchmark 2

Nasdaq-100 buy-and-hold.

### Benchmark 3

Simple periodic investing.

Example:

```text
Invest $500 every two weeks into VOO
```

The AI strategy should only be considered successful if it demonstrates meaningful risk-adjusted improvement over appropriate passive strategies.

Higher returns with dramatically higher drawdowns should not automatically be considered better.

---

# 22. Backtesting Requirements

Backtesting must avoid look-ahead bias.

The system must only use information that would have been available at the time the simulated recommendation was generated.

Examples of prohibited behavior:

```text
Using future earnings results
Using revised historical financial data unavailable at the time
Using future analyst ratings
Using future prices
```

Historical data timestamps must be preserved where possible.

---

# 23. AI Guardrails

The AI must:

- Never invent financial data.
- Never invent news.
- Identify missing data.
- Distinguish facts from interpretation.
- Provide confidence.
- Explain uncertainty.
- Avoid treating sentiment as fact.
- Avoid making decisions solely from one article.
- Avoid relying solely on technical indicators.
- Avoid making exact price predictions without quantitative justification.

The AI should return structured data wherever possible.

---

# 24. Architecture Requirements

The strategy should remain independent from:

- Brokerage providers
- Specific LLM providers
- Specific market-data providers
- Specific news providers

Use interfaces/adapters for external dependencies.

Conceptually:

```text
Data Provider
     ↓
Normalized Data Model
     ↓
Analysis Engine
     ↓
Scoring Engine
     ↓
Portfolio Engine
     ↓
Recommendation
```

Brokerage execution should eventually sit **after** the recommendation layer.

---

# 25. Initial MVP

The first implementation should focus exclusively on:

```text
Input:
    Available capital
    Current portfolio

Process:
    Analyze market
    Analyze candidate securities
    Rank opportunities
    Construct portfolio recommendation

Output:
    Ranked securities
    Scores
    Confidence
    Allocation
    Reasoning
    Risks
```

The MVP should not:

- Place trades.
- Manage brokerage accounts.
- Attempt intraday trading.
- Automatically rebalance a live portfolio.

---

# 26. Evolution

The strategy should evolve through measurable stages:

```text
V0
Manual data + AI analysis

        ↓

V1
Automated data collection

        ↓

V2
Historical recommendation tracking

        ↓

V3
Backtesting

        ↓

V4
Paper trading

        ↓

V5
Human-approved live execution

        ↓

V6
Potential automated execution
```

No later stage should be implemented solely because the previous stage works technically.

Each stage must demonstrate that the strategy itself is providing useful results.

---

# 27. Guiding Principle

The ultimate goal is not:

> "Build an AI that predicts which stock will go up."

The goal is:

> **"Build a system that consistently makes disciplined, data-driven, risk-aware investment decisions using the information available at the time of the decision."**

The system should optimize for **risk-adjusted portfolio outcomes**, not individual stock prediction accuracy.