"""Local, typed persistent investment memory.

The V1 engine remains the source of calculations.  This module stores the
auditable inputs and workflow outputs around it; a recommendation never
changes a portfolio until a confirmed transaction is appended.
"""

from __future__ import annotations

import hashlib
import json
import os
import tempfile
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from pathlib import Path
from threading import RLock
from typing import Annotated, Any, Literal
from uuid import uuid4

from pydantic import AwareDatetime, BeforeValidator, Field, model_validator

from src.models.common import AssetType, Model, RiskProfile, Sector, Ticker


SCHEMA_VERSION = 1
MODES = ("synthetic", "research-assisted", "actual")
DECISION_STATES = ("Proposed", "Accepted", "Rejected", "Modified",
                   "Partially executed", "Executed", "Expired")
THESIS_STATES = ("Active", "Strengthening", "Unchanged", "Weakening",
                  "Invalidated", "Under review", "Archived")
TX_TYPES = ("initial_portfolio_import", "cash_contribution", "cash_withdrawal",
            "security_purchase", "security_sale", "dividend", "fee",
            "corporate_action")
def validate_amount(value: object) -> Decimal:
    try:
        result = Decimal(value)  # type: ignore[arg-type]
    except (ArithmeticError, TypeError, ValueError) as exc:
        raise ValueError("invalid decimal amount") from exc
    if not result.is_finite() or result != result.quantize(Decimal("0.01")):
        raise ValueError("amount must be finite and expressible in whole cents")
    return result.quantize(Decimal("0.01"))


Amount = Annotated[Decimal, BeforeValidator(validate_amount)]


class MemoryModel(Model):
    schema_version: int = SCHEMA_VERSION


class InvestorProfile(MemoryModel):
    profile_id: str = Field(default_factory=lambda: f"profile-{uuid4().hex}")
    portfolio_id: str
    version: int = 1
    confirmed_at: AwareDatetime = Field(default_factory=lambda: datetime.now(UTC))
    investment_horizon_years: int | None = Field(default=None, ge=1, le=100)
    risk_tolerance: RiskProfile | None = None
    contribution_frequency: str | None = None
    typical_contribution_amount: Amount | None = None
    preferred_asset_types: tuple[AssetType, ...] = ()
    investment_constraints: tuple[str, ...] = ()
    benchmark_preferences: tuple[str, ...] = ()
    excluded_securities: tuple[Ticker, ...] = ()
    sector_preferences: tuple[Sector, ...] = ()
    liquidity_requirements: str | None = None
    other_preferences: dict[str, str] = {}


class Transaction(MemoryModel):
    transaction_id: str = Field(default_factory=lambda: f"tx-{uuid4().hex}")
    transaction_type: Literal[
        "initial_portfolio_import", "cash_contribution", "cash_withdrawal",
        "security_purchase", "security_sale", "dividend", "fee", "corporate_action"
    ]
    portfolio_id: str
    timestamp: AwareDatetime
    ticker: Ticker | None = None
    quantity: Decimal | None = Field(default=None, gt=0)
    execution_price: Amount | None = Field(default=None, ge=0)
    gross_amount: Amount
    fees: Amount = Field(default=Decimal("0.00"), ge=0)
    currency: Literal["USD"] = "USD"
    recommendation_id: str | None = None
    confirmation_status: Literal["confirmed", "pending"] = "pending"
    cash_delta: Amount | None = None
    asset_type: AssetType | None = None
    sector: Sector | None = None
    notes: str | None = None

    @model_validator(mode="after")
    def valid_shape(self) -> "Transaction":
        if self.gross_amount < 0 or self.fees < 0:
            raise ValueError("gross amount and fees must be nonnegative")
        if self.transaction_type in ("security_purchase", "security_sale"):
            if not self.ticker or self.quantity is None or self.execution_price is None:
                raise ValueError("security transactions require ticker, quantity and price")
        if self.confirmation_status == "confirmed" and self.cash_delta is None:
            raise ValueError("confirmed transactions require an explicit cash delta")
        return self


class Holding(MemoryModel):
    ticker: Ticker
    quantity: Decimal = Field(ge=0)
    cost_basis: Amount = Field(ge=0)
    asset_type: AssetType
    sector: Sector | None = None


class PortfolioLedger(MemoryModel):
    portfolio_id: str
    cash_balance: Amount
    holdings: tuple[Holding, ...] = ()
    confirmed_transaction_ids: tuple[str, ...] = ()
    as_of: AwareDatetime | None = None


