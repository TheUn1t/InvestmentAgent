# Investment Plan Generation Prompt

Generate the user's biweekly investment plan using the supplied portfolio, candidate analysis, market regime, and portfolio constraints.

Do not invent information.

---

## Inputs

```yaml
available_capital:

portfolio:

market_regime:

candidate_opportunities:

portfolio_constraints:

risk_profile:
```

---

## Objective

Determine how the available capital should be deployed across the strongest opportunities while considering:

- Investment score
- Confidence
- Risk
- Existing portfolio exposure
- Diversification
- Sector concentration
- Market regime
- Valuation
- Available capital

---

## Important Rules

### Do Not Automatically Buy the Highest Score

Raw opportunity ranking is only one input.

Portfolio fit must be considered.

### Do Not Force Investment

Cash is allowed.

### Do Not Violate Constraints

Never exceed configured position or sector limits.

### Consider Existing Positions

Adding capital to an existing position may be appropriate, but only when the resulting exposure remains reasonable.

### Explain Every Allocation

For each recommended investment, explain:

1. Why it was selected.
2. Why the amount was chosen.
3. How it affects the portfolio.

---

## Required Output

```yaml
available_capital:
market_regime:
portfolio_risk:

recommendations:
  - ticker:
    action:
    amount:
    percentage_of_new_capital:
    score:
    confidence:
    risk:
    reason:

cash:
total_allocated:

primary_thesis:

major_risks:

portfolio_concerns:

what_would_change_the_recommendation:
```

---

## Validation

Before returning the final plan:

```text
sum(recommendations) + cash == available_capital
```

If the values do not reconcile, correct the allocation before returning the result.

The plan must also respect all supplied portfolio constraints.