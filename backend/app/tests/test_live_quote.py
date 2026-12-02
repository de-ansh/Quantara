"""Live quotes: the latest price on demand, stored back, with an honest fallback."""

from datetime import UTC, datetime

import pytest

from app.api.v1 import chat as chat_api
from app.models.stock import Stock
from app.services import live_quote as lq


@pytest.fixture(autouse=True)
def _fresh_cache():
    lq._cache.clear()


async def _headers(client):
    login = await client.post("/api/v1/auth/login", json={"email": "test@quantara.com", "password": "password"})
    return {"Authorization": f"Bearer {login.json()['access_token']}"}


@pytest.mark.asyncio
async def test_quote_is_live_and_updates_the_stored_price(client, db_session, monkeypatch):
    db_session.add(Stock(ticker="EXAMPLE.NS", name="Example Foods", price=100.0, previous_close=100.0))
    await db_session.commit()
    calls = []
    at = datetime(2030, 1, 2, 9, 45, tzinfo=UTC)

    def bar(ticker):
        calls.append(ticker)
        return (103.0, at)
    monkeypatch.setattr(lq, "_latest_bar", bar)

    resp = await client.get("/api/v1/stocks/EXAMPLE.NS/quote", headers=await _headers(client))
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["price"] == 103.0 and body["change_pct"] == 3.0 and body["live"] is True
    assert body["as_of"].startswith("2030-01-02T09:45") and body["minutes_old"] < 0  # a test bar from the future
    db_session.expire_all()
    assert (await db_session.get(Stock, "EXAMPLE.NS")).price == 103.0  # the rest of the app sees it too

    await client.get("/api/v1/stocks/EXAMPLE.NS/quote", headers=await _headers(client))
    assert calls == ["EXAMPLE.NS"]  # within 15 s: served from the cache, one Yahoo call


@pytest.mark.asyncio
async def test_without_a_fresh_quote_it_says_so(client, db_session, monkeypatch):
    db_session.add(Stock(ticker="EXAMPLE.NS", name="Example Foods", price=100.0, previous_close=98.0))
    await db_session.commit()
    monkeypatch.setattr(lq, "_latest_bar", lambda t: None)  # Yahoo down
    body = (await client.get("/api/v1/stocks/EXAMPLE.NS/quote", headers=await _headers(client))).json()
    assert body["live"] is False and body["price"] == 100.0 and body["change_pct"] == 2.04
    assert (await client.get("/api/v1/stocks/NOPE.NS/quote", headers=await _headers(client))).status_code == 404


@pytest.mark.asyncio
async def test_the_assistant_tool_gives_the_live_price(db_session, monkeypatch):
    db_session.add(Stock(ticker="EXAMPLE.NS", name="Example Foods", price=100.0, previous_close=100.0))
    await db_session.commit()
    monkeypatch.setattr(lq, "_latest_bar", lambda t: (101.5, datetime(2030, 1, 2, 9, 45, tzinfo=UTC)))
    out = await chat_api._run_tool("live_price", {"ticker": "EXAMPLE.NS"}, {"id": "1"}, db_session, None, "t")
    assert out["price"] == 101.5 and out["live"] is True
    assert "live_price" in [t["function"]["name"] for t in chat_api.TOOLS]
    assert "quote field's own words" in chat_api.SYSTEM_PROMPT


@pytest.mark.asyncio
async def test_the_quote_wording_says_live_or_last_traded_in_ist(db_session, monkeypatch):
    from datetime import timedelta

    db_session.add(Stock(ticker="EXAMPLE.NS", name="Example Foods", price=100.0, previous_close=100.0))
    await db_session.commit()
    now = datetime.now(UTC)
    monkeypatch.setattr(lq, "_latest_bar", lambda t: (101.0, now - timedelta(minutes=2)))
    fresh = await lq.live_quote(db_session, "EXAMPLE.NS")
    assert fresh["quote"].startswith("live at ") and fresh["quote"].endswith(" IST")

    lq._cache.clear()
    closed_at = datetime(2030, 1, 2, 9, 59, tzinfo=UTC)  # 15:29 IST
    monkeypatch.setattr(lq, "_latest_bar", lambda t: (101.0, closed_at))
    old = await lq.live_quote(db_session, "EXAMPLE.NS")
    assert old["quote"] in ("live at 15:29 IST", "last traded at 15:29 IST on 02 Jan")  # future bar in a test
    monkeypatch.setattr(lq, "datetime", type("D", (), {"now": staticmethod(lambda tz=None: closed_at + timedelta(hours=3))}))
    lq._cache.clear()
    assert (await lq.live_quote(db_session, "EXAMPLE.NS"))["quote"] == "last traded at 15:29 IST on 02 Jan"
