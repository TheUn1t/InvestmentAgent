from datetime import UTC, datetime, timedelta
from decimal import Decimal

import pytest

from src.config import load_config
from src.data.providers import read_json
from src.data.synthetic import FIXTURES, SyntheticProvider
from src.memory import (
    InvestorProfile,
    MemoryStore,
    Recommendation,
    ResearchRecord,
    Thesis,
    Transaction,
)
from src.models.input import RunInput
from src.pipeline import analyze


def confirmed(store, kind, amount, **kwargs):
    store.append_transaction(Transaction(
        transaction_type=kind, portfolio_id=store.portfolio_id,
        timestamp=datetime.now(UTC), gross_amount=amount, cash_delta=kwargs.pop("cash_delta", amount),
        confirmation_status="confirmed", **kwargs,
    ))


def test_empty_initialization_and_mode_isolation(tmp_path):
    synthetic = MemoryStore(tmp_path, "synthetic", "p")
    context = synthetic.initialize()
    assert context.portfolio_id == "p"
    assert synthetic.ledger().cash_balance == Decimal("0.00")
    assert not MemoryStore(tmp_path, "actual", "p").context_path.exists()


def test_profile_ledger_duplicate_and_reproducible_holdings(tmp_path):
    store = MemoryStore(tmp_path, "synthetic", "p")
    store.initialize()
    profile = store.save_profile(InvestorProfile(
        portfolio_id="p", investment_horizon_years=10, risk_tolerance="MODERATE",
        contribution_frequency="biweekly",
    ))
    assert store.current_profile().version == profile.version == 1
    confirmed(store, "cash_contribution", "500.00")
    confirmed(store, "security_purchase", "100.00", cash_delta="-100.00",
              ticker="AAPL", quantity=Decimal("1"), execution_price=Decimal("100.00"),
              asset_type="EQUITY", sector="TECHNOLOGY")
    assert store.ledger().cash_balance == Decimal("400.00")
    assert store.ledger().holdings[0].cost_basis == Decimal("100.00")
    performance = store.calculate_performance(datetime.now(UTC))
    assert performance.valuation is None
    assert performance.limitations
    tx = store.read_transactions()[1]
    with pytest.raises(ValueError, match="duplicate"):
        store.append_transaction(tx)


def test_research_thesis_and_context_rebuild(tmp_path):
    store = MemoryStore(tmp_path, "synthetic", "p")
    store.initialize()
    research = ResearchRecord(
        securities=("AAPL",), category="fundamentals", source_id="fixture",
        classification="synthetic", refresh_after=datetime.now(UTC) - timedelta(days=1),
        verified_facts=("reported synthetic fact",),
    )
    store.save_research(research)
    store.save_thesis(Thesis(
        thesis_id="aapl-thesis", ticker="AAPL", version=1,
        original_rationale="explicit rationale", current_rationale="unchanged",
    ))
    assert store.find_research("AAPL")[0].research_id == research.research_id
    assert research.research_id in store.load_context().research_requiring_refresh
    store.context_path.unlink()
    recovered = store.load_context()
    assert "aapl-thesis" in recovered.active_thesis_ids
    assert research.research_id in recovered.research_requiring_refresh


def test_recommendation_acceptance_does_not_execute(tmp_path):
    store = MemoryStore(tmp_path, "synthetic", "p")
    store.initialize()
    recommendation = Recommendation(
        portfolio_id="p", available_capital=Decimal("500.00"),
        retained_cash=Decimal("0.00"), proposed_allocations=({"ticker": "AAPL", "amount": "500.00"},),
    )
    store.save_recommendation(recommendation)
    store.transition_recommendation(recommendation.recommendation_id, "Accepted")
    assert store.ledger().cash_balance == Decimal("0.00")
    assert store.load_context().pending_decision_ids
    store.transition_recommendation(recommendation.recommendation_id, "Rejected")
    assert store.ledger().holdings == ()


def test_two_cycle_synthetic_engine_can_be_resumed(tmp_path):
    store = MemoryStore(tmp_path, "synthetic", "p")
    store.initialize()
    run = RunInput.model_validate(read_json(FIXTURES / "demo_input.json"))
    result = analyze(run, load_config(), SyntheticProvider())
    recommendation = store.persist_analysis(result, "cycle-1")
    assert store.load_context().recent_recommendation_ids == (recommendation.recommendation_id,)
    fresh_store = MemoryStore(tmp_path, "synthetic", "p")
    assert fresh_store.session_context()["portfolio"].holdings == ()
