from pathlib import Path

from src.models.results import RunRecord


def label(value: str | None) -> str:
    return value.replace("_", " ").title() if value else "Unavailable"


def number(value: float | None) -> str:
    return f"{value:6.2f}" if value is not None else "   n/a"


def render_report(record: RunRecord, path: Path) -> str:
    result = record.analysis
    plan = result.plan
    regime = plan.market_regime
    before, after = result.portfolio_before, result.portfolio_after
    lines = [
        f"{'SYNTHETIC' if plan.synthetic else 'OBSERVED'} BIWEEKLY INVESTMENT PLAN",
        f"As of {plan.as_of} | " + (f"Seed {result.synthetic_seed} | " if plan.synthetic else "") + f"Run {record.run_id}",
        f"Market: {label(regime.trend)} trend / {label(regime.risk_appetite)} appetite / {label(regime.volatility)} volatility",
        f"Risk profile: {label(result.input.risk_profile)} | Horizon: {result.input.investment_horizon_years} years",
        f"Portfolio: ${before.total_value:,.2f} -> ${after.total_value:,.2f} | Risk: {label(before.risk)} -> {label(after.risk)}",
        "",
        "Portfolio exposure (before -> after):",
        f"  Cash: {before.cash_percentage:.2f}% -> {after.cash_percentage:.2f}%",
        f"  ETFs: {before.etf_percentage:.2f}% -> {after.etf_percentage:.2f}%",
        f"  Largest direct position: {before.largest_position_percentage:.2f}% -> {after.largest_position_percentage:.2f}%",
    ]
    for sector in sorted(before.sector_percentages.keys() | after.sector_percentages.keys()):
        lines.append(f"  {label(sector)}: {before.sector_percentages.get(sector, 0):.2f}% -> "
                     f"{after.sector_percentages.get(sector, 0):.2f}%")
    for concern in plan.portfolio_concerns:
        lines.append(f"  - {concern}")
    lines.extend(("", "Ranked securities (raw score):",
                  "  Ticker      Score   Tech   Fund  Event  Macro   Conf  Risk / Recommendation"))
    for item in result.rankings:
        scores = item.components
        lines.append(
            f"  {item.ticker:10} {number(item.composite_score)} "
            f"{number(scores.technical.score)} {number(scores.fundamentals.score)} "
            f"{number(scores.sentiment.score)} {number(scores.macro.score)} "
            f"{item.confidence:5}%  {label(item.risk)} / {label(item.recommendation)}"
        )
    if not result.rankings:
        lines.append("  No candidates in the effective universe.")
    lines.extend(("", "New contribution:"))
    if not plan.recommendations:
        lines.append("  No purchases.")
    for purchase in plan.recommendations:
        lines.append(f"  Buy {purchase.ticker}: ${purchase.amount:,.2f} ({purchase.percentage_of_new_capital:.2f}%)")
        lines.append(f"    {purchase.reason}")
    lines.extend((
        f"  Cash: ${plan.cash:,.2f} (required reserve: ${result.minimum_cash_reserve:,.2f})",
        f"  Check: ${plan.total_allocated:,.2f} purchases + ${plan.cash:,.2f} cash = ${plan.available_capital:,.2f}",
        "", f"Thesis: {plan.primary_thesis}",
    ))
    if plan.major_risks:
        lines.append("Major risks:")
        lines.extend(f"  - {risk}" for risk in plan.major_risks)
    lines.append("What would change the recommendation:")
    lines.extend(f"  - {change}" for change in plan.what_would_change_the_recommendation)
    lines.extend(("", f"Validated run history: {path}"))
    return "\n".join(lines)
