"""NSE's and BSE's RSS feeds as the fallback for filings, earnings calls and events (NSE's API blocks cloud servers)."""

from datetime import date, datetime

import pytest

from app.core.clock import utcnow
from app.models.exchange_filing import ExchangeFiling
from app.models.listed_security import ListedSecurity
from app.models.stock import Stock
from app.services import concalls as concalls_service
from app.services import exchange_feeds, nse_market
from app.services.exchange_feeds import normalize_name, parse_feed

# Shapes copied from the live feeds (company names made up)
BSE = """<rss><channel>
<item><title>Example Labs Ltd (544606)</title><link>https://www.bseindia.com/xml-data/corpfiling/AttachLive/a.pdf</link><scripcode>544606</scripcode><description>Transcript of the earnings conference call for Q2 FY27</description><pubDate>04-Dec-2026 00:24:36</pubDate></item>
<item><title>Example Nifty ETF (544196)</title><link>https://www.bseindia.com/x/b.pdf</link><scripcode>544196</scripcode><description>NAV as of 03-12-2026</description><pubDate>04-Dec-2026 00:45:45</pubDate></item>
<item><title>Union Liquid Fund Monthly IDCW Reinvestment (149001)</title><link>https://www.bseindia.com/x/d.pdf</link><scripcode>149001</scripcode><description>Record date for IDCW</description><pubDate>04-Dec-2026 00:20:10</pubDate></item>
<item><title>Other Co Ltd (500001)</title><link>https://www.bseindia.com/x/c.pdf</link><scripcode>500001</scripcode><description>Outcome of Board Meeting - Financial Results</description><pubDate>03-Dec-2026 18:10:00</pubDate></item>
</channel></rss>"""
NSE_ACTIONS = """<rss><channel>
<item><title>Example Labs Limited - Ex-Date: 10-Dec-2026</title><link>https://www.nseindia.com/companies-listing/corporate-filings-actions</link><description>SERIES:EQ |PURPOSE:FACE VALUE SPLIT (SUB-DIVISION) - FROM RS 10/- PER SHARE TO RE 1/- PER SHARE |FACE VALUE:10 |RECORD DATE:10-Dec-2026</description><pubDate>03-Dec-2026 06:12:02</pubDate></item>
<item><title>Old Co Limited - Ex-Date: 01-Nov-2026</title><link>https://www.nseindia.com/companies-listing/corporate-filings-actions</link><description>SERIES:EQ |PURPOSE:INTERIM DIVIDEND - RE 1 PER SHARE</description><pubDate>20-Oct-2026 06:12:02</pubDate></item>
</channel></rss>"""


def test_names_match_across_exchanges():
    assert normalize_name("Example Labs Limited") == normalize_name("Example Labs Ltd") == "example labs"
    assert normalize_name("M&M Financial Services Ltd.") == "m and m financial services"


def test_parse_feed_reads_bse_codes_and_drops_nav_notices():
    rows = parse_feed("bse", "announcements", BSE)
    assert [r["company"] for r in rows] == ["Example Labs Ltd", "Other Co Ltd"]  # fund notices are dropped
    assert rows[0]["scrip"] == "544606" and rows[0]["published_at"] == datetime(2026, 12, 4, 0, 24, 36)


def test_parse_feed_keeps_the_ex_date_from_the_title():
    rows = parse_feed("nse", "corporate_actions", NSE_ACTIONS)
    assert rows[0]["company"] == "Example Labs Limited" and "Ex-Date: 10-Dec-2026" in rows[0]["subject"]


async def _store(db, source, feed, xml):
    for r in parse_feed(source, feed, xml):
        db.add(ExchangeFiling(**r, ticker="EXLABS.NS" if r["company"].startswith("Example Labs") else None, fetched_at=utcnow()))
    await db.commit()


@pytest.mark.asyncio
async def test_kept_feeds_answer_filings_calls_and_actions(db_session):
    await _store(db_session, "bse", "announcements", BSE)
    await _store(db_session, "nse", "corporate_actions", NSE_ACTIONS)
    today = date(2026, 12, 4)

    filed = await exchange_feeds.filings(db_session, 2, today)
    assert [f["ticker"] for f in filed] == ["EXLABS.NS", "500001.BO"]  # unmatched names fall back to the BSE code
    assert filed[1]["category"] == "Financial Results" and filed[0]["pdf_url"].endswith("a.pdf")

    calls = await exchange_feeds.concalls(db_session, 7, today)
    assert [(c["ticker"], c["kind"]) for c in calls] == [("EXLABS.NS", "transcript")]

    actions = await exchange_feeds.corporate_actions(db_session, today)
    assert [(a["ticker"], a["kind"], a["ex_date"], a["record_date"]) for a in actions] == [
        ("EXLABS.NS", "Split", "2026-12-10", "2026-12-10")]  # past ex-dates are left out


@pytest.mark.asyncio
async def test_upcoming_results_prefer_announced_meetings_over_yahoos_estimate(db_session):
    db_session.add_all([
        Stock(ticker="EXLABS.NS", name="Example Labs", next_results_date=date(2027, 1, 20)),
        Stock(ticker="OTHER.NS", name="Other Co", next_results_date=date(2027, 1, 11)),
        Stock(ticker="PAST.NS", name="Past Co", next_results_date=date(2026, 11, 1)),
        ExchangeFiling(source="nse", feed="board_meetings", link="https://x/bm", company="Example Labs Limited", ticker="EXLABS.NS",
                       subject="Example Labs Limited - Meeting Date: 15-Jan-2027 | PURPOSE:FINANCIAL RESULTS",
                       published_at=datetime(2026, 12, 3), fetched_at=utcnow()),
    ])
    await db_session.commit()
    rows = await exchange_feeds.upcoming_results(db_session, date(2026, 12, 4))
    assert [(r["ticker"], r["date"]) for r in rows] == [("OTHER.NS", "2027-01-11"), ("EXLABS.NS", "2027-01-15")]
    assert rows[0]["detail"] == "Expected date (from Yahoo)" and "RESULTS" in rows[1]["detail"]


@pytest.mark.asyncio
async def test_pages_fall_back_to_the_kept_feeds_when_nse_refuses(client, db_session, monkeypatch):
    db_session.add(ListedSecurity(ticker="EXLABS.NS", name="Example Labs Limited", exchange="NSE"))
    await db_session.commit()
    await _store(db_session, "bse", "announcements", BSE)

    async def refused(path, ttl=0):
        return None

    monkeypatch.setattr(nse_market, "nse_json", refused)
    monkeypatch.setattr(concalls_service.nse_market, "nse_json", refused)
    login = await client.post("/api/v1/auth/login", json={"email": "test@quantara.com", "password": "password"})
    headers = {"Authorization": f"Bearer {login.json()['access_token']}"}

    filings = await client.get("/api/v1/market/filings?days=7", headers=headers)
    assert filings.status_code == 200 and {f["ticker"] for f in filings.json()} == {"EXLABS.NS", "500001.BO"}
    calls = await client.get("/api/v1/market/concalls?days=30", headers=headers)
    assert [c["kind"] for c in calls.json()] == ["transcript"]
    events = (await client.get("/api/v1/market/events", headers=headers)).json()
    assert events["ipos"] is None and isinstance(events["earnings"], list) and isinstance(events["corporate_actions"], list)
