"""Independent acceptance checks; failing checks are findings, not amended baselines."""

from datetime import date, timedelta
from decimal import Decimal
import socket

import pytest
from pydantic import ValidationError

from src.config import load_config
from src.data.providers import read_json
from src.data.synthetic import FIXTURES, Fixture, SyntheticProvider
from src.fundamentals import score_fundamentals
from src.indicators import calculate_indicators, macd, pearson
from src.models.common import Risk
from src.models.evidence import Bar, EquityMetrics, FundMetrics, PriceHistory
from src.models.input import PortfolioInput, RunInput
from src.pipeline import analyze
from src.scoring import security_risk


def demo():
    return RunInput.model_validate(read_json(FIXTURES / "demo_input.json"))


def test_step_response_and_nonperfect_correlation():
    # Both EMAs have settled at 100. A last-bar impulse of 351 produces
    # changes of 54 and 26; the signal moves one fifth of the difference.
    assert macd([100] * 40 + [451]) == pytest.approx((28, 5.6, 22.4))
    # Centered vectors (-1,0,1) and (-1,1,0) have unit dot product.
    assert pearson([2, 3, 4], [5, 7, 6]) == pytest.approx(0.5)


def test_distinct_asset_models_with_minimal_coverage():
    bands = load_config().strategy.bands
    equity = EquityMetrics(revenue_growth=0.20, eps_growth=-0.15, debt_to_equity=0.5,
                          forward_pe=23, historical_forward_pe=30, peer_forward_pe=10)
    fund = FundMetrics(expense_ratio=0.002, tracking_difference=-0.015,
                       effective_holdings=100, holdings_quality=0.30)
    # Equity: 100, 0, 75, 50. Fund: 80, 25, 100, 0. Absent factors
    # contribute neither zero observations nor denominator weight.
    assert score_fundamentals(equity, bands, "company")[0].score == 56.25
    assert score_fundamentals(fund, bands, "fund")[0].score == 51.25


def test_demo_conservative_ceiling_and_cash_offline(monkeypatch):
    def deny_network(*args, **kwargs):
        pytest.fail("offline analysis attempted socket creation")

    monkeypatch.setattr(socket, "socket", deny_network)
    run = RunInput.model_validate(demo().model_dump() | {"risk_profile": "CONSERVATIVE"})
    result = analyze(run, load_config(), SyntheticProvider())
    # NVDA is HIGH; VOO is already above the $3,675 direct position cap.
    # Two remaining eligible names at the $175 contribution cap each.
    assert {row.ticker: row.amount for row in result.plan.recommendations} == {
        "MSFT": Decimal("175"), "GOOGL": Decimal("175")}
    assert result.plan.cash == 150
    assert result.portfolio_after.total_value == 10500


def test_drawdown_hits_inclusive_first_risk_cutoff():
    # A gradual decline means volatility cannot drive the risk category;
    # a flat benchmark has no beta. Exactly $8 lost from a $100 peak.
    start = date(2026, 1, 1)
    prices = [100] * 56 + list(range(99, 91, -1))
    bars = [Bar(date=start + timedelta(days=i), close=p, volume=100) for i, p in enumerate(prices)]
    benchmark = [bar.model_copy(update={"close": 100}) for bar in bars]
    metrics = calculate_indicators(bars, benchmark)
    assert metrics["annualized_volatility"] < 0.12
    assert security_risk(metrics) is Risk.MODERATE


def test_duplicate_normalized_fixture_security_is_rejected():
    payload = read_json(FIXTURES / "scenario.json")
    payload["securities"][" msft "] = payload["securities"]["AAPL"]
    with pytest.raises(ValidationError):
        Fixture.model_validate(payload)


def test_missing_portfolio_cash_is_unknown():
    with pytest.raises(ValidationError):
        PortfolioInput.model_validate({"as_of": "2026-12-01", "positions": []})


def test_monthly_observations_cannot_authorize_daily_strategy_buys():
    def monthly(history, cutoff):
        bars = [bar.model_dump() | {"date": cutoff - timedelta(days=28 * i)}
                for i, bar in zip(reversed(range(len(history.bars))), history.bars)]
        return PriceHistory.model_validate(history.model_dump() | {"bars": bars})

    class MonthlyProvider(SyntheticProvider):
        def market(self, as_of, seed):
            market = super().market(as_of, seed)
            return market.model_copy(update={"benchmark": monthly(market.benchmark, as_of)})

        def security(self, ticker, as_of, seed):
            item = super().security(ticker, as_of, seed)
            return item.model_copy(update={"prices": monthly(item.prices, as_of)})

    try:
        result = analyze(demo(), load_config(), MonthlyProvider())
    except ValueError as exc:
        # Rejecting the entire non-daily benchmark is also appropriate.
        assert any(word in str(exc).lower() for word in ("session", "frequency", "interval", "gap", "daily"))
    else:
        assert not result.plan.recommendations
