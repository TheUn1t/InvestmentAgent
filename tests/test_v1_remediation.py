"""Offline contract and numerical boundary tests for the audited admission gates."""
import json
import socket
from datetime import date, timedelta
from decimal import Decimal
from math import inf, nextafter

import pytest
from pydantic import ValidationError

from src.config import Configuration, load_config
from src.data.providers import RetrievalError, read_json
from src.data.quality import session_error
from src.data.synthetic import FIXTURES, SyntheticProvider
from src.main import main
from src.market import classify_market
from src.models.common import Recommendation, Risk
from src.models.evidence import Bar, EvidenceIssue, MarketEvidence, Provenance, SecurityEvidence
from src.models.input import PortfolioInput, Position, RunInput
from src.models.results import RunRecord
from src.persistence import create_record, persist_run, read_verified_run
from src.pipeline import analyze
from src.portfolio.analysis import analyze_portfolio
from src.scoring import recommendation_for, security_risk


@pytest.fixture(scope="module")
def scenario():
    return RunInput.model_validate(read_json(FIXTURES / "demo_input.json"))


class LocalResponses:
    """Independent transport stub backed only by already captured responses."""

    def __init__(self, scenario):
        fixtures = SyntheticProvider()
        self.version = "local-conformance"
        self.conditions = fixtures.market(scenario.as_of, scenario.seed)
        universe = load_config().universe
        self.responses = {symbol: fixtures.security(symbol, scenario.as_of, scenario.seed)
                          for symbol in universe.equities + universe.etfs}

    def market(self, as_of, seed):
        return self.conditions

    def security(self, ticker, as_of, seed):
        response = self.responses[ticker]
        if isinstance(response, Exception):
            raise response
        return response


@pytest.fixture
def provider(scenario):
    return LocalResponses(scenario)


def ranked(result, ticker):
    return next(item for item in result.rankings if item.ticker == ticker)


@pytest.mark.parametrize("fault", [
    "weekly", "monthly", "missing", "prefix", "short", "stale", "future", "duplicate",
    "reversed", "zero price", "negative volume", "failed parse", "snapshot",
])
def test_bad_candidate_isolated_without_funding(fault, scenario, provider):
    item = provider.responses["MSFT"].model_dump()
    prices = item["prices"]
    bars = list(prices["bars"])
    if fault in ("weekly", "monthly"):
        prices["interval"] = {"weekly": "1wk", "monthly": "1mo"}[fault]
    elif fault == "missing":
        del bars[-20]
    elif fault == "prefix":
        bars.pop(0)
    elif fault == "short":
        bars = bars[-63:]
    elif fault == "stale":
        bars = bars[:-5]
    elif fault == "future":
        bars[-1]["date"] = scenario.as_of + timedelta(days=1)
    elif fault == "duplicate":
        bars.append(bars[-1])
    elif fault == "reversed":
        bars.reverse()
    elif fault == "zero price":
        bars[-1]["close"] = 0
    elif fault == "negative volume":
        bars[-1]["volume"] = -1
    elif fault == "snapshot":
        prices["provenance"]["snapshot_id"] = "different-vintage"
    prices["bars"] = bars
    provider.responses["MSFT"] = RetrievalError("Security request timed out.") if fault == "failed parse" else item
    result = analyze(scenario, load_config(), provider)
    score = ranked(result, "MSFT")
    assert score.exclusion_reasons and score.confidence_penalties
    assert score.components.technical.score is None
    assert "MSFT" not in {row.ticker for row in result.plan.recommendations}
    assert ranked(result, "GOOGL").exclusion_reasons == ()
    assert any(row.ticker == "GOOGL" for row in result.plan.recommendations)


