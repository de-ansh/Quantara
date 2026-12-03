"""Insurance cover planning: the household's details in, its life, health, critical-illness and accident cover needs,
gaps, prices and findings out (app.services.protection). What Quantara already knows is offered as a starting point."""

import secrets
from datetime import date
from typing import Any, Literal

from fastapi import APIRouter, File, HTTPException, UploadFile, status
from openai.types.chat import ChatCompletionToolParam
from pydantic import BaseModel, Field
from sqlalchemy import select

from app.api.v1.portfolio import _merged
from app.core.dependencies import CurrentUser, DBSession, RedisClient, enforce_rate_limit
from app.core.logging import get_logger
from app.models.portfolio import Portfolio
from app.models.user import User
from app.services import protection_ai as ai
from app.services import protection_plans as plans
from app.services.protection import (
    CityTier,
    ProtectionProfile,
    build_strategy,
    calculate_hlv,
    income_to_replace,
    plan_health_cover,
)

router = APIRouter()
logger = get_logger(__name__)


class Suggested(BaseModel):
    """Values Quantara already has, to start the form from; null where it has none."""
    age: int | None = Field(None, description="from the retirement goal")
    monthly_expenses: float | None = Field(None, description="from the retirement goal")
    liquid_savings: float | None = Field(None, description="today's value of your rupee holdings across portfolios")


class Protection(BaseModel):
    profile: ProtectionProfile | None = Field(None, description="null until saved")
    saved_on: date | None = None
    suggested: Suggested
    strategy: dict[str, Any] | None = Field(None, description="the cover plan for the saved profile; null until saved")


def _years_since(day: date) -> int:
    return (date.today() - day).days * 4 // 1461  # whole years, leap days included


async def _suggested(db: Any, user: User) -> Suggested:
    portfolios = (await db.execute(select(Portfolio).where(Portfolio.user_id == user.id))).scalars().all()
    holdings, _ = await _merged(db, portfolios)
    invested = sum(h.market_value if h.market_value is not None else h.cost_value for h in holdings if h.currency == "INR")
    goal = user.retirement_goal or {}
    age = goal.get("age")
    if age is not None and goal.get("saved_on"):
        age = min(int(age) + _years_since(date.fromisoformat(goal["saved_on"])), int(goal.get("retire_age", 100)))
    return Suggested(age=age, monthly_expenses=goal.get("expense"), liquid_savings=round(invested) if holdings else None)


async def _user(db: Any, current_user: dict) -> User:
    user: User | None = await db.get(User, int(current_user["id"]))
    if user is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")
    return user


def _saved(user: User) -> tuple[ProtectionProfile, date | None] | None:
    if not user.protection_profile:
        return None
    saved = dict(user.protection_profile)
    saved_on = date.fromisoformat(saved.pop("saved_on")) if saved.get("saved_on") else None
    profile = ProtectionProfile(**saved)
    if saved_on:  # read back a year older for each year since it was saved
        profile.age = min(80, profile.age + _years_since(saved_on))
    return profile, saved_on


async def _profile(db: Any, current_user: dict) -> tuple[User, ProtectionProfile]:
    user = await _user(db, current_user)
    found = _saved(user)
    if found is None:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Save your household details on the Insurance cover page first")
    return user, found[0]


@router.get("", response_model=Protection)
async def get_protection(current_user: CurrentUser, db: DBSession) -> Protection:
    """Your saved household details, the cover plan they give, and what Quantara can fill in for you."""
    user = await _user(db, current_user)
    suggested = await _suggested(db, user)
    found = _saved(user)
    if found is None:
        return Protection(suggested=suggested)
    profile, saved_on = found
    return Protection(profile=profile, saved_on=saved_on, suggested=suggested, strategy=build_strategy(profile))


@router.put("", response_model=Protection)
async def save_protection(body: ProtectionProfile, current_user: CurrentUser, db: DBSession) -> Protection:
    user = await _user(db, current_user)
    user.protection_profile = {**body.model_dump(mode="json"), "saved_on": date.today().isoformat()}
    await db.commit()
    return Protection(profile=body, saved_on=date.today(), suggested=await _suggested(db, user), strategy=build_strategy(body))


