"""IPOs when NSE's IPO API refuses the server (it blocks cloud servers).

- Upcoming: red herring prospectuses filed with SEBI. A company files its RHP just before the issue opens, and
  SEBI's public list is open to servers. It gives the company, the filing date and the document, not the price
  band, bid dates or subscription, which only NSE's IPO pages carry.
- New listings: NSE's equity list on its open archive host has each company's date of listing. It doesn't say how a
  company came to list, so IPOs sit alongside direct listings and demergers; they're labelled "New listing", not IPO.
"""

import csv
import html
import io
import re
import time
from datetime import date, datetime, timedelta
from typing import Any

import httpx

from app.core.logging import get_logger

logger = get_logger(__name__)

SEBI_RHPS = "https://www.sebi.gov.in/sebiweb/home/HomeAction.do?doListing=yes&sid=3&ssid=15&smid=11"
NSE_EQUITY_LIST = "https://nsearchives.nseindia.com/content/equities/EQUITY_L.csv"
TTL = 6 * 3600.0
RHP_DAYS = 30
LISTED_DAYS = 45
_HEADERS = {"User-Agent": "Quantara/1.0 (personal research app)"}
_cache: dict[str, tuple[float, str]] = {}

_ROW = re.compile(r"<tr[^>]*>(.*?)</tr>", re.S)


async def _text(client: httpx.AsyncClient, url: str) -> str | None:
    hit = _cache.get(url)
    if hit and time.monotonic() - hit[0] < TTL:
        return hit[1]
    try:
        resp = await client.get(url)
        resp.raise_for_status()
    except httpx.HTTPError as e:
        logger.warning(f"IPO source unavailable ({url}): {e}")
        return hit[1] if hit else None
    _cache[url] = (time.monotonic(), resp.text)
    return resp.text


def parse_sebi_rhps(page: str, today: date) -> list[dict]:
    """RHPs SEBI listed in the last RHP_DAYS, newest first."""
    out = []
    for row in _ROW.findall(page):
        when = re.search(r"<td>\s*([A-Z][a-z]{2} \d{2}, \d{4})\s*</td>", row)
        link = re.search(r'<a href="(https://www\.sebi\.gov\.in/filings/public-issues/[^"]+)"[^>]*title="([^"]+)"', row)
        if not when or not link:
            continue
        filed = datetime.strptime(when.group(1), "%b %d, %Y").date()
        if filed < today - timedelta(days=RHP_DAYS):
            continue
        name = html.unescape(link.group(2).split("<br")[0])
        name = re.sub(r"\s*[–-]\s*RHP\s*$", "", name).strip()
        name = name.title() if name.isupper() else name  # some filings are in capitals
        out.append({
            "symbol": None, "company": name, "status": f"Prospectus filed {filed:%d %b}", "start_date": None,
            "end_date": None, "listing_date": None, "price": None, "segment": "Main board", "subscribed_times": None,
            "document_url": link.group(1), "analysable": False,
        })
    return out


def parse_recent_listings(text: str, today: date) -> list[dict]:
    """Companies NSE listed in the last LISTED_DAYS, newest first."""
    out = []
    for r in csv.DictReader(io.StringIO(text)):
        r = {k.strip(): (v or "").strip() for k, v in r.items() if k}
        try:
            listed = datetime.strptime(r.get("DATE OF LISTING", ""), "%d-%b-%Y").date()
        except ValueError:
            continue
        if listed < today - timedelta(days=LISTED_DAYS) or listed > today:
            continue
        if re.search(r"-RE\d*$", r.get("SYMBOL", "")):  # rights entitlements list too, but aren't IPOs
            continue
        out.append({
            "symbol": r.get("SYMBOL"), "company": r.get("NAME OF COMPANY"), "status": "New listing", "start_date": None,
            "end_date": None, "listing_date": listed.isoformat(), "price": None, "segment": r.get("SERIES") or None,
            "subscribed_times": None, "document_url": None, "analysable": False,
        })
    return sorted(out, key=lambda o: o["listing_date"], reverse=True)


def _key(name: str | None) -> str:
    return re.sub(r"[^a-z0-9]", "", re.sub(r"\blimited\b|\bltd\b", "", (name or "").lower()))


async def ipos(today: date) -> list[dict] | None:
    """Upcoming (RHP filed, not yet listed) then recently listed; None when both sources are down."""
    async with httpx.AsyncClient(headers=_HEADERS, timeout=30, follow_redirects=True) as client:
        page, listing = await _text(client, SEBI_RHPS), await _text(client, NSE_EQUITY_LIST)
    if page is None and listing is None:
        return None
    listed: list[dict[str, Any]] = parse_recent_listings(listing, today) if listing else []
    done = {_key(o["company"]) for o in listed}
    upcoming = [o for o in (parse_sebi_rhps(page, today) if page else []) if _key(o["company"]) not in done]
    return upcoming + listed
