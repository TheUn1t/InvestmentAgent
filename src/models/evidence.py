from datetime import UTC
from enum import StrEnum
from typing import Annotated, Literal, Self

from pydantic import AwareDatetime, Field, StrictBool, model_validator

from src.models.common import AssetType, CalendarDate, Fraction, Model, Sector, Text, Ticker

Growth = Annotated[float, Field(strict=True, ge=-1_000, le=1_000)]
Multiple = Annotated[float, Field(strict=True, ge=0.0001, le=1_000_000)]
Nonnegative = Annotated[float, Field(strict=True, ge=0, le=1e15)]


class IssueKind(StrEnum):
    MISSING = "MISSING"
    INVALID = "INVALID"
    INSUFFICIENT_HISTORY = "INSUFFICIENT_HISTORY"
    STALE = "STALE"
    CONFLICTING = "CONFLICTING"


class EvidenceIssue(Model):
    kind: IssueKind
    field: Text
    detail: Text
    critical: bool


class Provenance(Model):
    provider_id: Text
    source_id: Text
    available_at: CalendarDate
    provider_version: Text | None = None
    synthetic: StrictBool
    observed_at: AwareDatetime
    effective_at: AwareDatetime
    retrieved_at: AwareDatetime
    quality: Literal["VALID", "SUSPECT", "INVALID"]
    snapshot_id: Text

    @model_validator(mode="after")
    def check_timing(self) -> Self:
        if max(self.observed_at, self.effective_at).astimezone(UTC).date() > self.available_at:
            raise ValueError("observation/effective time cannot postdate first availability")
        if (self.retrieved_at < max(self.observed_at, self.effective_at)
                or self.retrieved_at.astimezone(UTC).date() < self.available_at):
            raise ValueError("retrieval cannot precede the available observation")
        return self


class Retrieval(Model):
    provenance: Provenance
    status: Literal["SUCCESS", "EMPTY", "PARTIAL", "STALE", "FAILED", "UNAVAILABLE"]
    requested_from: CalendarDate
    requested_through: CalendarDate
    complete_through: CalendarDate | None = None
    reason: Text | None = None

    @model_validator(mode="after")
    def check_coverage(self) -> Self:
        if self.requested_from > self.requested_through:
            raise ValueError("invalid requested coverage")
        if self.complete_through is not None and not self.requested_from <= self.complete_through <= self.requested_through:
            raise ValueError("confirmed coverage is outside the request")
        if self.status in ("SUCCESS", "EMPTY"):
            if self.complete_through != self.requested_through:
                raise ValueError("successful retrieval must confirm requested coverage")
            if self.complete_through > self.provenance.observed_at.astimezone(UTC).date():
                raise ValueError("coverage cannot extend beyond feed observation")
        elif not self.reason:
            raise ValueError("incomplete retrieval requires a reason")
        return self


class Bar(Model):
    date: CalendarDate
    close: Annotated[float, Field(strict=True, ge=0.0001, le=1e18)]
    volume: Annotated[int, Field(strict=True, ge=0, le=2**63 - 1)]


class PriceHistory(Model):
    provenance: Provenance
    interval: Literal["1d", "1wk", "1mo"]
    calendar: Literal["SYNTH_WEEKDAY", "XNYS_2024_2026"]
    currency: Literal["USD"]
    basis: Literal["SYNTHETIC_CLOSE", "SPLIT_ADJUSTED_CLOSE"]
    bars: tuple[Bar, ...]

    @model_validator(mode="after")
    def check_dates(self) -> Self:
        dates = [bar.date for bar in self.bars]
        if dates != sorted(set(dates)):
            raise ValueError("price bars must be chronological and unique")
        if dates and dates[-1] > self.provenance.available_at:
            raise ValueError("a price cannot be available before its observation")
        return self


class EquityMetrics(Model):
    revenue_growth: Growth | None = None
    eps_growth: Growth | None = None
    operating_margin: Annotated[float, Field(strict=True, ge=-1_000, le=1)] | None = None
    fcf_growth: Growth | None = None
    debt_to_equity: Nonnegative | None = None
    forward_pe: Multiple | None = None
    historical_forward_pe: Multiple | None = None
    peer_forward_pe: Multiple | None = None


class FundMetrics(Model):
    expense_ratio: Fraction | None = None
    daily_dollar_volume: Nonnegative | None = None
    effective_holdings: Annotated[float, Field(strict=True, ge=1, le=1e6)] | None = None
    top_ten_weight: Fraction | None = None
    tracking_difference: Growth | None = None
    holdings_quality: Fraction | None = None


class Fundamentals(Model):
    provenance: Provenance
    period_end: CalendarDate
    metrics: EquityMetrics | FundMetrics
    metric_sources: dict[str, Provenance] = Field(default_factory=dict)

    @model_validator(mode="after")
    def check_dates(self) -> Self:
        if self.period_end > self.provenance.available_at:
            raise ValueError("fundamentals cannot be available before period end")
        return self


class NewsEvent(Model):
    event_id: Text
    provenance: Provenance
    summary: Text
    impact: Annotated[float, Field(strict=True, ge=-1, le=1)] | None
    materiality: Fraction
    source_quality: Fraction
    relevance: Fraction
    novelty: Fraction


class SecurityIdentity(Model):
    instrument_id: Text | None = None
    asset_type: AssetType
    sector: Sector | None = None

    @model_validator(mode="after")
    def check_classification(self) -> Self:
        if (self.asset_type is AssetType.EQUITY) != (self.sector is not None):
            raise ValueError("equities require a sector; ETFs use a separate bucket")
        return self


class SecurityEvidence(Model):
    ticker: Ticker
    identity: SecurityIdentity | None = None
    identity_source: Provenance | None = None
    prices: PriceHistory | None = None
    fundamentals: Fundamentals | None = None
    events: tuple[NewsEvent, ...] | None = None
    issues: tuple[EvidenceIssue, ...] = ()
    retrievals: dict[Literal["identity", "prices", "fundamentals", "events"], Retrieval] = Field(default_factory=dict)


class MarketEvidence(Model):
    benchmark: PriceHistory
    breadth: Fraction
    annualized_volatility: Nonnegative
    provenance: Provenance
    retrieval: Retrieval


class Trend(StrEnum):
    BULLISH = "BULLISH"
    NEUTRAL = "NEUTRAL"
    BEARISH = "BEARISH"


class RiskAppetite(StrEnum):
    RISK_ON = "RISK_ON"
    NEUTRAL = "NEUTRAL"
    RISK_OFF = "RISK_OFF"


class Volatility(StrEnum):
    LOW = "LOW"
    NORMAL = "NORMAL"
    HIGH = "HIGH"


class MarketRegime(Model):
    trend: Trend
    risk_appetite: RiskAppetite
    volatility: Volatility
