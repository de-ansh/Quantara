"""Indices and ETFs when NSE refuses us. NSE (and BSE) block requests from cloud servers, so on the Oracle VM the
Indices & ETFs pages and the market overview's index tiles come from here instead: index levels and ETF prices from
Yahoo Finance's public chart data, ETF NAVs from AMFI (already stored in mutual_funds), the ETF list from our own
stock directory. NSE-only figures (index P/E, P/B, dividend yield, advances/declines, ETF traded value) are None.
"""

import asyncio
import time
from datetime import UTC, datetime, timedelta
from typing import Any
from urllib.parse import quote

import httpx
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.logging import get_logger
from app.models.listed_security import ListedSecurity
from app.models.mutual_fund import MutualFund

logger = get_logger(__name__)

SPARK = "https://query1.finance.yahoo.com/v8/finance/spark"
SPARK_BATCH = 20  # Yahoo's limit per request
INDEX_TTL = 60.0
ETF_TTL = 120.0
_HEADERS = {"User-Agent": "Quantara/1.0", "Accept": "application/json"}

BROAD, SECTOR, THEME, STRATEGY = "Broad Market Indices", "Sectoral Indices", "Thematic Indices", "Strategy Indices"
# (NSE's name, Yahoo symbol, NSE's category). Every symbol here was checked to return data from the server.
INDICES: tuple[tuple[str, str, str], ...] = (
    ("NIFTY 50", "^NSEI", BROAD), ("NIFTY NEXT 50", "^NSMIDCP", BROAD), ("NIFTY 100", "^CNX100", BROAD),
    ("NIFTY 200", "^CNX200", BROAD), ("NIFTY 500", "^CRSLDX", BROAD), ("NIFTY TOTAL MARKET", "NIFTY_TOTAL_MKT.NS", BROAD),
    ("NIFTY LARGEMIDCAP 250", "NIFTY_LARGEMID250.NS", BROAD), ("NIFTY MIDCAP 50", "^NSEMDCP50", BROAD),
    ("NIFTY MIDCAP 100", "NIFTY_MIDCAP_100.NS", BROAD), ("NIFTY MIDCAP SELECT", "NIFTY_MID_SELECT.NS", BROAD),
    ("NIFTY SMALLCAP 100", "^CNXSC", BROAD), ("NIFTY MICROCAP 250", "NIFTY_MICROCAP250.NS", BROAD),
    ("NIFTY AUTO", "^CNXAUTO", SECTOR), ("NIFTY BANK", "^NSEBANK", SECTOR), ("NIFTY FINANCIAL SERVICES", "NIFTY_FIN_SERVICE.NS", SECTOR),
    ("NIFTY FMCG", "^CNXFMCG", SECTOR), ("NIFTY HEALTHCARE INDEX", "NIFTY_HEALTHCARE.NS", SECTOR), ("NIFTY IT", "^CNXIT", SECTOR),
    ("NIFTY MEDIA", "^CNXMEDIA", SECTOR), ("NIFTY METAL", "^CNXMETAL", SECTOR), ("NIFTY PHARMA", "^CNXPHARMA", SECTOR),
    ("NIFTY PRIVATE BANK", "NIFTY_PVT_BANK.NS", SECTOR), ("NIFTY PSU BANK", "^CNXPSUBANK", SECTOR),
    ("NIFTY REALTY", "^CNXREALTY", SECTOR), ("NIFTY CONSUMER DURABLES", "NIFTY_CONSR_DURBL.NS", SECTOR),
    ("NIFTY OIL & GAS", "NIFTY_OIL_AND_GAS.NS", SECTOR),
    ("NIFTY COMMODITIES", "^CNXCMDT", THEME), ("NIFTY INDIA CONSUMPTION", "^CNXCONSUM", THEME), ("NIFTY ENERGY", "^CNXENERGY", THEME),
    ("NIFTY INFRASTRUCTURE", "^CNXINFRA", THEME), ("NIFTY MNC", "^CNXMNC", THEME), ("NIFTY PSE", "^CNXPSE", THEME),
    ("NIFTY SERVICES SECTOR", "^CNXSERVICE", THEME), ("NIFTY INDIA DIGITAL", "NIFTY_IND_DIGITAL.NS", THEME),
    ("NIFTY INDIA MANUFACTURING", "NIFTY_INDIA_MFG.NS", THEME), ("NIFTY INDIA DEFENCE", "NIFTY_IND_DEFENCE.NS", THEME),
    ("NIFTY DIVIDEND OPPORTUNITIES 50", "^CNXDIVOP", STRATEGY), ("NIFTY200 MOMENTUM 30", "NIFTY200MOMENTM30.NS", STRATEGY),
)
VIX = ("INDIA VIX", "^INDIAVIX")
HEADLINE = ("NIFTY 50", "NIFTY NEXT 50", "NIFTY BANK", "NIFTY MIDCAP 100", "NIFTY SMALLCAP 100", "INDIA VIX")

_cache: dict[str, tuple[float, Any]] = {}


async def _spark(symbols: list[str], range_: str = "1y", interval: str = "1d") -> dict[str, dict]:
    """Closes per symbol (a year of daily ones by default), 20 symbols a request; symbols Yahoo doesn't return are
    left out."""
    sem = asyncio.Semaphore(4)

    async def batch(client: httpx.AsyncClient, chunk: list[str]) -> dict[str, dict]:
        async with sem:
            url = f"{SPARK}?symbols={','.join(quote(s) for s in chunk)}&range={range_}&interval={interval}"
            resp = await client.get(url)
            resp.raise_for_status()
            data = resp.json()
            return data if isinstance(data, dict) else {}

    async with httpx.AsyncClient(headers=_HEADERS, timeout=20) as client:
        parts = await asyncio.gather(*(batch(client, symbols[i:i + SPARK_BATCH]) for i in range(0, len(symbols), SPARK_BATCH)))
    return {k: v for part in parts for k, v in part.items() if isinstance(v, dict)}


