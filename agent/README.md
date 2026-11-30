# Investment Agent

The Investment Agent is the AI reasoning layer of the AI Investment Agent project.

Its responsibility is to interpret structured financial data, news, filings, sentiment, market conditions, and portfolio information and produce structured investment analysis.

The agent does **not** directly execute trades.

---

## Responsibilities

The agent is responsible for:

- Interpreting financial information.
- Analyzing company-specific events.
- Evaluating news and sentiment.
- Identifying changes to investment theses.
- Identifying catalysts and risks.
- Interpreting quantitative signals.
- Producing structured investment assessments.
- Ranking investment opportunities.
- Assisting the portfolio engine in constructing a biweekly investment plan.
- Explaining recommendations in human-readable language.

---

## Non-Responsibilities

The agent should not:

- Place trades.
- Access brokerage credentials.
- Invent missing data.
- Calculate financial metrics when authoritative calculated values are already available from the quantitative engine.
- Override portfolio risk constraints.
- Force an investment recommendation.
- Treat its own generated reasoning as financial data.
- Make decisions using information that was unavailable at the decision timestamp.

---

## Agent Architecture

The agent should conceptually operate as several specialized reasoning stages:

```text
                    INPUT DATA
                        │
          ┌─────────────┼─────────────┐
          ▼             ▼             ▼
       MARKET       FUNDAMENTALS     NEWS
          │             │             │
          └─────────────┼─────────────┘
                        ▼
                SECURITY ANALYSIS
                        │
                        ▼
                EVENT ANALYSIS
                        │
                        ▼
                THESIS ANALYSIS
                        │
                        ▼
                OPPORTUNITY RANKING
                        │
                        ▼
              PORTFOLIO ANALYSIS
                        │
                        ▼
              INVESTMENT PLAN
```

The implementation may use one model or multiple specialized agents.

The external behavior should remain consistent regardless of implementation.

---

## Structured Output

The agent should prefer structured JSON outputs internally.

Human-readable reports should be generated from structured results rather than being the primary source of truth.

---

## Source Attribution

Important claims should retain their source.

The system should be able to answer:

> "Why did the agent reach this conclusion?"

and identify the underlying data or source.

---

## Deterministic vs AI Responsibilities

### Deterministic

Prefer application code for:

- Mathematical calculations.
- Technical indicators.
- Portfolio percentages.
- Dollar allocations.
- Position limits.
- Risk limits.
- Historical performance.
- Returns.
- Volatility.
- Correlation.
- Ranking calculations where deterministic inputs are available.

### AI

Prefer the AI for:

- News interpretation.
- Event classification.
- Earnings transcript analysis.
- Filing interpretation.
- Sentiment interpretation.
- Thesis analysis.
- Contradictory evidence analysis.
- Risk identification.
- Catalyst identification.
- Natural-language explanation.

The AI should not replace deterministic calculations unnecessarily.

---

## Important Principle

The agent should never be asked:

> "What stock should I buy?"

without supplying the underlying data.

Instead, the system should provide the agent with a structured evidence package and ask it to interpret that evidence.

This makes the system more reproducible, auditable, and testable.