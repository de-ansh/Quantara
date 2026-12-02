"""SIP fund choices: per asset class, the fund the monthly SIP goes into (instead of what you hold)

Revision ID: 20261202_0032
Revises: 20261130_0031
Create Date: 2026-12-02 12:00:00

"""
from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = '20261202_0032'
down_revision: str | None = '20261130_0031'
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("users", sa.Column("sip_funds", sa.JSON(), nullable=True))


def downgrade() -> None:
    op.drop_column("users", "sip_funds")
