from datetime import UTC, date
from decimal import Decimal

from src.config import EvidenceRules, MarketRules
from src.data.quality import history_issue, history_receipt_issue, source_error
from src.models.evidence import MarketEvidence, MarketRegime, RiskAppetite, Trend, Volatility


def classify_market(
    market: MarketEvidence, as_of: date, rules: MarketRules, evidence: EvidenceRules,
) -> MarketRegime:
    bars = market.benchmark.bars
    issue = history_issue(market.benchmark, as_of, evidence.maximum_price_age_days, market.provenance)
    if issue:
        raise ValueError(issue.detail)
    availability = market.provenance.available_at, market.benchmark.provenance.available_at
    if max(*availability, bars[-1].date) > as_of:
        raise ValueError("market data was unavailable at the as_of cutoff")
    observed = min(market.provenance.observed_at, market.provenance.effective_at).astimezone(UTC).date()
    if (as_of - min(observed, bars[-1].date)).days > evidence.maximum_price_age_days:
        raise ValueError("market or benchmark data is stale")
    problem = source_error(market.provenance, as_of, market.provenance)
    if problem:
        raise ValueError(problem)
    issue = history_receipt_issue(market.benchmark, market.retrieval, as_of, market.provenance)
    if issue:
        raise ValueError(issue.detail)

    # Compare price levels rather than a subtracted return for stable band boundaries.
    start, end = Decimal(str(bars[-64].close)), Decimal(str(bars[-1].close))
    band = Decimal(str(rules.trend_band))
    trend = Trend.NEUTRAL
    if end > start * (1 + band):
        trend = Trend.BULLISH
    elif end < start * (1 - band):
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