@router.delete("", status_code=status.HTTP_204_NO_CONTENT)
async def forget_protection(current_user: CurrentUser, db: DBSession) -> None:
    user = await _user(db, current_user)
    user.protection_profile = None
    await db.commit()


@router.get("/options")
async def plan_options(current_user: CurrentUser, db: DBSession) -> dict[str, Any]:
    """Four ways to buy each cover type, priced for your household with one recommended, and insurers ranked on their
    IRDAI claim records for your household."""
    _, profile = await _profile(db, current_user)
    s = build_strategy(profile)
    d = plans.data()
    return {"types": plans.options_for(profile, s),
            "insurers": {"source": d["source"], **plans.rank_insurers(profile, s), "general_health": d["general_health"]},
            "disclaimer": "Plan types with indicative premiums from rate tables, not insurer quotes. Insurer claim records are "
                          "official IRDAI figures; get actual quotes before buying."}


@router.get("/family")
async def family_plan(current_user: CurrentUser, db: DBSession) -> dict[str, Any]:
    """What each person in your household should hold, how to buy it, and what it costs."""
    _, profile = await _profile(db, current_user)
    return plans.plan_family(profile, build_strategy(profile))


@router.get("/catalog")
async def catalog(current_user: CurrentUser) -> list[dict[str, Any]]:
    """Every plan type, priced for a reference household (a married 35-year-old in a metro on ₹20L a year)."""
    return plans.catalog()


@router.get("/catalog/{plan_id}")
async def catalog_plan(plan_id: str, current_user: CurrentUser) -> dict[str, Any]:
    found = next((x for x in plans.catalog() if x["id"].lower() == plan_id.lower()), None)
    if found is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="No such plan type")
    return found


class CompareRequest(BaseModel):
    ids: list[str] = Field(..., max_length=16)


@router.post("/compare")
async def compare(body: CompareRequest, current_user: CurrentUser) -> dict[str, Any]:
    return plans.compare(body.ids)


class LifeCalculator(BaseModel):
    income: float = Field(..., gt=0, le=1e10)
    years: int = Field(..., ge=1, le=60)
    inflation: float = Field(..., ge=0, le=20, description="% a year the income grows")
    existing_cover: float = Field(0, ge=0, le=1e11)
    spouse_income: float = Field(0, ge=0, le=1e10)
    monthly_expenses: float = Field(0, ge=0, le=1e9)


@router.post("/calculators/life")
async def life_calculator(body: LifeCalculator, current_user: CurrentUser) -> dict[str, Any]:
    """Human life value: the cover that replaces what the family loses, after a working partner's take-home."""
    return calculate_hlv(body.income, body.years, body.inflation, body.existing_cover,
                         income_to_replace(body.income, body.spouse_income, body.monthly_expenses * 12))


class RiskScenario(BaseModel):
    scenario: Literal["death", "illness", "disability"]
    cost: float = Field(..., gt=0, le=1e10, description="treatment or final costs today")
    years: int = Field(..., ge=1, le=50, description="recovery window")
    inflation: float = Field(..., ge=0, le=25)
    existing_cover: float = Field(0, ge=0, le=1e11)
    age: int = Field(35, ge=18, le=100)
    income: float = Field(0, ge=0, le=1e10)
    monthly_expenses: float = Field(0, ge=0, le=1e9)


@router.post("/calculators/risk")
async def risk_simulator(body: RiskScenario, current_user: CurrentUser) -> dict[str, Any]:
    """What a death, illness or disability would cost, how much your cover absorbs, and how long it lasts."""
    return plans.simulate_risk(**body.model_dump())


class HealthPlanner(BaseModel):
    adults: int = Field(..., ge=1, le=6)
    children: int = Field(..., ge=0, le=10)
    city_tier: CityTier
    employer_cover: float = Field(0, ge=0, le=1e9)
    existing_cover: float = Field(0, ge=0, le=1e9)
    risks: list[str] = Field(default_factory=list, max_length=10)
    eldest_age: int = Field(35, ge=18, le=100)


