# Portfolio Allocation Instructions

## Purpose

Convert investment opportunities into a practical biweekly allocation of newly available capital.

The portfolio engine must optimize the **portfolio**, not simply purchase the highest-ranked securities.

---

# Inputs

```yaml
available_capital:
current_portfolio:
candidate_scores:
risk_profile:
market_regime:
portfolio_constraints:
```

---

# Portfolio Analysis

Before allocating new capital, calculate:

- Total portfolio value.
- Position weights.
- Sector weights.
- Largest positions.
- Concentration.
- Existing exposure to candidates.
- Approximate correlation between major holdings.
- Portfolio risk.

---

# Allocation Principles

The portfolio engine should favor:

1. High-quality opportunities.
2. Strong risk-adjusted potential.
3. Diversification.
4. Reasonable valuation.
5. Appropriate portfolio exposure.
6. Long-term compounding.

It should avoid:

- Excessive concentration.
- Blindly adding to the highest-ranked position.
- Excessive exposure to one sector.
- Large allocations to highly volatile securities without justification.
- Forced investment.

---

# New Capital

The system receives a fixed amount.

Example:

```text
Available capital: $500
```

The engine determines:

```text
Investment allocation
+
Cash allocation
=
$500
```

---

# Position Constraints

The implementation should support configurable limits such as:

```yaml
max_new_position_percent:
max_sector_percent:
max_portfolio_position_percent:
minimum_cash_percent:
```

Exact defaults should be defined in configuration rather than hard-coded.

---

# Portfolio Context Example

Suppose:

```text
Current Portfolio

NVDA    30%
VOO     25%
GOOGL   10%
MSFT     8%
AMZN     7%
Other   20%
```

And the ranking is:

```text
NVDA    95
AMD     91
GOOGL   88
MSFT    86
VOO     84
```

The engine should not simply allocate most of the new capital to NVDA.

The existing 30% exposure should materially affect the allocation.

A lower-ranked security may receive more new capital because it improves portfolio diversification.

---

# Cash

Cash is a valid allocation.

Example:

```text
Available: $500

VOO      $150
GOOGL    $125
MSFT     $75
AMD      $50
Cash     $100
```

The engine may increase cash when:

- Market regime is bearish.
- Volatility is elevated.
- Investment scores are weak.
- Portfolio risk is already high.
- Valuations are unusually stretched.
- Evidence is uncertain.

---

# Allocation Method

The initial implementation should use a transparent rules-based approach.

Do not immediately use an opaque machine-learning optimizer.

A basic approach:

```text
Candidate attractiveness
×
Confidence
×
Portfolio fit
×
Risk adjustment
```

can be used to calculate an allocation priority.

The resulting allocations should then be constrained by portfolio limits.

---

# Allocation Explainability

For every allocation, explain:

```text
Why this security?
Why this amount?
Why not more?
Why not less?
How does it affect the existing portfolio?
```

Example:

> NVDA has the highest raw investment score, but existing exposure is already high. The recommended allocation is therefore limited to $75. GOOGL receives a larger allocation because it has a strong score while improving portfolio diversification.

---

# Rebalancing

The initial system should **not automatically rebalance existing holdings**.

The system's primary task is determining where **new biweekly capital** should be deployed.

Future versions may analyze whether existing holdings should be reduced or sold.

---

# Selling

Selling should initially be treated separately from new-capital allocation.

The system may identify:

```text
Potential Sell
Potential Reduce
Hold
```

but should not automatically liquidate positions.

---

# Final Allocation Output

The portfolio engine should return:

```yaml
available_capital:
allocated_capital:
cash:
positions:
  - ticker:
    amount:
    percentage:
    score:
    confidence:
    risk:
    reason:
portfolio_after_allocation:
```

The allocation amounts must sum correctly.

---

# Validation

Before returning an allocation:

1. Verify total allocation equals available capital.
2. Verify no position constraint is violated.
3. Verify sector constraints.
4. Verify cash requirements.
5. Verify that all selected securities have valid analysis.
6. Verify that no recommendation depends on missing critical data.

If validation fails, the system should return an error rather than silently produce an invalid portfolio.