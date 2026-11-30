from datetime import date
from decimal import Decimal

from src.config import Strategy, TECHNICAL_FACTORS, Weights
from src.events import score_events
from src.fundamentals import score_factors, score_fundamentals
from src.indicators import calculate_indicators
from src.models.common import AssetType, Recommendation, Risk, RiskProfile
from src.models.evidence import (
    EquityMetrics, EvidenceIssue, IssueKind, MarketEvidence, MarketRegime, RiskAppetite,
    SecurityEvidence, Trend, Volatility,
)
from src.models.results import Component, Components, ConfidencePenalty, Factor, SecurityScore

PENALTIES = {
    IssueKind.MISSING: 8,
    IssueKind.INVALID: 20,
    IssueKind.INSUFFICIENT_HISTORY: 12,
    IssueKind.STALE: 15,
    IssueKind.CONFLICTING: 12,
}


def composite_score(components: Components, weights: Weights) -> float | None:
    total = Decimal(0)
    for name, weight in weights.model_dump().items():
        score = getattr(components, name).score
        if score is None:
            return None
        total += Decimal(str(score)) * weight
    return float(total)


def recommendation_for(score: float, strategy: Strategy) -> Recommendation:
    return next(level for level in Recommendation if score >= strategy.recommendations[level])


def macro_component(regime: MarketRegime, indicators: dict[str, float], market: MarketEvidence,
                    price_ref: str | None) -> Component:
    trend = {Trend.BULLISH: 15, Trend.NEUTRAL: 0, Trend.BEARISH: -15}[regime.trend]
    appetite = {RiskAppetite.RISK_ON: 10, RiskAppetite.NEUTRAL: 0, RiskAppetite.RISK_OFF: -10}[regime.risk_appetite]
    volatility = {Volatility.LOW: 5, Volatility.NORMAL: 0, Volatility.HIGH: -10}[regime.volatility]
    fields = {
        "trend": (trend, (market.benchmark.provenance.source_id,)),
        "risk_appetite": (appetite, (market.provenance.source_id,)),
        "volatility": (volatility, (market.provenance.source_id,)),
    }
    if "beta" in indicators and price_ref is not None:
        sensitivity = min(1, max(0, indicators["beta"] - 1))
        fields["beta_interaction"] = (
            appetite * sensitivity, (price_ref, market.benchmark.provenance.source_id),
        )
    factors = {
        name: Factor(metric=value, score=round(50 + value, 2), evidence_refs=refs)
        for name, (value, refs) in fields.items()
    }
    return Component(score=round(50 + sum(value for value, _ in fields.values()), 2), factors=factors)


def security_risk(indicators: dict[str, float]) -> Risk | None:
    if "annualized_volatility" not in indicators or "drawdown_63" not in indicators:
        return None
    moves = [
        (indicators["annualized_volatility"], (0.12, 0.22, 0.36)),
        (-indicators["drawdown_63"], (0.08, 0.15, 0.25)),
    ]
    if "beta" in indicators:
        moves.append((abs(indicators["beta"]), (0.8, 1.25, 1.8)))
    severity = max(sum(value >= cutoff for cutoff in cutoffs) for value, cutoffs in moves)
    return list(Risk)[severity]


