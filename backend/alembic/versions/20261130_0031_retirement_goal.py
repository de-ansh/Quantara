"""Retirement goal: the Retirement calculator's inputs, saved to track progress against

Revision ID: 20261130_0031
Revises: 20261129_0030
Create Date: 2026-11-30 12:00:00

"""
from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = '20261130_0031'
down_revision: str | None = '20261129_0030'
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("users", sa.Column("retirement_goal", sa.JSON(), nullable=True))


def downgrade() -> None:
    op.drop_column("users", "retirement_goal")
