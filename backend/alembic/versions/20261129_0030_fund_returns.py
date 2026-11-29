"""Fund track records: 1/3/5-year returns from NAV history, to compare a fund with its peers

Revision ID: 20261129_0030
Revises: 20261125_0029
Create Date: 2026-11-29 12:00:00

"""
from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = '20261129_0030'
down_revision: str | None = '20261125_0029'
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    for years in (1, 3, 5):
        op.add_column("mutual_funds", sa.Column(f"return_{years}y_pct", sa.Float(), nullable=True))
    op.add_column("mutual_funds", sa.Column("returns_checked_at", sa.DateTime(), nullable=True))


def downgrade() -> None:
    op.drop_column("mutual_funds", "returns_checked_at")
    for years in (5, 3, 1):
        op.drop_column("mutual_funds", f"return_{years}y_pct")