def series_stats(entry: dict, now: datetime | None = None) -> dict | None:
    """Last price, today's change, 1-month and 1-year return and the 52-week range from one spark entry."""
    points = [(t, c) for t, c in zip(entry.get("timestamp") or [], entry.get("close") or [], strict=False) if c is not None]
    if len(points) < 2:
        return None
    now = now or datetime.now(UTC)
    last, prev = points[-1][1], points[-2][1]
    month_ago = (now - timedelta(days=30)).timestamp()
    base_30 = next((c for t, c in reversed(points) if t <= month_ago), None)
    base_1y = points[0][1]
    closes = [c for _, c in points]
    pct = lambda a, b: round((a / b - 1) * 100, 2) if a and b else None  # noqa: E731
    return {
        "last": round(last, 2), "change": round(last - prev, 2), "change_pct": pct(last, prev),
        "return_30d": pct(last, base_30), "return_1y": pct(last, base_1y),
        "year_high": round(max(closes), 2), "year_low": round(min(closes), 2),
    }


async def _cached(key: str, ttl: float, build: Any) -> Any:
    hit = _cache.get(key)
    if hit and time.monotonic() - hit[0] < ttl:
        return hit[1]
    try:
        data = await asyncio.wait_for(build(), 30)
    except (httpx.HTTPError, ValueError, TimeoutError) as e:
        logger.warning(f"Yahoo market data unavailable ({key}): {e}")
        return hit[1] if hit else None
    if data:
        _cache[key] = (time.monotonic(), data)
    return data or (hit[1] if hit else None)


async def _index_stats() -> dict[str, dict] | None:
    async def build() -> dict[str, dict]:
        symbols = {sym: name for name, sym, _ in INDICES} | {VIX[1]: VIX[0]}
        raw = await _spark(list(symbols))
        return {symbols[s]: st for s, entry in raw.items() if s in symbols and (st := series_stats(entry))}

    result: dict[str, dict] | None = await _cached("indices", INDEX_TTL, build)
    return result


async def index_list() -> list[dict] | None:
    """Rows shaped like nse_market.parse_index_list's, NSE-only fields None."""
    stats = await _index_stats()
    if not stats:
        return None
    return [
        {"name": name, "category": category.title(), **{k: stats[name][k] for k in ("last", "change_pct", "year_high", "year_low", "return_30d", "return_1y")},
         "pe": None, "pb": None, "dividend_yield": None, "advances": None, "declines": None}
        for name, _, category in INDICES if name in stats
    ]


async def market_feed() -> dict | None:
    """Headline indices and sector indices for the market overview, shaped like nse_market.parse_indices."""
    stats = await _index_stats()
    if not stats:
        return None
    row = lambda n: {"name": n, "last": stats[n]["last"], "change": stats[n]["change"], "change_pct": stats[n]["change_pct"]}  # noqa: E731
    sectors = [row(n) for n, _, c in INDICES if c == SECTOR and n in stats]
    sectors.sort(key=lambda s: s["change_pct"] if s["change_pct"] is not None else float("-inf"), reverse=True)
    return {"headline": [row(n) for n in HEADLINE if n in stats], "sectors": sectors, "breadth": None}


async def etf_list(db: AsyncSession) -> list[dict] | None:
    """Every NSE ETF in our directory, priced from Yahoo, with its AMFI NAV; shaped like nse_market.parse_etfs."""
    from app.services.nse_market import etf_category  # one categoriser for both sources

    etfs = (await db.execute(
        select(ListedSecurity.ticker, ListedSecurity.name, ListedSecurity.isin)
        .where(ListedSecurity.is_etf.is_(True), ListedSecurity.exchange == "NSE")
    )).all()
    if not etfs:
        return None
    isins = [e.isin for e in etfs if e.isin]
    navs = {
        i: f.nav
        for f in (await db.execute(select(MutualFund).where(MutualFund.isin.in_(isins) | MutualFund.isin_reinvest.in_(isins)))).scalars()
        for i in (f.isin, f.isin_reinvest) if i
    }

    async def build() -> dict[str, dict]:
        raw = await _spark([e.ticker for e in etfs])
        return {s: st for s, entry in raw.items() if (st := series_stats(entry))}

    stats: dict[str, dict] | None = await _cached("etfs", ETF_TTL, build)
    if not stats:
        return None
    out = []
    for e in etfs:
        st = stats.get(e.ticker)
        if not st:
            continue
        symbol = e.ticker.removesuffix(".NS")
        # Directory names read "SYMBOL – what it tracks"; the part after the dash is the underlying
        underlying = e.name.split(" – ", 1)[1] if " – " in e.name else None
        nav = navs.get(e.isin or "")
        out.append({
            "symbol": symbol, "underlying": underlying, "category": etf_category(underlying or "", symbol),
            "price": st["last"], "change_pct": st["change_pct"], "nav": nav,
            "premium_pct": round((st["last"] / nav - 1) * 100, 2) if nav else None,
            "traded_value": None, "year_high": st["year_high"], "year_low": st["year_low"],
            "return_30d": st["return_30d"], "return_1y": st["return_1y"],
        })
    return sorted(out, key=lambda r: r["symbol"])
