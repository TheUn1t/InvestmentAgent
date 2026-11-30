from enum import StrEnum
from typing import Annotated, Literal, Self

from pydantic import Field, model_validator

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
    source_id: Text
    available_at: CalendarDate
    provider_version: Text
    synthetic: Literal[True] = True


class Bar(Model):
    date: CalendarDate
    close: Annotated[float, Field(strict=True, ge=0.0001, le=1e18)]
    volume: Annotated[int, Field(strict=True, ge=0)]


class PriceHistory(Model):
    provenance: Provenance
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
    prices: PriceHistory | None = None
    fundamentals: Fundamentals | None = None
    events: tuple[NewsEvent, ...] | None = None
    issues: tuple[EvidenceIssue, ...] = ()


class MarketEvidence(Model):
    benchmark: PriceHistory
    breadth: Fraction
    annualized_volatility: Nonnegative
    provenance: Provenance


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