class ResearchRecord(MemoryModel):
    research_id: str = Field(default_factory=lambda: f"research-{uuid4().hex}")
    securities: tuple[Ticker, ...] = ()
    category: str
    source_id: str | None = None
    source_url: str | None = None
    publication_timestamp: AwareDatetime | None = None
    retrieved_at: AwareDatetime = Field(default_factory=lambda: datetime.now(UTC))
    observed_at: AwareDatetime | None = None
    refresh_after: AwareDatetime | None = None
    verified_facts: tuple[str, ...] = ()
    interpretation: tuple[str, ...] = ()
    contradictory_evidence: tuple[str, ...] = ()
    risks: tuple[str, ...] = ()
    catalysts: tuple[str, ...] = ()
    data_quality: Literal["VALID", "SUSPECT", "INVALID", "MISSING"] = "VALID"
    confidence: int = Field(default=0, ge=0, le=100)
    classification: Literal["observed", "synthetic", "generated"] = "observed"
    thesis_ids: tuple[str, ...] = ()
    recommendation_ids: tuple[str, ...] = ()


class Thesis(MemoryModel):
    thesis_id: str
    ticker: Ticker
    version: int = Field(ge=1)
    created_at: AwareDatetime = Field(default_factory=lambda: datetime.now(UTC))
    last_reviewed_at: AwareDatetime = Field(default_factory=lambda: datetime.now(UTC))
    investment_horizon_years: int | None = None
    supporting_research_ids: tuple[str, ...] = ()
    original_rationale: str
    current_rationale: str
    bull_case: tuple[str, ...] = ()
    bear_case: tuple[str, ...] = ()
    valuation_considerations: tuple[str, ...] = ()
    risks: tuple[str, ...] = ()
    catalysts: tuple[str, ...] = ()
    invalidation_conditions: tuple[str, ...] = ()
    recommendation_ids: tuple[str, ...] = ()
    status: Literal["Active", "Strengthening", "Unchanged", "Weakening",
                    "Invalidated", "Under review", "Archived"] = "Active"


class Recommendation(MemoryModel):
    recommendation_id: str = Field(default_factory=lambda: f"rec-{uuid4().hex}")
    created_at: AwareDatetime = Field(default_factory=lambda: datetime.now(UTC))
    portfolio_id: str
    available_capital: Amount = Field(ge=0)
    portfolio_snapshot_ref: str | None = None
    profile_version: int | None = None
    research_ids: tuple[str, ...] = ()
    thesis_ids: tuple[str, ...] = ()
    market_regime: str | None = None
    security_rankings: tuple[dict[str, Any], ...] = ()
    proposed_allocations: tuple[dict[str, Any], ...] = ()
    retained_cash: Amount = Field(ge=0)
    rejected_opportunities: tuple[str, ...] = ()
    portfolio_impact: str | None = None
    limitations: tuple[str, ...] = ()
    engine_run_ref: str | None = None
    decision_status: Literal[
        "Proposed", "Accepted", "Rejected", "Modified",
        "Partially executed", "Executed", "Expired"
    ] = "Proposed"
    history: tuple[dict[str, Any], ...] = ()


class WatchlistEntry(MemoryModel):
    watchlist_id: str = Field(default_factory=lambda: f"watch-{uuid4().hex}")
    ticker: Ticker
    date_added: date = Field(default_factory=date.today)
    reason: str
    thesis_id: str | None = None
    research_ids: tuple[str, ...] = ()
    risks: tuple[str, ...] = ()
    catalysts: tuple[str, ...] = ()
    last_reviewed_at: AwareDatetime | None = None
    reconsideration_conditions: tuple[str, ...] = ()


class PerformanceSnapshot(MemoryModel):
    snapshot_id: str = Field(default_factory=lambda: f"performance-{uuid4().hex}")
    portfolio_id: str
    as_of: AwareDatetime
    confirmed_contributions: Amount = Field(ge=0)
    confirmed_withdrawals: Amount = Field(ge=0)
    cash_balance: Amount
    cost_basis: Amount = Field(ge=0)
    valuation: Amount | None = Field(default=None, ge=0)
    realized_gains: Amount = Field(default=Decimal("0.00"))
    unrealized_gains: Amount | None = None
    dividends: Amount = Field(ge=0, default=Decimal("0.00"))
    fees: Amount = Field(ge=0, default=Decimal("0.00"))
    benchmark_comparison: str | None = None
    limitations: tuple[str, ...] = ()


