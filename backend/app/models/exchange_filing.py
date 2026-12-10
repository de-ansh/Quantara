"""One item from NSE's or BSE's public RSS feeds (announcements, results, board meetings, corporate actions).

The feeds hold only the latest few items, so they are polled every couple of minutes and kept here: this is what
the Filings, Earnings calls and Events pages read when NSE's website API refuses the server.
"""

from datetime import datetime

from sqlalchemy import DateTime, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.core.clock import utcnow
from app.core.database import Base


class ExchangeFiling(Base):
    __tablename__ = "exchange_filings"
    __table_args__ = (UniqueConstraint("source", "feed", "link", "company", name="uq_exchange_filing"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    source: Mapped[str] = mapped_column(String(3), nullable=False, comment="nse or bse")
    feed: Mapped[str] = mapped_column(String(20), nullable=False, index=True,
                                      comment="announcements, results, board_meetings or corporate_actions")
    link: Mapped[str] = mapped_column(String(600), nullable=False)
    company: Mapped[str] = mapped_column(String(255), nullable=False)
    scrip: Mapped[str | None] = mapped_column(String(20), nullable=True, comment="BSE scrip code")
    ticker: Mapped[str | None] = mapped_column(String(30), nullable=True, index=True, comment="NSE ticker when matched")
    subject: Mapped[str | None] = mapped_column(Text, nullable=True)
    published_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, index=True, comment="IST, as published")
    fetched_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, nullable=False)
    # Filled for filings on held or watched stocks (services/filing_summary.py)
    ai_headline: Mapped[str | None] = mapped_column(String(200), nullable=True, comment="AI headline of the filing")
    ai_hook: Mapped[str | None] = mapped_column(String(300), nullable=True, comment="AI: the one most notable fact")
    ai_category: Mapped[str | None] = mapped_column(String(40), nullable=True,
                                                    comment="AI category, one of filing_summary.CATEGORIES")
    ai_sentiment: Mapped[str | None] = mapped_column(String(10), nullable=True,
                                                     comment="AI: Positive, Neutral or Negative for shareholders")
    ai_summary: Mapped[str | None] = mapped_column(Text, nullable=True, comment="AI summary, one or two sentences")
