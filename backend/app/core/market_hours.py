"""When NSE trades: Monday to Friday, 9:15 to 15:30 IST. Exchange holidays aren't known here, so on a holiday the
fast refresh simply finds no new trades."""

from datetime import UTC, datetime
from zoneinfo import ZoneInfo

IST = ZoneInfo("Asia/Kolkata")


def nse_open(now: datetime | None = None) -> bool:
    ist = (now or datetime.now(UTC)).astimezone(IST)
    minutes = ist.hour * 60 + ist.minute
    return ist.weekday() < 5 and 9 * 60 + 15 <= minutes <= 15 * 60 + 30


def nse_traded_today(now: datetime | None = None) -> bool:
    """Whether today's session has begun (and maybe ended): from 9:15 IST on a weekday until midnight."""
    ist = (now or datetime.now(UTC)).astimezone(IST)
    return ist.weekday() < 5 and ist.hour * 60 + ist.minute >= 9 * 60 + 15
