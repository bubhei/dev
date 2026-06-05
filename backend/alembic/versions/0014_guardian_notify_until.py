"""add student_guardians.notify_until

Paid notification coverage for an additional guardian expires; renewing means
paying again. ``notify_enabled`` remains the no-expiry admin override.

Revision ID: 0014
Revises: 0013
Create Date: 2026-06-05
"""
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0014"
down_revision: str | None = "0013"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("student_guardians", sa.Column("notify_until", sa.Date(), nullable=True))


def downgrade() -> None:
    op.drop_column("student_guardians", "notify_until")
