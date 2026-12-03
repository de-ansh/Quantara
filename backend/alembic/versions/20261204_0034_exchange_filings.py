"""Exchange filings from NSE's and BSE's RSS feeds, and Yahoo's next results date per stock

Revision ID: 20261204_0034
Revises: 20261203_0033
Create Date: 2026-12-04 12:00:00

"""
from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = '20261204_0034'
down_revision: str | None = '20261203_0033'
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "exchange_filings",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("source", sa.String(3), nullable=False, comment="nse or bse"),
        sa.Column("feed", sa.String(20), nullable=False,
                  comment="announcements, results, board_meetings or corporate_actions"),
        sa.Column("link", sa.String(600), nullable=False),
        sa.Column("company", sa.String(255), nullable=False),
        sa.Column("scrip", sa.String(20), nullable=True, comment="BSE scrip code"),
        sa.Column("ticker", sa.String(30), nullable=True, comment="NSE ticker when matched"),
        sa.Column("subject", sa.Text(), nullable=True),
        sa.Column("published_at", sa.DateTime(), nullable=False, comment="IST, as published"),
        sa.Column("fetched_at", sa.DateTime(), nullable=False),
        sa.UniqueConstraint("source", "feed", "link", "company", name="uq_exchange_filing"),
    )
    op.create_index("ix_exchange_filings_feed", "exchange_filings", ["feed"])
    op.create_index("ix_exchange_filings_ticker", "exchange_filings", ["ticker"])
    op.create_index("ix_exchange_filings_published_at", "exchange_filings", ["published_at"])
    op.add_column("stocks", sa.Column("next_results_date", sa.Date(), nullable=True))
    op.add_column("stocks", sa.Column("results_date_checked_at", sa.DateTime(), nullable=True))


def downgrade() -> None:
    op.drop_column("stocks", "results_date_checked_at")
    op.drop_column("stocks", "next_results_date")
    op.drop_table("exchange_filings")