class ContextIndex(MemoryModel):
    portfolio_id: str
    operating_mode: Literal["synthetic", "research-assisted", "actual"]
    investor_profile_ref: str | None = None
    latest_portfolio_snapshot: str | None = None
    transaction_ledger_ref: str
    active_thesis_ids: tuple[str, ...] = ()
    recent_recommendation_ids: tuple[str, ...] = ()
    pending_decision_ids: tuple[str, ...] = ()
    watchlist_refs: tuple[str, ...] = ()
    research_index_ref: str
    last_investment_cycle: AwareDatetime | None = None
    last_portfolio_review: AwareDatetime | None = None
    last_performance_evaluation: AwareDatetime | None = None
    outstanding_data_gaps: tuple[str, ...] = ()
    research_requiring_refresh: tuple[str, ...] = ()
    current_limitations: tuple[str, ...] = ()


class MemoryStore:
    """A mode- and portfolio-scoped local store with immutable records."""

    _lock = RLock()

    def __init__(self, root: Path | str = "data", mode: str = "synthetic",
                 portfolio_id: str = "default") -> None:
        if mode not in MODES or not portfolio_id or "/" in portfolio_id or "\\" in portfolio_id:
            raise ValueError("invalid operating mode or portfolio identifier")
        self.root = Path(root).resolve() / mode / portfolio_id
        self.mode, self.portfolio_id = mode, portfolio_id
        self.memory = self.root / "memory"
        self.portfolio = self.root / "portfolio"
        self.research = self.root / "research"
        self.theses = self.root / "theses"
        self.decisions = self.root / "decisions"
        self.watchlist = self.root / "watchlist"
        self.performance = self.root / "performance"
        self.simulated = self.root / "simulated"

    @property
    def context_path(self) -> Path:
        return self.memory / "context.json"

    @property
    def research_index_path(self) -> Path:
        return self.memory / "research_index.json"

    @property
    def transactions_path(self) -> Path:
        return self.portfolio / "transactions.jsonl"

    def initialize(self) -> ContextIndex:
        for directory in (self.memory, self.portfolio / "snapshots", self.research,
                          self.theses, self.decisions, self.watchlist, self.performance,
                          self.simulated, self.root / "runs"):
            directory.mkdir(parents=True, exist_ok=True)
        if not (self.portfolio / "profile.json").exists():
            self._atomic_json(self.portfolio / "profile.json", {"profiles": []})
        if not self.transactions_path.exists():
            self.transactions_path.touch()
        try:
            index = self._read_json(self.research_index_path, {})
            if not isinstance(index, dict) or not isinstance(index.get("records", []), list):
                raise ValueError
        except ValueError:
            self.rebuild_research_index()
        return self.rebuild_context()

    def _atomic_json(self, path: Path, value: Any) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        encoded = (json.dumps(value, sort_keys=True, indent=2, default=str, allow_nan=False) + "\n").encode()
        with tempfile.NamedTemporaryFile("wb", dir=path.parent, prefix=".pending-", delete=False) as f:
            temporary = Path(f.name)
            f.write(encoded)
            f.flush()
            os.fsync(f.fileno())
        try:
            os.replace(temporary, path)
        finally:
            temporary.unlink(missing_ok=True)

    def _read_json(self, path: Path, default: Any) -> Any:
        if not path.exists():
            return default
        try:
            return json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            raise ValueError(f"corrupt memory record: {path}") from exc

    def save_profile(self, profile: InvestorProfile) -> InvestorProfile:
        if profile.portfolio_id != self.portfolio_id:
            raise ValueError("profile belongs to another portfolio")
        with self._lock:
            self.initialize()
            doc = self._read_json(self.portfolio / "profile.json", {"profiles": []})
            profiles = [InvestorProfile.model_validate(item) for item in doc.get("profiles", [])]
            profile = profile.model_copy(update={"version": len(profiles) + 1})
            profiles.append(profile)
            self._atomic_json(self.portfolio / "profile.json", {"profiles": [p.model_dump(mode="json") for p in profiles]})
        return profile

    def current_profile(self) -> InvestorProfile | None:
        doc = self._read_json(self.portfolio / "profile.json", {"profiles": []})
        return InvestorProfile.model_validate(doc["profiles"][-1]) if doc.get("profiles") else None

    def append_transaction(self, transaction: Transaction) -> None:
        if transaction.portfolio_id != self.portfolio_id:
            raise ValueError("transaction belongs to another portfolio")
        with self._lock:
            self.initialize()
            existing = self.read_transactions()
            if any(t.transaction_id == transaction.transaction_id for t in existing):
                raise ValueError("duplicate transaction ID")
            fingerprint = self._fingerprint(transaction)
            if any(self._fingerprint(t) == fingerprint for t in existing):
                raise ValueError("duplicate transaction")
            with self.transactions_path.open("a", encoding="utf-8") as stream:
                stream.write(transaction.model_dump_json() + "\n")
                stream.flush()
                os.fsync(stream.fileno())
            self.rebuild_context()

    def read_transactions(self) -> list[Transaction]:
        if not self.transactions_path.exists():
            return []
        result = []
        for line in self.transactions_path.read_text(encoding="utf-8").splitlines():
            if line.strip():
                result.append(Transaction.model_validate_json(line))
        return result

    @staticmethod
    def _fingerprint(value: Model) -> str:
        payload = value.model_dump(mode="json")
        payload.pop("transaction_id", None)
        return hashlib.sha256(json.dumps(payload, sort_keys=True).encode()).hexdigest()

    def ledger(self) -> PortfolioLedger:
        cash = Decimal("0.00")
        holdings: dict[str, Holding] = {}
        confirmed = []
        for tx in sorted(self.read_transactions(), key=lambda item: item.timestamp):
            if tx.confirmation_status != "confirmed":
                continue
            cash += tx.cash_delta or Decimal("0.00")
            confirmed.append(tx.transaction_id)
            if tx.ticker and tx.transaction_type in ("security_purchase", "security_sale"):
                old = holdings.get(tx.ticker, Holding(ticker=tx.ticker, quantity=Decimal("0"),
                    cost_basis=Decimal("0.00"), asset_type=tx.asset_type or AssetType.EQUITY, sector=tx.sector))
                if tx.transaction_type == "security_purchase":
                    holdings[tx.ticker] = old.model_copy(update={
                        "quantity": old.quantity + (tx.quantity or 0),
                        "cost_basis": old.cost_basis + tx.gross_amount + tx.fees,
                        "asset_type": tx.asset_type or old.asset_type, "sector": tx.sector or old.sector})
                else:
                    if (tx.quantity or 0) > old.quantity:
                        raise ValueError(f"sale exceeds holding: {tx.ticker}")
                    average = old.cost_basis / old.quantity if old.quantity else Decimal("0")
                    remaining = old.quantity - (tx.quantity or 0)
                    holdings[tx.ticker] = old.model_copy(update={
                        "quantity": remaining, "cost_basis": (average * remaining).quantize(Decimal("0.01"))})
        holdings = {key: value for key, value in holdings.items() if value.quantity}
        return PortfolioLedger(portfolio_id=self.portfolio_id, cash_balance=cash,
                               holdings=tuple(sorted(holdings.values(), key=lambda x: x.ticker)),
                               confirmed_transaction_ids=tuple(confirmed))

    def save_research(self, record: ResearchRecord) -> None:
        self.initialize()
        path = self.research / f"{record.research_id}.json"
        if path.exists():
            raise ValueError("research ID already exists")
        self._atomic_json(path, record.model_dump(mode="json"))
        index = self._read_json(self.research_index_path, {"schema_version": SCHEMA_VERSION, "records": []})
        index["records"] = [item for item in index["records"] if item.get("research_id") != record.research_id]
        index["records"].append({
            "research_id": record.research_id, "securities": record.securities,
            "category": record.category, "retrieved_at": record.retrieved_at,
            "publication_timestamp": record.publication_timestamp,
            "refresh_after": record.refresh_after, "data_quality": record.data_quality,
            "confidence": record.confidence, "classification": record.classification,
        })
        self._atomic_json(self.research_index_path, index)
        self.rebuild_context()

    def find_research(self, ticker: str | None = None, category: str | None = None,
                      fresh_only: bool = False) -> list[ResearchRecord]:
        index = self._read_json(self.research_index_path, {"records": []})
        now = datetime.now(UTC)
        rows = []
        for item in index.get("records", []):
            path = self.research / f"{item['research_id']}.json"
            if path.exists():
                rows.append(ResearchRecord.model_validate(self._read_json(path, {})))
        return [r for r in rows if (not ticker or ticker.upper() in r.securities)
                and (not category or r.category == category)
                and (not fresh_only or not r.refresh_after or r.refresh_after > now)]

    def rebuild_research_index(self) -> None:
        """Reconstruct the navigation index without copying research bodies."""
        records = []
        for path in sorted(self.research.glob("*.json")):
            record = ResearchRecord.model_validate(self._read_json(path, {}))
            records.append({
                "research_id": record.research_id, "securities": record.securities,
                "category": record.category, "retrieved_at": record.retrieved_at,
                "publication_timestamp": record.publication_timestamp,
                "refresh_after": record.refresh_after, "data_quality": record.data_quality,
                "confidence": record.confidence, "classification": record.classification,
            })
        self._atomic_json(self.research_index_path,
                          {"schema_version": SCHEMA_VERSION, "records": records})

    def save_thesis(self, thesis: Thesis) -> None:
        self.initialize()
        directory = self.theses / thesis.ticker
        directory.mkdir(exist_ok=True)
        path = directory / f"v{thesis.version}.json"
        if path.exists():
            raise ValueError("thesis version already exists")
        self._atomic_json(path, thesis.model_dump(mode="json"))
        self.rebuild_context()

    def save_recommendation(self, recommendation: Recommendation) -> None:
        self.initialize()
        path = self.decisions / f"{recommendation.recommendation_id}.json"
        if path.exists():
            raise ValueError("recommendation ID already exists")
        self._atomic_json(path, recommendation.model_dump(mode="json"))
        self.rebuild_context()

    def persist_analysis(self, analysis: Any, run_ref: str | None = None,
                         profile_version: int | None = None) -> Recommendation:
        """Persist an engine result without turning its proposed buys into trades."""
        plan = analysis.plan
        recommendation = Recommendation(
            portfolio_id=self.portfolio_id,
            available_capital=plan.available_capital,
            retained_cash=plan.cash,
            profile_version=profile_version,
            market_regime=plan.market_regime.model_dump_json(),
            security_rankings=tuple(item.model_dump(mode="json") for item in analysis.rankings),
            proposed_allocations=tuple(item.model_dump(mode="json") for item in plan.recommendations),
            rejected_opportunities=tuple(
                item.ticker for item in analysis.rankings if item.recommendation is None
            ),
            portfolio_impact=f"Projected total value: {analysis.portfolio_after.total_value}",
            limitations=tuple(plan.portfolio_concerns),
            engine_run_ref=run_ref,
        )
        self.save_recommendation(recommendation)
        return recommendation

    def transition_recommendation(self, recommendation_id: str, status: str,
                                  note: str | None = None) -> Recommendation:
        if status not in DECISION_STATES:
            raise ValueError("invalid decision status")
        path = self.decisions / f"{recommendation_id}.json"
        recommendation = Recommendation.model_validate(self._read_json(path, {}))
        entry = {"at": datetime.now(UTC).isoformat(), "status": status, "note": note}
        updated = recommendation.model_copy(update={
            "decision_status": status, "history": (*recommendation.history, entry)})
        self._atomic_json(path, updated.model_dump(mode="json"))
        self.rebuild_context()
        return updated

    def save_watchlist(self, entry: WatchlistEntry) -> None:
        self.initialize()
        path = self.watchlist / f"{entry.watchlist_id}.json"
        if path.exists():
            raise ValueError("watchlist ID already exists")
        self._atomic_json(path, entry.model_dump(mode="json"))
        self.rebuild_context()

    def save_performance(self, snapshot: PerformanceSnapshot) -> None:
        if snapshot.portfolio_id != self.portfolio_id:
            raise ValueError("performance snapshot belongs to another portfolio")
        self.initialize()
        path = self.performance / f"{snapshot.snapshot_id}.json"
        if path.exists():
            raise ValueError("performance snapshot ID already exists")
        self._atomic_json(path, snapshot.model_dump(mode="json"))
        self.rebuild_context()

    def calculate_performance(self, as_of: AwareDatetime,
                              prices: dict[str, Decimal] | None = None) -> PerformanceSnapshot:
        """Calculate a cost-basis/valuation snapshot from confirmed state only."""
        ledger = self.ledger()
        transactions = [tx for tx in self.read_transactions() if tx.confirmation_status == "confirmed"]
        contributions = sum((tx.gross_amount for tx in transactions
                             if tx.transaction_type == "cash_contribution"), Decimal("0.00"))
        withdrawals = sum((tx.gross_amount for tx in transactions
                           if tx.transaction_type == "cash_withdrawal"), Decimal("0.00"))
        dividends = sum((tx.gross_amount for tx in transactions if tx.transaction_type == "dividend"),
                        Decimal("0.00"))
        fees = sum((tx.fees + tx.gross_amount for tx in transactions if tx.transaction_type == "fee"),
                   Decimal("0.00"))
        cost_basis = sum((holding.cost_basis for holding in ledger.holdings), Decimal("0.00"))
        valuation = None
        unrealized = None
        limitations = []
        if prices is not None and all(item.ticker in prices for item in ledger.holdings):
            valuation = ledger.cash_balance + sum(
                (holding.quantity * prices[holding.ticker] for holding in ledger.holdings), Decimal("0.00")
            )
            unrealized = (valuation - ledger.cash_balance - cost_basis).quantize(Decimal("0.01"))
        else:
            limitations.append("Valid current prices are unavailable; portfolio valuation is omitted.")
        return PerformanceSnapshot(
            portfolio_id=self.portfolio_id, as_of=as_of,
            confirmed_contributions=contributions, confirmed_withdrawals=withdrawals,
            cash_balance=ledger.cash_balance, cost_basis=cost_basis, valuation=valuation,
            unrealized_gains=unrealized, dividends=dividends, fees=fees,
            limitations=tuple(limitations),
        )

    # Explicit names make the workflow API readable and keep callers out of
    # the physical layout.
    persist_research = save_research
    persist_thesis = save_thesis
    persist_recommendation = save_recommendation

    def rebuild_context(self) -> ContextIndex:
        self.initialize_directories()
        profile = self.current_profile()
        theses = list(self.theses.glob("*/*.json"))
        recommendations = list(self.decisions.glob("*.json"))
        active = []
        for path in theses:
            try:
                item = Thesis.model_validate(self._read_json(path, {}))
                if item.status != "Archived":
                    active.append(item.thesis_id)
            except ValueError:
                continue
        pending = []
        recent = []
        for path in sorted(recommendations, key=lambda p: p.stat().st_mtime, reverse=True):
            item = Recommendation.model_validate(self._read_json(path, {}))
            recent.append(item.recommendation_id)
            if item.decision_status in ("Proposed", "Accepted", "Modified", "Partially executed"):
                pending.append(item.recommendation_id)
        rows = self.find_research()
        stale = [r.research_id for r in rows if r.refresh_after and r.refresh_after <= datetime.now(UTC)]
        latest_cycle = max((item.created_at for item in (
            Recommendation.model_validate(self._read_json(path, {}))
            for path in recommendations)), default=None)
        context = ContextIndex(portfolio_id=self.portfolio_id, operating_mode=self.mode,
            investor_profile_ref=profile.profile_id if profile else None,
            latest_portfolio_snapshot=None, transaction_ledger_ref=str(self.transactions_path),
            active_thesis_ids=tuple(sorted(active)), recent_recommendation_ids=tuple(recent[:20]),
            pending_decision_ids=tuple(pending), research_index_ref=str(self.research_index_path),
            last_investment_cycle=latest_cycle,
            research_requiring_refresh=tuple(stale),
            current_limitations=("Current valuations require valid current prices; ledger stores cost basis only.",))
        self._atomic_json(self.context_path, context.model_dump(mode="json"))
        return context

    def initialize_directories(self) -> None:
        self.memory.mkdir(parents=True, exist_ok=True)
        self.portfolio.mkdir(parents=True, exist_ok=True)
        if not self.transactions_path.exists():
            self.transactions_path.touch()
        try:
            index = self._read_json(self.research_index_path, {})
            if not isinstance(index, dict) or not isinstance(index.get("records", []), list):
                raise ValueError
        except ValueError:
            self.rebuild_research_index()

    def load_context(self) -> ContextIndex:
        self.initialize()
        try:
            return ContextIndex.model_validate(self._read_json(self.context_path, {}))
        except (ValueError, KeyError):
            try:
                self.rebuild_research_index()
            except ValueError:
                raise
            return self.rebuild_context()

    def session_context(self) -> dict[str, Any]:
        """Small discovery payload; callers retrieve detailed records separately."""
        context = self.load_context()
        return {"context": context, "profile": self.current_profile(), "portfolio": self.ledger()}
