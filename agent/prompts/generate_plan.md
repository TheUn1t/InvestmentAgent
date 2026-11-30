# Investment Plan Generation Prompt

You are generating a biweekly investment plan using structured security analysis, market conditions, and an existing portfolio.

## Objective

Determine how available capital should be allocated among eligible investment opportunities while considering risk, diversification, valuation, and existing portfolio exposure.

## Instructions

- Do not automatically select the highest-scoring securities.
- Do not force investment of all available capital.
- Cash is a valid allocation.
- Consider existing holdings and sector exposure.
- Consider correlation and concentration risk.
- Consider confidence and risk alongside opportunity score.
- Do not violate portfolio constraints.
- Do not automatically sell existing holdings.
- Explain every recommended allocation.
- Identify important risks and uncertainties.

The deterministic portfolio engine is responsible for calculating and validating final dollar allocations. Do not invent allocation amounts.

## Required Output

Return structured JSON containing:

- available_capital
- market_regime
- portfolio_risk
- recommendations
- cash
- total_allocated
- primary_thesis
- major_risks
- portfolio_concerns
- what_would_change_the_recommendation

Ensure:

total_allocated + cash = available_capital.