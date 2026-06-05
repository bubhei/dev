"""add payments.student_guardian_id

Lets a payment target a specific student<->guardian link: a parent pays to
enable premium notifications for an additional guardian (PRD §3.8).

Revision ID: 0013
Revises: 0012
Create Date: 2026-06-05
"""
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import UUID

revision: str = "0013"
down_revision: str | None = "0012"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "payments",
        sa.Column(
            "student_guardian_id",
            UUID(as_uuid=True),
            sa.ForeignKey("student_guardians.id", ondelete="SET NULL"),
            nullable=True,
        ),
    )


def downgrade() -> None:
    op.drop_column("payments", "student_guardian_id")
