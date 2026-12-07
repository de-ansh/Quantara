"""Mutual funds from a CAMS/KFintech consolidated account statement."""

import pytest

from app.core.clock import utcnow
from app.models.mutual_fund import MutualFund
from app.services import cas_import
from app.services.cas_import import CasError, holdings

# casparser's dict output, trimmed to what the import reads (names made up)
CAS = {"folios": [
    {"folio": "1/1", "amc": "Example AMC", "schemes": [
        {"scheme": "Example Flexi Cap Fund - Direct Growth", "isin": "INF000A01AA1", "close": "100.000",
         "valuation": {"cost": "10000.00", "value": "13000", "nav": "130"}},
        {"scheme": "Example Liquid Fund - Direct Growth", "isin": "INF000A01BB2", "close": "0.000",
         "valuation": {"cost": "0", "value": "0", "nav": "10"}},  # fully redeemed: left out
    ]},
    {"folio": "2/1", "amc": "Example AMC", "schemes": [
        {"scheme": "Example Flexi Cap Fund - Direct Growth", "isin": "INF000A01AA1", "close": "50.000",
         "valuation": {"cost": "8000.00", "value": "6500", "nav": "130"}},  # same fund, second folio
        {"scheme": "Example Gold Fund - Direct Growth", "isin": "INF000A01CC3", "close": "20.000",
         "valuation": {"cost": None, "value": "400", "nav": "20"}},  # a summary statement has no cost
    ]},
]}


def test_holdings_add_up_folios_and_skip_redeemed_schemes():
    rows = {r["isin"]: r for r in holdings(CAS)}
    assert set(rows) == {"INF000A01AA1", "INF000A01CC3"}
    assert rows["INF000A01AA1"]["units"] == 150.0 and rows["INF000A01AA1"]["cost_basis"] == 120.0  # 18,000 / 150
    assert rows["INF000A01CC3"]["cost_basis"] == 0.0


def test_oversized_files_are_refused_before_parsing():
    with pytest.raises(CasError, match="over 10 MB"):
        cas_import.read_cas(b"x" * (cas_import.MAX_BYTES + 1), "pw")


@pytest.mark.asyncio
async def test_cas_endpoint_matches_schemes_and_explains_the_rest(client, db_session, monkeypatch):
    db_session.add(MutualFund(scheme_code=120001, name="Example Flexi Cap Fund - Direct Plan - Growth",
                              isin="INF000A01AA1", nav=130.0, nav_date=utcnow().date()))
    await db_session.commit()
    seen = {}

    def fake_read(data, password):
        seen["password"] = password
        if password == "wrong":
            raise CasError("Wrong password.")
        return CAS

    monkeypatch.setattr(cas_import, "read_cas", fake_read)
    login = await client.post("/api/v1/auth/login", json={"email": "test@quantara.com", "password": "password"})
    headers = {"Authorization": f"Bearer {login.json()['access_token']}"}
    files = {"file": ("cas.pdf", b"%PDF-1.7 example", "application/pdf")}

    resp = await client.post("/api/v1/portfolio/funds/cas", headers=headers, files=files, data={"password": "ABCDE1234F"})
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["funds"] == [{"scheme_code": 120001, "name": "Example Flexi Cap Fund - Direct Plan - Growth", "units": 150.0, "cost_basis": 120.0}]
    assert len(body["skipped"]) == 1 and "Example Gold Fund" in body["skipped"][0]
    assert seen["password"] == "ABCDE1234F"

    bad = await client.post("/api/v1/portfolio/funds/cas", headers=headers, files=files, data={"password": "wrong"})
    assert bad.status_code == 422 and bad.json()["detail"] == "Wrong password."
