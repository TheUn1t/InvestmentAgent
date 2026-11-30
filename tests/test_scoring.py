from datetime import UTC, date, datetime, time, timedelta

import pytest

from src.config import load_config
from src.data.synthetic import SyntheticProvider
from src.events import score_events
from src.market import classify_market
from src.models.common import AssetType, Recommendation, Risk, RiskProfile
from src.models.evidence import IssueKind, MarketRegime, NewsEvent, Provenance
from src.models.results import Component, Components
from src.scoring import assess_security, composite_score, macro_component, rank_scores, recommendation_for, security_risk

AS_OF = date(2026, 12, 1)


def report(event_id, source, days, impact, credibility=1, materiality=1):
    stamp = datetime.combine(AS_OF - timedelta(days=days), time.min, UTC)
    return NewsEvent(
        event_id=event_id, provenance=Provenance(source_id=source, provider_version="test",
                                                available_at=stamp.date(), provider_id="test", synthetic=True,
                                                observed_at=stamp, effective_at=stamp, retrieved_at=stamp,
                                                quality="VALID", snapshot_id="test"),
        summary="Synthetic evidence.", impact=impact, source_quality=credibility, materiality=materiality,
        relevance=1, novelty=1,
    )


def test_event_recency_materiality_and_duplicates():
    settings = load_config().strategy.evidence
    first = report("A", "source-1", 10, 0.8, materiality=0.5)
    duplicate = report("A", "source-2", 0, 0.8, credibility=0.4, materiality=0.5)
    old = report("B", "source-3", 31, 1)
    recycled = report("B", "source-4", 1, 1)
    component, contributions, issues = score_events((recycled, old, duplicate, first), AS_OF, settings)
    # One event: a 10-day half life × 0.5 materiality × 0.8 impact = 0.20.
    assert component.score == 60
    assert contributions["A"].source_ids == ("source-1", "source-2")
    assert contributions["A"].weight == 0.25
    assert "B" not in contributions
    assert not issues


def test_conflicting_events_are_flagged_and_future_events_ignored():
    settings = load_config().strategy.evidence
    first = report("A", "source-1", 1, 0.8)
    conflict = report("A", "source-2", 1, -0.9)
    future = report("B", "source-3", -1, 1)
    component, contributions, issues = score_events((first, conflict, future), AS_OF, settings)
    assert component.score == 50
    assert contributions["A"].weight == 0
    assert list(contributions) == ["A"]
    assert {issue.kind for issue in issues} == {IssueKind.CONFLICTING, IssueKind.INVALID}
    assert score_events((future,), AS_OF, settings)[0].score is None


def test_weighted_composite_and_cutoffs():
    strategy = load_config().strategy
    components = Components(**{
        name: Component(score=value, factors={})
        for name, value in zip(("technical", "fundamentals", "sentiment", "macro"), (88, 94, 91, 72))
    })
    assert composite_score(components, strategy.scoring) == 88.45
    assert recommendation_for(89.999, strategy) is Recommendation.BUY
    assert recommendation_for(90, strategy) is Recommendation.STRONG_BUY
    assert recommendation_for(0, strategy) is Recommendation.AVOID


def test_macro_beta_interaction_and_risk_are_separate():
    market = SyntheticProvider().market(AS_OF, 42)
    regime = MarketRegime(trend="BEARISH", risk_appetite="RISK_OFF", volatility="HIGH")
    indicators = {"beta": 1.5, "annualized_volatility": 0.12, "drawdown_63": -0.25}
    component = macro_component(regime, indicators, market, "asset:prices")
    assert component.score == 10  # 50 - 15 - 10 - 10 - 5
    assert component.factors["beta_interaction"].metric == -5
    assert component.factors["beta_interaction"].evidence_refs == ("asset:prices", "SYNTH_MARKET:prices")
    assert security_risk(indicators) is Risk.VERY_HIGH  # Drawdown hits all three cutoffs.
    assert security_risk({"annualized_volatility": 0.12, "drawdown_63": -0.01}) is Risk.MODERATE


def test_missing_stale_and_short_history_produce_distinct_exclusions():
    provider = SyntheticProvider()
    strategy = load_config().strategy
    market = provider.market(AS_OF, 42)
    regime = classify_market(market, AS_OF, strategy.market, strategy.evidence)
    equity = provider.security("MSFT", AS_OF, 42)
    stale_financials = equity.fundamentals.model_copy(update={"period_end": AS_OF - timedelta(days=181)})
    short_history = equity.prices.model_copy(update={"bars": equity.prices.bars[-60:]})
    incomplete = equity.model_copy(update={"prices": short_history, "fundamentals": stale_financials, "events": None})

    def assess(evidence):
        return assess_security(evidence, AssetType.EQUITY, market, regime, AS_OF, strategy, RiskProfile.MODERATE)

    healthy, incomplete = assess(equity), assess(incomplete)
    assert healthy.composite_score is not None
    assert incomplete.composite_score is None
    assert incomplete.confidence == 65  # 100 - 8 - 12 - 15
    assert {issue.kind for issue in incomplete.issues} == {
        IssueKind.MISSING, IssueKind.STALE, IssueKind.INSUFFICIENT_HISTORY,
    }
    assert all(issue.critical for issue in incomplete.issues)
    assert rank_scores([incomplete, healthy]) == (healthy, incomplete)


def test_missing_optional_financial_metric_reduces_confidence_without_inventing_value():
    provider = SyntheticProvider()
    strategy = load_config().strategy
    market = provider.market(AS_OF, 42)
    regime = classify_market(market, AS_OF, strategy.market, strategy.evidence)
    equity = provider.security("MSFT", AS_OF, 42)
    metrics = equity.fundamentals.metrics.model_copy(update={"eps_growth": None})
    financials = equity.fundamentals.model_copy(update={"metrics": metrics})
    result = assess_security(equity.model_copy(update={"fundamentals": financials}), AssetType.EQUITY,
                             market, regime, AS_OF, strategy, RiskProfile.MODERATE)
    assert result.confidence == 92
    assert result.composite_score is not None
    assert "eps_growth" not in result.components.fundamentals.factors
    assert result.issues[0].critical is False
