import pytest

from src.config import load_config
from src.fundamentals import band_score, score_fundamentals
from src.models.evidence import EquityMetrics, FundMetrics


def test_linear_mapping_supports_both_directions_and_clips():
    assert band_score(4, (0, 8)) == 50
    assert band_score(0.002, (0.01, 0)) == 80
    assert band_score(10, (0, 8)) == 100
    assert band_score(-1, (0, 8)) == 0


def test_equity_scoring_uses_peer_and_historical_valuation():
    metrics = EquityMetrics(revenue_growth=0.05, eps_growth=0.05, operating_margin=0.175,
                            fcf_growth=0.05, debt_to_equity=1, forward_pe=23,
                            historical_forward_pe=22, peer_forward_pe=18)
    component, missing = score_fundamentals(metrics, load_config().strategy.bands, "equity:metrics")
    assert missing == ()
    assert component.factors["valuation_relative"].metric == pytest.approx(1.15)
    assert component.score == 50
    assert component.factors["valuation_relative"].evidence_refs == ("equity:metrics",)


def test_etf_scores_fund_metrics_without_company_data():
    metrics = FundMetrics(expense_ratio=0.005, daily_dollar_volume=50_500_000, effective_holdings=52.5,
                          top_ten_weight=0.525, tracking_difference=-0.01, holdings_quality=0.575)
    bands = load_config().strategy.bands
    component, missing = score_fundamentals(metrics, bands, "etf:metrics")
    assert missing == ()
    assert component.score == 50
    assert "revenue_growth" not in component.factors
    assert component.factors["absolute_tracking_difference"].metric == 0.01

    incomplete, missing = score_fundamentals(FundMetrics(expense_ratio=0.005), bands, "etf:metrics")
    assert incomplete.score is None
    assert "absolute_tracking_difference" in missing
