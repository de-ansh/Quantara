from datetime import date, datetime

import pandas as pd
import pytest
from httpx import AsyncClient

from app.core.clock import utcnow
from app.models.stock import Stock
from app.services import dividends, price_service, stock_lookup

TODAY = date(2026, 11, 30)


def test_trailing_keeps_the_last_365_days():
    history = [(date(2025, 11, 30), 9.0), (date(2025, 12, 1), 2.0), (date(2026, 6, 1), 3.0), (date(2026, 12, 5), 4.0)]
    assert dividends.trailing(history, TODAY) == [(date(2025, 12, 1), 2.0), (date(2026, 6, 1), 3.0)]


def test_upcoming_reads_cash_dividends_on_held_stocks_not_yet_ex():
    rows = [
        {"symbol": "AAA", "subject": "Interim Dividend - Rs 9.50 Per Share", "exDate": "05-Dec-2026"},
        {"symbol": "AAA", "subject": "Dividend - Re 1 Per Share", "exDate": "29-Nov-2026"},  # already ex
        {"symbol": "BBB", "subject": "Bonus 1:1", "exDate": "06-Dec-2026"},  # not cash
        {"symbol": "CCC", "subject": "Dividend - Rs 2 Per Share", "exDate": "02-Dec-2026"},  # not held
        {"symbol": "BBB", "subject": "Final Dividend - Rs 4 Per Share", "exDate": "01-Dec-2026"},
    ]
    got = dividends.parse_upcoming(rows, {"AAA.NS", "BBB.NS"}, TODAY)
    assert [(t, ex.isoformat(), v) for t, ex, v, _ in got] == [("BBB.NS", "2026-12-01", 4.0), ("AAA.NS", "2026-12-05", 9.5)]


def test_fetch_reads_the_dividend_column_per_ticker(monkeypatch):
    days = pd.to_datetime(["2026-02-04", "2026-05-27", "2026-08-10"])
    columns = pd.MultiIndex.from_product([["Close", "Dividends"], ["AAA.NS", "BBB.NS"]])
    frame = pd.DataFrame([[10, 20, 6.5, 0], [11, 21, 0, 0], [12, 22, 8.0, 0]], index=days, columns=columns)
    monkeypatch.setattr("yfinance.download", lambda *a, **k: frame)
    got = dividends.fetch_dividends(["AAA.NS", "BBB.NS", "GONE.NS"])
    assert got == {"AAA.NS": [(date(2026, 2, 4), 6.5), (date(2026, 8, 10), 8.0)], "BBB.NS": []}


@pytest.mark.asyncio
async def test_dividends_endpoint_adds_up_income_and_upcoming(client: AsyncClient, db_session, monkeypatch):
    monkeypatch.setattr(price_service, "fetch_quotes", lambda tickers: {})
    monkeypatch.setattr(stock_lookup, "last_close", lambda t: None)
    now = utcnow()
    db_session.add_all([
        Stock(ticker="AAA.NS", name="Example A", sector="Banks", price=100.0, price_updated_at=now),
        Stock(ticker="BBB.NS", name="Example B", sector="Energy", price=50.0, price_updated_at=now),
    ])
    await db_session.commit()
    dividends._cache.clear()
    today = date.today()
    monkeypatch.setattr(dividends, "fetch_dividends", lambda tickers: {
        "AAA.NS": [(today.replace(day=1), 3.0), (date(today.year - 2, 1, 1), 50.0)], "BBB.NS": []})

    async def upcoming(held, day):
        return [("AAA.NS", day, 2.0, "Interim Dividend - Rs 2 Per Share")]
    monkeypatch.setattr("app.api.v1.portfolio.upcoming_dividends", upcoming)

    login = await client.post("/api/v1/auth/login", json={"email": "test@quantara.com", "password": "password"})
    headers = {"Authorization": f"Bearer {login.json()['access_token']}"}
    for name in ("One", "Two"):
        await client.post("/api/v1/portfolio/", headers=headers, json={"name": name, "positions": [
            {"ticker": "AAA.NS", "weight": 0.5, "shares": 10, "cost_basis": 60},
            {"ticker": "BBB.NS", "weight": 0.5, "shares": 10, "cost_basis": 50}]})
    body = (await client.get("/api/v1/portfolio/dividends", headers=headers)).json()
    assert [(p["ticker"], p["shares"], p["per_share"], p["income"], p["yield_pct"]) for p in body["payers"]] == [
        ("AAA.NS", 20, 3.0, 60.0, 3.0)]
    # ₹60 on ₹3,000 of stocks today, ₹2,200 cost
    assert body["totals"] == [{"currency": "INR", "income": 60.0, "yield_pct": 2.0, "yield_on_cost": 2.73}]
    assert body["non_payers"] == ["Example B"]
    assert body["upcoming"][0]["amount"] == 40.0 and body["funds"] == 0
    assert (await client.get("/api/v1/portfolio/dividends")).status_code in (401, 403)


@pytest.mark.asyncio
async def test_history_is_cached_and_survives_yahoo_failing(monkeypatch):
    dividends._cache.clear()
    calls = []
    monkeypatch.setattr(dividends, "fetch_dividends", lambda t: calls.append(t) or {"AAA.NS": [(TODAY, 1.0)]})
    first = datetime(2026, 11, 30, 9)
    assert await dividends.dividend_history(["AAA.NS"], first) == {"AAA.NS": [(TODAY, 1.0)]}
    await dividends.dividend_history(["AAA.NS"], first.replace(hour=12))
    assert len(calls) == 1

    def down(t):
        raise RuntimeError("down")
    monkeypatch.setattr(dividends, "fetch_dividends", down)
    assert await dividends.dividend_history(["AAA.NS"], first.replace(day=29, month=12)) == {"AAA.NS": [(TODAY, 1.0)]}
