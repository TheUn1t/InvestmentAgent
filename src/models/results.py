from typing import Annotated, Literal

from pydantic import AwareDatetime, Field, JsonValue, StrictBool

from src.models.common import CalendarDate, Confidence, Fraction, Model, Money, Recommendation, Risk, Score, Text, Ticker
from src.models.evidence import EvidenceIssue, MarketEvidence, MarketRegime, SecurityEvidence
from src.models.input import Position, RunInput


class Factor(Model):
    metric: float
    score: Score
    evidence_refs: tuple[Text, ...]


class Component(Model):
    score: Score | None
    factors: dict[str, Factor]


class Components(Model):
    technical: Component
    fundamentals: Component
    sentiment: Component
    macro: Component


class ConfidencePenalty(Model):
    reason: Text
    points: int


class EventContribution(Model):
    source_ids: tuple[Text, ...]
    representative_source_id: Text | None
    source_quality: Fraction | None
    age_days: int
    weight: Fraction
    impact: float | None


class SecurityScore(Model):
    ticker: Ticker
    components: Components
    composite_score: Score | None
    confidence: Confidence
    confidence_penalties: tuple[ConfidencePenalty, ...]
    risk: Risk | None
    recommendation: Recommendation | None
    issues: tuple[EvidenceIssue, ...]
    exclusion_reasons: tuple[Text, ...]
    indicators: dict[str, float]
    event_contributions: dict[str, EventContribution]


class PortfolioSnapshot(Model):
    total_value: Money
    cash: Money
    positions: tuple[Position, ...]
    position_percentages: dict[str, Score]
    sector_values: dict[str, Money]
    sector_percentages: dict[str, Score]
    etf_value: Money
    etf_percentage: Score
    cash_percentage: Score
    largest_position_percentage: Score
    risk: Risk


class PortfolioAdjustment(Model):
    ticker: Ticker
    position_utilization: Fraction
    sector_utilization: Fraction
    max_positive_correlation: Fraction | None
    correlation_pairs: dict[str, float | None]
    correlation_observations: dict[str, int]
    portfolio_fit: Fraction
    risk_adjustment: Fraction
    priority: Fraction
    position_headroom: Money
    sector_headroom: Money | None
    contribution_cap: Money
    allocated: Money
    reasons: tuple[Text, ...]


class Allocation(Model):
    ticker: Ticker
    action: Literal["BUY"] = "BUY"
    recommendation: Literal[Recommendation.STRONG_BUY, Recommendation.BUY, Recommendation.WEAK_BUY]
    amount: Annotated[Money, Field(gt=0)]
    percentage_of_new_capital: Score
    score: Score
    confidence: Confidence
    risk: Risk
    reason: Text


class InvestmentPlan(Model):
    as_of: CalendarDate
    synthetic: StrictBool
    available_capital: Money
    market_regime: MarketRegime
    portfolio_risk: Risk
    recommendations: tuple[Allocation, ...]
    cash: Money
    total_allocated: Money
    primary_thesis: Text
    major_risks: tuple[Text, ...]
    portfolio_concerns: tuple[Text, ...]
    what_would_change_the_recommendation: tuple[Text, ...]


class ValidationResult(Model):
    passed: Literal[True] = True
    checks: tuple[Text, ...]


class AnalysisResult(Model):
    input: RunInput
    strategy_version: Text
    universe_version: Text
    configuration_sha256: Text
    configuration: dict[str, JsonValue]
    provider_version: Text | None
    synthetic_seed: int | None
    market_evidence: MarketEvidence
    security_evidence: tuple[SecurityEvidence, ...]
    rankings: tuple[SecurityScore, ...]
    portfolio_before: PortfolioSnapshot
    portfolio_after: PortfolioSnapshot
    portfolio_adjustments: tuple[PortfolioAdjustment, ...]
    inherited_violations: tuple[Text, ...]
    minimum_cash_reserve: Money
    plan: InvestmentPlan
    validation: ValidationResult


class RunRecord(Model):
    schema_version: Literal[2]
    runtime_versions: dict[str, Text]
    run_id: Text
    executed_at: AwareDatetime
    code_version: Text | None
    analysis: AnalysisResult
