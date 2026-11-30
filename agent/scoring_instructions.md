# Investment Scoring Instructions

## Purpose

Produce a consistent 0–100 investment attractiveness score for each candidate security.

The score represents the quality of the opportunity **at the time of analysis**.

It is not a prediction of the exact future price.

---

# Score Components

Initial weighting:

| Category | Weight |
|---|---:|
| Technical / Market | 25% |
| Fundamentals | 35% |
| Sentiment / Events | 25% |
| Macro / Market Regime | 15% |

---

# Technical Score

Evaluate:

- Momentum
- Trend
- Relative strength
- Volume
- Volatility
- Technical indicators

Output:

```yaml
technical_score: 0-100
```

Strong technical conditions should increase the score.

Extreme volatility or deteriorating trend should reduce the score.

Technical analysis should never independently determine the final recommendation.

---

# Fundamental Score

Evaluate:

- Revenue growth
- EPS growth
- Profitability
- Free cash flow
- Balance sheet
- Debt
- Earnings expectations
- Valuation

Output:

```yaml
fundamental_score: 0-100
```

Strong fundamentals and attractive valuation should increase the score.

Weak fundamentals or excessive valuation should reduce the score.

---

# Sentiment / Event Score

Evaluate:

- Recent financial news
- Earnings sentiment
- Analyst revisions
- Company events
- Regulatory events
- Relevant social sentiment

Output:

```yaml
sentiment_score: 0-100
```

Positive material events should increase the score.

Negative material events should decrease the score.

Repeated reporting of the same event should not artificially increase the score.

---

# Macro Score

Evaluate:

- Market regime
- Sector conditions
- Interest rates
- Volatility
- Risk appetite
- Relevant macroeconomic conditions

Output:

```yaml
macro_score: 0-100
```

The macro score represents how favorable the current environment is for the security.

---

# Composite Score

Calculate:

```text
Composite Score =
    Technical Score × 0.25
  + Fundamental Score × 0.35
  + Sentiment Score × 0.25
  + Macro Score × 0.15
```

Round the final result appropriately.

---

# Confidence

Confidence is separate from investment score.

Confidence should reflect:

- Data completeness.
- Data quality.
- Source reliability.
- Signal consistency.
- Agreement between analytical categories.
- Amount of contradictory evidence.
- Presence of major unknown events.

Example:

```text
Score: 91
Confidence: 63%
```

is valid.

A high score does not guarantee high confidence.

---

# Risk

Risk should be independently assessed.

Consider:

- Volatility
- Beta
- Drawdown
- Valuation
- Earnings uncertainty
- Debt
- Regulatory exposure
- Event risk
- Sector risk
- Portfolio concentration

Classify:

```text
Low
Moderate
High
Very High
```

---

# Recommendation Mapping

Initial score guidance:

```text
90–100    STRONG BUY
80–89     BUY
70–79     WEAK BUY
55–69     HOLD
45–54     WEAK SELL
30–44     SELL
0–29      AVOID
```

These thresholds are initial configuration and should eventually be validated through backtesting.

Portfolio context may override the raw recommendation.

Example:

```text
Score: 94
Recommendation: BUY

But:

Existing position: 35%
Portfolio concentration: excessive

Final portfolio action:
HOLD / limited additional allocation
```

---

# Evidence Requirements

A high score should generally require multiple supporting categories.

Avoid:

```text
Technical: 95
Fundamentals: 42
Sentiment: 40
Macro: 45

Final Score: 64
```

being interpreted as a strong investment simply because technical momentum is strong.

Similarly:

```text
Fundamentals: 95
Technical: 35
Sentiment: 30
Macro: 40
```

may represent a high-quality company with poor current market conditions.

The final analysis should explain these conflicts.

---

# Score Explainability

Every score must be decomposable.

Example:

```text
NVDA

Technical:       88
Fundamentals:    94
Sentiment:       91
Macro:           72

Composite:       88.45
Confidence:      84%
Risk:            High
```

The system should be able to explain why each component received its score.

---

# Future Optimization

The initial scoring weights are assumptions.

After sufficient historical data has been collected, evaluate:

- Alternative weights.
- Nonlinear scoring.
- Machine-learning models.
- Factor models.
- Regime-specific weights.

Do not optimize weights against future information.

Any model improvement must be evaluated using proper historical validation and out-of-sample testing.