"""A stock's price right now, for the assistant and the stock page.

The 15-minute batch refresh (price_service) keeps every tracked stock roughly current; this fetches one
stock on demand. NSE's per-stock quote API refuses scripted requests from servers (Akamai), so the
quote is Yahoo's latest one-minute bar: the price and the minute it is from. Each quote also updates
the stored price, so the rest of the app catches up.
"""

import asyncio
import time
from datetime import UTC, datetime, timedelta, timezone
from typing import Any

import yfinance as yf
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.clock import utcnow
from app.core.logging import get_logger
from app.models.stock import Stock
from app.services.stock_lookup import resolve_ticker

logger = get_logger(__name__)

IST = timezone(timedelta(hours=5, minutes=30))
FRESH_MINUTES = 15  # older than this: the market is closed or quotes are delayed
CACHE_SECONDS = 15.0  # one Yahoo call per stock per 15 s, however many tabs or questions ask
_cache: dict[str, tuple[float, tuple[float, datetime] | None]] = {}


def _latest_bar(ticker: str) -> tuple[float, datetime] | None:
    """(price, time of that price) from the last one-minute bar of the latest session."""
    try:
        bars = yf.Ticker(ticker).history(period="1d", interval="1m")
    except Exception as e:  # Yahoo down or throttling: the caller falls back to the stored price
        logger.warning(f"Live quote failed for {ticker}: {e}")
        return None
    if bars.empty:
        return None
    stamp = bars.index[-1].to_pydatetime()
    return float(bars["Close"].iloc[-1]), stamp.astimezone(UTC)


async def latest_price(ticker: str) -> tuple[float, datetime] | None:
    hit = _cache.get(ticker)
    if hit and time.monotonic() - hit[0] < CACHE_SECONDS:
        return hit[1]
    quote = await asyncio.to_thread(_latest_bar, ticker)
    _cache[ticker] = (time.monotonic(), quote)
    return quote


async def live_quote(db: AsyncSession, text: str) -> dict[str, Any]:
    """The stock's latest price and move today; stores the price. {"error": ...} for an unknown name."""
    ticker = await resolve_ticker(db, text) or text.strip().upper()
    stock = (await db.execute(select(Stock).where(Stock.ticker == ticker))).scalar_one_or_none()
    if stock is None:
        return {"error": f"{text} is not a tracked listing; try find_ticker"}
    quote = await latest_price(ticker)
    if quote is not None:
        stock.price, stock.price_updated_at = quote[0], utcnow()
        await db.commit()
    price = quote[0] if quote else stock.price
    prev = stock.previous_close
    as_of = quote[1] if quote else (stock.price_updated_at.replace(tzinfo=UTC) if stock.price_updated_at else None)
    return {
        "ticker": ticker,
        "name": stock.name,
        "price": round(price, 2) if price is not None else None,
        "previous_close": prev,
        "change_pct": round((price / prev - 1) * 100, 2) if price and prev else None,
        "as_of": as_of.isoformat() if as_of else None,
        "minutes_old": (age := round((datetime.now(UTC) - as_of).total_seconds() / 60) if as_of else None),
        # Ready-made wording, so the assistant neither converts time zones nor calls a closing price "current"
        "quote": None if as_of is None else (
            f"live at {as_of.astimezone(IST):%H:%M} IST" if quote and age is not None and age <= FRESH_MINUTES
            else f"last traded at {as_of.astimezone(IST):%H:%M} IST on {as_of.astimezone(IST):%d %b}"),
        "live": quote is not None,  # false: Yahoo didn't answer, this is the last stored price
    }
