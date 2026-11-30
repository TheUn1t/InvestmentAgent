from collections import defaultdict
from datetime import date

from src.config import EvidenceRules
from src.models.evidence import EvidenceIssue, IssueKind, NewsEvent
from src.models.results import Component, EventContribution, Factor


def score_events(
    events: tuple[NewsEvent, ...], as_of: date, rules: EvidenceRules,
) -> tuple[Component, dict[str, EventContribution], tuple[EvidenceIssue, ...]]:
    grouped: dict[str, list[NewsEvent]] = defaultdict(list)
    future = any(event.provenance.available_at > as_of for event in events)
    known = [event for event in events if event.provenance.available_at <= as_of]
    issues = []
    if future:
        issues.append(EvidenceIssue(
            kind=IssueKind.INVALID, field="events", detail="Future-dated event coverage was ignored.",
            critical=not known,
        ))
    for event in known:
        grouped[event.event_id].append(event)

    contributions = {}
    factors = {}
    directions = set()
    for event_id, group in sorted(grouped.items()):
        source_ids = tuple(sorted({event.provenance.source_id for event in group}))
        age = (as_of - min(event.provenance.available_at for event in group)).days
        if age > rules.event_window_days:
            continue
        usable = [event for event in group if event.impact is not None]
        if not usable:
            issues.append(EvidenceIssue(
                kind=IssueKind.MISSING, field=f"events:{event_id}"[:1000], detail="Investment impact is unknown.",
                critical=False,
            ))
        signs = {event.impact > 0 for event in usable if event.impact != 0}
        if len(signs) > 1:
            issues.append(EvidenceIssue(
                kind=IssueKind.CONFLICTING, field=f"events:{event_id}"[:1000],
                detail="Sources disagree on investment direction; the event was not directional.", critical=False,
            ))
        if not usable or len(signs) > 1:
            contributions[event_id] = EventContribution(
                source_ids=source_ids, representative_source_id=None, source_quality=None,
                age_days=age, weight=0, impact=None,
            )
            continue

        best = min(usable, key=lambda event: (
            -event.source_quality, -event.materiality, -event.relevance, -event.novelty,
            event.provenance.available_at, event.provenance.source_id, event.impact,
        ))
        recency = 2 ** (-age / rules.event_half_life_days)
        weight = best.source_quality * best.materiality * best.relevance * best.novelty * recency
        contributions[event_id] = EventContribution(
            source_ids=source_ids, representative_source_id=best.provenance.source_id,
            source_quality=best.source_quality, age_days=age, weight=weight, impact=best.impact,
        )
        if weight > 0 and best.impact:
            directions.add(best.impact > 0)
        factors[event_id] = Factor(metric=weight * best.impact,
                                   score=round(50 + 50 * weight * best.impact, 2), evidence_refs=source_ids)
    if len(directions) > 1:
        issues.append(EvidenceIssue(
            kind=IssueKind.CONFLICTING, field="events", detail="Recent events point in opposite directions.",
            critical=False,
        ))
    total_weight = sum(item.weight for item in contributions.values())
    direction = sum(factor.metric for factor in factors.values()) / max(1.0, total_weight)
    score = None if future and not known else round(50 + 50 * max(-1.0, min(1.0, direction)), 2)
    return Component(score=score, factors=factors), contributions, tuple(issues)
