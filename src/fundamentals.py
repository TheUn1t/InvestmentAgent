from collections.abc import Mapping
from statistics import mean

from src.config import Band, Bands, EQUITY_FACTORS, ETF_FACTORS
from src.models.evidence import EquityMetrics, FundMetrics
from src.models.results import Component, Factor


def band_score(metric: float, band: Band) -> float:
    low_score, high_score = band
    if metric <= min(band):
        return 0.0 if low_score < high_score else 100.0
    if metric >= max(band):
        return 100.0 if low_score < high_score else 0.0
    fraction = (metric - low_score) / (high_score - low_score)
    return round(100 * fraction, 2)


def score_factors(
    metrics: Mapping[str, float | None], bands: Mapping[str, Band],
    refs: Mapping[str, tuple[str, ...]], *, usable: bool,
) -> Component:
    factors = {
        name: Factor(metric=metric, score=band_score(metric, bands[name]), evidence_refs=refs[name])
        for name, metric in metrics.items() if metric is not None
    }
    return Component(
        score=round(mean(factor.score for factor in factors.values()), 2) if usable else None,
        factors=factors,
    )


def score_fundamentals(
    metrics: EquityMetrics | FundMetrics, bands: Bands, evidence_ref: str,
    sources: Mapping[str, str] | None = None,
) -> tuple[Component, tuple[str, ...]]:
    if isinstance(metrics, EquityMetrics):
        names = EQUITY_FACTORS
        scoring_bands = bands.equity
        values = {name: getattr(metrics, name) for name in names[:-1]}
        historical, peer = metrics.historical_forward_pe, metrics.peer_forward_pe
        values["valuation_relative"] = (
            metrics.forward_pe / mean((historical, peer))
            if metrics.forward_pe is not None and historical is not None and peer is not None else None
        )
        mandatory = ("valuation_relative",)
    else:
        names = ETF_FACTORS
        scoring_bands = bands.etf
        values = {
            name: (abs(metrics.tracking_difference) if metrics.tracking_difference is not None else None)
            if name == "absolute_tracking_difference" else getattr(metrics, name)
            for name in names
        }
        mandatory = ("expense_ratio", "absolute_tracking_difference")

    missing = tuple(name for name in names if values[name] is None)
    usable = len(names) - len(missing) >= 4 and all(name not in missing for name in mandatory)
    sources = sources or {}
    refs = {name: (sources.get(name, evidence_ref),) for name in names}
    if isinstance(metrics, EquityMetrics):
        refs["valuation_relative"] = tuple(dict.fromkeys(
            sources.get(key, evidence_ref) for key in ("forward_pe", "historical_forward_pe", "peer_forward_pe")))
    else:
        refs["absolute_tracking_difference"] = (sources.get("tracking_difference", evidence_ref),)
    return score_factors(values, scoring_bands, refs, usable=usable), missing
