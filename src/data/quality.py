"""Point-in-time admission checks shared by scoring, regime and overlap."""
from datetime import UTC, date, timedelta

from src.models.evidence import EvidenceIssue, IssueKind, PriceHistory, Provenance, Retrieval, SecurityEvidence

# Full-day XNYS closures; early closes are sessions. Bounded deliberately:
# do not extrapolate an exchange schedule or depend on a network calendar.
XNYS_CLOSED = frozenset(date.fromisoformat(value) for value in """
2024-01-01 2024-01-15 2024-02-19 2024-03-29 2024-05-27 2024-06-19 2024-07-04 2024-09-02 2024-11-28 2024-12-25
2025-01-01 2025-01-09 2025-01-20 2025-02-17 2025-04-18 2025-05-26 2025-06-19 2025-07-04 2025-09-01 2025-11-27 2025-12-25
2026-01-01 2026-01-19 2026-02-16 2026-04-03 2026-05-25 2026-06-19 2026-07-03 2026-09-07 2026-11-26 2026-12-25
""".split())


def session_error(bars, cutoff: date, calendar: str) -> str | None:
    if calendar == "XNYS_2024_2026" and not (2024 <= bars[0].date.year <= cutoff.year <= 2026):
        return "Date outside supported exchange session calendar."
    day = cutoff
    for bar in reversed(bars):
        if calendar != "CALENDAR_DAY":
            while day.weekday() >= 5 or (calendar == "XNYS_2024_2026" and day in XNYS_CLOSED):
                if day == date.min:
                    break
                day -= timedelta(days=1)
        if bar.date != day:
            return f"Missing or unexpected daily session: expected {day}, received {bar.date}."
        if day != date.min:
            day -= timedelta(days=1)
    return None


def source_error(source: Provenance, cutoff: date, snapshot: Provenance) -> str | None:
    if (source.synthetic, source.snapshot_id) != (snapshot.synthetic, snapshot.snapshot_id):
        return "Mixed origin or mismatched snapshot."
    if source.available_at > cutoff or source.retrieved_at.astimezone(UTC).date() > cutoff:
        return "Source unavailable at the cutoff."
    if source.quality != "VALID":
        return "Source failed its quality check."
    return None


def price_issue(item: SecurityEvidence, cutoff: date, max_age: int, snapshot: Provenance) -> EvidenceIssue | None:
    prices = item.prices
    if prices is None:
        return EvidenceIssue(kind=IssueKind.MISSING, field="prices", detail="Missing daily history.", critical=True)
    return history_issue(prices, cutoff, max_age, snapshot) or history_receipt_issue(
        prices, item.retrievals.get("prices"), cutoff, snapshot)


def history_receipt_issue(history: PriceHistory, receipt: Retrieval | None, cutoff: date,
                          snapshot: Provenance) -> EvidenceIssue | None:
    first = history.bars[0].date
    problem = retrieval_issue("prices", receipt, cutoff, first, True, snapshot)
    if problem:
        return problem
    day = receipt.requested_from
    while day < first:
        if day.weekday() < 5 and (history.calendar != "XNYS_2024_2026" or day not in XNYS_CLOSED):
            return EvidenceIssue(kind=IssueKind.INVALID, field="prices", critical=True,
                                 detail=f"Requested daily history is missing initial session {day}.")
        day += timedelta(days=1)
    return None


def retrieval_issue(field: str, receipt: Retrieval | None, cutoff: date, start: date,
                    populated: bool, snapshot: Provenance) -> EvidenceIssue | None:
    kind = IssueKind.INVALID
    if receipt is None:
        detail = "No retrieval receipt."
        kind = IssueKind.MISSING
    elif problem := source_error(receipt.provenance, cutoff, snapshot):
        detail = problem
    elif receipt.status not in ("SUCCESS", "EMPTY"):
        detail = f"{receipt.status}: {receipt.reason}"[:1000]
        kind = {"STALE": IssueKind.STALE, "UNAVAILABLE": IssueKind.MISSING}.get(receipt.status, kind)
    elif receipt.requested_through != cutoff or receipt.requested_from > start:
        detail = "Receipt does not cover the required interval through cutoff."
        kind = IssueKind.STALE
    elif receipt.status != ("SUCCESS" if populated else "EMPTY"):
        detail = "Retrieval status contradicts the observations."
    else:
        return None
    return EvidenceIssue(field=field, kind=kind, detail=detail, critical=True)


def history_issue(history: PriceHistory, cutoff: date, max_age: int, snapshot: Provenance) -> EvidenceIssue | None:
    bars = history.bars
    kind = IssueKind.INVALID
    detail = source_error(history.provenance, cutoff, snapshot)
    if detail:
        return EvidenceIssue(kind=kind, field="prices", detail=detail, critical=True)
    if history.interval != "1d":
        detail = "Daily observation interval required."
    elif len(bars) < 64:
        kind, detail = IssueKind.INSUFFICIENT_HISTORY, "At least 64 daily observations required."
    elif (cutoff - bars[-1].date).days > max_age:
        kind, detail = IssueKind.STALE, "Most recent daily price is stale."
    elif bars[-1].date != history.provenance.observed_at.astimezone(UTC).date():
        detail = "Daily history observation time disagrees with final bar."
    elif not snapshot.synthetic and (history.calendar != "XNYS_2024_2026" or history.basis != "SPLIT_ADJUSTED_CLOSE"):
        detail = "Observed prices require the supported exchange calendar and split-adjusted USD closes."
    else:
        detail = session_error(bars, cutoff, history.calendar)
    if detail:
        return EvidenceIssue(kind=kind, field="prices", detail=detail, critical=True)
    return None
