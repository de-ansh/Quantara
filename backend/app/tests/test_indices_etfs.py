"""Indices list and constituents, and the ETF list, from NSE feeds."""

import pytest

from app.core.clock import utcnow
from app.models.listed_security import ListedSecurity
from app.models.mutual_fund import MutualFund
from app.models.stock import Stock
from app.services import nse_market, yahoo_market
from app.services.nse_market import (
    etf_category,
    index_file_candidates,
    parse_etfs,
    parse_index_list,
)

NIFTY50 = {"key": "INDICES ELIGIBLE IN DERIVATIVES", "index": "NIFTY 50", "last": 25240.6, "percentChange": -0.06,
           "pe": "20.59", "pb": "3.1", "dy": "1.35", "yearHigh": 26373.2, "yearLow": 22179.9, "perChange30d": 12.87,
           "perChange365d": -2.45, "advances": "20", "declines": "30"}
CSV = "Company Name,Industry,Symbol,Series,ISIN Code\nTata Consultancy Services Ltd.,IT,TCS,EQ,X\nInfosys Ltd.,IT,INFY,EQ,Y\n"


def test_index_list_parses_nse_strings():
    [idx] = parse_index_list([NIFTY50, {"key": "X"}])
    assert idx == {"name": "NIFTY 50", "category": "Indices Eligible In Derivatives", "last": 25240.6, "change_pct": -0.06,
                   "pe": 20.59, "pb": 3.1, "dividend_yield": 1.35, "year_high": 26373.2, "year_low": 22179.9,
                   "return_30d": 12.87, "return_1y": -2.45, "advances": 20, "declines": 30}


def test_index_file_names_follow_both_nse_patterns():
    assert index_file_candidates("NIFTY 50") == ["ind_nifty50list.csv", "ind_nifty50_list.csv"]
    assert index_file_candidates("NIFTY INDIA DEFENCE")[1] == "ind_niftyindiadefence_list.csv"


@pytest.mark.parametrize("underlying,category", [
    ("Domestic price of Silver- based on LBMA Silver daily spot fixing price", "Silver"),
    ("Domestic Price of Gold", "Gold"),
    ("NASDAQ 100 Index", "International"),
    ("Nifty 1D Rate Index", "Debt"),
    ("CRISIL IBX Gilt Index - April 2033", "Debt"),
    ("Nifty Bank Index", "Banking & financial"),
    ("Nifty IT Index", "Sector & theme"),
    ("Nifty200 Momentum 30 Index", "Factor & strategy"),
    ("Nifty 50 Index", "Broad market"),
])
def test_etf_categories(underlying, category):
    assert etf_category(underlying) == category


def test_etf_category_falls_back_to_the_symbol():
    assert etf_category("Index", "LIQUIDBEES") == "Debt"
    assert etf_category("Index", "GOLDBEES") == "Gold"
    assert etf_category("Government Securities", "GILT5YBEES") == "Debt"


def test_etfs_compute_premium_and_sort_by_traded_value():
    rows = [
        {"symbol": "SMALL", "assets": "Nifty 50 Index", "ltP": "100", "nav": "100", "trdVal": "1000", "per": "0.1"},
        {"symbol": "SILVERBEES", "assets": "Domestic price of Silver", "ltP": "171.78", "nav": "176.6596",
         "trdVal": "4185174352.23", "per": "-2.86", "wkhi": "360", "wklo": "143.65", "perChange30d": -15.24, "perChange365d": 19.45},
    ]
    etfs = parse_etfs(rows)
    assert [e["symbol"] for e in etfs] == ["SILVERBEES", "SMALL"]
    assert etfs[0]["premium_pct"] == -2.76 and etfs[0]["category"] == "Silver" and etfs[1]["premium_pct"] == 0.0


@pytest.mark.asyncio
async def test_index_endpoint_joins_constituents_with_our_data(client, db_session, monkeypatch):
    db_session.add(Stock(ticker="TCS.NS", name="TCS", sector="IT", price=3100, previous_close=3000, market_cap=1.1e13,
                         pe_ratio=24, return_1y_pct=-20, price_updated_at=utcnow()))
    await db_session.commit()

    async def nse(path, ttl=0):
        return {"data": [NIFTY50]} if path == "api/allIndices" else None

    async def index_file(filename):
        return CSV if filename == "ind_nifty50list.csv" else None

    monkeypatch.setattr(nse_market, "nse_json", nse)
    monkeypatch.setattr(nse_market, "_index_file", index_file)
    monkeypatch.setattr(yahoo_market, "_spark", _no_spark)  # the fallback is down too
    yahoo_market._cache.clear()
    login = await client.post("/api/v1/auth/login", json={"email": "test@quantara.com", "password": "password"})
    headers = {"Authorization": f"Bearer {login.json()['access_token']}"}

    resp = await client.get("/api/v1/market/indices/nifty%2050", headers=headers)
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["index"]["pe"] == 20.59
    assert [m["ticker"] for m in body["members"]] == ["TCS.NS", "INFY.NS"]  # largest first; untracked last
    assert body["members"][0]["change_pct"] == 3.33 and body["members"][1]["price"] is None

    assert (await client.get("/api/v1/market/indices/NIFTY%20NOPE", headers=headers)).status_code == 404
    listed = await client.get("/api/v1/market/indices", headers=headers)
    assert [i["name"] for i in listed.json()] == ["NIFTY 50"]
    assert (await client.get("/api/v1/market/etfs", headers=headers)).json() is None  # feed down: None, not []