@pytest.mark.parametrize("status,kind", [
    ("FAILED", "INVALID"), ("PARTIAL", "INVALID"), ("STALE", "STALE"), ("UNAVAILABLE", "MISSING"),
])
def test_empty_feed_needs_positive_coverage(status, kind, scenario, provider):
    item = provider.responses["AAPL"].model_dump()
    assert item["events"] == () and item["retrievals"]["events"]["status"] == "EMPTY"
    valid = ranked(analyze(scenario, load_config(), provider), "AAPL")
    assert valid.components.sentiment.score == 50 and valid.confidence == 100
    item["retrievals"]["events"].update(status=status, complete_through=None, reason="Source coverage interrupted.")
    provider.responses["AAPL"] = item
    score = ranked(analyze(scenario, load_config(), provider), "AAPL")
    assert score.components.sentiment.score is None
    assert any(issue.critical and issue.field == "events" and issue.kind == kind for issue in score.issues)
    assert score.confidence < valid.confidence


def test_previously_empty_feed_and_duplicate_issue(scenario, provider):
    item = provider.responses["MSFT"].model_dump()
    receipt = item["retrievals"]["events"]
    yesterday = scenario.as_of - timedelta(days=1)
    receipt.update(status="EMPTY", requested_through=yesterday, complete_through=yesterday)
    item["events"] = ()
    item["issues"] = (EvidenceIssue(kind="STALE", field="events", detail="Cached result.", critical=True),)
    provider.responses["MSFT"] = item
    score = ranked(analyze(scenario, load_config(), provider), "MSFT")
    assert score.components.sentiment.score is None
    assert score.confidence == 85
    assert len(score.confidence_penalties) == 1


@pytest.mark.parametrize("stream", ["identity", "fundamentals", "events"])
def test_later_revision_unusable_at_cutoff(stream, scenario, provider):
    item = provider.responses["MSFT"].model_dump()
    if stream == "identity":
        source = item["identity_source"]
    elif stream == "fundamentals":
        source = item["fundamentals"]["provenance"]
    else:
        source = item["events"][0]["provenance"]
    source["retrieved_at"] += timedelta(days=1)
    provider.responses["MSFT"] = item
    result = analyze(scenario, load_config(), provider)
    score = ranked(result, "MSFT")
    assert any(issue.critical and issue.field == stream for issue in score.issues)
    assert all(row.ticker != "MSFT" for row in result.plan.recommendations)


def test_stale_conditions_cannot_be_refreshed_by_new_receipt(scenario, provider):
    market = provider.conditions.model_dump()
    market["provenance"]["observed_at"] -= timedelta(days=5)
    provider.conditions = MarketEvidence.model_validate(market)
    with pytest.raises(ValueError, match="stale"):
        analyze(scenario, load_config(), provider)


def test_cash_only_partial_price_responses_and_market_failure(scenario, provider):
    for ticker, response in provider.responses.items():
        item = response.model_dump()
        item["retrievals"]["prices"].update(status="PARTIAL", reason="Missing page.", complete_through=None)
        provider.responses[ticker] = item
    result = analyze(scenario, load_config(), provider)
    assert result.plan.recommendations == () and result.plan.cash == Decimal("500.00")
    assert all(item.exclusion_reasons for item in result.rankings)
    market = provider.conditions.model_dump()
    market["retrieval"].update(status="FAILED", reason="Disconnected.", complete_through=None)
    provider.conditions = MarketEvidence.model_validate(market)
    with pytest.raises(ValueError, match="FAILED"):
        analyze(scenario, load_config(), provider)


def test_full_day_closures_and_early_close_are_different():
    # Carter national mourning, Good Friday, and Thanksgiving + early-close Friday.
    for days in (("2025-01-08", "2025-01-10"), ("2026-04-02", "2026-04-06"),
                 ("2026-11-25", "2026-11-27", "2026-11-30")):
        bars = [Bar(date=day, close=10, volume=1) for day in days]
        assert session_error(bars, bars[-1].date, "XNYS_2024_2026") is None
    assert session_error([bars[0], bars[2]], bars[2].date, "XNYS_2024_2026")


