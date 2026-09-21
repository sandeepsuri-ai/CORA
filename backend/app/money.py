from __future__ import annotations

from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from typing import Iterable


USD_SCALE = 8
USD_QUANTUM = Decimal("0.00000001")
USD_ROUNDING = ROUND_HALF_UP


def quantize_usd(value: Decimal | int | float | str) -> Decimal:
    """Convert an external numeric value to CORA's fixed-point USD representation."""
    try:
        amount = value if isinstance(value, Decimal) else Decimal(str(value))
        if not amount.is_finite():
            raise ValueError("USD amounts must be finite.")
        return amount.quantize(USD_QUANTUM, rounding=USD_ROUNDING)
    except (InvalidOperation, ValueError) as exc:
        raise ValueError(f"Invalid USD amount: {value!r}") from exc


def sum_usd(values: Iterable[Decimal | int | float | str]) -> Decimal:
    return quantize_usd(sum((quantize_usd(value) for value in values), Decimal("0")))


def usd_json(value: Decimal | int | float | str) -> float:
    """Serialize fixed-point USD through the repository's public JSON-number contract."""
    return float(quantize_usd(value))