"""Insurance cover planning: the household's details in, its life, health, critical-illness and accident cover needs,
gaps, prices and findings out (app.services.protection). What Quantara already knows is offered as a starting point."""

from datetime import date
from typing import Any

from fastapi import APIRouter, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy import select

from app.api.v1.portfolio import _merged
from app.core.dependencies import CurrentUser, DBSession
from app.models.portfolio import Portfolio
from app.models.user import User
from app.services.protection import ProtectionProfile, build_strategy

router = APIRouter()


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


@router.get("", response_model=Protection)
async def get_protection(current_user: CurrentUser, db: DBSession) -> Protection:
    """Your saved household details, the cover plan they give, and what Quantara can fill in for you."""
    user = await _user(db, current_user)
    suggested = await _suggested(db, user)
    if not user.protection_profile:
        return Protection(suggested=suggested)
    saved = dict(user.protection_profile)
    saved_on = date.fromisoformat(saved.pop("saved_on")) if saved.get("saved_on") else None
    profile = ProtectionProfile(**saved)
    if saved_on:  # read back a year older for each year since it was saved
        profile.age = min(80, profile.age + _years_since(saved_on))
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
