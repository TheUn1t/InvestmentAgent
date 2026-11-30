import pytest
from pydantic import ValidationError

from src.config import Configuration, ROOT, load_config


def test_default_config_round_trip_and_fingerprint():
    config = load_config()
    snapshot = config.snapshot()
    snapshot["universe"]["equities"].reverse()
    assert Configuration.model_validate(snapshot).fingerprint() == config.fingerprint()


@pytest.mark.parametrize("field,value", [
    ("scoring.technical", "0.24"),
    ("recommendations.BUY", 90),
    ("allocation.maximum_new_security_percent", "101"),
    ("allocation.minimum_recommendation", "SELL"),
    ("allocation.correlation_min_observations", 61),
    ("risk_adjustments.HIGH", 1),
    ("market.breadth_low", 0.9),
    ("bands.etf.expense_ratio", [0.1, 0.1]),
])
def test_invalid_configuration(field, value):
    payload = load_config().snapshot()
    section, key = field.rsplit(".", 1)
    target = payload["strategy"]
    for name in section.split("."):
        target = target[name]
    target[key] = value
    with pytest.raises(ValidationError):
        Configuration.model_validate(payload)


def test_duplicate_yaml_keys_rejected(tmp_path):
    duplicate = tmp_path / "strategy.yaml"
    duplicate.write_text("strategy:\n  name: first\n  name: second\n", encoding="utf-8")
    with pytest.raises(ValueError, match="duplicate"):
        load_config(duplicate, ROOT / "config" / "universe.yaml")
