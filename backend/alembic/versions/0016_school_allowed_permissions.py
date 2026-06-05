"""add school_permissions (per-school allowed permission pool)

The super admin can restrict which permissions a school may use. No rows for a
school == unrestricted. Per-school role copies and user reassignment are handled
idempotently by the RBAC seed on startup (and at school creation).

Revision ID: 0016
Revises: 0015
Create Date: 2026-06-05
"""
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import UUID

revision: str = "0016"
down_revision: str | None = "0015"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "school_permissions",
        sa.Column(
            "school_id",
            UUID(as_uuid=True),
            sa.ForeignKey("schools.id", ondelete="CASCADE"),
            primary_key=True,
        ),
        sa.Column(
            "permission_id",
            UUID(as_uuid=True),
            sa.ForeignKey("permissions.id", ondelete="CASCADE"),
            primary_key=True,
        ),
    )
    op.execute(
        """
        DO $$
        BEGIN
            IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'app_runtime') THEN
                GRANT SELECT, INSERT, UPDATE, DELETE ON school_permissions TO app_runtime;
            END IF;
        END$$;
        """
    )


def downgrade() -> None:
    op.drop_table("school_permissions")
