"""Plan options, insurer ranking, family plan, calculators and catalogue give exactly ShieldIQ's output.
fixtures/protection_shieldiq_plans.json is ShieldIQ's own output for the eight households in protection_shieldiq.json."""

import json
from pathlib import Path

import pytest

from app.services import protection_plans as plans
from app.services.protection import (
    ProtectionProfile,
    build_strategy,
    calculate_hlv,
    income_to_replace,
    plan_health_cover,
)
from app.tests.test_protection import CASES, same, snake

GOLDEN = snake(json.loads((Path(__file__).parent / "fixtures" / "protection_shieldiq_plans.json").read_text()))


@pytest.mark.parametrize("name", sorted(CASES))
def test_options_ranking_and_family_match_shieldiq(name):
    profile = ProtectionProfile(**snake(CASES[name]["profile"]))
    s = build_strategy(profile)
    want = GOLDEN["households"][name]
    same(plans.options_for(profile, s), want["options"], "options")
    same(plans.rank_insurers(profile, s), want["ranking"], "ranking")
    same(plans.plan_family(profile, s), want["family"], "family")


def test_catalogue_and_compare_match_shieldiq():
    same(plans.catalog(), GOLDEN["catalog"], "catalog")
    same(plans.compare(["TL-BASIC", "HL-COMPREHENSIVE", "ci-rider"]), GOLDEN["compare"], "compare")


def test_calculators_match_shieldiq():
    for case in GOLDEN["hlv"]:
        i = case["input"]
        got = calculate_hlv(i["income"], i["years"], i["inflation"], i.get("existing_cover", 0),
                            income_to_replace(i["income"], i.get("spouse_income", 0), i.get("monthly_expenses", 0) * 12))
        same(got, case["result"], "hlv")
    for case in GOLDEN["risk"]:
        same(plans.simulate_risk(**case["input"]), case["result"], f"risk {case['input']['scenario']}")
    for case in GOLDEN["health"]:
        i = case["input"]
        same(plan_health_cover(i["adults"], i["children"], i["city_tier"], i["existing_cover"], i["risks"], i["eldest_age"], i["employer_cover"]),
             case["result"], "health")


@pytest.mark.asyncio
async def test_plan_family_catalogue_calculator_and_snapshot_endpoints(client):
    base = "/api/v1/protection"
    for path in ("/options", "/family", "/catalog", "/snapshots"):
        assert (await client.get(base + path)).status_code in (401, 403)
    login = await client.post("/api/v1/auth/login", json={"email": "test@quantara.com", "password": "password"})
    h = {"Authorization": f"Bearer {login.json()['access_token']}"}

    assert (await client.get(base + "/options", headers=h)).status_code == 409  # nothing saved yet
    assert (await client.post(base + "/snapshots", headers=h, json={"name": "x"})).status_code == 409
    name = "family_one_income_home_loan"
    await client.put(base, headers=h, json=snake(CASES[name]["profile"]))

    options = (await client.get(base + "/options", headers=h)).json()
    assert [t["recommended_id"] for t in options["types"]] == [t["recommended_id"] for t in GOLDEN["households"][name]["options"]]
    assert options["insurers"]["life"][0]["insurer"] == GOLDEN["households"][name]["ranking"]["life"][0]["insurer"]
    assert options["insurers"]["source"]["publisher"] == "IRDAI" and len(options["insurers"]["general_health"]) == 14
    family = (await client.get(base + "/family", headers=h)).json()
    assert family["total_annual_premium"] == GOLDEN["households"][name]["family"]["total_annual_premium"]

    assert len((await client.get(base + "/catalog", headers=h)).json()) == 16
    assert (await client.get(base + "/catalog/tl-basic", headers=h)).json()["title"] == "Pure Level Term"
    assert (await client.get(base + "/catalog/nope", headers=h)).status_code == 404
    assert (await client.post(base + "/compare", headers=h, json={"ids": ["TL-BASIC", "TL-ROP"]})).json()["compared_count"] == 2

    life = (await client.post(base + "/calculators/life", headers=h, json={"income": 1800000, "years": 28, "inflation": 6})).json()
    assert life == pytest.approx(GOLDEN["hlv"][0]["result"])
    risk = GOLDEN["risk"][1]
    assert (await client.post(base + "/calculators/risk", headers=h, json=risk["input"])).json()["shortfall_amount"] == risk["result"]["shortfall_amount"]
    assert (await client.post(base + "/calculators/health", headers=h, json={"adults": 0, "children": 0, "city_tier": "Tier 1 (Metro)"})).status_code == 422

    snap = (await client.post(base + "/snapshots", headers=h, json={"name": "Before buying term"})).json()
    assert snap["score"] == snake(CASES[name]["result"])["score"] and snap["name"] == "Before buying term"
    assert [x["id"] for x in (await client.get(base + "/snapshots", headers=h)).json()] == [snap["id"]]
    assert (await client.delete(f"{base}/snapshots/{snap['id']}", headers=h)).status_code == 204
    assert (await client.delete(f"{base}/snapshots/{snap['id']}", headers=h)).status_code == 404
