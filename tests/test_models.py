from datetime import date
from decimal import Decimal

import pytest
from pydantic import ValidationError

from src.models.input import PortfolioInput, Position, RunInput

AS_OF = date(2026, 12, 1)


@pytest.mark.parametrize("value", [True, 1.25, "NaN", "-0.01", "10.001", "1000000000000"])
def test_rejects_non_cent_or_invalid_capital(value):
    with pytest.raises(ValidationError):
        RunInput(as_of=AS_OF, seed=0, available_capital=value,
                 portfolio=PortfolioInput(as_of=AS_OF, cash=0, positions=()))


def test_money_has_canonical_encoding():
    run = RunInput(as_of=AS_OF, seed=0, available_capital="-0",
                   portfolio=PortfolioInput(as_of=AS_OF, cash=0, positions=()))
    assert run.available_capital == Decimal(0)
    assert run.model_dump(mode="json")["available_capital"] == "0.00"


def test_duplicate_positions_rejected_after_ticker_normalization():
    position = Position(ticker=" aapl ", market_value="100", asset_type="EQUITY", sector="TECHNOLOGY")
    assert position.ticker == "AAPL"
    with pytest.raises(ValidationError, match="duplicate portfolio ticker"):
        PortfolioInput(as_of=AS_OF, cash=0, positions=(position, position))


def test_stale_portfolio_input_is_not_an_empty_portfolio():
    with pytest.raises(ValidationError, match="same as_of"):
        RunInput(as_of=AS_OF, seed=0, available_capital="10",
                 portfolio=PortfolioInput(as_of=date(2026, 11, 30), cash=0, positions=()))


@pytest.mark.parametrize("timestamp", ["2026-12-01T00:00:00Z", 1796083200, "2026-02-29"])
def test_calendar_cutoff_does_not_accept_timestamps_or_invalid_dates(timestamp):
    with pytest.raises(ValidationError):
        PortfolioInput(as_of=timestamp, cash=0, positions=())
