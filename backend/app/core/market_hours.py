"""When NSE trades: Monday to Friday, 9:15 to 15:30 IST. Exchange holidays aren't known here, so on a holiday the
fast refresh simply finds no new trades."""

from datetime import UTC, datetime
from zoneinfo import ZoneInfo

IST = ZoneInfo("Asia/Kolkata")


def nse_open(now: datetime | None = None) -> bool:
    ist = (now or datetime.now(UTC)).astimezone(IST)
    minutes = ist.hour * 60 + ist.minute
    return ist.weekday() < 5 and 9 * 60 + 15 <= minutes <= 15 * 60 + 30
