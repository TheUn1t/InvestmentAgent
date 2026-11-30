from datetime import date

import pytest

from src.data.providers import read_json
from src.data.synthetic import FIXTURES, HISTORY_LENGTH, SyntheticProvider
from src.models.evidence import EquityMetrics, FundMetrics, IssueKind
from src.models.input import RunInput


def test_synthetic_provider_is_repeatable_and_date_bounded():
    scenario = RunInput.model_validate(read_json(FIXTURES / "demo_input.json"))
    first = SyntheticProvider()
    second = SyntheticProvider()
    as_of = scenario.as_of
    etf = first.security("VOO", as_of, scenario.seed)
    equity = first.security("MSFT", as_of, scenario.seed)
    assert isinstance(etf.fundamentals.metrics, FundMetrics)
    assert isinstance(equity.fundamentals.metrics, EquityMetrics)
    assert len(etf.prices.bars) == HISTORY_LENGTH
    assert all(bar.date <= as_of and bar.date.weekday() < 5 for bar in etf.prices.bars)
    assert etf == second.security("VOO", as_of, scenario.seed)
    assert etf.prices != first.security("VOO", as_of, scenario.seed + 1).prices


def test_missing_security_is_distinct_from_invalid_fixture(tmp_path):
    fixture = tmp_path / "fixture.json"
    fixture.write_text(
        '{"version":"synthetic-test","market":{"price":{"initial_cents":1000,'
        '"drift_bps":0,"shock_bps":0,"volume":10000,"volume_trend":0},'
        '"breadth":0.5,"annualized_volatility":0.1},"securities":{"AAA":{"identity":null}}}',
        encoding="utf-8",
    )
    provider = SyntheticProvider(fixture)
    invalid = provider.security("AAA", date(2026, 1, 2), 0)
    missing = provider.security("BBB", date(2026, 1, 2), 0)
    assert invalid.issues[0].kind is IssueKind.INVALID
    assert missing.identity is None
    assert not missing.issues


def test_duplicate_json_keys_rejected(tmp_path):
    path = tmp_path / "input.json"
    path.write_text('{"cash":"0.00","cash":"100.00"}', encoding="utf-8")
    with pytest.raises(ValueError, match="duplicate JSON key"):
        read_json(path)
