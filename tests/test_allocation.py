from decimal import Decimal

from src.portfolio.allocator import allocate_capital


def test_allocation_does_not_exceed_available_capital():
    capital = Decimal("500")

    candidates = [
        {
            "ticker": "AAA",
            "score": 90,
            "confidence": 90,
            "risk": "Moderate",
            "sector": "Technology",
        },
        {
            "ticker": "BBB",
            "score": 80,
            "confidence": 85,
            "risk": "Low",
            "sector": "Healthcare",
        },
    ]

    result = allocate_capital(
        available_capital=capital,
        candidates=candidates,
        portfolio={},
    )

    allocated = sum(
        Decimal(str(item["amount"]))
        for item in result["recommendations"]
    )

    cash = Decimal(str(result["cash"]))

    assert allocated + cash == capital


def test_allocation_never_exceeds_capital():
    capital = Decimal("100")

    candidates = [
        {
            "ticker": "AAA",
            "score": 99,
            "confidence": 99,
            "risk": "Low",
            "sector": "Technology",
        }
    ]

    result = allocate_capital(
        available_capital=capital,
        candidates=candidates,
        portfolio={},
    )

    total = sum(
        Decimal(str(item["amount"]))
        for item in result["recommendations"]
    ) + Decimal(str(result["cash"]))

    assert total <= capital


def test_empty_candidates_returns_cash():
    capital = Decimal("500")

    result = allocate_capital(
        available_capital=capital,
        candidates=[],
        portfolio={},
    )

    assert result["cash"] == float(capital)
    assert result["recommendations"] == []