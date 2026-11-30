from datetime import date, timedelta
from math import sqrt

import pytest

from src.indicators import aligned_returns, beta, calculate_indicators, interval_returns, macd, maximum_drawdown, pearson, rsi
from src.models.evidence import Bar


def bars(values, volumes=None):
    start = date(2026, 1, 1)
    if volumes is None:
        volumes = [100] * len(values)
    return tuple(Bar(date=start + timedelta(days=i), close=price, volume=volumes[i])
                 for i, price in enumerate(values))


def test_returns_trend_relative_strength_and_volume():
    prices = bars(list(range(100, 164)), [100] * 44 + [150] * 20)
    metrics = calculate_indicators(prices, bars([100] * 64))
    assert metrics["return_1"] == pytest.approx(1 / 162)
    assert metrics["return_63"] == pytest.approx(0.63)
    assert metrics["relative_return_63"] == pytest.approx(0.63)
    assert metrics["sma_20"] == 153.5
    assert metrics["sma_50"] == 138.5
    assert metrics["sma_gap"] == pytest.approx(163 / 138.5 - 1)
    assert metrics["volume_confirmation"] == 0.5
    assert "beta" not in metrics


def test_sample_annualized_volatility_and_drawdown():
    prices = bars([100] * 62 + [110, 99])
    # 61 zero returns and opposite 0.10 returns: sample variance = .02 / 62.
    result = calculate_indicators(prices, prices)
    assert result["annualized_volatility"] == pytest.approx(sqrt(0.02 / 62 * 252))
    assert result["drawdown_63"] == pytest.approx(-0.1)
    assert maximum_drawdown([100, 80, 120, 90, 110]) == pytest.approx(-0.25)
    assert result["beta"] == pytest.approx(1)


def test_wilder_rsi_and_sma_seeded_macd():
    closes = [100, 102, 101, 103, 102]
    # The first two changes (+2,-1) seed averages of 1 and .5.
    # Update +2 then -1 -> .75 and .625.
    assert rsi(closes, period=2) == pytest.approx(100 - 100 / (1 + 0.75 / 0.625))
    assert rsi([10] * 20) == 50
    assert rsi(list(range(1, 20))) == 100
    # Linear trend: both EMAs lag by (period - 1) / 2, hence line = 7.
    assert macd(list(range(1, 45))) == pytest.approx((7, 7, 0))
    assert macd([10] * 33) is None


def test_matched_intervals_and_correlation():
    samples = bars([100, 110, 100, 105])
    left, right = aligned_returns(interval_returns(samples), interval_returns(samples[1:]), 60)
    assert left == right == pytest.approx([100 / 110 - 1, 0.05])
    assert pearson(left, right) == pytest.approx(1)
    assert pearson([1, 2, 3], [6, 4, 2]) == pytest.approx(-1)
    assert beta([1, 2, 3], [6, 4, 2]) == pytest.approx(-0.5)
    assert pearson([1, 2], [0, 0]) is None
