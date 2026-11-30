from collections import defaultdict
from dataclasses import dataclass
from decimal import ROUND_CEILING, ROUND_DOWN, Decimal

from src.config import AllocationRules
from src.models.common import CENT, ZERO, Risk, Sector
from src.models.evidence import MarketRegime, RiskAppetite, SecurityEvidence, Volatility
from src.models.results import Allocation, PortfolioAdjustment, SecurityScore
from src.portfolio.analysis import percent


@dataclass(frozen=True)
class AllocationResult:
    recommendations: tuple[Allocation, ...]
    cash: Decimal
    minimum_cash: Decimal
    adjustments: tuple[PortfolioAdjustment, ...]


def minimum_cash(capital: Decimal, regime: MarketRegime, rules: AllocationRules) -> Decimal:
    rates = [rules.minimum_cash_percent]
    if regime.risk_appetite is RiskAppetite.RISK_OFF:
        rates.append(rules.risk_off_cash_percent)
    if regime.volatility is Volatility.HIGH:
        rates.append(rules.high_volatility_cash_percent)
    return (capital * max(rates) / 100).quantize(CENT, rounding=ROUND_CEILING)


def _distribute(
    budget: Decimal, active: dict[str, Decimal], individual: dict[str, Decimal],
    sectors: dict[str, Sector | None], remaining_by_sector: dict[Sector, Decimal],
) -> tuple[dict[str, Decimal], dict[str, list[str]]]:
    totals: dict[str, Decimal] = defaultdict(lambda: ZERO)
    limits: dict[str, list[str]] = defaultdict(list)
    while budget > 0 and active:
        weight = sum(active.values())
        provisional = {ticker: budget * priority / weight for ticker, priority in active.items()}
        targets = {ticker: min(proposed, individual[ticker] - totals[ticker])
                   for ticker, proposed in provisional.items()}
        by_sector: dict[Sector, Decimal] = defaultdict(lambda: ZERO)
        for ticker, target in targets.items():
            if (sector := sectors[ticker]) is not None:
                by_sector[sector] += target
        shared_limits = {sector for sector, requested in by_sector.items() if requested > remaining_by_sector[sector]}
        finished = []
        for ticker, target in targets.items():
            sector = sectors[ticker]
            if sector in shared_limits:
                target = target * remaining_by_sector[sector] / by_sector[sector]
                limits[ticker].append("Shared sector headroom limited the allocation.")
                finished.append(ticker)
            elif provisional[ticker] >= individual[ticker] - totals[ticker]:
                limits[ticker].append("A position or single-security contribution cap limited the allocation.")
                finished.append(ticker)
            targets[ticker] = target.quantize(CENT, rounding=ROUND_DOWN)
        for ticker, amount in targets.items():
            totals[ticker] += amount
            budget -= amount
            if (sector := sectors[ticker]) is not None:
                remaining_by_sector[sector] -= amount
        if not finished:
            break  # Remaining cents are rounding residual, intentionally retained as cash.
        for ticker in finished:
            del active[ticker]
    return dict(totals), dict(limits)


def allocate_capital(
    available_capital: Decimal, candidates: tuple[SecurityScore, ...],
    adjustments: tuple[PortfolioAdjustment, ...], evidence: dict[str, SecurityEvidence],
    regime: MarketRegime, rules: AllocationRules,
) -> AllocationResult:
    reserve = minimum_cash(available_capital, regime, rules)
    active = {}
    individual = {}
    sectors = {}
    sector_rooms = {}
    decisions: dict[str, list[str]] = {}
    scores = {candidate.ticker: candidate for candidate in candidates}
    for adjustment in sorted(adjustments, key=lambda item: item.ticker):
        ticker = adjustment.ticker
        score = scores[ticker]
        identity = evidence[ticker].identity
        sector = identity.sector if identity else None
        sectors[ticker] = sector
        individual[ticker] = min(adjustment.position_headroom, adjustment.contribution_cap)
        reasons = list(adjustment.reasons) + list(score.exclusion_reasons)
        decisions[ticker] = reasons
        if adjustment.sector_headroom is not None:
            sector_rooms[sector] = adjustment.sector_headroom
        if score.exclusion_reasons:
            continue
        if available_capital == reserve:
            reasons.append("No new capital is available after the required cash reserve.")
        elif individual[ticker] == 0 or adjustment.sector_headroom == 0:
            reasons.append("No purchase capacity under the configured caps.")
        elif adjustment.priority <= 0:
            reasons.append("Allocation priority is zero.")
        else:
            active[ticker] = Decimal(str(adjustment.priority))
    amounts, limits = _distribute(available_capital - reserve, active, individual, sectors, sector_rooms)

    purchases = []
    final_adjustments = []
    for adjustment in sorted(adjustments, key=lambda item: (-item.priority, item.ticker)):
        ticker = adjustment.ticker
        score = scores[ticker]
        amount = amounts.get(ticker, ZERO)
        reasons = decisions[ticker] + limits.get(ticker, [])
        if amount > 0:
            explanation = (
                f"Priority {adjustment.priority:.3f} after portfolio fit {adjustment.portfolio_fit:.3f} "
                f"and risk adjustment {adjustment.risk_adjustment:.2f}. "
                f"Existing position uses {adjustment.position_utilization:.1%} of its cap"
            )
            if sectors[ticker] is not None:
                explanation += f"; existing sector uses {adjustment.sector_utilization:.1%} of its cap"
            if adjustment.max_positive_correlation is not None:
                explanation += f"; highest positive holding correlation {adjustment.max_positive_correlation:.2f}"
            explanation += f". Direct exposure increases by ${amount:.2f}."
            if limits.get(ticker):
                explanation += " " + " ".join(limits[ticker])
            purchases.append(Allocation(
                ticker=ticker, recommendation=score.recommendation, amount=amount,
                percentage_of_new_capital=percent(amount, available_capital),
                score=score.composite_score, confidence=score.confidence, risk=score.risk,
                reason=explanation,
            ))
            reasons.append(explanation)
        elif not reasons:
            reasons.append("Provisional allocation rounded down to zero cents.")
        final_adjustments.append(adjustment.model_copy(update={"allocated": amount, "reasons": tuple(reasons)}))
    return AllocationResult(
        recommendations=tuple(purchases),
        cash=available_capital - sum((item.amount for item in purchases), ZERO),
        minimum_cash=reserve,
        adjustments=tuple(final_adjustments),
    )
