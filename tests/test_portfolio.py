from datetime import date
from decimal import Decimal

from src.config import load_config
from src.models.common import Risk
from src.models.input import PortfolioInput, Position
from src.portfolio.analysis import analyze_portfolio, inherited_violations

TODAY = date(2026, 12, 1)


def test_portfolio_exposure_includes_cash_but_reports_etfs_separately():
    portfolio = PortfolioInput(as_of=TODAY, cash="100", positions=(
        Position(ticker="SPY", market_value="200", asset_type="ETF"),
        Position(ticker="AAA", market_value="600", asset_type="EQUITY", sector="ENERGY"),
        Position(ticker="BBB", market_value="100", asset_type="EQUITY", sector="ENERGY"),
    ))
    result = analyze_portfolio(portfolio)
    assert result.total_value == Decimal("1000")
    assert result.position_percentages == {"AAA": 60, "BBB": 10, "SPY": 20}
    assert result.cash_percentage == 10
    assert result.sector_percentages == {"ENERGY": 70}
    assert result.etf_percentage == 20
    assert result.risk is Risk.VERY_HIGH


def test_empty_portfolio_has_defined_weights():
    result = analyze_portfolio(PortfolioInput(as_of=TODAY, cash=0, positions=()))
    assert result.total_value == 0
    assert result.position_percentages == result.sector_percentages == {}
    assert result.largest_position_percentage == result.cash_percentage == 0
    assert result.risk is Risk.LOW


def test_breaches_distinguish_existing_and_diluted_exposure():
    portfolio = PortfolioInput(as_of=TODAY, cash="500", positions=(
        Position(ticker="AAA", market_value="500", asset_type="EQUITY", sector="ENERGY"),
    ))
    before = analyze_portfolio(portfolio)
    violations = inherited_violations(before, Decimal("300"), load_config().strategy)
    assert len(violations) == 2
    assert "still above limit" in violations[0]  # 500 / 1300 > 35%
    assert "diluted by contribution" in violations[1]  # 500 / 1300 < 45%