async def _no_spark(symbols):
    return {}


DAY = 86400
NOW = 1_780_000_000  # a fixed "today", as a Unix time


def _entry(closes):
    """A spark entry with one close a day ending at NOW; None closes (no trade yet) are allowed."""
    return {"timestamp": [NOW - (len(closes) - 1 - i) * DAY for i in range(len(closes))], "close": closes}


def test_series_stats_reads_last_change_and_returns():
    from datetime import UTC, datetime
    closes = [100.0] + [110.0] * 330 + [120.0, 123.0, None]  # today's close not in yet
    st = yahoo_market.series_stats(_entry(closes), now=datetime.fromtimestamp(NOW, UTC))
    assert st["last"] == 123.0 and st["change_pct"] == 2.5  # 120 -> 123
    assert st["return_1y"] == 23.0 and st["return_30d"] == round((123 / 110 - 1) * 100, 2)
    assert st["year_high"] == 123.0 and st["year_low"] == 100.0
    assert yahoo_market.series_stats(_entry([None, 5.0])) is None  # one price is not a series


@pytest.mark.asyncio
async def test_without_nse_indices_and_etfs_come_from_yahoo_and_amfi(client, db_session, monkeypatch):
    db_session.add_all([
        ListedSecurity(ticker="NIFTYBEES.NS", name="NIFTYBEES – Nifty 50 Index", exchange="NSE", isin="INF204KB14I2", is_etf=True),
        ListedSecurity(ticker="GOLDBEES.NS", name="GOLDBEES – Gold", exchange="NSE", isin="INF204KB17I5", is_etf=True),
        MutualFund(scheme_code=1, name="Example Nifty ETF", isin="INF204KB14I2", nav=250.0, nav_date=utcnow().date()),
    ])
    await db_session.commit()

    async def nse(path, ttl=0):
        return None  # NSE refuses every request, as it does from cloud servers

    async def spark(symbols):
        prices = {"^NSEI": [24000.0, 25000.0], "^NSEBANK": [50000.0, 49000.0], "^INDIAVIX": [14.0, 15.4],
                  "NIFTYBEES.NS": [250.0, 252.5]}  # GOLDBEES: Yahoo has nothing, so it's left out
        return {s: _entry(prices[s]) for s in symbols if s in prices}

    monkeypatch.setattr(nse_market, "nse_json", nse)
    monkeypatch.setattr(yahoo_market, "_spark", spark)
    yahoo_market._cache.clear()
    login = await client.post("/api/v1/auth/login", json={"email": "test@quantara.com", "password": "password"})
    headers = {"Authorization": f"Bearer {login.json()['access_token']}"}

    indices = (await client.get("/api/v1/market/indices", headers=headers)).json()
    assert [i["name"] for i in indices] == ["NIFTY 50", "NIFTY BANK"]  # NSE's order; VIX only on the overview
    assert indices[0]["last"] == 25000.0 and indices[0]["change_pct"] == 4.17 and indices[0]["pe"] is None
    assert indices[0]["category"] == "Broad Market Indices"

    etfs = (await client.get("/api/v1/market/etfs", headers=headers)).json()
    assert [e["symbol"] for e in etfs] == ["NIFTYBEES"]
    assert etfs[0]["nav"] == 250.0 and etfs[0]["premium_pct"] == 1.0 and etfs[0]["underlying"] == "Nifty 50 Index"
    assert etfs[0]["category"] == "Broad market" and etfs[0]["traded_value"] is None

    detail = await client.get("/api/v1/market/indices/NIFTY%20BANK", headers=headers)
    assert detail.status_code == 200 and detail.json()["index"]["last"] == 49000.0

    overview = (await client.get("/api/v1/market/overview", headers=headers)).json()
    names = [i["name"] for i in overview["indices"]]
    assert "NIFTY 50" in names and "INDIA VIX" in names
    assert overview["breadth"] is None
