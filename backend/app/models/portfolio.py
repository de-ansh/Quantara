"""Portfolio and Position models for user portfolio management."""

from datetime import date, datetime

from sqlalchemy import JSON, Date, DateTime, Float, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.clock import utcnow
from app.core.database import Base
from app.models.mutual_fund import MutualFund


class Portfolio(Base):
    """Portfolio model representing a user's multi-asset portfolio."""

    __tablename__ = "portfolios"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    user_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("users.id"), nullable=False, index=True
    )
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    initial_investment: Mapped[float] = mapped_column(Float, default=100000.0, nullable=False)
    # Last tradebook import: {"imported_at", "trades", "excluded": [symbols left out], "warnings": [...]}
    tradebook: Mapped[dict | None] = mapped_column(JSON, nullable=True)

    # Relationships
    positions: Mapped[list["PortfolioPosition"]] = relationship(
        "PortfolioPosition",
        back_populates="portfolio",
        cascade="all, delete-orphan",
        lazy="selectin",
    )
    funds: Mapped[list["PortfolioFund"]] = relationship(
        "PortfolioFund",
        cascade="all, delete-orphan",
        passive_deletes=True,
        lazy="selectin",
    )

    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, default=utcnow, onupdate=utcnow, nullable=False
    )

    def __repr__(self) -> str:
        return f"<Portfolio(id={self.id}, user_id={self.user_id}, name={self.name})>"


class PortfolioPosition(Base):
    """Position model representing an asset holding within a portfolio."""

    __tablename__ = "portfolio_positions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    portfolio_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("portfolios.id"), nullable=False, index=True
    )
    ticker: Mapped[str] = mapped_column(
        String(20), ForeignKey("stocks.ticker"), nullable=False, index=True
    )
    shares: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    cost_basis: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    weight: Mapped[float] = mapped_column(
        Float, nullable=False, comment="Target portfolio weight (0.0 - 1.0)"
    )

    # Relationship
    portfolio: Mapped["Portfolio"] = relationship("Portfolio", back_populates="positions")

    def __repr__(self) -> str:
        return f"<PortfolioPosition(ticker={self.ticker}, weight={self.weight})>"


class PortfolioFund(Base):
    """Units of a mutual fund scheme held in a portfolio (valued at NAV, not in the simulator)."""

    __tablename__ = "portfolio_funds"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    portfolio_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("portfolios.id", ondelete="CASCADE"), nullable=False, index=True
    )
    scheme_code: Mapped[int] = mapped_column(Integer, ForeignKey("mutual_funds.scheme_code"), nullable=False)
    units: Mapped[float] = mapped_column(Float, nullable=False)
    cost_basis: Mapped[float] = mapped_column(Float, default=0.0, nullable=False, comment="Average cost per unit")

    fund: Mapped["MutualFund"] = relationship("MutualFund", lazy="selectin")


class PortfolioTrade(Base):
    """One executed buy or sell from an imported broker tradebook: the buy dates behind a portfolio's holdings."""

    __tablename__ = "portfolio_trades"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    portfolio_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("portfolios.id", ondelete="CASCADE"), nullable=False, index=True
    )
    symbol: Mapped[str] = mapped_column(String(20), nullable=False)  # tracked ticker when known, else as given
    day: Mapped[date] = mapped_column(Date, nullable=False)
    side: Mapped[str] = mapped_column(String(4), nullable=False)  # buy | sell
    quantity: Mapped[float] = mapped_column(Float, nullable=False)
    price: Mapped[float] = mapped_column(Float, nullable=False)


class PortfolioValue(Base):
    """A portfolio's value and invested amount on one day, per currency: the record its value chart is drawn from.

    Rewritten on every price pass, so a day's row ends at that day's closing value.
    """

    __tablename__ = "portfolio_values"

    portfolio_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("portfolios.id", ondelete="CASCADE"), primary_key=True
    )
    day: Mapped[date] = mapped_column(Date, primary_key=True)
    currency: Mapped[str] = mapped_column(String(3), primary_key=True)
    market_value: Mapped[float] = mapped_column(Float, nullable=False, comment="Holdings at that day's price or NAV")
    cost_value: Mapped[float] = mapped_column(Float, nullable=False, comment="What those holdings cost")