@router.post("/calculators/health")
async def health_planner(body: HealthPlanner, current_user: CurrentUser) -> dict[str, Any]:
    """Family health cover by city, family size and risks, as a base policy plus a super top-up."""
    return plan_health_cover(body.adults, body.children, body.city_tier, body.existing_cover, body.risks, body.eldest_age, body.employer_cover)


MAX_SNAPSHOTS = 50


class SnapshotRequest(BaseModel):
    name: str = Field(..., min_length=1, max_length=200)


@router.get("/snapshots")
async def snapshots(current_user: CurrentUser, db: DBSession) -> list[dict[str, Any]]:
    """Dated snapshots of your cover plan, newest first, to see how the gaps change."""
    user = await _user(db, current_user)
    return list(user.protection_snapshots or [])


@router.post("/snapshots", status_code=status.HTTP_201_CREATED)
async def save_snapshot(body: SnapshotRequest, current_user: CurrentUser, db: DBSession) -> dict[str, Any]:
    """Record today's score, gaps and premium; the figures come from your saved details, never from the request."""
    user, profile = await _profile(db, current_user)
    s = build_strategy(profile)
    snap = {"id": secrets.token_hex(6), "name": body.name.strip(), "saved_on": date.today().isoformat(), "score": s["score"],
            "rating": s["rating"], "life_gap": s["life"]["gap"], "health_gap": s["health"]["gap"] + (s["parents_health"] or {}).get("gap", 0),
            "annual_premium": s["affordability"]["estimated_annual_premium"]}
    user.protection_snapshots = [snap, *(user.protection_snapshots or [])][:MAX_SNAPSHOTS]
    await db.commit()
    return snap


@router.delete("/snapshots/{snapshot_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_snapshot(snapshot_id: str, current_user: CurrentUser, db: DBSession) -> None:
    user = await _user(db, current_user)
    kept = [x for x in (user.protection_snapshots or []) if x.get("id") != snapshot_id]
    if len(kept) == len(user.protection_snapshots or []):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="No such snapshot")
    user.protection_snapshots = kept or None
    await db.commit()


# ---- AI: a written plan, calculator explanations, a profile from a description, and a policy PDF read
AI_PER_HOUR = 30
MAX_PDF_BYTES = 10 * 1024 * 1024


async def _ai(redis: Any, current_user: dict, make: Any) -> Any:
    await enforce_rate_limit(redis, f"protection-ai:{current_user['id']}", AI_PER_HOUR, 3600)
    try:
        return await make()
    except ai.AiError as e:
        logger.error(f"Protection AI failed: {e}")
        raise HTTPException(status.HTTP_502_BAD_GATEWAY, "The assistant is unavailable right now; try again in a minute") from e


@router.post("/ai/plan", response_model=ai.WrittenPlan)
async def written_plan(current_user: CurrentUser, db: DBSession, redis: RedisClient) -> Any:
    """Your cover plan written out: where you stand, what to do in order, and what to watch."""
    _, profile = await _profile(db, current_user)
    return await _ai(redis, current_user, lambda: ai.written_plan(current_user, redis, profile, build_strategy(profile)))


class ExplainRequest(BaseModel):
    calculator: Literal["life", "health", "risk"]
    inputs: dict[str, Any] = Field(..., max_length=20)
    result: dict[str, Any] = Field(..., max_length=20)


@router.post("/ai/explain", response_model=ai.Explanation)
async def explain(body: ExplainRequest, current_user: CurrentUser, redis: RedisClient) -> Any:
    """A calculator result in plain words: what drives it, and what would move it."""
    return await _ai(redis, current_user, lambda: ai.explain(current_user, redis, body.calculator, body.inputs, body.result))


class DescribeRequest(BaseModel):
    description: str = Field(..., min_length=10, max_length=2000)


@router.post("/ai/describe", response_model=ai.ProfileDraft)
async def describe(body: DescribeRequest, current_user: CurrentUser, redis: RedisClient) -> Any:
    """Your household from your own words, to review in the form; nothing is saved."""
    return await _ai(redis, current_user, lambda: ai.draft_profile(current_user, body.description))


