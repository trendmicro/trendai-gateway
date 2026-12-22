from __future__ import annotations

from decimal import ROUND_HALF_UP, Decimal
from typing import Union

def usd_from_nano(nano: str) -> Decimal:
    """The USD amount of a nano-USD string, which the API uses for every money field."""
    return Decimal(int(nano)).scaleb(-9)


def nano_from_usd(usd: Union[Decimal, int, str]) -> str:
    """The nano-USD string of a USD amount, rounded half up to a whole nano. A float is not accepted, since it cannot hold a money amount exactly."""
    if isinstance(usd, float):
        raise TypeError("pass the amount as Decimal, int or str, not float")
    nano = Decimal(usd).scaleb(9).quantize(Decimal(1), rounding=ROUND_HALF_UP)
    return str(int(nano))
