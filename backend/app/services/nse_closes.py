"""NSE's official closing prices, from the daily bhavcopy on its archive host (reachable from the server).

Yahoo's daily history sometimes has no bar for a day a stock did trade: on 9 Dec 2026 about 1,600 NSE stocks had
none. The price job then took the close from two days back as "previous close", so the day's change shown was wrong
(often the wrong sign). Once today's session has begun, previous close for NSE stocks comes from here instead.
"""

import csv
import io
from datetime import UTC, date, datetime, timedelta

import httpx

from app.core.logging import get_logger
from app.core.market_hours import IST, nse_traded_today

logger = get_logger(__name__)

BHAVCOPY = "https://nsearchives.nseindia.com/products/content/sec_bhavdata_full_{day:%d%m%Y}.csv"
EQUITY_SERIES = {"EQ", "BE", "BZ", "SM", "ST", "SZ"}
# A split or bonus on its ex-date: NSE's close is unadjusted, Yahoo's previous close is adjusted. Keep Yahoo's then;
# a real one-day gap between the two closes is never this large.
MAX_GAP = 0.15
_HEADERS = {"User-Agent": "Mozilla/5.0"}
_cache: dict[date, dict[str, float]] = {}


def parse_bhavcopy(text: str) -> dict[str, float]:
    """{TICKER.NS: close} for the equity series (main board and SME)."""
    out = {}
    for row in csv.DictReader(io.StringIO(text)):
        r = {(k or "").strip(): (v or "").strip() for k, v in row.items()}
        if r.get("SERIES") in EQUITY_SERIES and r.get("SYMBOL"):
            try:
                out[f"{r['SYMBOL']}.NS"] = float(r["CLOSE_PRICE"])
            except (KeyError, ValueError):
                continue
    return out


async def closes_before(day: date) -> dict[str, float]:
    """Closes from the last trading day before `day`; {} when NSE's archive can't be read."""
    if day in _cache:
        return _cache[day]
    async with httpx.AsyncClient(headers=_HEADERS, timeout=30) as client:
        for back in range(1, 10):
            d = day - timedelta(days=back)
            if d.weekday() >= 5:
                continue
            try:
                resp = await client.get(BHAVCOPY.format(day=d))
            except httpx.HTTPError as e:
                logger.warning(f"NSE bhavcopy unavailable: {type(e).__name__}")
                return {}
            if resp.status_code == 404:  # a holiday: no file, try the day before
                continue
            if resp.status_code != 200 or not resp.text.startswith("SYMBOL"):
                logger.warning(f"NSE bhavcopy for {d} answered {resp.status_code}")
                return {}  # never fall back past a day that may have traded
            closes = parse_bhavcopy(resp.text)
            _cache.clear()
            _cache[day] = closes
            return closes
    return {}


async def fix_previous_closes(prevs: dict[str, float | None], now: datetime | None = None) -> dict[str, float | None]:
    """Yahoo's previous closes with NSE's official ones put in for NSE stocks, once today's session has begun."""
    now = now or datetime.now(UTC)
    if not nse_traded_today(now) or not any(t.endswith(".NS") for t in prevs):
        return prevs
    official = await closes_before(now.astimezone(IST).date())
    out = dict(prevs)
    for t, prev in prevs.items():
        close = official.get(t)
        if close and (not prev or abs(close / prev - 1) <= MAX_GAP):
            out[t] = close
    return out
