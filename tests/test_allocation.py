from datetime import date
from decimal import Decimal
from random import Random

import pytest

from src.config import Strategy, load_config
from src.data.synthetic import SyntheticProvider
from src.models.common import Recommendation, Risk
from src.models.evidence import MarketRegime, SecurityEvidence, SecurityIdentity
from src.models.input import PortfolioInput, Position
from src.models.results import Component, Components, SecurityScore
from src.portfolio.allocator import allocate_capital
from src.portfolio.analysis import analyze_portfolio, portfolio_adjustments

TODAY = date(2026, 12, 1)
NORMAL = MarketRegime(trend="NEUTRAL", risk_appetite="NEUTRAL", volatility="NORMAL")
RISK_OFF = MarketRegime(trend="BULLISH", risk_appetite="RISK_OFF", volatility="HIGH")
SECURITIES = {
    ticker: SecurityEvidence(ticker=ticker, identity=SecurityIdentity(
        asset_type="ETF" if sector is None else "EQUITY", sector=sector,
    ))
    for ticker, sector in (("AAA", "TECHNOLOGY"), ("BBB", "HEALTH_CARE"), ("CCC", None), ("DDD", "TECHNOLOGY"))
}


def candidate(ticker, score=90, confidence=90, risk=Risk.MODERATE, excluded=()):
    component = Component(score=score, factors={})
    return SecurityScore(
        ticker=ticker, components=Components(technical=component, fundamentals=component,
                                              sentiment=component, macro=component),
        composite_score=score, confidence=confidence, confidence_penalties=(), risk=risk,
        recommendation=Recommendation.STRONG_BUY if score >= 90 else Recommendation.BUY,
        issues=(), exclusion_reasons=excluded, indicators={}, event_contributions={},
    )


def allocate(capital, scores, positions=(), cash="0", regime=NORMAL, **rules):
    settings = load_config().strategy.model_dump()
    settings["allocation"].update(rules)
    strategy = Strategy.model_validate(settings)
    portfolio = analyze_portfolio(PortfolioInput(as_of=TODAY, cash=cash, positions=positions))
    adjustments = portfolio_adjustments(portfolio, Decimal(capital), scores, SECURITIES, TODAY, strategy)
    return allocate_capital(Decimal(capital), scores, adjustments, SECURITIES, regime, strategy.allocation)


def amounts(result):
    return {item.ticker: item.amount for item in result.recommendations}


def test_allocation_reconciles_and_makes_purchases_when_eligible():
    result = allocate("500", (candidate("AAA"), candidate("BBB", 80, 85, Risk.LOW)))
    assert amounts(result) == {"AAA": Decimal("175"), "BBB": Decimal("175")}
    assert sum(amounts(result).values()) + result.cash == Decimal("500")
    assert result.cash == Decimal("150")


def test_allocation_never_exceeds_capital_or_single_contribution_cap():
    result = allocate("100", (candidate("AAA", 99, 99, Risk.LOW),), cash="900")
    assert amounts(result) == {"AAA": Decimal("35")}
    assert sum(amounts(result).values()) + result.cash <= Decimal("100")


def test_empty_or_ineligible_candidates_return_all_cash():
    for candidates in ((), (candidate("AAA", confidence=10, excluded=("Insufficient confidence.",)),)):
        result = allocate("500", candidates)
        assert result.cash == Decimal("500")
        assert result.recommendations == ()


def test_zero_capital_is_exact_and_does_not_buy():
    result = allocate("0", (candidate("AAA"),))
    assert result.cash == 0
    assert result.recommendations == ()


def test_round_down_and_leave_residual_in_cash():
    candidates = tuple(candidate(ticker) for ticker in ("AAA", "BBB", "CCC"))
    result = allocate("500", candidates)
    assert amounts(result) == dict.fromkeys(("AAA", "BBB", "CCC"), Decimal("166.66"))
    assert result.cash == Decimal("0.02")
    assert allocate("500", candidates[::-1]) == result


def test_existing_position_and_sector_breaches_block_worsening():
    held = Position(ticker="AAA", market_value="900", asset_type="EQUITY", sector="TECHNOLOGY")
    result = allocate("100", tuple(candidate(ticker) for ticker in SECURITIES), (held,), cash="100")
    assert amounts(result) == {"BBB": Decimal("35"), "CCC": Decimal("35")}
    by_ticker = {item.ticker: item for item in result.adjustments}
    assert any("position remains above" in reason for reason in by_ticker["AAA"].reasons)
    assert any("sector remains above" in reason for reason in by_ticker["DDD"].reasons)


