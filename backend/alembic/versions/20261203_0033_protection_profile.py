"""Protection profile and snapshots: the household details the insurance cover planner works from, and dated
snapshots of its score, gaps and premiums

Revision ID: 20261203_0033
Revises: 20261202_0032
Create Date: 2026-12-03 12:00:00

"""
from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = '20261203_0033'
down_revision: str | None = '20261202_0032'
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("users", sa.Column("protection_profile", sa.JSON(), nullable=True))
    op.add_column("users", sa.Column("protection_snapshots", sa.JSON(), nullable=True))


def downgrade() -> None:
    op.drop_column("users", "protection_snapshots")
    op.drop_column("users", "protection_profile")
