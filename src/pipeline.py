from src.config import Configuration
from pydantic import ValidationError

from src.data.providers import EvidenceProvider, RetrievalError
from src.data.quality import retrieval_issue, source_error
from src.market import classify_market
from src.models.common import ZERO, AssetType, Risk
from src.models.evidence import EvidenceIssue, IssueKind, MarketEvidence, RiskAppetite, SecurityEvidence, Volatility
from src.models.input import RunInput
from src.models.results import AnalysisResult, InvestmentPlan
from src.portfolio.allocator import allocate_capital
from src.portfolio.analysis import analyze_portfolio, inherited_violations, portfolio_adjustments
from src.portfolio.validation import project_portfolio, validate_plan
from src.scoring import assess_security, rank_scores

ETF_DISCLOSURE = "Full ETF look-through exposure is unavailable; direct equity sectors and ETFs are reported separately."


def analyze(run: RunInput, config: Configuration, provider: EvidenceProvider) -> AnalysisResult:
    strategy = config.strategy
    universe = config.universe
    before = analyze_portfolio(run.portfolio)
    canonical_run = run.model_copy(update={
        "portfolio": run.portfolio.model_copy(update={"positions": before.positions}),
        "excluded": tuple(sorted(run.excluded)),
    })
    raw_market = provider.market(run.as_of, run.seed)
    market = MarketEvidence.model_validate(raw_market.model_dump() if isinstance(raw_market, MarketEvidence) else raw_market)
    regime = classify_market(market, run.as_of, strategy.market, strategy.evidence)

    universe_types = dict.fromkeys(universe.equities, AssetType.EQUITY) | dict.fromkeys(universe.etfs, AssetType.ETF)
    excluded = set(universe.excluded) | set(run.excluded)
    candidates = sorted(universe_types.keys() - excluded)
    holdings = {position.ticker: position for position in before.positions}
    evidence = {}
    for ticker in sorted(set(candidates) | holdings.keys()):
        try:
            response = provider.security(ticker, run.as_of, run.seed)
            item = SecurityEvidence.model_validate(response.model_dump() if isinstance(response, SecurityEvidence) else response)
            if item.ticker != ticker:
                raise RetrievalError(f"Provider returned a mismatched ticker for {ticker}.")
        except (ValueError, OSError) as exc:
            detail = "Invalid provider response" if isinstance(exc, ValidationError) else "Failed provider retrieval"
            item = SecurityEvidence(ticker=ticker, issues=(EvidenceIssue(
                kind=IssueKind.INVALID, field="provider", detail=f"{detail}: {str(exc)[:800]}", critical=True,
            ),))
        position = holdings.get(ticker)
        current_identity = (
            item.identity and item.identity_source
            and not source_error(item.identity_source, run.as_of, market.provenance)
            and not retrieval_issue("identity", item.retrievals.get("identity"), run.as_of, run.as_of, True,
                                    market.provenance)
        )
        if position and (
            (ticker in universe_types and position.asset_type != universe_types[ticker])
            or (current_identity and (position.asset_type, position.sector) != (item.identity.asset_type, item.identity.sector))
        ):
            raise ValueError(f"portfolio classification contradicts security metadata: {ticker}")
        evidence[ticker] = item.model_copy(update={
            "events": None if item.events is None else tuple(sorted(item.events, key=lambda event: event.model_dump_json())),
            "issues": tuple(sorted(item.issues, key=lambda issue: (issue.field, issue.kind, issue.detail, issue.critical))),
        })
    rankings = rank_scores([
        assess_security(evidence[ticker], universe_types[ticker], market, regime, run.as_of,
                        strategy, run.risk_profile)
        for ticker in candidates
    ])
    adjustments = portfolio_adjustments(before, run.available_capital, rankings, evidence, run.as_of, strategy,
                                        market.provenance)
    breaches = inherited_violations(before, run.available_capital, strategy)
    allocation = allocate_capital(run.available_capital, rankings, adjustments, evidence, regime, strategy.allocation)

    purchases = allocation.recommendations
    risks = []
    if regime.volatility is Volatility.HIGH or regime.risk_appetite is RiskAppetite.RISK_OFF:
        risks.append("High volatility or risk-off conditions trigger the configured defensive cash rule.")
    risky_purchases = [row.ticker for row in purchases if row.risk in (Risk.HIGH, Risk.VERY_HIGH)]
    if risky_purchases:
        risks.append("Elevated security risk: " + ", ".join(risky_purchases[:20]) + ".")
    if any(item.issues for item in rankings):
        risks.append("Evidence limitations or disagreement affect one or more ranked candidates.")
    if allocation.cash and run.available_capital:
        risks.append("Retained cash may miss gains during a market advance.")
    if run.available_capital == ZERO:
        thesis = "No new contribution to allocate."
    elif not purchases:
        thesis = "Retain the full contribution: no purchase fits the eligibility, reserve, and exposure rules."
    else:
        thesis = (
            "Deploy new capital to opportunities that clear score, confidence, and risk gates "
            "and fit the existing portfolio. Keep the reserve and unallocated residual in cash."
        )
    plan = InvestmentPlan(
        as_of=run.as_of, synthetic=market.provenance.synthetic, available_capital=run.available_capital, market_regime=regime,
        portfolio_risk=before.risk, recommendations=purchases, cash=allocation.cash,
        total_allocated=sum((row.amount for row in purchases), ZERO),
        primary_thesis=thesis, major_risks=tuple(risks), portfolio_concerns=(ETF_DISCLOSURE, *breaches),
        what_would_change_the_recommendation=(
            "A change in financial, technical, or event evidence moves candidates across the eligibility gates.",
            "Changes in risk appetite or volatility alter the required cash reserve.",
            "Portfolio or contribution changes create or remove capacity under the exposure limits.",
        ),
    )
    after = project_portfolio(before, plan, evidence)
    validation = validate_plan(run, before, after, plan, rankings, evidence, allocation.adjustments, strategy)
    return AnalysisResult(
        input=canonical_run, strategy_version=strategy.version, universe_version=universe.version,
        configuration_sha256=config.fingerprint(), configuration=config.snapshot(), provider_version=provider.version,
        synthetic_seed=run.seed if market.provenance.synthetic else None,
        market_evidence=market, security_evidence=tuple(evidence.values()), rankings=rankings,
        portfolio_before=before, portfolio_after=after, portfolio_adjustments=allocation.adjustments,
        inherited_violations=breaches, minimum_cash_reserve=allocation.minimum_cash,
        plan=plan, validation=validation,
    )
