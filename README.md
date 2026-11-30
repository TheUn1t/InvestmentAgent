# AI Investment Agent

An AI-assisted investment analysis and portfolio allocation system designed to evaluate market conditions, company fundamentals, financial news, sentiment, and portfolio exposure to produce a **biweekly investment recommendation**.

The initial goal is **not automated trading**.

The system will act as a personal investment research and decision-support agent:

> Given a fixed amount of capital available for investment and the user's existing portfolio, determine which investment opportunities currently have the best risk-adjusted potential and recommend how the available capital should be allocated.

Automated brokerage execution is explicitly out of scope for the initial versions.

---

## Project Goals

The system should eventually be able to:

1. Collect current market and financial data.
2. Analyze individual stocks and ETFs.
3. Analyze company fundamentals.
4. Analyze financial news and events.
5. Analyze market and media sentiment.
6. Identify broader market conditions and regimes.
7. Score investment opportunities using a combination of quantitative and AI-derived signals.
8. Evaluate the user's existing portfolio.
9. Account for concentration, diversification, and existing exposure.
10. Recommend how a fixed amount of new capital should be allocated.
11. Explain the reasoning behind each recommendation.
12. Track historical recommendations and their eventual performance.
13. Backtest the strategy against historical data.
14. Eventually support paper trading.
15. Potentially support automated brokerage execution only after the strategy has been thoroughly validated.

---

## Non-Goals

The initial system should **not**:

- Execute real trades.
- Connect to a brokerage account.
- Attempt high-frequency trading.
- Attempt to predict exact stock prices.
- Automatically trade based solely on an LLM response.
- Treat social-media sentiment as fact.
- force an investment recommendation when market conditions do not justify one.
- Optimize solely for maximum return while ignoring risk.
- assume every available dollar must be invested.

---

## Core Philosophy

The system should separate **quantitative analysis** from **AI interpretation**.

### Quantitative Engine

The quantitative engine should calculate deterministic metrics such as:

- Price returns
- Momentum
- Moving averages
- RSI
- MACD
- Volume trends
- Volatility
- Beta
- Drawdown
- Revenue growth
- EPS growth
