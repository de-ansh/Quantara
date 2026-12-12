"""Daily value and invested amount of each portfolio, per currency

Revision ID: 20261212_0037
Revises: 20261211_0036
Create Date: 2026-12-12 12:00:00

"""
from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = '20261212_0037'
down_revision: str | None = '20261211_0036'
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "portfolio_values",
        sa.Column("portfolio_id", sa.Integer(), sa.ForeignKey("portfolios.id", ondelete="CASCADE"), primary_key=True),
        sa.Column("day", sa.Date(), primary_key=True),
        sa.Column("currency", sa.String(3), primary_key=True),
        sa.Column("market_value", sa.Float(), nullable=False, comment="Holdings at that day's price or NAV"),
        sa.Column("cost_value", sa.Float(), nullable=False, comment="What those holdings cost"),
    )


def downgrade() -> None:
    op.drop_table("portfolio_values")
