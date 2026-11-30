from collections import defaultdict
from decimal import Decimal

from src.config import Strategy
from src.models.common import CENT, ZERO, AssetType, Risk
from src.models.evidence import SecurityEvidence
from src.models.input import PortfolioInput, Position, RunInput
from src.models.results import InvestmentPlan, PortfolioAdjustment, PortfolioSnapshot, SecurityScore, ValidationResult
from src.portfolio.allocator import minimum_cash
from src.portfolio.analysis import analyze_portfolio, cap_amount, percent
from src.scoring import recommendation_for


def project_portfolio(
    before: PortfolioSnapshot, plan: InvestmentPlan, evidence: dict[str, SecurityEvidence],
) -> PortfolioSnapshot:
    positions = {item.ticker: item for item in before.positions}
    for purchase in plan.recommendations:
        identity = evidence[purchase.ticker].identity
        if identity is None:
            raise ValueError(f"cannot project unclassified purchase: {purchase.ticker}")
        existing = positions.get(purchase.ticker)
        positions[purchase.ticker] = Position(
            ticker=purchase.ticker, market_value=(existing.market_value if existing else ZERO) + purchase.amount,
            asset_type=identity.asset_type, sector=identity.sector,
        )
    return analyze_portfolio(PortfolioInput(
        as_of=plan.as_of, positions=tuple(positions.values()), cash=before.cash + plan.cash,
    ))


def validate_plan(
    run: RunInput, before: PortfolioSnapshot, after: PortfolioSnapshot, plan: InvestmentPlan,
    scores: tuple[SecurityScore, ...], evidence: dict[str, SecurityEvidence],
    adjustments: tuple[PortfolioAdjustment, ...], strategy: Strategy,
) -> ValidationResult:
    capital = run.available_capital
    rules = strategy.allocation
    allocated = sum((row.amount for row in plan.recommendations), ZERO)
    if (plan.as_of != run.as_of or plan.available_capital != capital or plan.portfolio_risk != before.risk
            or plan.total_allocated != allocated
            or plan.cash < 0 or allocated + plan.cash != capital):
        raise ValueError("investment plan does not reconcile with the run contribution")
    if plan.cash < minimum_cash(capital, plan.market_regime, rules):
        raise ValueError("investment plan violates the minimum cash reserve")

    ranked = {score.ticker: score for score in scores}
    tracked = {item.ticker: item for item in adjustments}
    if len(ranked) != len(scores) or len(tracked) != len(adjustments) or set(tracked) != set(ranked):
        raise ValueError("portfolio adjustments do not cover all candidates exactly once")
    held = {position.ticker: position for position in before.positions}
    holdings_total = before.total_value + capital
    max_position = cap_amount(holdings_total, rules.maximum_total_position_percent)
    max_sector = cap_amount(holdings_total, rules.maximum_total_sector_percent)
    max_new = cap_amount(capital, rules.maximum_new_security_percent)
    purchases = {}
    sector_additions: dict[str, Decimal] = defaultdict(lambda: ZERO)
    for row in plan.recommendations:
        ticker = row.ticker
        if ticker in purchases or row.amount <= 0 or row.amount != row.amount.quantize(CENT):
            raise ValueError(f"duplicate ticker or invalid purchase amount: {ticker}")
        score = ranked.get(ticker)
        identity = evidence[ticker].identity if ticker in evidence else None
        if (score is None or identity is None or score.exclusion_reasons or any(issue.critical for issue in score.issues)
                or row.confidence < rules.minimum_confidence
                or list(Risk).index(row.risk) > list(Risk).index(strategy.profile_max_risk[run.risk_profile])
                or strategy.recommendations[row.recommendation] < strategy.recommendations[rules.minimum_recommendation]
                or recommendation_for(row.score, strategy) != row.recommendation
                or row.score != score.composite_score or row.risk != score.risk or row.confidence != score.confidence
                or row.recommendation != score.recommendation or ticker in run.excluded):
            raise ValueError(f"purchase does not match eligible evidence-backed ranking: {ticker}")
        if row.percentage_of_new_capital != percent(row.amount, capital):
            raise ValueError(f"purchase percentage does not match contribution: {ticker}")
        existing = held.get(ticker)
        if existing and (existing.asset_type != identity.asset_type or existing.sector != identity.sector):
            raise ValueError(f"purchase would change the classification of an existing position: {ticker}")
        exposure = existing.market_value if existing else ZERO
        if row.amount > max_new or exposure + row.amount > max_position:
            raise ValueError(f"purchase exceeds position or contribution capacity: {ticker}")
        if identity.asset_type is AssetType.EQUITY:
            sector_additions[identity.sector] += row.amount
        purchases[ticker] = row.amount
    for sector, addition in sector_additions.items():
        if before.sector_values.get(sector, ZERO) + addition > max_sector:
            raise ValueError(f"purchases exceed sector exposure capacity: {sector}")
    if any(item.allocated != purchases.get(ticker, ZERO) for ticker, item in tracked.items()):
        raise ValueError("portfolio adjustments disagree with the validated allocation")
    if after.total_value != holdings_total or after != project_portfolio(before, plan, evidence):
        raise ValueError("post-contribution portfolio does not match the purchases and retained cash")

    return ValidationResult(checks=(
        "Exact cent reconciliation and cash reserve",
        "Unique eligible purchases with consistent contribution percentages",
        "Post-contribution position and sector limits; per-security contribution cap",
        "Portfolio adjustments and after-contribution exposure reconcile without selling",
    ))
