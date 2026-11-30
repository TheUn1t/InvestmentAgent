import json
from decimal import Decimal

import pytest
from jsonschema import Draft202012Validator, FormatChecker

from src.config import ROOT, Configuration, load_config
from src.data.providers import read_json
from src.data.synthetic import FIXTURES, SyntheticProvider
from src.models.evidence import IssueKind
from src.models.input import RunInput
from src.pipeline import analyze


@pytest.fixture
def demo():
    return RunInput.model_validate(read_json(FIXTURES / "demo_input.json"))


@pytest.fixture
def plan_validator():
    schema = json.loads((ROOT / "agent" / "output_schema.json").read_text(encoding="utf-8"))
    Draft202012Validator.check_schema(schema)
    return Draft202012Validator(schema, format_checker=FormatChecker())


def test_demo_includes_buy_and_cash_and_validates_output(demo, plan_validator):
    result = analyze(demo, load_config(), SyntheticProvider())
    plan_validator.validate(result.plan.model_dump(mode="json"))
    for example in (ROOT / "agent").rglob("sample_recommendation.json"):
        plan_validator.validate(read_json(example))
    assert result.validation.passed
    assert len(result.rankings) == 10
    assert result.plan.recommendations
    assert result.plan.cash > 0
    assert result.plan.total_allocated + result.plan.cash == Decimal("500")
    assert result.plan.cash == Decimal("125.01")
    assert {row.ticker: row.amount for row in result.plan.recommendations} == {
        "GOOGL": Decimal("175.00"), "MSFT": Decimal("130.77"), "NVDA": Decimal("69.22"),
    }
    assert result.portfolio_after.total_value == Decimal("10500")
    assert result.portfolio_after.etf_value == Decimal("4000")
    assert any("VOO" in entry for entry in result.inherited_violations)
    assert result.rankings[0].composite_score >= result.rankings[-1].composite_score
    assert result.rankings[0].ticker == "NVDA"
    assert result.rankings[0].composite_score == 87.1115


def test_identical_and_reordered_inputs_produce_identical_analysis(demo):
    config = load_config()
    baseline = analyze(demo, config, SyntheticProvider())
    assert baseline == analyze(demo, config, SyntheticProvider())
    raw_input = demo.model_dump()
    raw_input["portfolio"]["positions"] = tuple(reversed(raw_input["portfolio"]["positions"]))
    raw_config = config.snapshot()
    raw_config["universe"]["equities"].reverse()
    raw_config["universe"]["etfs"].reverse()
    raw_config["strategy"]["risk_adjustments"] = dict(reversed(
        list(raw_config["strategy"]["risk_adjustments"].items())
    ))
    reversed_result = analyze(RunInput.model_validate(raw_input), Configuration.model_validate(raw_config),
                              SyntheticProvider())
    assert reversed_result.model_dump_json() == baseline.model_dump_json()


@pytest.mark.parametrize("capital,excluded", [("0.00", []), ("500.00", ["MSFT", "GOOGL", "NVDA", "VOO"])])
def test_cash_only_and_empty_portfolio(demo, plan_validator, capital, excluded):
    payload = demo.model_dump()
    payload["available_capital"] = capital
    payload["excluded"] = excluded
    payload["portfolio"].update({"cash": "0.00", "positions": []})
    result = analyze(RunInput.model_validate(payload), load_config(), SyntheticProvider())
    assert not result.plan.recommendations
    assert result.plan.cash == Decimal(capital)
    assert result.portfolio_after.total_value == Decimal(capital)
    plan_validator.validate(result.plan.model_dump(mode="json"))


def test_missing_candidate_is_recorded_without_disrupting_valid_candidates(demo):
    config = load_config().snapshot()
    config["universe"]["equities"].append("UNKNOWN")
    provider = SyntheticProvider()
    baseline = analyze(demo, load_config(), provider)
    result = analyze(demo, Configuration.model_validate(config), provider)
    unknown = next(item for item in result.rankings if item.ticker == "UNKNOWN")
    assert unknown.exclusion_reasons
    assert all(issue.kind is IssueKind.MISSING for issue in unknown.issues)
    assert result.plan.recommendations
    assert "UNKNOWN" not in {row.ticker for row in result.plan.recommendations}
    assert tuple(item for item in result.rankings if item.ticker != "UNKNOWN") == baseline.rankings


def test_equity_and_fund_paths_are_distinct_and_fund_can_receive_capital(demo):
    payload = demo.model_dump()
    payload["portfolio"]["positions"] = [
        item for item in payload["portfolio"]["positions"] if item["ticker"] != "VOO"
    ]
    result = analyze(RunInput.model_validate(payload), load_config(), SyntheticProvider())
    scores = {item.ticker: item for item in result.rankings}
    assert "valuation_relative" in scores["MSFT"].components.fundamentals.factors
    assert "expense_ratio" in scores["VOO"].components.fundamentals.factors
    assert "valuation_relative" not in scores["VOO"].components.fundamentals.factors
    assert scores["VOO"].confidence == 100
    assert result.portfolio_before.etf_value == Decimal("0")
    assert result.portfolio_after.etf_value == next(
        row.amount for row in result.plan.recommendations if row.ticker == "VOO"
    )