@router.post("/ai/policy")
async def read_policy(current_user: CurrentUser, db: DBSession, redis: RedisClient, file: UploadFile = File(...)) -> dict[str, Any]:
    """A policy document's key terms, exclusions, waiting periods and red flags, and how much of your gap it closes."""
    pdf = await file.read(MAX_PDF_BYTES + 1)
    if len(pdf) > MAX_PDF_BYTES:
        raise HTTPException(status.HTTP_413_CONTENT_TOO_LARGE, "The PDF is over 10 MB")
    if not pdf.startswith(b"%PDF"):
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "That isn't a PDF")
    found = _saved(await _user(db, current_user))
    strategy = build_strategy(found[0]) if found else None
    out: dict[str, Any] = await _ai(redis, current_user, lambda: ai.read_policy(current_user, redis, (file.filename or "policy.pdf")[:100], pdf, strategy))
    return out


# ---- For the chat assistant (web and Slack)
COVER_PROMPT = """
Insurance cover (my_cover tool):
- Use my_cover for any question about life, health, critical-illness or accident insurance, the user's cover gaps, \
premiums, which plan type or insurer to choose, or cover for a family member. Quote its figures; never invent them.
- Plan premiums are estimates for plan types, never an insurer's quote: never attach them to a named insurer; \
tell the user to get actual quotes before buying.
- Name insurers only when the user asks which insurer to choose or about a named insurer.
- Choosing an insurer: use only the ranked IRDAI records in my_cover (life insurers for term cover, health insurers \
for health cover). Give the top three of the relevant ranking in its order, with score, and its strengths and \
watch-out quoted as figures (e.g. "100% paid within 30 days, 5.1 complaints per 10,000 policies"), saying they're \
IRDAI claim and service records; never reorder or rank by your own judgment, and present it as a \
ranking of published records, not advice to buy. General insurers selling health are unranked: quote only their \
claims ratio (over 100% means paying out more than they earn) and solvency (below 1.5 is under IRDAI's minimum).
- If my_cover says no details are saved, point the user to the Insurance cover page."""

COVER_TOOL: ChatCompletionToolParam = {"type": "function", "function": {
    "name": "my_cover",
    "description": "The user's insurance cover plan: life, health, critical-illness and accident needs and gaps, "
                   "estimated premiums, findings, the plan types recommended for each gap, the family plan, and "
                   "insurers ranked on IRDAI claim records for this household.",
    "parameters": {"type": "object", "properties": {}},
}}


async def my_cover(user: dict, db: Any) -> dict[str, Any]:
    u = await db.get(User, int(user["id"]))
    found = _saved(u) if u else None
    if found is None:
        return {"note": "no household details saved yet; the user can enter them on the Insurance cover page"}
    profile = found[0]
    s = build_strategy(profile)
    ranking = plans.rank_insurers(profile, s)
    compact = ("insurer", "rank", "score", "strengths", "watch_out", "three_year", "solvency_ratio")
    return {
        "score": s["score"], "rating": s["rating"], "life": s["life"], "health": {k: s["health"][k] for k in ("recommended_cover", "existing", "gap")},
        "parents_health": s["parents_health"], "critical_illness": s["critical_illness"], "personal_accident": s["personal_accident"],
        "premiums": {k: s["affordability"][k] for k in ("estimated_annual_premium", "premium_budget", "tax")},
        "findings": [f"{i['title']}: {i['detail']}" for i in s["insights"]],
        "plan_types": [{"type": t["label"], "cover": t["cover"], "recommended": next((o["name"] for o in t["options"] if o["recommended"]), None),
                        "why": t["recommendation_reason"], "options": [{"name": o["name"], "annual_premium": o["annual_premium"], "best_for": o["best_for"]} for o in t["options"]]}
                       for t in plans.options_for(profile, s)],
        "family": plans.plan_family(profile, s),
        "insurers": {"period": plans.data()["source"]["three_year_period"], "adjustments": ranking["adjustments"],
                     "life": [{k: r[k] for k in compact} for r in ranking["life"]], "health": [{k: r[k] for k in compact} for r in ranking["health"]],
                     "general_health_unranked": plans.data()["general_health"]},
    }