def test_explicit_origin_and_observed_only_contract(scenario, provider):
    # A local test double for the observed contract; no live observations.
    def observed(payload):
        if isinstance(payload, dict):
            data = {key: observed(value) for key, value in payload.items()}
            if "snapshot_id" in data:
                data.update(synthetic=False, provider_id="test-vendor", snapshot_id="archived-release")
            if "bars" in data:
                # Restrict to a known contiguous 64-session exchange window.
                # Labor Day and Thanksgiving are the only closures within it.
                bars = [bar for bar in data["bars"] if bar["date"] not in (date(2026, 9, 7), date(2026, 11, 26))]
                data.update(calendar="XNYS_2024_2026", basis="SPLIT_ADJUSTED_CLOSE", bars=bars[-64:])
            return data
        if isinstance(payload, (list, tuple)):
            return [observed(value) for value in payload]
        return payload

    market = observed(provider.conditions.model_dump())
    market["retrieval"]["requested_from"] = market["benchmark"]["bars"][0]["date"]
    provider.conditions = MarketEvidence.model_validate(market)
    for ticker, item in provider.responses.items():
        data = observed(item.model_dump())
        data["retrievals"]["prices"]["requested_from"] = data["prices"]["bars"][0]["date"]
        financials = data["fundamentals"]
        financials["metric_sources"] = {
            key: financials["provenance"] | {"source_id": f"{ticker}:{key}:release"}
            for key, value in financials["metrics"].items() if value is not None
        }
        provider.responses[ticker] = SecurityEvidence.model_validate(data)
    config = load_config()
    result = analyze(scenario, config, provider)
    assert result.plan.synthetic is False and result.plan.recommendations
    factors = ranked(result, "MSFT").components.fundamentals.factors
    assert set(factors["valuation_relative"].evidence_refs) == {
        "MSFT:forward_pe:release", "MSFT:peer_forward_pe:release", "MSFT:historical_forward_pe:release"}
    item = provider.responses["MSFT"].model_dump()
    source = item["fundamentals"]["metric_sources"]["forward_pe"]
    source["synthetic"] = True
    provider.responses["MSFT"] = item
    mixed = ranked(analyze(scenario, config, provider), "MSFT")
    assert mixed.exclusion_reasons and mixed.components.fundamentals.score is None
    del source["synthetic"]
    with pytest.raises(ValidationError):
        Provenance.model_validate(source)
    item = provider.responses["GOOGL"].model_dump()
    item["prices"]["basis"] = "UNADJUSTED_CLOSE"
    provider.responses["GOOGL"] = item
    assert ranked(analyze(scenario, config, provider), "GOOGL").exclusion_reasons


@pytest.mark.parametrize("name,cutoffs", [
    ("annualized_volatility", (0.12, 0.22, 0.36)),
    ("drawdown_63", (0.08, 0.15, 0.25)),
    ("beta", (0.8, 1.25, 1.8)),
])
def test_risk_gate_float_neighbors(name, cutoffs):
    levels = (Risk.LOW, Risk.MODERATE, Risk.HIGH, Risk.VERY_HIGH)
    for index, cutoff in enumerate(cutoffs):
        for value, expected in ((nextafter(cutoff, -inf), levels[index]), (cutoff, levels[index + 1]),
                                (nextafter(cutoff, inf), levels[index + 1])):
            metrics = {"annualized_volatility": 0, "drawdown_63": 0,
                       name: -value if name in ("drawdown_63", "beta") else value}
            assert security_risk(metrics) == expected


@pytest.mark.parametrize("sector,thresholds", [(False, (15, 30, 45)), (True, (25, 40, 55))])
def test_portfolio_risk_cent_neighbors(sector, thresholds):
    for index, threshold in enumerate(thresholds):
        for delta in (-1, 0, 1):
            value = Decimal(threshold * 100 + delta) / 100
            # Five sector positions keep all individual weights below 15%.
            if sector:
                base = (value / 5).quantize(Decimal(".01"))
                parts = [base] * 4 + [value - 4 * base]
            else:
                parts = [value]
            positions = tuple(Position(ticker=f"T{i}", market_value=part, asset_type="EQUITY" if sector else "ETF",
                                       sector="ENERGY" if sector else None) for i, part in enumerate(parts))
            portfolio = PortfolioInput(as_of="2026-12-01", cash=100 - value, positions=positions)
            assert analyze_portfolio(portfolio).risk == list(Risk)[index + int(delta >= 0)]