def assess_security(
    security: SecurityEvidence, expected_type: AssetType, market: MarketEvidence, regime: MarketRegime,
    as_of: date, strategy: Strategy, profile: RiskProfile,
) -> SecurityScore:
    issues = list(security.issues)
    empty = Component(score=None, factors={})
    technical = fundamental = sentiment = empty
    indicators = {}
    contributions = {}
    price_ref = None
    settings = strategy.evidence

    def issue(kind: IssueKind, field: str, detail: str, critical: bool = True) -> None:
        issues.append(EvidenceIssue(kind=kind, field=field, detail=detail, critical=critical))

    def missing(field: str, detail: str) -> None:
        if not any(item.kind is IssueKind.INVALID and item.field in (field, "fixture") for item in issues):
            issue(IssueKind.MISSING, field, detail)

    if security.identity is None:
        missing("identity", "Security classification is unavailable.")
    elif security.identity.asset_type is not expected_type:
        issue(IssueKind.INVALID, "identity", "Security asset type disagrees with the configured universe.")

    if (prices := security.prices) is None:
        missing("prices", "Price history is unavailable.")
    elif prices.provenance.available_at > as_of:
        issue(IssueKind.INVALID, "prices", "Price history was unavailable at the as_of cutoff.")
    elif len(prices.bars) < 64:
        issue(IssueKind.INSUFFICIENT_HISTORY, "prices", "At least 64 observations are required.")
    elif (as_of - prices.bars[-1].date).days > settings.maximum_price_age_days:
        issue(IssueKind.STALE, "prices", "Most recent price exceeds the maximum age.")
    else:
        price_ref = prices.provenance.source_id
        indicators = calculate_indicators(prices.bars, market.benchmark.bars)
        technical_values = {name: indicators.get(name) for name in TECHNICAL_FACTORS}
        refs = {name: (price_ref,) for name in TECHNICAL_FACTORS}
        refs["relative_return_63"] += (market.benchmark.provenance.source_id,)
        usable = all(value is not None for value in technical_values.values())
        if not usable:
            issue(IssueKind.INSUFFICIENT_HISTORY, "technical", "Volume baseline or matched benchmark endpoints unavailable.")
        technical = score_factors(technical_values, strategy.bands.technical, refs, usable=usable)
        if len(prices.bars) < 253:
            issue(IssueKind.INSUFFICIENT_HISTORY, "long_lookbacks",
                  "Annual return or 200-session trend may be unavailable.", False)
        if "beta" not in indicators:
            issue(IssueKind.INSUFFICIENT_HISTORY, "beta", "Too few matched returns or no benchmark variance.", False)

    if (financials := security.fundamentals) is None:
        missing("fundamentals", "Financial observations are unavailable.")
    elif financials.provenance.available_at > as_of:
        issue(IssueKind.INVALID, "fundamentals", "Financial observations were unavailable at the as_of cutoff.")
    elif (as_of - financials.period_end).days > settings.maximum_fundamental_age_days:
        issue(IssueKind.STALE, "fundamentals", "Financial observation period exceeds the maximum age.")
    elif isinstance(financials.metrics, EquityMetrics) != (expected_type is AssetType.EQUITY):
        issue(IssueKind.INVALID, "fundamentals", "Financial observations do not match the asset type.")
    else:
        fundamental, absent = score_fundamentals(
            financials.metrics, strategy.bands, financials.provenance.source_id,
        )
        for field in absent:
            issue(IssueKind.MISSING, field, "Financial factor unavailable.", fundamental.score is None)

    if security.events is None:
        missing("events", "Event coverage is unavailable; this is distinct from an empty event feed.")
    else:
        sentiment, contributions, event_issues = score_events(security.events, as_of, settings)
        issues.extend(event_issues)
    ordered_issues = tuple(sorted(issues, key=lambda item: (item.field, item.kind, item.detail)))
    penalties = [
        ConfidencePenalty(reason=f"{item.kind}: {item.field}", points=PENALTIES[item.kind])
        for item in ordered_issues
    ]
    known_quality = [event.source_quality for event in contributions.values() if event.source_quality is not None]
    if known_quality and max(known_quality) < 0.6:
        penalties.append(ConfidencePenalty(reason="Low source quality across directional event coverage", points=8))
    confidence = max(0, 100 - sum(penalty.points for penalty in penalties))

    components = Components(
        technical=technical, fundamentals=fundamental, sentiment=sentiment,
        macro=macro_component(regime, indicators, market, price_ref),
    )
    score = composite_score(components, strategy.scoring)
    risk = security_risk(indicators)
    level = recommendation_for(score, strategy) if score is not None else None
    exclusions = [f"{item.kind} {item.field}: {item.detail}" for item in ordered_issues if item.critical]
    if level is None:
        exclusions.append("Composite score unavailable.")
    elif (strategy.recommendations[level]
          < strategy.recommendations[strategy.allocation.minimum_recommendation]):
        exclusions.append(f"Recommendation tier {level} is below the configured buy threshold.")
    if confidence < strategy.allocation.minimum_confidence:
        exclusions.append(f"Confidence {confidence} is below the configured minimum.")
    if risk is None:
        exclusions.append("Security risk unavailable.")
    elif list(Risk).index(risk) > list(Risk).index(strategy.profile_max_risk[profile]):
        exclusions.append(f"Security risk {risk} exceeds the {profile} profile ceiling.")
    return SecurityScore(
        ticker=security.ticker, components=components, composite_score=score, confidence=confidence,
        confidence_penalties=tuple(penalties), risk=risk, recommendation=level, issues=ordered_issues,
        exclusion_reasons=tuple(exclusions), indicators=indicators, event_contributions=contributions,
    )


def rank_scores(scores: list[SecurityScore]) -> tuple[SecurityScore, ...]:
    return tuple(sorted(scores, key=lambda item: (
        item.composite_score is None, -(item.composite_score or 0), item.ticker,
    )))
