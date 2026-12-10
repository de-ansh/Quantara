"""AI summary of an exchange filing: headline, key point, category, sentiment and a short summary

Revision ID: 20261210_0035
Revises: 20261204_0034
Create Date: 2026-12-10 12:00:00

"""
from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = '20261210_0035'
down_revision: str | None = '20261204_0034'
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

COLUMNS = (
    ("ai_headline", sa.String(200), "AI headline of the filing"),
    ("ai_hook", sa.String(300), "AI: the one most notable fact"),
    ("ai_category", sa.String(40), "AI category, one of filing_summary.CATEGORIES"),
    ("ai_sentiment", sa.String(10), "AI: Positive, Neutral or Negative for shareholders"),
    ("ai_summary", sa.Text(), "AI summary, one or two sentences"),
)


def upgrade() -> None:
    for name, type_, comment in COLUMNS:
        op.add_column("exchange_filings", sa.Column(name, type_, nullable=True, comment=comment))


def downgrade() -> None:
    for name, _, _ in reversed(COLUMNS):
        op.drop_column("exchange_filings", name)
