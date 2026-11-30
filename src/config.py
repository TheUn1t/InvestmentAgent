import hashlib
import json
from decimal import Decimal
from pathlib import Path
from typing import Annotated, Self

import yaml
from pydantic import Field, model_validator

from src.models.common import BUY_TIERS, Confidence, Fraction, Model, Recommendation, Risk, RiskProfile, Text, Ticker

ROOT = Path(__file__).resolve().parent.parent
MAX_INPUT_BYTES = 1_000_000
Ratio = Annotated[Decimal, Field(ge=0, le=1, decimal_places=4)]
Percent = Annotated[Decimal, Field(ge=0, le=100, decimal_places=4)]
Days = Annotated[int, Field(strict=True, ge=1, le=3660)]
BandEndpoint = Annotated[float, Field(strict=True, ge=-1e15, le=1e15)]
Band = tuple[BandEndpoint, BandEndpoint]

TECHNICAL_FACTORS = ("return_63", "sma_gap", "relative_return_63", "volume_confirmation")
EQUITY_FACTORS = (
    "revenue_growth", "eps_growth", "operating_margin", "fcf_growth", "debt_to_equity", "valuation_relative",
)
ETF_FACTORS = (
    "expense_ratio", "daily_dollar_volume", "effective_holdings", "top_ten_weight",
    "absolute_tracking_difference", "holdings_quality",
)


class Weights(Model):
    technical: Ratio
    fundamentals: Ratio
    sentiment: Ratio
    macro: Ratio

    @model_validator(mode="after")
    def check_sum(self) -> Self:
        if sum(self.model_dump().values()) != 1:
            raise ValueError("scoring weights must sum to 1")
        return self


class AllocationRules(Model):
    minimum_recommendation: Recommendation
    minimum_confidence: Confidence
    maximum_total_position_percent: Percent
    maximum_total_sector_percent: Percent
    maximum_new_security_percent: Percent
    minimum_cash_percent: Percent
    risk_off_cash_percent: Percent
    high_volatility_cash_percent: Percent
    correlation_lookback: Days
    correlation_min_observations: Annotated[int, Field(strict=True, ge=2)]
    overlap_penalty: Fraction

    @model_validator(mode="after")
    def check_rules(self) -> Self:
        if self.minimum_recommendation not in BUY_TIERS:
            raise ValueError("minimum allocation recommendation must be a buy tier")
        if self.correlation_min_observations > self.correlation_lookback:
            raise ValueError("minimum correlation observations cannot exceed lookback")
        return self


class EvidenceRules(Model):
    maximum_price_age_days: Days
    maximum_fundamental_age_days: Days
    event_window_days: Days
    event_half_life_days: Days


class MarketRules(Model):
    trend_band: Fraction
    breadth_low: Fraction
    breadth_high: Fraction
    volatility_low: Fraction
    volatility_high: Fraction

    @model_validator(mode="after")
    def check_order(self) -> Self:
        if self.breadth_low >= self.breadth_high or self.volatility_low >= self.volatility_high:
            raise ValueError("market lower bounds must be below upper bounds")
        return self


class Bands(Model):
    technical: dict[str, Band]
    equity: dict[str, Band]
    etf: dict[str, Band]

    @model_validator(mode="after")
    def check_factors(self) -> Self:
        for name, factors in (("technical", TECHNICAL_FACTORS), ("equity", EQUITY_FACTORS), ("etf", ETF_FACTORS)):
            bands = getattr(self, name)
            if bands.keys() != set(factors):
                raise ValueError(f"{name} band keys must match the expected factors")
            if any(left == right for left, right in bands.values()):
                raise ValueError(f"{name} band endpoints must be distinct")
        return self


class Strategy(Model):
    name: Text
    version: Text
    scoring: Weights
    recommendations: dict[Recommendation, Confidence]
    allocation: AllocationRules
    risk_adjustments: dict[Risk, Fraction]
    profile_max_risk: dict[RiskProfile, Risk]
    evidence: EvidenceRules
    market: MarketRules
    bands: Bands

    @model_validator(mode="after")
    def check_levels(self) -> Self:
        if self.recommendations.keys() != set(Recommendation):
            raise ValueError("every recommendation requires a threshold")
        minima = [self.recommendations[level] for level in Recommendation]
        if minima != sorted(set(minima), reverse=True) or minima[-1] != 0:
            raise ValueError("recommendation thresholds must strictly descend to 0")
        if self.risk_adjustments.keys() != set(Risk) or self.profile_max_risk.keys() != set(RiskProfile):
            raise ValueError("risk adjustments and profile limits must cover all respective enums")
        adjustments = [self.risk_adjustments[level] for level in Risk]
        ceilings = [list(Risk).index(self.profile_max_risk[profile]) for profile in RiskProfile]
        if adjustments != sorted(adjustments, reverse=True) or ceilings != sorted(ceilings):
            raise ValueError("risk adjustments and profile limits must be monotonic")
        return self


class Universe(Model):
    version: Text
    equities: tuple[Ticker, ...]
    etfs: tuple[Ticker, ...]
    excluded: tuple[Ticker, ...]

    @model_validator(mode="after")
    def check_tickers(self) -> Self:
        tickers = self.equities + self.etfs
        if not tickers or len(set(tickers)) != len(tickers):
            raise ValueError("universe tickers must be nonempty and unique across groups")
        if len(set(self.excluded)) != len(self.excluded) or not set(self.excluded) <= set(tickers):
            raise ValueError("universe exclusions must be unique, known tickers")
        return self


class Configuration(Model):
    strategy: Strategy
    universe: Universe

    def snapshot(self) -> dict:
        result = self.model_dump(mode="json")
        for key in ("equities", "etfs", "excluded"):
            result["universe"][key].sort()
        return json.loads(json.dumps(result, sort_keys=True))

    def fingerprint(self) -> str:
        canonical = json.dumps(self.snapshot(), separators=(",", ":"))
        return hashlib.sha256(canonical.encode()).hexdigest()


class UniqueKeyLoader(yaml.SafeLoader):
    def construct_mapping(self, node, deep=False):
        self.flatten_mapping(node)
        mapping = {}
        for key_node, value_node in node.value:
            key = self.construct_object(key_node, deep=deep)
            if not isinstance(key, str) or key in mapping:
                raise ValueError(f"duplicate or non-string YAML key at line {key_node.start_mark.line + 1}")
            mapping[key] = self.construct_object(value_node, deep=deep)
        return mapping


def read_local_text(path: Path) -> str:
    with path.open("rb") as stream:
        payload = stream.read(MAX_INPUT_BYTES + 1)
    if len(payload) > MAX_INPUT_BYTES:
        raise ValueError(f"input exceeds {MAX_INPUT_BYTES} bytes: {path}")
    return payload.decode("utf-8")


def load_config(
    strategy_path: Path = ROOT / "config" / "strategy.yaml",
    universe_path: Path = ROOT / "config" / "universe.yaml",
) -> Configuration:
    data = {}
    for key, path in (("strategy", strategy_path), ("universe", universe_path)):
        try:
            payload = yaml.load(read_local_text(path), Loader=UniqueKeyLoader)
        except (yaml.YAMLError, RecursionError) as exc:
            raise ValueError(f"invalid YAML in {path}: {exc}") from exc
        if not isinstance(payload, dict) or payload.keys() != {key}:
            raise ValueError(f"{path} requires one top-level key: {key}")
        data.update(payload)
    try:
        return Configuration.model_validate(data)
    except RecursionError as exc:
        raise ValueError("configuration nesting is too deep") from exc