def test_sector_limit_is_shared_and_residual_goes_to_other_eligible_sector():
    held = Position(ticker="OLD", market_value="400", asset_type="EQUITY", sector="TECHNOLOGY")
    result = allocate("100", (candidate("AAA"), candidate("DDD"), candidate("BBB")), (held,), cash="500",
                      maximum_new_security_percent=100)
    # TECHNOLOGY headroom is 45% of $1,000 (including retained cash) minus $400.
    assert amounts(result) == {"AAA": Decimal("25"), "DDD": Decimal("25"), "BBB": Decimal("50")}
    assert result.cash == 0


def test_market_reserve_rounds_up_no_double_counting():
    result = allocate("103.01", (candidate("AAA"),), regime=RISK_OFF, maximum_total_position_percent=100,
                      maximum_total_sector_percent=100, maximum_new_security_percent=100)
    assert result.minimum_cash == result.cash == Decimal("25.76")
    assert amounts(result) == {"AAA": Decimal("77.25")}


def test_portfolio_fit_penalizes_exposure_and_measured_overlap():
    portfolio = analyze_portfolio(PortfolioInput(as_of=TODAY, cash="600", positions=(
        Position(ticker="AAA", market_value="200", asset_type="EQUITY", sector="TECHNOLOGY"),
        Position(ticker="OLD", market_value="100", asset_type="EQUITY", sector="HEALTH_CARE"),
        Position(ticker="UNK", market_value="100", asset_type="EQUITY", sector="ENERGY"),
    )))
    market = SyntheticProvider().market(TODAY, 42)
    history = market.benchmark
    receipts = {"prices": market.retrieval}
    evidence = {
        "AAA": SECURITIES["AAA"].model_copy(update={"prices": history, "retrievals": receipts}),
        "OLD": SecurityEvidence(ticker="OLD", prices=history, retrievals=receipts),
    }
    strategy = load_config().strategy
    (result,) = portfolio_adjustments(portfolio, Decimal("200"), (candidate("AAA"),), evidence, TODAY, strategy)
    # Post-contribution total $1,200 -> position cap $420 and sector cap $540.
    # Perfect correlation with OLD; UNK has no usable history.
    expected_fit = (1 - 100 / 420) * (1 - 100 / 540) * 0.75
    assert result.correlation_pairs == {"OLD": pytest.approx(1.0), "UNK": None}
    assert result.correlation_observations == {"OLD": 60, "UNK": 0}
    assert result.portfolio_fit == pytest.approx(expected_fit)
    assert result.priority == pytest.approx(0.9 * 0.9 * expected_fit * 0.9)
    assert result.position_headroom == Decimal("220")
    assert result.sector_headroom == Decimal("340")


@pytest.mark.parametrize("capital", ["0.01", "0.03", "7.77", "500.01"])
def test_allocation_invariants_across_small_and_large_budgets(capital):
    result = allocate(capital, tuple(candidate(ticker) for ticker in SECURITIES))
    assert result.cash >= 0
    assert all(0 < amount <= Decimal(capital) * Decimal("0.35") for amount in amounts(result).values())
    assert sum(amounts(result).values()) + result.cash == Decimal(capital)


def test_allocation_invariants_across_generated_scenarios():
    rng = Random(410)
    for _ in range(25):
        capital = Decimal(rng.randrange(0, 100_000)) / 100
        opening_cash = Decimal(rng.randrange(0, 50_000)) / 100
        existing = Decimal(rng.randrange(0, 50_000)) / 100
        held = Position(ticker="AAA", market_value=existing, asset_type="EQUITY", sector="TECHNOLOGY")
        candidates = tuple(candidate(ticker, rng.randint(80, 100), rng.randint(60, 100)) for ticker in SECURITIES)
        result = allocate(str(capital), candidates, (held,), cash=str(opening_cash))
        purchased = amounts(result)
        assert result.cash + sum(purchased.values()) == capital
        assert result.cash >= 0
        assert all(amount <= capital * Decimal("0.35") for amount in purchased.values())
        post_total = capital + opening_cash + existing
        tech_add = purchased.get("AAA", 0) + purchased.get("DDD", 0)
        assert not tech_add or existing + tech_add <= post_total * Decimal("0.45")
        for ticker, amount in purchased.items():
            starting = existing if ticker == "AAA" else Decimal(0)
            assert starting + amount <= post_total * Decimal("0.35")
        assert result == allocate(str(capital), candidates[::-1], (held,), cash=str(opening_cash))
