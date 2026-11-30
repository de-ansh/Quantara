"""Dividend income: what each held stock paid per share over the last year (Yahoo), and declared dividends still to
go ex (NSE corporate actions)."""

import asyncio
import re
from datetime import date, datetime, timedelta
from typing import Any

from app.core.clock import utcnow
from app.core.logging import get_logger
from app.services.nse_market import EVENTS_TTL, _date, nse_json
from app.services.price_service import yf_download

logger = get_logger(__name__)

UPCOMING_DAYS = 90  # how far ahead to look for declared dividends
CACHE_TTL = timedelta(hours=12)  # dividends are declared a few times a year
# shortcut: per-process cache, lost on restart; fine for one user, move to Redis if it gets many
_cache: dict[str, tuple[datetime, list[tuple[date, float]]]] = {}

_AMOUNT = re.compile(r"dividend\D*?(?:rs\.?|re\.?|inr|₹)\s*([\d]+(?:\.\d+)?)", re.I)


def fetch_dividends(tickers: list[str]) -> dict[str, list[tuple[date, float]]]:
    """{ticker: [(ex date, per share)]} over the last 13 months from one batched Yahoo download."""
    frame = yf_download(tickers, period="13mo", interval="1d", actions=True, auto_adjust=False, progress=False)
    out: dict[str, list[tuple[date, float]]] = {}
    for t in tickers:
        if ("Close", t) not in frame:
            continue  # Yahoo had nothing: leave it out so the next request tries again
        paid = frame[("Dividends", t)].dropna() if ("Dividends", t) in frame else frame[("Close", t)].iloc[:0]
        out[t] = [(d.date(), float(v)) for d, v in paid.items() if v > 0]
    return out


async def dividend_history(tickers: list[str], now: datetime | None = None) -> dict[str, list[tuple[date, float]]]:
    now = now or utcnow()
    missing = [t for t in tickers if t not in _cache or _cache[t][0] < now - CACHE_TTL]
    if missing:
        try:
            for t, rows in (await asyncio.to_thread(fetch_dividends, missing)).items():
                _cache[t] = (now, rows)
        except Exception as e:  # Yahoo down: show what's cached
            logger.warning(f"Dividend history unavailable: {e}")
    return {t: _cache[t][1] for t in tickers if t in _cache}


def trailing(history: list[tuple[date, float]], today: date) -> list[tuple[date, float]]:
    """Payments that went ex in the last 365 days."""
    return [(d, v) for d, v in history if today - timedelta(days=365) < d <= today]


def parse_upcoming(rows: list[dict], held: set[str], today: date) -> list[tuple[str, date, float, str]]:
    """(ticker, ex date, per share, subject) for declared cash dividends on held NSE stocks, not yet ex."""
    out = []
    for r in rows:
        ticker, subject = f"{r.get('symbol')}.NS", str(r.get("subject") or "")
        if ticker not in held or not (m := _AMOUNT.search(subject)):
            continue
        if (ex := _date(r.get("exDate"))) and ex >= today:
            out.append((ticker, ex, float(m.group(1)), subject))
    return sorted(out, key=lambda u: u[1])


async def upcoming_dividends(held: set[str], today: date) -> list[tuple[str, date, float, str]]:
    if not any(t.endswith(".NS") for t in held):
        return []
    end = today + timedelta(days=UPCOMING_DAYS)
    data: Any = await nse_json("api/corporates-corporateActions?index=equities"
                               f"&from_date={today:%d-%m-%Y}&to_date={end:%d-%m-%Y}", EVENTS_TTL)  # None when NSE refuses
    rows = data.get("data") if isinstance(data, dict) else data
    return parse_upcoming(rows, held, today) if isinstance(rows, list) else []
