import json
from datetime import date
from pathlib import Path
from typing import Protocol

from src.config import read_local_text
from src.models.evidence import MarketEvidence, SecurityEvidence


class EvidenceProvider(Protocol):
    version: str | None

    def market(self, as_of: date, seed: int) -> MarketEvidence: ...

    def security(self, ticker: str, as_of: date, seed: int) -> SecurityEvidence: ...


class RetrievalError(ValueError):
    """A provider could not complete the requested retrieval."""


def _unique_object(pairs: list[tuple[str, object]]) -> dict[str, object]:
    result: dict[str, object] = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"duplicate JSON key: {key}")
        result[key] = value
    return result


def _invalid_constant(token: str) -> None:
    raise ValueError(f"invalid JSON constant: {token}")


def read_json(path: Path) -> object:
    return parse_json(read_local_text(path))


def parse_json(document: bytes | str) -> object:
    return json.loads(document, object_pairs_hook=_unique_object, parse_constant=_invalid_constant)
