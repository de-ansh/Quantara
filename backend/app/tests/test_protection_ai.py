"""The AI side of cover planning: strict JSON in, figures and arithmetic from the engine, cached, and safe on bad input."""

import json
from types import SimpleNamespace

import pytest
import pytest_asyncio
from redis.asyncio import Redis

from app.core.config import settings
from app.services import protection_ai as ai
from app.tests.test_protection import CASES, snake

PLAN = {"summary": "Close the life gap first.", "watchouts": [],
        "priorities": [{"title": "Term cover", "action": "Buy ₹2.6 Cr of term cover", "rationale": "Your family relies on you", "urgency": "high"}]}
POLICY = {"is_insurance_policy": True, "policy_name": "Example Term Plan", "insurer": "Example Life", "policy_type": "term_life",
          "sum_assured": 10000000, "annual_premium": 12000, "policy_term_years": 30, "plain_summary": "Pays on death.",
          "key_benefits": ["Lump sum"], "exclusions": ["Suicide in year one"], "waiting_periods": [], "sub_limits": [], "red_flags": []}


@pytest_asyncio.fixture
async def openai(monkeypatch):
    """A fake OpenAI client that answers from `answers` in turn and records each request."""
    calls: list[dict] = []
    answers: list[str] = []

    class Completions:
        async def create(self, **kw):
            calls.append(kw)
            return SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content=answers.pop(0)))])

    monkeypatch.setattr(ai, "AsyncOpenAI", lambda **kw: SimpleNamespace(chat=SimpleNamespace(completions=Completions())))
    r = Redis.from_url(settings.redis_url)
    yield SimpleNamespace(calls=calls, answers=answers)
    async for key in r.scan_iter("protection:ai:*"):
        await r.delete(key)
    await r.aclose()


def test_schemas_are_strict_all_the_way_down():
    def check(s):
        if "properties" in s:
            assert s["additionalProperties"] is False and set(s["required"]) == set(s["properties"])
            for v in s["properties"].values():
                check(v)
        if "items" in s:
            check(s["items"])
    for schema in (ai.PLAN_SCHEMA, ai.EXPLAIN_SCHEMA, ai.DRAFT_SCHEMA, ai.POLICY_SCHEMA):
        check(ai._strict(schema))
    assert set(ai.DRAFT_SCHEMA["properties"]) == set(ai.ProfileDraft.model_fields)  # every field the model returns is checked
    assert set(ai.POLICY_SCHEMA["properties"]) == set(ai.PolicyTerms.model_fields)


async def _login(client):
    login = await client.post("/api/v1/auth/login", json={"email": "test@quantara.com", "password": "password"})
    return {"Authorization": f"Bearer {login.json()['access_token']}"}


@pytest.mark.asyncio
async def test_written_plan_is_cached_and_a_bad_answer_is_a_clean_error(client, openai):
    h = await _login(client)
    assert (await client.post("/api/v1/protection/ai/plan", headers=h)).status_code == 409  # nothing saved
    await client.put("/api/v1/protection", headers=h, json=snake(CASES["family_one_income_home_loan"]["profile"]))
    openai.answers.append(json.dumps(PLAN))
    first = (await client.post("/api/v1/protection/ai/plan", headers=h)).json()
    again = (await client.post("/api/v1/protection/ai/plan", headers=h)).json()
    assert first == again and first["priorities"][0]["urgency"] == "high" and len(openai.calls) == 1  # second from cache
    sent = openai.calls[0]
    assert sent["store"] is False and sent["response_format"]["json_schema"]["strict"] is True
    assert '"gap": 25911873' in sent["messages"][0]["content"]  # the engine's figures, given to the model

    openai.answers.append('{"age": "thirty"')  # broken JSON and the wrong type
    bad = await client.post("/api/v1/protection/ai/describe", headers=h, json={"description": "I am 34, earn 18L, married"})
    assert bad.status_code == 502 and "unavailable" in bad.json()["detail"]


@pytest.mark.asyncio
async def test_describe_returns_a_draft_to_review(client, openai):
    h = await _login(client)
    draft = dict.fromkeys(ai.DRAFT_SCHEMA["properties"]) | {
        "age": 34, "income": 1800000, "marital_status": "Married", "dependent_details": [{"relation": "child", "age": 3}],
        "employer_benefits": ["Group Health"], "lifestyle_risks": [], "health_conditions": ["asthma"], "notes": ["City not given"]}
    openai.answers.append(json.dumps(draft))
    got = (await client.post("/api/v1/protection/ai/describe", headers=h, json={"description": "I'm 34, earn 18L, married, one kid of 3"})).json()
    assert got["income"] == 1800000 and got["dependent_details"] == [{"relation": "child", "age": 3}] and got["city_tier"] is None
    assert "18L" in openai.calls[0]["messages"][0]["content"]
    assert (await client.post("/api/v1/protection/ai/describe", headers=h, json={"description": "short"})).status_code == 422


@pytest.mark.asyncio
async def test_policy_pdf_is_checked_read_and_measured_against_the_gap(client, openai):
    h = await _login(client)
    url = "/api/v1/protection/ai/policy"
    assert (await client.post(url, headers=h, files={"file": ("x.pdf", b"not a pdf", "application/pdf")})).status_code == 422
    assert (await client.post(url, headers=h, files={"file": ("x.pdf", b"%PDF" + b"0" * (10 * 1024 * 1024), "application/pdf")})).status_code == 413
    await client.put("/api/v1/protection", headers=h, json=snake(CASES["family_one_income_home_loan"]["profile"]))
    openai.answers.append(json.dumps(POLICY))
    got = (await client.post(url, headers=h, files={"file": ("term.pdf", b"%PDF-1.7 example", "application/pdf")})).json()
    assert got["terms"]["policy_name"] == "Example Term Plan"
    # 1 Cr against the 2.59 Cr life gap: computed here, not by the model
    assert got["fit"] == {"category": "life", "gap": 25911873, "covers_pct": 39, "remaining_gap": 15911873,
                          "summary": "If this is new cover, it closes 39% of your ₹2.59 Cr life gap, leaving ₹1.59 Cr."}
    part = openai.calls[0]["messages"][0]["content"][1]
    assert part["type"] == "file" and part["file"]["file_data"].startswith("data:application/pdf;base64,")


@pytest.mark.asyncio
async def test_my_cover_gives_the_assistant_the_plan_or_says_none_is_saved(db_session):
    from sqlalchemy import select

    from app.api.v1.protection import my_cover
    from app.core.dependencies import user_dict
    from app.models.user import User

    user = (await db_session.execute(select(User))).scalars().first()
    assert "no household details" in (await my_cover(user_dict(user), db_session))["note"]
    user.protection_profile = snake(CASES["dual_income_parents"]["profile"])
    await db_session.commit()
    got = await my_cover(user_dict(user), db_session)
    assert len(got["plan_types"]) == 4 and got["insurers"]["life"][0]["rank"] == 1 and "parents" in got["insurers"]["adjustments"]
    assert any(p["id"] == "parents-health" for p in got["family"]["policies"])
