from datetime import date

from src.config import EvidenceRules, MarketRules
from src.models.evidence import MarketEvidence, MarketRegime, RiskAppetite, Trend, Volatility


def classify_market(
    market: MarketEvidence, as_of: date, rules: MarketRules, evidence: EvidenceRules,
) -> MarketRegime:
    bars = market.benchmark.bars
    if len(bars) < 64:
        raise ValueError("benchmark requires at least 64 observations")
    availability = market.provenance.available_at, market.benchmark.provenance.available_at
    if max(*availability, bars[-1].date) > as_of:
        raise ValueError("market data was unavailable at the as_of cutoff")
    if (as_of - min(market.provenance.available_at, bars[-1].date)).days > evidence.maximum_price_age_days:
        raise ValueError("market or benchmark data is stale")

    # Compare price levels rather than a subtracted return for stable band boundaries.
    start, end = bars[-64].close, bars[-1].close
    trend = Trend.NEUTRAL
    if end > start * (1 + rules.trend_band):
        trend = Trend.BULLISH
    elif end < start * (1 - rules.trend_band):
        trend = Trend.BEARISH

    appetite = RiskAppetite.NEUTRAL
    if market.breadth >= rules.breadth_high:
        appetite = RiskAppetite.RISK_ON
    elif market.breadth <= rules.breadth_low:
        appetite = RiskAppetite.RISK_OFF

    volatility = Volatility.NORMAL
    if market.annualized_volatility >= rules.volatility_high:
        volatility = Volatility.HIGH
    elif market.annualized_volatility <= rules.volatility_low:
        volatility = Volatility.LOW
    return MarketRegime(trend=trend, risk_appetite=appetite, volatility=volatility)
