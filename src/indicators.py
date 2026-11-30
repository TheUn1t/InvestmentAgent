from collections.abc import Sequence
from datetime import date
from decimal import Decimal
from math import sqrt
from statistics import mean, stdev

from src.models.evidence import Bar
from src.data.quality import session_error

ReturnInterval = tuple[date, date]
RETURN_WINDOWS = (1, 5, 21, 63, 126, 252)


def interval_returns(bars: Sequence[Bar]) -> dict[ReturnInterval, float]:
    return {
        (left.date, right.date): right.close / left.close - 1
        for left, right in zip(bars, bars[1:])
    }


def aligned_returns(
    left: dict[ReturnInterval, float], right: dict[ReturnInterval, float], lookback: int,
) -> tuple[list[float], list[float]]:
    common = sorted(left.keys() & right.keys())[-lookback:]
    return [left[interval] for interval in common], [right[interval] for interval in common]


def pearson(left: Sequence[float], right: Sequence[float]) -> float | None:
    x_mean, y_mean = mean(left), mean(right)
    x_offsets = [value - x_mean for value in left]
    y_offsets = [value - y_mean for value in right]
    denominator = sqrt(sum(x * x for x in x_offsets) * sum(y * y for y in y_offsets))
    if denominator == 0:
        return None
    ratio = sum(x * y for x, y in zip(x_offsets, y_offsets)) / denominator
    return min(1.0, max(-1.0, ratio))


def beta(asset: Sequence[float], benchmark: Sequence[float]) -> float | None:
    x_mean, y_mean = mean(asset), mean(benchmark)
    variance = sum((value - y_mean) ** 2 for value in benchmark)
    if variance == 0:
        return None
    covariance = sum((x - x_mean) * (y - y_mean) for x, y in zip(asset, benchmark))
    return covariance / variance


def rsi(closes: Sequence[float], period: int = 14) -> float | None:
    if len(closes) <= period:
        return None
    changes = [right - left for left, right in zip(closes, closes[1:])]
    gain = mean(max(change, 0) for change in changes[:period])
    loss = mean(max(-change, 0) for change in changes[:period])
    for change in changes[period:]:
        gain = (gain * (period - 1) + max(change, 0)) / period
        loss = (loss * (period - 1) + max(-change, 0)) / period
    if loss == 0:
        return 100.0 if gain else 50.0
    return 100 - 100 / (1 + gain / loss)


def ema(values: Sequence[float], period: int) -> list[float]:
    if len(values) < period:
        return []
    series = [mean(values[:period])]
    alpha = 2 / (period + 1)
    for value in values[period:]:
        series.append(alpha * value + (1 - alpha) * series[-1])
    return series


def macd(closes: Sequence[float]) -> tuple[float, float, float] | None:
    fast, slow = ema(closes, 12), ema(closes, 26)
    if len(slow) < 9:
        return None
    line = [a - b for a, b in zip(fast[-len(slow):], slow)]
    signal = ema(line, 9)[-1]
    return line[-1], signal, line[-1] - signal


def maximum_drawdown(closes: Sequence[float]) -> float:
    peak = closes[0]
    worst = 0.0
    for close in closes:
        peak = max(peak, close)
        # Compare decimal price levels before converting the return to float;
        # 92/100 - 1 in binary undercounts an inclusive 8% risk threshold.
        top = Decimal(str(peak))
        worst = min(worst, float((Decimal(str(close)) - top) / top))
    return worst


def calculate_indicators(bars: Sequence[Bar], benchmark: Sequence[Bar]) -> dict[str, float]:
    if not bars:
        return {}
    # Array-level math also supports consecutive calendar days for analytical
    # examples. Provider admission independently enforces its declared calendar.
    for series in (bars, benchmark):
        if series and all(session_error(series, series[-1].date, calendar)
                          for calendar in ("SYNTH_WEEKDAY", "XNYS_2024_2026", "CALENDAR_DAY")):
            raise ValueError("daily indicators require consecutive sessions")
    closes = [bar.close for bar in bars]
    result = {}
    for window in RETURN_WINDOWS:
        if len(closes) > window:
            result[f"return_{window}"] = closes[-1] / closes[-window - 1] - 1
    for window in (20, 50, 200):
        if len(closes) >= window:
            result[f"sma_{window}"] = mean(closes[-window:])
    if "sma_50" in result:
        result["sma_gap"] = closes[-1] / result["sma_50"] - 1
    if (strength := rsi(closes)) is not None:
        result["rsi_14"] = strength
    if (lines := macd(closes)) is not None:
        result["macd"], result["macd_signal"], result["macd_histogram"] = lines
    if len(bars) >= 40:
        prior = mean(bar.volume for bar in bars[-40:-20])
        if prior > 0:
            change = mean(bar.volume for bar in bars[-20:]) / prior - 1
            result["volume_trend"] = change
            if "return_63" in result:
                direction = (result["return_63"] > 0) - (result["return_63"] < 0)
                result["volume_confirmation"] = change * direction
    if len(closes) >= 64:
        returns = list(interval_returns(bars[-64:]).values())
        result["annualized_volatility"] = stdev(returns) * sqrt(252)
        result["drawdown_63"] = maximum_drawdown(closes[-64:])
    if len(closes) >= 64:
        reference = {bar.date: bar.close for bar in benchmark}
        start, end = bars[-64].date, bars[-1].date
        if start in reference and end in reference:
            result["relative_return_63"] = result["return_63"] - (reference[end] / reference[start] - 1)
    asset_returns, market_returns = aligned_returns(interval_returns(bars), interval_returns(benchmark), 63)
    if len(asset_returns) >= 20 and (sensitivity := beta(asset_returns, market_returns)) is not None:
        result["beta"] = sensitivity
    return result
