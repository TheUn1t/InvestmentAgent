from datetime import date, timedelta

import pytest

from src.config import load_config
from src.data.synthetic import SyntheticProvider
from src.market import classify_market
from src.models.evidence import Bar, MarketEvidence, PriceHistory, Provenance


@pytest.mark.parametrize("last,breadth,volatility,expected", [
    (110, 0.4, 0.25, ("BULLISH", "RISK_OFF", "HIGH")),
    (90, 0.6, 0.12, ("BEARISH", "RISK_ON", "LOW")),
    (102, 0.5, 0.2, ("NEUTRAL", "NEUTRAL", "NORMAL")),
])
def test_regime_axes_are_independent(last, breadth, volatility, expected):
    as_of = date(2026, 3, 12)
    market = SyntheticProvider().market(as_of, 42)
    bars = tuple(Bar(date=bar.date, close=price, volume=100)
                 for bar, price in zip(market.benchmark.bars[-64:], [100] * 63 + [last]))
    market = market.model_copy(update={"benchmark": market.benchmark.model_copy(update={"bars": bars}),
                                       "retrieval": market.retrieval.model_copy(update={"requested_from": bars[0].date}),
                                       "breadth": breadth, "annualized_volatility": volatility})
    strategy = load_config().strategy
    result = classify_market(market, as_of, strategy.market, strategy.evidence)
    assert tuple(result.model_dump(mode="json").values()) == expected
    with pytest.raises(ValueError, match="stale"):
        classify_market(market, as_of + timedelta(days=5), strategy.market, strategy.evidence)
    with pytest.raises(ValueError, match="unavailable"):
        classify_market(market, as_of - timedelta(days=1), strategy.market, strategy.evidence)