def test_all_recommendation_threshold_neighbors():
    strategy = load_config().strategy
    levels = list(Recommendation)
    for i, threshold in enumerate((90, 80, 70, 55, 45, 30)):
        assert recommendation_for(nextafter(threshold, -inf), strategy) == levels[i + 1]
        assert recommendation_for(threshold, strategy) == levels[i]
        assert recommendation_for(nextafter(threshold, inf), strategy) == levels[i]


def test_market_boundaries(scenario, provider):
    market = provider.conditions
    strategy = load_config().strategy
    for axis, threshold, expected in (
        ("breadth", .40, ("RISK_OFF", "RISK_OFF", "NEUTRAL")),
        ("breadth", .60, ("NEUTRAL", "RISK_ON", "RISK_ON")),
        ("annualized_volatility", .12, ("LOW", "LOW", "NORMAL")),
        ("annualized_volatility", .25, ("NORMAL", "HIGH", "HIGH")),
    ):
        for value, label in zip((nextafter(threshold, -inf), threshold, nextafter(threshold, inf)), expected):
            result = classify_market(market.model_copy(update={axis: value}), scenario.as_of, strategy.market, strategy.evidence)
            assert (result.risk_appetite if axis == "breadth" else result.volatility) == label
    for boundary, expected in ((98, ("BEARISH", "NEUTRAL", "NEUTRAL")), (102, ("NEUTRAL", "NEUTRAL", "BULLISH"))):
        for price, label in zip((boundary - .01, boundary, boundary + .01), expected):
            bars = list(market.benchmark.bars)
            bars[-64] = bars[-64].model_copy(update={"close": 100})
            bars[-1] = bars[-1].model_copy(update={"close": price})
            trial = market.model_copy(update={"benchmark": market.benchmark.model_copy(update={"bars": tuple(bars)})})
            assert classify_market(trial, scenario.as_of, strategy.market, strategy.evidence).trend == label


def test_ticker_collisions_after_normalization(scenario):
    item = scenario.portfolio.positions[0].model_dump()
    with pytest.raises(ValidationError, match="duplicate"):
        PortfolioInput(as_of=scenario.as_of, cash=0, positions=[item, item | {"ticker": " nvda "}])
    data = load_config().snapshot()
    data["universe"]["etfs"].append(" msft ")
    with pytest.raises(ValidationError, match="unique"):
        Configuration.model_validate(data)


def test_offline_cli_and_verified_history(tmp_path, monkeypatch):
    def offline(*args, **kwargs):
        raise AssertionError("socket or DNS requested during offline CLI")

    monkeypatch.setattr(socket, "socket", offline)
    monkeypatch.setattr(socket, "getaddrinfo", offline)
    assert main(["--output-dir", str(tmp_path)]) == 0
    path, = tmp_path.glob("*.json")
    record = read_verified_run(path)
    assert record.schema_version == 2 and record.analysis.plan.synthetic
    data = json.loads(path.read_bytes())
    data["analysis"]["plan"]["cash"] = "0.00"
    path.write_text(json.dumps(data), encoding="utf-8")
    with pytest.raises(ValueError, match="reproduce"):
        read_verified_run(path)
    data["schema_version"] = 1
    with pytest.raises(ValidationError, match="schema_version"):
        RunRecord.model_validate(data)


def test_replay_from_capture_after_source_changes(tmp_path, scenario, provider):
    provider.responses["MSFT"] = RetrievalError("Incomplete retrieval.")
    analysis = analyze(scenario, load_config(), provider)
    path = persist_run(create_record(analysis), tmp_path)
    provider.responses.clear()
    assert read_verified_run(path).analysis == analysis
