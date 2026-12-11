"""Clear results PDF links that NSE sent as the text "null" (stored as .../corporate/null)

Revision ID: 20261211_0036
Revises: 20261210_0035
Create Date: 2026-12-11 12:00:00

"""
from collections.abc import Sequence

from alembic import op

revision: str = '20261211_0036'
down_revision: str | None = '20261210_0035'
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute("UPDATE quarterly_results SET pdf_url = NULL WHERE pdf_url LIKE '%/null'")


def downgrade() -> None:
    pass  # the broken links aren't worth restoring
