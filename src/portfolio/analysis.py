from collections import defaultdict
from datetime import date
from decimal import ROUND_DOWN, Decimal

from src.config import Strategy
from src.data.quality import price_issue
from src.indicators import aligned_returns, interval_returns, pearson
from src.models.common import CENT, ZERO, AssetType, Risk
from src.models.evidence import Provenance, SecurityEvidence
from src.models.input import PortfolioInput
from src.models.results import PortfolioAdjustment, PortfolioSnapshot, SecurityScore


def percent(amount: Decimal, total: Decimal) -> float:
    return float(amount / total * 100) if total else 0.0


def cap_amount(total: Decimal, limit: Decimal) -> Decimal:
    return (total * limit / 100).quantize(CENT, rounding=ROUND_DOWN)


def analyze_portfolio(portfolio: PortfolioInput) -> PortfolioSnapshot:
    positions = tuple(sorted(portfolio.positions, key=lambda item: item.ticker))
    sectors: dict[str, Decimal] = defaultdict(lambda: ZERO)
    etfs = ZERO
    for position in positions:
        if position.asset_type is AssetType.ETF:
            etfs += position.market_value
        else:
            sectors[position.sector] += position.market_value
    total = portfolio.cash + sum((position.market_value for position in positions), ZERO)
    percentages = {item.ticker: percent(item.market_value, total) for item in positions}
    largest = max(percentages.values(), default=0.0)
    sector_percentages = {name: percent(value, total) for name, value in sectors.items()}
    largest_sector = max(sector_percentages.values(), default=0.0)
    position_severity = sum(largest >= threshold for threshold in (15, 30, 45))
    sector_severity = sum(largest_sector >= threshold for threshold in (25, 40, 55))
    return PortfolioSnapshot(
        total_value=total, cash=portfolio.cash, positions=positions, position_percentages=percentages,
        sector_values=sectors, sector_percentages=sector_percentages, etf_value=etfs,
        etf_percentage=percent(etfs, total), cash_percentage=percent(portfolio.cash, total),
        largest_position_percentage=largest, risk=list(Risk)[max(position_severity, sector_severity)],
    )


def inherited_violations(
    before: PortfolioSnapshot, capital: Decimal, strategy: Strategy,
) -> tuple[str, ...]:
    result = []
    rules = strategy.allocation
    groups = (
        ("Position", {item.ticker: item.market_value for item in before.positions}, rules.maximum_total_position_percent),
        ("Sector", before.sector_values, rules.maximum_total_sector_percent),
    )
    for title, values, limit in groups:
        limit_before = cap_amount(before.total_value, limit)
        limit_after = cap_amount(before.total_value + capital, limit)
        for label, value in sorted(values.items()):
            if value > limit_before:
                status = "still above limit after contribution" if value > limit_after else "diluted by contribution"
                result.append(f"{title} {label}: existing {percent(value, before.total_value):.2f}% "
                              f"exceeds {limit.normalize():f}% ({status}).")
    return tuple(result)


def portfolio_adjustments(
    before: PortfolioSnapshot, capital: Decimal, scores: tuple[SecurityScore, ...],
    evidence: dict[str, SecurityEvidence], as_of: date, strategy: Strategy,
    snapshot: Provenance | None = None,
) -> tuple[PortfolioAdjustment, ...]:
    rules = strategy.allocation
    after_total = before.total_value + capital
    position_cap = cap_amount(after_total, rules.maximum_total_position_percent)
    sector_cap = cap_amount(after_total, rules.maximum_total_sector_percent)
    contribution_cap = cap_amount(capital, rules.maximum_new_security_percent)
    holdings = {item.ticker: item.market_value for item in before.positions if item.market_value}
    histories = {}
    for ticker, item in evidence.items():
        history = item.prices
        if (history and not price_issue(item, as_of, strategy.evidence.maximum_price_age_days,
                                        snapshot or history.provenance)
                and not any(issue.critical and issue.field in ("fixture", "prices") for issue in item.issues)):
            histories[ticker] = interval_returns(history.bars)
    result = []
    for score in scores:
        ticker = score.ticker
        identity = evidence[ticker].identity
        sector = identity.sector if identity else None
        position_value = holdings.get(ticker, ZERO)
        sector_value = before.sector_values.get(sector, ZERO)
        position_room = max(ZERO, position_cap - position_value)
        sector_room = max(ZERO, sector_cap - sector_value) if sector is not None else None
        position_utilization = min(1.0, float(position_value / position_cap)) if position_cap else 1.0
        sector_utilization = 0.0
        if sector is not None:
            sector_utilization = min(1.0, float(sector_value / sector_cap)) if sector_cap else 1.0

        correlations = {}
        observations = {}
        for holding in sorted(holdings.keys() - {ticker}):
            left, right = aligned_returns(histories.get(ticker, {}), histories.get(holding, {}),
                                          rules.correlation_lookback)
            observations[holding] = len(left)
            correlations[holding] = pearson(left, right) if len(left) >= rules.correlation_min_observations else None
        measured = [value for value in correlations.values() if value is not None]
        overlap = max(0.0, max(measured)) if measured else None
        fit = ((1 - 0.5 * position_utilization) * (1 - 0.5 * sector_utilization)
               * (1 - rules.overlap_penalty * (overlap or 0)))
        risk_factor = strategy.risk_adjustments[score.risk] if score.risk else 0.0
        priority = (score.composite_score or 0) / 100 * (score.confidence / 100) * fit * risk_factor
        reasons = []
        if position_value > position_cap:
            reasons.append("Existing position remains above its limit; no additional exposure allowed.")
        elif position_room == 0:
            reasons.append("No position headroom.")
        if sector is not None and sector_value > sector_cap:
            reasons.append("Existing sector remains above its limit; no additional exposure allowed.")
        elif sector_room == 0:
            reasons.append("No sector headroom.")
        if any(value is None for value in correlations.values()):
            reasons.append("Correlation unavailable for one or more holdings; unknown pairs are not penalized.")
        result.append(PortfolioAdjustment(
            ticker=ticker, position_utilization=position_utilization, sector_utilization=sector_utilization,
            max_positive_correlation=overlap, correlation_pairs=correlations,
            correlation_observations=observations, portfolio_fit=fit,
            risk_adjustment=risk_factor, priority=priority, position_headroom=position_room,
            sector_headroom=sector_room, contribution_cap=contribution_cap, allocated=ZERO,
            reasons=tuple(reasons),
        ))
    return tuple(result)
