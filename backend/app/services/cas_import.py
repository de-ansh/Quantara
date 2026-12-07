"""Mutual funds from a CAMS or KFintech consolidated account statement (CAS PDF), via casparser.

One statement lists every fund an investor holds across brokers and banks, so one upload replaces a holdings file
per platform. The PDF and its password are only used in memory: nothing from them is stored or logged.
"""

import io
from decimal import Decimal
from typing import Any

MAX_BYTES = 10 * 1024 * 1024


class CasError(ValueError):
    """A statement we can't read; the message is safe to show the user."""


def read_cas(data: bytes, password: str) -> dict[str, Any]:
    import casparser
    from casparser.exceptions import IncorrectPasswordError, ParserException

    if len(data) > MAX_BYTES:
        raise CasError("That file is over 10 MB; a CAS statement is usually well under 1 MB.")
    try:
        result: dict[str, Any] = casparser.read_cas_pdf(io.BytesIO(data), password, output="dict")
    except IncorrectPasswordError as e:
        raise CasError("Wrong password. It's the one you chose when requesting the statement (often your PAN in capitals).") from e
    except (ParserException, ValueError) as e:
        raise CasError("That doesn't look like a CAMS or KFintech consolidated account statement.") from e
    return result


def holdings(cas: dict[str, Any]) -> list[dict[str, Any]]:
    """One row per scheme still held: ISIN, name, units and average cost per unit (0 when the statement has none).

    The same scheme in two folios is added together.
    """
    by_key: dict[str, dict[str, Any]] = {}
    for folio in cas.get("folios") or []:
        for s in folio.get("schemes") or []:
            units = Decimal(str(s.get("close") or 0))
            if units <= 0:
                continue  # fully redeemed
            key = s.get("isin") or s.get("amfi") or s.get("scheme")
            cost = (s.get("valuation") or {}).get("cost")
            row = by_key.setdefault(key, {"isin": s.get("isin"), "name": s.get("scheme") or "", "units": Decimal(0), "cost": Decimal(0), "has_cost": True})
            row["units"] += units
            if cost is None:
                row["has_cost"] = False
            else:
                row["cost"] += Decimal(str(cost))
    return [
        {"isin": r["isin"], "name": r["name"], "units": float(r["units"]),
         "cost_basis": float(r["cost"] / r["units"]) if r["has_cost"] and r["units"] else 0.0}
        for r in by_key.values()
    ]
