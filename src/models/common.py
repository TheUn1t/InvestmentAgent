import re
from datetime import date, datetime
from decimal import Decimal
from enum import StrEnum
from typing import Annotated

from pydantic import BaseModel, BeforeValidator, ConfigDict, Field, StringConstraints

CENT = Decimal("0.01")
ZERO = Decimal("0.00")
MAX_MONEY = Decimal("999999999999.99")
ISO_DATE = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}")


class Model(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, allow_inf_nan=False)


def validate_money(value: object) -> Decimal:
    if not isinstance(value, (Decimal, int, str)) or isinstance(value, bool):
        raise ValueError("use a decimal string or integer for USD money")
    try:
        amount = Decimal(value)
        if not amount.is_finite() or not 0 <= amount <= MAX_MONEY:
            raise ValueError("money must be finite, nonnegative and within the USD limit")
        cents = amount.quantize(CENT)
    except ArithmeticError as exc:
        raise ValueError("invalid USD amount") from exc
    if cents != amount:
        raise ValueError("USD money must be expressible in whole cents")
    return cents if amount else ZERO


def normalize_ticker(value: object) -> object:
    return value.strip().upper() if isinstance(value, str) and value.isascii() else value


def validate_date(value: object) -> date:
    if isinstance(value, date) and not isinstance(value, datetime):
        return value
    if isinstance(value, str) and ISO_DATE.fullmatch(value):
        return date.fromisoformat(value)
    raise ValueError("expected a calendar date in YYYY-MM-DD form")


CalendarDate = Annotated[date, BeforeValidator(validate_date)]
Money = Annotated[Decimal, BeforeValidator(validate_money)]
Ticker = Annotated[
    str, BeforeValidator(normalize_ticker), StringConstraints(pattern=r"^[A-Z][A-Z0-9.-]{0,14}$")
]
Text = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=1000)]
Score = Annotated[float, Field(ge=0, le=100, strict=True)]
Confidence = Annotated[int, Field(ge=0, le=100, strict=True)]
Fraction = Annotated[float, Field(ge=0, le=1, strict=True)]


class AssetType(StrEnum):
    EQUITY = "EQUITY"
    ETF = "ETF"


class Sector(StrEnum):
    COMMUNICATION_SERVICES = "COMMUNICATION_SERVICES"
    CONSUMER_DISCRETIONARY = "CONSUMER_DISCRETIONARY"
    CONSUMER_STAPLES = "CONSUMER_STAPLES"
    ENERGY = "ENERGY"
    FINANCIALS = "FINANCIALS"
    HEALTH_CARE = "HEALTH_CARE"
    INDUSTRIALS = "INDUSTRIALS"
    MATERIALS = "MATERIALS"
    REAL_ESTATE = "REAL_ESTATE"
    TECHNOLOGY = "TECHNOLOGY"
    UTILITIES = "UTILITIES"


class Risk(StrEnum):
    LOW = "LOW"
    MODERATE = "MODERATE"
    HIGH = "HIGH"
    VERY_HIGH = "VERY_HIGH"


class RiskProfile(StrEnum):
    CONSERVATIVE = "CONSERVATIVE"
    MODERATE = "MODERATE"
    MODERATE_AGGRESSIVE = "MODERATE_AGGRESSIVE"
    AGGRESSIVE = "AGGRESSIVE"


class Recommendation(StrEnum):
    STRONG_BUY = "STRONG_BUY"
    BUY = "BUY"
    WEAK_BUY = "WEAK_BUY"
    HOLD = "HOLD"
    WEAK_SELL = "WEAK_SELL"
    SELL = "SELL"
    AVOID = "AVOID"


BUY_TIERS = (Recommendation.STRONG_BUY, Recommendation.BUY, Recommendation.WEAK_BUY)
