from typing import Annotated, Self

from pydantic import Field, model_validator

from src.models.common import MAX_MONEY, ZERO, AssetType, CalendarDate, Model, Money, RiskProfile, Sector, Ticker


class Position(Model):
    ticker: Ticker
    market_value: Money
    asset_type: AssetType
    sector: Sector | None = None

    @model_validator(mode="after")
    def check_classification(self) -> Self:
        if (self.asset_type is AssetType.EQUITY) != (self.sector is not None):
            raise ValueError("equities require a sector; ETFs use a separate, unclassified bucket")
        return self


class PortfolioInput(Model):
    as_of: CalendarDate
    cash: Money = ZERO
    positions: tuple[Position, ...]

    @model_validator(mode="after")
    def check_positions(self) -> Self:
        tickers = [position.ticker for position in self.positions]
        if len(set(tickers)) != len(tickers):
            raise ValueError("duplicate portfolio ticker")
        if self.cash + sum(position.market_value for position in self.positions) > MAX_MONEY:
            raise ValueError("portfolio total exceeds the USD limit")
        return self


class RunInput(Model):
    as_of: CalendarDate
    seed: Annotated[int, Field(strict=True, ge=0, le=2**32 - 1)]
    available_capital: Money
    portfolio: PortfolioInput
    risk_profile: RiskProfile = RiskProfile.MODERATE
    investment_horizon_years: Annotated[int, Field(strict=True, gt=0, le=100)] = 10
    excluded: tuple[Ticker, ...] = ()

    @model_validator(mode="after")
    def check_input(self) -> Self:
        if self.portfolio.as_of != self.as_of:
            raise ValueError("portfolio snapshot must have the same as_of date as the run")
        if len(set(self.excluded)) != len(self.excluded):
            raise ValueError("duplicate excluded ticker")
        total = self.available_capital + self.portfolio.cash
        if total + sum(position.market_value for position in self.portfolio.positions) > MAX_MONEY:
            raise ValueError("post-contribution portfolio total exceeds the USD limit")
        return self
