from datetime import date, timedelta
from hashlib import sha256
from pathlib import Path
from typing import Annotated

from pydantic import Field, StringConstraints, ValidationError

from src.data.providers import read_json
from src.models.common import AssetType, Fraction, Model, Text, Ticker
from src.models.evidence import (
    Bar, EquityMetrics, EvidenceIssue, Fundamentals, FundMetrics, IssueKind, MarketEvidence,
    NewsEvent, Nonnegative, PriceHistory, Provenance, SecurityEvidence, SecurityIdentity,
)

FIXTURES = Path(__file__).resolve().parent / "fixtures"
HISTORY_LENGTH = 270
BENCHMARK = "SYNTH_MARKET"
ONE_DAY = timedelta(days=1)
BasisPoints = Annotated[int, Field(strict=True, ge=-500, le=500)]
FixtureLag = Annotated[int, Field(strict=True, ge=0, le=365)]
FixtureID = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120)]


class PriceFixture(Model):
    initial_cents: Annotated[int, Field(strict=True, ge=100, le=1_000_000)]
    drift_bps: BasisPoints
    shock_bps: Annotated[int, Field(strict=True, ge=0, le=500)]
    volume: Annotated[int, Field(strict=True, ge=1, le=100_000_000)]
    volume_trend: Annotated[int, Field(strict=True, ge=-60, le=100)]


class EventFixture(Model):
    key: FixtureID
    source: FixtureID
    age_days: FixtureLag
    summary: Text
    impact: Annotated[float, Field(strict=True, ge=-1, le=1)] | None
    materiality: Fraction
    source_quality: Fraction
    relevance: Fraction = 1.0
    novelty: Fraction = 1.0


class MarketFixture(Model):
    price: PriceFixture
    breadth: Fraction
    annualized_volatility: Nonnegative


class SecurityFixture(Model):
    identity: SecurityIdentity
    price: PriceFixture | None = None
    metrics: dict | None = None
    period_age_days: FixtureLag = 45
    release_age_days: FixtureLag = 12
    events: tuple[EventFixture, ...] | None = None


class Fixture(Model):
    version: Text
    market: MarketFixture
    securities: dict[Ticker, object]


def _shock(seed: int, key: str, day: date, radius: int) -> int:
    digest = sha256(f"{seed}:{key}:{day.isoformat()}".encode()).digest()
    return int.from_bytes(digest[:8]) % (2 * radius + 1) - radius


def _sessions(as_of: date) -> list[date]:
    if as_of.year < 1901:
        raise ValueError("synthetic provider requires an as_of year of 1901 or later")
    sessions = []
    day = as_of
    while len(sessions) < HISTORY_LENGTH:
        if day.weekday() < 5:
            sessions.append(day)
        day -= ONE_DAY
    return list(reversed(sessions))


class SyntheticProvider:
    def __init__(self, path: Path = FIXTURES / "scenario.json") -> None:
        self._fixture = Fixture.model_validate(read_json(path))
        self.version = self._fixture.version

    def _source(self, source_id: str, available_at: date) -> Provenance:
        return Provenance(source_id=source_id, available_at=available_at, provider_version=self.version)

    def _history(self, ticker: str, spec: PriceFixture, as_of: date, seed: int) -> PriceHistory:
        days = _sessions(as_of)
        cents = spec.initial_cents
        bars = []
        for index, day in enumerate(days):
            common = _shock(seed, BENCHMARK, day, 55)
            specific = _shock(seed, ticker, day, spec.shock_bps) if ticker != BENCHMARK else 0
            change = spec.drift_bps + common + specific
            cents = max(1, (cents * (10_000 + change) + 5_000) // 10_000)
            volume_pct = 100 + _shock(seed, f"{ticker}:volume", day, 15)
            if index >= HISTORY_LENGTH - 20:
                volume_pct += spec.volume_trend
            bars.append(Bar(date=day, close=cents / 100, volume=spec.volume * volume_pct // 100))
        return PriceHistory(provenance=self._source(f"{ticker}:prices", days[-1]), bars=tuple(bars))

    def market(self, as_of: date, seed: int) -> MarketEvidence:
        spec = self._fixture.market
        return MarketEvidence(
            benchmark=self._history(BENCHMARK, spec.price, as_of, seed),
            breadth=spec.breadth,
            annualized_volatility=spec.annualized_volatility,
            provenance=self._source(f"{BENCHMARK}:conditions", as_of),
        )

    def security(self, ticker: str, as_of: date, seed: int) -> SecurityEvidence:
        if ticker not in self._fixture.securities:
            return SecurityEvidence(ticker=ticker)
        issues = []
        try:
            spec = SecurityFixture.model_validate(self._fixture.securities[ticker])
        except ValidationError as exc:
            detail = ", ".join(str(error["loc"]) for error in exc.errors()[:8])
            return SecurityEvidence(ticker=ticker, issues=(EvidenceIssue(
                kind=IssueKind.INVALID, field="fixture", detail=f"Invalid security fixture fields: {detail}",
                critical=True,
            ),))

        fundamentals = None
        if spec.metrics is not None:
            metrics_type = EquityMetrics if spec.identity.asset_type is AssetType.EQUITY else FundMetrics
            try:
                fundamentals = Fundamentals(
                    provenance=self._source(f"{ticker}:fundamentals", as_of - timedelta(days=spec.release_age_days)),
                    period_end=as_of - timedelta(days=spec.period_age_days),
                    metrics=metrics_type.model_validate(spec.metrics),
                )
            except ValidationError as exc:
                detail = ", ".join(str(error["loc"]) for error in exc.errors()[:8])
                issues.append(EvidenceIssue(
                    kind=IssueKind.INVALID, field="fundamentals",
                    detail=f"Invalid financial observation fields: {detail}", critical=True,
                ))

        events = None
        if spec.events is not None:
            events = tuple(sorted((
                NewsEvent(
                    event_id=f"{ticker}:{event.key}",
                    provenance=self._source(f"{ticker}:{event.source}", as_of - timedelta(days=event.age_days)),
                    **event.model_dump(exclude={"key", "source", "age_days"}),
                )
                for event in spec.events
            ), key=lambda event: (event.event_id, event.provenance.available_at, event.provenance.source_id)))
        return SecurityEvidence(
            ticker=ticker,
            identity=spec.identity,
            prices=self._history(ticker, spec.price, as_of, seed) if spec.price else None,
            fundamentals=fundamentals,
            events=events,
            issues=tuple(issues),
        )
