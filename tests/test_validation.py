from datetime import date
from decimal import Decimal

import pytest

from src.config import load_config
from src.data.providers import read_json
from src.data.synthetic import FIXTURES, SyntheticProvider
from src.models.evidence import MarketRegime
from src.models.input import PortfolioInput, RunInput
from src.models.results import InvestmentPlan
from src.pipeline import analyze
from src.portfolio.analysis import analyze_portfolio
from src.portfolio.validation import project_portfolio, validate_plan


def test_validator_rejects_unreconciled_cash_even_with_no_buys():
    as_of = date(2026, 12, 1)
    run = RunInput(as_of=as_of, seed=42, available_capital="500",
                   portfolio=PortfolioInput(as_of=as_of, cash=0, positions=()))
    before = analyze_portfolio(run.portfolio)
    plan = InvestmentPlan(
        as_of=as_of, synthetic=True, market_regime=MarketRegime(trend="NEUTRAL", risk_appetite="NEUTRAL", volatility="NORMAL"),
        available_capital="500", portfolio_risk="LOW", recommendations=(), cash="500",
        total_allocated="0", primary_thesis="Cash only.", major_risks=(), portfolio_concerns=(),
        what_would_change_the_recommendation=(),
    )
    after = project_portfolio(before, plan, {})
    strategy = load_config().strategy
    assert validate_plan(run, before, after, plan, (), {}, (), strategy).passed
    wrong = InvestmentPlan.model_validate(plan.model_dump() | {"cash": "499.99"})
    with pytest.raises(ValueError, match="does not reconcile"):
        validate_plan(run, before, after, wrong, (), {}, (), strategy)


def test_validator_independently_rejects_a_reconciled_but_over_cap_purchase():
    config = load_config()
    run = RunInput.model_validate(read_json(FIXTURES / "demo_input.json"))
    result = analyze(run, config, SyntheticProvider())
    plan = result.plan.model_dump()
    dollars = Decimal("0.01")
    assert plan["recommendations"][0]["amount"] == Decimal("175")
    row = plan["recommendations"][0]
    row["amount"] += dollars
    row["percentage_of_new_capital"] = 35.002
    plan["total_allocated"] += dollars
    plan["cash"] -= dollars
    tampered = InvestmentPlan.model_validate(plan)
    evidence = {item.ticker: item for item in result.security_evidence}
    after = project_portfolio(result.portfolio_before, tampered, evidence)
    with pytest.raises(ValueError, match="exceeds position or contribution"):
        validate_plan(run, result.portfolio_before, after, tampered, result.rankings, evidence,
                      result.portfolio_adjustments, config.strategy)
