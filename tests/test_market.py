from datetime import date, timedelta

import pytest

from src.config import load_config
from src.market import classify_market
from src.models.evidence import Bar, MarketEvidence, PriceHistory, Provenance


@pytest.mark.parametrize("last,breadth,volatility,expected", [
    (110, 0.4, 0.25, ("BULLISH", "RISK_OFF", "HIGH")),
    (90, 0.6, 0.12, ("BEARISH", "RISK_ON", "LOW")),
    (102, 0.5, 0.2, ("NEUTRAL", "NEUTRAL", "NORMAL")),
])
def test_regime_axes_are_independent(last, breadth, volatility, expected):
    benchmark = tuple(Bar(date=date(2026, 1, 1) + timedelta(days=index), close=price, volume=100)
                      for index, price in enumerate([100] * 63 + [last]))
    as_of = benchmark[-1].date
    source = Provenance(source_id="market", available_at=as_of, provider_version="test")
    market = MarketEvidence(benchmark=PriceHistory(provenance=source, bars=benchmark),
                            provenance=source, breadth=breadth, annualized_volatility=volatility)
    strategy = load_config().strategy
    result = classify_market(market, as_of, strategy.market, strategy.evidence)
    assert tuple(result.model_dump(mode="json").values()) == expected
    with pytest.raises(ValueError, match="stale"):
        classify_market(market, as_of + timedelta(days=5), strategy.market, strategy.evidence)
    with pytest.raises(ValueError, match="unavailable"):
        classify_market(market, as_of - timedelta(days=1), strategy.market, strategy.evidence)
