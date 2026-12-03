"""The protection engine gives exactly ShieldIQ's figures. fixtures/protection_shieldiq.json is ShieldIQ's own
buildStrategy output for eight made-up households (one and two incomes, parents, conditions, surcharge, old profiles)."""

import json
import re
from pathlib import Path

import pytest

from app.services.protection import ProtectionProfile, build_strategy, inr, jround

CASES = json.loads((Path(__file__).parent / "fixtures" / "protection_shieldiq.json").read_text())


def snake(value):
    """ShieldIQ's camelCase keys as this engine's snake_case; localisation params aren't ported."""
    if isinstance(value, dict):
        return {re.sub(r"([A-Z])", r"_\1", k).lower(): snake(v) for k, v in value.items() if k != "params"}
    if isinstance(value, list):
        return [snake(v) for v in value]
    return value


def same(got, want, path="result"):
    if isinstance(want, dict):
        assert isinstance(got, dict) and set(got) == set(want), f"{path}: keys {sorted(set(got) ^ set(want))}"
        for k in want:
            same(got[k], want[k], f"{path}.{k}")
    elif isinstance(want, list):
        assert isinstance(got, list) and len(got) == len(want), f"{path}: {got} != {want}"
        for i, (g, w) in enumerate(zip(got, want, strict=True)):
            same(g, w, f"{path}[{i}]")
    elif isinstance(want, (int, float)) and not isinstance(want, bool):
        assert got == pytest.approx(want, abs=1e-6), f"{path}: {got} != {want}"
    else:
        assert got == want, f"{path}: {got!r} != {want!r}"


@pytest.mark.parametrize("name", sorted(CASES))
def test_matches_shieldiq(name):
    case = snake(CASES[name])
    same(build_strategy(ProtectionProfile(**case["profile"])), case["result"])


def test_helpers_match_javascript():
    assert jround(2.5) == 3 and jround(-2.5) == -2 and jround(1250, 100) == 1300  # JS Math.round, not banker's
    assert inr(26800000) == "₹2.68 Cr" and inr(4500000) == "₹45.0L" and inr(42800) == "₹42,800" and inr(999) == "₹999"


@pytest.mark.asyncio
async def test_protection_api_saves_the_profile_and_offers_what_quantara_knows(client, db_session):
    from datetime import date, timedelta

    from sqlalchemy import select

    from app.models.user import User

    url = "/api/v1/protection"
    assert (await client.get(url)).status_code in (401, 403)
    login = await client.post("/api/v1/auth/login", json={"email": "test@quantara.com", "password": "password"})
    headers = {"Authorization": f"Bearer {login.json()['access_token']}"}
    await client.put("/api/v1/portfolio/retirement-goal", headers=headers, json={
        "age": 34, "retire_age": 60, "life_age": 85, "expense": 70000, "inflation": 6, "pre_return": 12,
        "post_return": 8, "monthly_now": 10000})

    empty = (await client.get(url, headers=headers)).json()
    assert empty["profile"] is None and empty["strategy"] is None
    assert empty["suggested"] == {"age": 34, "monthly_expenses": 70000, "liquid_savings": None}  # no portfolios yet

    profile = CASES["family_one_income_home_loan"]["profile"]
    saved = (await client.put(url, headers=headers, json=snake(profile))).json()
    want = snake(CASES["family_one_income_home_loan"]["result"])
    assert saved["strategy"]["life"]["gap"] == want["life"]["gap"] and saved["strategy"]["score"] == want["score"]
    assert (await client.put(url, headers=headers, json={**snake(profile), "age": 12})).status_code == 422

    # A year on, the profile reads back a year older
    user = (await db_session.execute(select(User).where(User.email == "test@quantara.com"))).scalar_one()
    user.protection_profile = {**user.protection_profile, "saved_on": (date.today() - timedelta(days=366)).isoformat()}
    await db_session.commit()
    later = (await client.get(url, headers=headers)).json()
    assert later["profile"]["age"] == profile["age"] + 1 and later["strategy"]["life"]["gap"] != want["life"]["gap"]

    assert (await client.delete(url, headers=headers)).status_code == 204
    assert (await client.get(url, headers=headers)).json()["profile"] is None
