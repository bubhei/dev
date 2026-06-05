"""add student_guardians.notify_enabled

The primary guardian is notified for free; each additional guardian only
receives attendance notifications once enabled (paid for) — PRD §3.8.

Revision ID: 0012
Revises: 0011
Create Date: 2026-06-05
"""
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0012"
down_revision: str | None = "0011"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "student_guardians",
        sa.Column(
            "notify_enabled",
            sa.Boolean(),
            nullable=False,
            server_default=sa.false(),
        ),
    )
    op.alter_column("student_guardians", "notify_enabled", server_default=None)


def downgrade() -> None:
    op.drop_column("student_guardians", "notify_enabled")
