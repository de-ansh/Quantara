"""Daily portfolio values and the return chart drawn from them."""

from datetime import UTC, date, datetime

import pytest
from sqlalchemy import select

from app.models.mutual_fund import MutualFund
from app.models.portfolio import Portfolio, PortfolioFund, PortfolioPosition, PortfolioValue
from app.models.stock import Stock
from app.models.user import User
from app.services import portfolio_history
from app.services.portfolio_history import benchmark_index, growth_index, snapshot_values

WEDNESDAY = datetime(2026, 12, 9, 12, 0, tzinfo=UTC)
SATURDAY = datetime(2026, 12, 12, 12, 0, tzinfo=UTC)


def test_money_added_is_not_counted_as_a_gain():
    d = [date(2026, 12, n) for n in (1, 2, 3)]
    # day 2: +10% on 1,000; day 3: 500 more bought and the 1,600 holding is flat
    points = [(d[0], 1000.0, 1000.0), (d[1], 1100.0, 1000.0), (d[2], 1600.0, 1500.0)]
    assert [round(g, 2) for g in growth_index(points)] == [100.0, 110.0, 110.0]
    assert growth_index([]) == []


def test_benchmark_takes_the_last_close_on_or_before_each_day():
    days = [date(2026, 12, 4), date(2026, 12, 5), date(2026, 12, 8)]
    closes = {date(2026, 12, 4): 200.0, date(2026, 12, 8): 210.0}  # no close on the 5th
    assert benchmark_index(days, closes) == [100.0, 100.0, 105.0]
    assert benchmark_index(days, {}) == [None, None, None]


async def _portfolio(db_session, name="Main", user_id=None):
    user_id = user_id or (await db_session.execute(select(User))).scalars().first().id
    pf = Portfolio(user_id=user_id, name=name)
    db_session.add(pf)
    return pf


@pytest.mark.asyncio
async def test_snapshot_writes_todays_value_and_rewrites_it_later_in_the_day(db_session):
    db_session.add_all([Stock(ticker="EXLABS.NS", name="Example Labs", price=100.0), Stock(ticker="NOPRICE.NS", name="No price"),
                        Stock(ticker="EXUS", name="Example US", price=50.0),
                        MutualFund(scheme_code=900001, name="Example Fund - Direct Plan - Growth", nav=20.0, nav_date=WEDNESDAY.date())])
    pf = await _portfolio(db_session)
    pf.positions.extend([PortfolioPosition(ticker="EXLABS.NS", weight=0.5, shares=10, cost_basis=80),
                         PortfolioPosition(ticker="NOPRICE.NS", weight=0.2, shares=5, cost_basis=10),  # not counted: no price
                         PortfolioPosition(ticker="EXUS", weight=0.3, shares=2, cost_basis=40)])
    pf.funds.append(PortfolioFund(scheme_code=900001, units=50, cost_basis=18))
    await db_session.commit()

    assert await snapshot_values(db_session, SATURDAY) == 0  # nothing trades at weekends
    assert await snapshot_values(db_session, WEDNESDAY) == 2  # INR and USD
    stock = (await db_session.execute(select(Stock).where(Stock.ticker == "EXLABS.NS"))).scalar_one()
    stock.price = 110.0
    await db_session.commit()
    await snapshot_values(db_session, WEDNESDAY)

    rows = {r.currency: r for r in (await db_session.execute(select(PortfolioValue))).scalars()}
    assert (rows["INR"].market_value, rows["INR"].cost_value) == (10 * 110 + 50 * 20, 10 * 80 + 50 * 18)
    assert (rows["USD"].market_value, rows["USD"].cost_value) == (100.0, 80.0)


@pytest.mark.asyncio
async def test_value_history_sums_portfolios_and_is_private(client, db_session, monkeypatch):
    from app.tests.test_access_controls import _auth_headers

    async def closes(currency, since):
        return {date(2026, 12, 1): 100.0, date(2026, 12, 2): 102.0}

    monkeypatch.setattr(portfolio_history, "benchmark_closes", closes)
    stranger = User(email="other@example.com", hashed_password="x")
    db_session.add(stranger)
    await db_session.flush()
    a, b = await _portfolio(db_session, "A"), await _portfolio(db_session, "B")
    theirs = await _portfolio(db_session, "Theirs", user_id=stranger.id)
    await db_session.flush()
    for pf, v in ((a, 1000.0), (b, 500.0), (theirs, 9e6)):
        db_session.add_all([PortfolioValue(portfolio_id=pf.id, day=date(2026, 12, 1), currency="INR", market_value=v, cost_value=v),
                            PortfolioValue(portfolio_id=pf.id, day=date(2026, 12, 2), currency="INR", market_value=v * 1.1, cost_value=v)])
    await db_session.commit()
    headers = await _auth_headers(client)

    [series] = (await client.get("/api/v1/portfolio/value-history", headers=headers)).json()
    assert series["currency"] == "INR" and series["benchmark"] == "Nifty 50"
    assert [p["value"] for p in series["points"]] == [1500.0, 1650.0]  # a stranger's portfolio isn't included
    assert [p["growth"] for p in series["points"]] == [100.0, 110.0]
    assert [p["benchmark"] for p in series["points"]] == [100.0, 102.0]

    one = (await client.get(f"/api/v1/portfolio/value-history?portfolio_id={b.id}", headers=headers)).json()
    assert one[0]["points"][0]["value"] == 500.0
    assert (await client.get(f"/api/v1/portfolio/value-history?portfolio_id={theirs.id}", headers=headers)).status_code == 404
    assert (await client.get("/api/v1/portfolio/value-history")).status_code == 401
